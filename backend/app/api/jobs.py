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
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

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
    result: dict | None = field(default=None, repr=False)

    def public(self) -> dict:
        return {
            "id": self.id,
            "filenames": self.filenames,
            "status": self.status,
            "done": self.done,
            "total": self.total,
            "error": self.error,
            "result": self.result,
        }


_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="analysis")
_jobs: dict[str, AnalysisJob] = {}
_lock = threading.Lock()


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
    workdir = Path(tempfile.mkdtemp(prefix="lincoln-analysis-"))

    try:
        job.status = "running"
        paths = []
        for name, content in files:
            path = workdir / Path(name).name
            path.write_bytes(content)
            paths.append(path)

        def progress(done: int, total: int) -> None:
            job.done = done
            job.total = total

        job.result = work(paths, progress)
        job.status = "done"

    except Exception as exc:  # reported to the caller, never swallowed
        job.error = f"{type(exc).__name__}: {exc}"
        job.status = "failed"

    finally:
        shutil.rmtree(workdir, ignore_errors=True)
