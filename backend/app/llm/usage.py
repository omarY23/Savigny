"""Conservative local request pacing and per-job token reservations."""
import json
import logging
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.llm.progress import emit

_run = ContextVar("external_token_run", default=None)
_lock = threading.Lock()
_next_request = 0.0
logger = logging.getLogger(__name__)


class TokenBudgetExceeded(RuntimeError):
    pass


@contextmanager
def usage_budget():
    token = _run.set({"reserved": 0})
    try:
        yield
    finally:
        _run.reset(token)


def reserve(payload: dict, provider: str) -> None:
    """Charge every HTTP attempt, including repairs; cache hits never reach here.

    This is an estimate, not a tokenizer or a provider quota guarantee. Reserve
    the full output allowance, even when the response is shorter or rejected.
    """
    global _next_request
    estimate = (len(json.dumps(payload.get("messages", []), ensure_ascii=False))
                + len(json.dumps(payload.get("response_format", {}), ensure_ascii=False))) // 3 + 1
    estimate += payload.get("max_completion_tokens", 0)
    state = _run.get()
    cap = settings.external_run_token_budget
    if state is not None and cap and state["reserved"] + estimate > cap:
        raise TokenBudgetExceeded(
            f"Local analysis token budget reached ({cap} estimated tokens). "
            "No further API request was sent. Analyse again to reuse cached results, "
            "or increase EXTERNAL_RUN_TOKEN_BUDGET."
        )
    if state is not None:
        state["reserved"] += estimate
    logger.info("External token reservation: provider=%s estimated_tokens=%d run_reserved=%d run_cap=%d",
                provider, estimate, state["reserved"] if state else 0, cap)
    if not settings.external_tokens_per_minute and not settings.external_min_request_interval_seconds:
        return
    with _lock:
        now = time.monotonic()
        delay = max(0, _next_request - now)
        spacing = settings.external_min_request_interval_seconds
        if settings.external_tokens_per_minute:
            spacing = max(spacing, estimate * 60 / settings.external_tokens_per_minute)
        _next_request = now + delay + spacing
    if delay:
        logger.info("External request pacing: provider=%s wait_seconds=%.1f", provider, delay)
        emit({"phase": "pacing", "provider": provider,
              "retry_at": (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat()})
        time.sleep(delay)
