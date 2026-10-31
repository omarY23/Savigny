import httpx
import pytest
from pydantic import BaseModel

from app.core.config import settings
from app.llm.providers.api import APIProvider, ProviderRateLimitError
from app.llm.progress import report_to, emit
from app.api.jobs import AnalysisJob, _run


class Output(BaseModel):
    value: str


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setattr(settings, "llm_cache_enabled", False)
    monkeypatch.setattr(settings, "external_rate_limit_wait_seconds", 2)
    sleeps = []
    monkeypatch.setattr("app.llm.providers.api.time.sleep", sleeps.append)
    provider = APIProvider(model="fast", fallback_model="strong", provider_name="test",
                           api_key="fake", base_url="https://example.invalid")
    return provider, sleeps


def response(status, retry="2", content=None):
    return httpx.Response(status, headers={"retry-after": retry},
                          request=httpx.Request("POST", "https://example.invalid"),
                          json=content or {"error": {"code": "rate_limit_exceeded"}})


def run(provider):
    return provider.structured(system="test", prompt="synthetic", schema=Output, max_retries=3)


def test_exhaustion_does_not_restart_output_retries_or_switch_models(setup, monkeypatch):
    provider, sleeps = setup
    calls = []
    def post(*args, **kwargs):
        calls.append(kwargs["json"]["model"])
        return response(429)
    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(ProviderRateLimitError, match="HTTP 429"):
        run(provider)
    assert sleeps == [2]
    assert calls == ["fast", "fast"]


def test_long_retry_after_is_not_shortened(setup, monkeypatch):
    provider, sleeps = setup
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: response(429, "3600"))
    with pytest.raises(ProviderRateLimitError, match="3600 seconds"):
        run(provider)
    assert sleeps == []


def test_transient_limit_publishes_wait_and_clears_it(setup, monkeypatch):
    provider, sleeps = setup
    responses = iter([response(429), response(200, content={"choices": [{"message": {"content": '{"value":"ok"}'}}]})])
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: next(responses))
    events = []
    with report_to(events.append):
        assert run(provider).value == "ok"
    assert sleeps == [2]
    assert any(e.get("phase") == "rate_limited" and e.get("retry_at") for e in events)
    assert events[-1] == {}


def test_budget_shared_with_output_repairs(setup, monkeypatch):
    provider, sleeps = setup
    responses = iter([response(429), response(200, content={"choices": [{"message": {"content": '{}'}}]}), response(429)])
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: next(responses))
    with pytest.raises(ProviderRateLimitError):
        run(provider)
    assert sleeps == [2]


def test_worker_publishes_detail_and_cleans_listener():
    job = AnalysisJob(id="test", filenames=[])
    def work(paths, progress):
        emit({"phase": "rate_limited"})
        assert job.public()["detail"]["phase"] == "rate_limited"
        progress(1, 2)
        return {"ok": True}
    _run(job, [], work)
    emit({"unexpected": True})
    assert job.status == "done"
    assert job.detail == {}
    assert job.done == 1
