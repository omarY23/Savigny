import pytest
from app.core.config import settings
from app.llm import usage


def test_budget_blocks_request_before_spending_more(monkeypatch):
    monkeypatch.setattr(settings, "external_run_token_budget", 150)
    payload = {"messages": [], "max_completion_tokens": 100}
    with usage.usage_budget():
        usage.reserve(payload, "test")
        with pytest.raises(usage.TokenBudgetExceeded):
            usage.reserve(payload, "test")
    with usage.usage_budget():
        usage.reserve(payload, "test")


def test_pacing_shared_between_requests_and_publishes_wait(monkeypatch):
    monkeypatch.setattr(settings, "external_tokens_per_minute", 6000)
    monkeypatch.setattr(settings, "external_min_request_interval_seconds", 15)
    monkeypatch.setattr(usage, "_next_request", 0)
    monkeypatch.setattr(usage.time, "monotonic", lambda: 100)
    sleeps, events = [], []
    monkeypatch.setattr(usage.time, "sleep", sleeps.append)
    monkeypatch.setattr(usage, "emit", events.append)
    usage.reserve({"max_completion_tokens": 100}, "test")
    usage.reserve({"max_completion_tokens": 100}, "test")
    assert sleeps == [15]
    assert events[0]["phase"] == "pacing"


def test_output_and_schema_included_in_estimate(monkeypatch):
    monkeypatch.setattr(settings, "external_run_token_budget", 100)
    with usage.usage_budget(), pytest.raises(usage.TokenBudgetExceeded):
        usage.reserve({"response_format": {"schema": "x" * 300}, "max_completion_tokens": 50}, "test")
