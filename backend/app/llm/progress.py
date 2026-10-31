"""Request status scoped to the current analysis worker."""
from contextlib import contextmanager
from contextvars import ContextVar

_listener = ContextVar("llm_progress_listener", default=None)


def emit(detail: dict) -> None:
    listener = _listener.get()
    if listener is not None:
        listener(detail)


@contextmanager
def report_to(listener):
    token = _listener.set(listener)
    try:
        yield
    finally:
        _listener.reset(token)
