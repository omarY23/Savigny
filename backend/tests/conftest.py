import pytest
from app.core.config import settings


@pytest.fixture(autouse=True)
def disable_external_pacing_in_offline_tests(monkeypatch):
    # Production .env settings must never cause offline tests to sleep.
    monkeypatch.setattr(settings, "external_tokens_per_minute", 0)
    monkeypatch.setattr(settings, "external_min_request_interval_seconds", 0)
    monkeypatch.setattr(settings, "external_run_token_budget", 0)
