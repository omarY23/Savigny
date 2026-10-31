# app/api/jobs.py

"""
In-process analysis jobs.

Local LLM analysis takes minutes, so jobs run in a single
worker thread (one model, one job at a time) and callers
poll for status and progress. Jobs live in memory: a
restart loses running jobs, which callers see as unknown
and can resubmit.
"""

import shutil
import tempfile
import threading
import uuid
import logging
import time
import traceback
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
from app.llm.progress import report_to
from app.llm.usage import usage_budget

JobStatus = Literal["queued", "running", "done", "failed"]

# work(files, progress) -> result payload
Work = Callable[[list[Path], Callable[[int, int], None]], dict]


@dataclass
class AnalysisJob:
    id: str
    filenames: list[str]
    status: JobStatus = "queued"
    done: int = 0
    total: int = 0
    error: str | None = None
    detail: dict = field(default_factory=dict)
    result: dict | None = field(default=None, repr=False)

    def public(self) -> dict:
        return {
            "id": self.id,
            "filenames": self.filenames,
            "status": self.status,
            "done": self.done,
            "total": self.total,
            "error": self.error,
            "detail": self.detail,
            "result": self.result,
        }


_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="analysis")
_jobs: dict[str, AnalysisJob] = {}
_lock = threading.Lock()
logger = logging.getLogger(__name__)


def submit(files: list[tuple[str, bytes]], work: Work) -> AnalysisJob:
    """Queue `work` over uploaded files (name, content)."""

    job = AnalysisJob(id=uuid.uuid4().hex, filenames=[Path(name).name for name, _ in files])

    with _lock:
        _jobs[job.id] = job

    _executor.submit(_run, job, files, work)
    return job


def get(job_id: str) -> AnalysisJob | None:
    with _lock:
        return _jobs.get(job_id)


def _run(job: AnalysisJob, files: list[tuple[str, bytes]], work: Work) -> None:
    started = time.monotonic()
    logger.info("Analysis job started: job=%s files=%d", job.id, len(files))
    workdir = Path(tempfile.mkdtemp(prefix="lincoln-analysis-"))

    try:
        job.status = "running"
        paths = []
        for name, content in files:
            path = workdir / Path(name).name
            path.write_bytes(content)
            paths.append(path)

        def progress(done: int, total: int) -> None:
            logger.info("Analysis progress: job=%s done=%d total=%d elapsed_seconds=%.1f",
                        job.id, done, total, time.monotonic() - started)
            job.done = done
            job.total = total

        def detail(value: dict) -> None:
            job.detail = value

        with report_to(detail), usage_budget():
            job.result = work(paths, progress)
        job.status = "done"

    except Exception as exc:  # reported to the caller, never swallowed
        logger.error("Analysis job failed: job=%s done=%d total=%d error_type=%s elapsed_seconds=%.1f",
                     job.id, job.done, job.total, type(exc).__name__, time.monotonic() - started)
        # Trace locations only: exception messages and local variables can
        # contain confidential model output or source text.
        logger.error("Analysis failure locations: job=%s frames=%s", job.id,
                     [(Path(frame.filename).name, frame.name, frame.lineno)
                      for frame in traceback.extract_tb(exc.__traceback__)])
        job.error = f"{type(exc).__name__}: {exc}"
        job.status = "failed"

    finally:
        logger.info("Analysis job ended: job=%s status=%s elapsed_seconds=%.1f",
                    job.id, job.status, time.monotonic() - started)
        job.detail = {}
        shutil.rmtree(workdir, ignore_errors=True)
