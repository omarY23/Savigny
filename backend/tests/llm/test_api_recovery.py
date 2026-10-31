import json
from typing import Literal

import httpx
import pytest
from pydantic import BaseModel

from app.core.config import settings
from app.llm.providers.api import APIProvider


class Item(BaseModel):
    category: Literal["alpha", "beta"]
    condition: str | None = None


class Output(BaseModel):
    items: list[Item]


def rejected(generation, code="json_validate_failed", status=400):
    return httpx.Response(status, request=httpx.Request("POST", "https://provider.invalid/chat/completions"),
                          json={"error": {"code": code, "message": "Schema invalid",
                                          "failed_generation": json.dumps(generation)}})


def success(generation):
    return httpx.Response(200, request=httpx.Request("POST", "https://provider.invalid/chat/completions"),
                          json={"choices": [{"message": {"content": json.dumps(generation)}}]})


@pytest.fixture
def provider(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "llm_cache_dir", str(tmp_path))
    monkeypatch.setattr(settings, "llm_cache_enabled", False)
    return APIProvider(model="fast", fallback_model="strong", provider_name="test-provider",
                       api_key="test-only", base_url="https://provider.invalid")


def run(provider, **kwargs):
    return provider.structured(system="Return the requested schema", prompt="Extract items",
                               schema=Output, strict_schema=True, **kwargs)


def test_provider_rejection_for_omitted_defaults_is_validated_locally(provider, monkeypatch):
    calls = []
    def post(*args, **kwargs):
        calls.append(kwargs["json"])
        return rejected({"items": [{"category": "alpha"}]})
    monkeypatch.setattr(httpx, "post", post)
    result = run(provider)
    assert result.items[0].condition is None
    assert len(calls) == 1


def test_invalid_enum_is_repaired_or_escalated_not_mapped_to_another_value(provider, monkeypatch):
    models = []
    responses = [rejected({"items": [{"category": "not-allowed"}]}),
                 rejected({"items": [{"category": "still-not-allowed"}]}),
                 success({"items": [{"category": "beta", "condition": None}]})]
    def post(*args, **kwargs):
        models.append(kwargs["json"]["model"])
        return responses.pop(0)
    monkeypatch.setattr(httpx, "post", post)
    result = run(provider, max_retries=1)
    assert result.items[0].category == "beta"
    assert models == ["fast", "fast", "strong"]


def test_invalid_values_or_extra_fields_are_not_accepted_as_default_recovery():
    assert APIProvider._recover_declared_defaults(rejected({"items": [{"category": "invalid"}]}), Output) is None
    assert APIProvider._recover_declared_defaults(rejected({"items": [{"category": "alpha", "invented": True}]}), Output) is None
    assert APIProvider._recover_declared_defaults(rejected({"items": []}, code="invalid_api_key"), Output) is None


def test_authentication_and_request_errors_do_not_trigger_model_fallback(provider, monkeypatch):
    models = []
    def post(*args, **kwargs):
        models.append(kwargs["json"]["model"])
        return rejected({}, code="invalid_api_key", status=401)
    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(RuntimeError, match="schema=Output, status=401, code=invalid_api_key"):
        run(provider, max_retries=0)
    assert models == ["fast"]


def test_errors_expose_protocol_metadata_without_document_content(provider, monkeypatch, caplog):
    provider._fallback_model = None
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: rejected({"PrivateTenderText": True}))
    with pytest.raises(RuntimeError) as error:
        run(provider, max_retries=0)
    assert "schema=Output" in str(error.value)
    assert "code=json_validate_failed" in str(error.value)
    assert "PrivateTenderText" not in caplog.text
    assert "PrivateTenderText" not in str(error.value)


def test_default_recovery_is_cached_only_after_successful_validation(provider, monkeypatch):
    monkeypatch.setattr(settings, "llm_cache_enabled", True)
    calls = []
    def post(*args, **kwargs):
        calls.append(1)
        return rejected({"items": [{"category": "alpha"}]})
    monkeypatch.setattr(httpx, "post", post)
    assert run(provider) == run(provider)
    assert len(calls) == 1


def test_schema_rejection_switches_to_json_mode_with_local_validation(provider, monkeypatch):
    from copy import deepcopy
    calls = []
    responses = iter([rejected({"items": [{"category": "invalid"}]}),
                      success({"items": [{"category": "beta", "condition": None}]})])
    def post(*args, **kwargs):
        calls.append(deepcopy(kwargs["json"]))
        return next(responses)
    monkeypatch.setattr(httpx, "post", post)
    assert run(provider, max_retries=1).items[0].category == "beta"
    assert calls[0]["response_format"]["type"] == "json_schema"
    assert calls[1]["response_format"] == {"type": "json_object"}
    assert "JSON schema" in calls[1]["messages"][0]["content"]


def test_json_mode_invalid_output_is_never_accepted(provider, monkeypatch):
    from app.llm.providers.api import StructuredOutputError
    provider._fallback_model = None
    responses = iter([rejected({"items": [{"category": "invalid"}]}),
                      success({"items": [{"category": "still-invalid"}]})])
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: next(responses))
    with pytest.raises(StructuredOutputError):
        run(provider, max_retries=1)


def test_local_validation_errors_provide_repair_feedback(provider, monkeypatch):
    from copy import deepcopy
    calls = []
    responses = iter([success({"items": [{"category": "invalid"}]}),
                      success({"items": [{"category": "alpha"}]})])
    def post(*args, **kwargs):
        calls.append(deepcopy(kwargs["json"]))
        return next(responses)
    monkeypatch.setattr(httpx, "post", post)
    assert run(provider, max_retries=1).items[0].category == "alpha"
    assert "Validation errors" in calls[1]["messages"][-1]["content"]


def test_413_never_retries_unchanged_or_switches_models(provider, monkeypatch):
    from app.llm.providers.api import RequestTooLargeError
    calls = []
    def post(*args, **kwargs):
        calls.append(kwargs["json"]["model"])
        return rejected({}, code="rate_limit_exceeded", status=413)
    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(RequestTooLargeError, match="status=413"):
        run(provider, max_retries=3)
    assert calls == ["fast"]


def test_transient_connection_failure_recovers_without_output_retry(provider, monkeypatch):
    sleeps, calls = [], []
    monkeypatch.setattr("app.llm.providers.api.time.sleep", sleeps.append)
    monkeypatch.setattr(settings, "external_connect_retry_delay_seconds", 1)
    def post(*args, **kwargs):
        calls.append(kwargs["json"]["model"])
        if len(calls) < 3:
            raise httpx.ConnectError("private network diagnostic")
        return success({"items": [{"category": "alpha"}]})
    monkeypatch.setattr(httpx, "post", post)
    assert run(provider, max_retries=0).items[0].category == "alpha"
    assert sleeps == [1, 2]
    assert calls == ["fast"] * 3


def test_persistent_connection_failure_is_bounded_and_does_not_switch_models(provider, monkeypatch, caplog):
    from app.llm.providers.api import ProviderConnectionError
    calls = []
    monkeypatch.setattr(settings, "external_connect_retries", 2)
    monkeypatch.setattr("app.llm.providers.api.time.sleep", lambda _: None)
    def post(*args, **kwargs):
        calls.append(kwargs["json"]["model"])
        raise httpx.ConnectError("private network diagnostic")
    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(ProviderConnectionError, match="after 3 attempts") as error:
        run(provider, max_retries=5)
    assert calls == ["fast"] * 3
    assert "private network diagnostic" not in str(error.value)
    assert "private network diagnostic" not in caplog.text
