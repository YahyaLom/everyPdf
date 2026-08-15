"""Asenkron iş kuyruğu — non-blocking UI'ın omurgası.

Şartname §1.3: işlemler arka plan iş parçacıklarında yürütülür; ilerleme,
iptal ve duraklatma desteklenir. Her iş bir ThreadPoolExecutor worker'ında
çalışır; handler'lar JobContext üzerinden ilerleme raporlar ve iptal/duraklat
sinyallerini kooperatif olarak kontrol eder.
"""
from __future__ import annotations

import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from . import settings
from .errors import CancelledError, PdfToolError, user_friendly


@dataclass
class JobContext:
    """Handler'lara verilen ilerleme/iptal köprüsü."""

    job: "Job"

    def progress(self, fraction: float, message: str = "") -> None:
        self.checkpoint()
        self.job.progress = max(0.0, min(1.0, fraction))
        if message:
            self.job.progress_message = message

    def checkpoint(self) -> None:
        """Uzun döngülerde çağrılır: duraklatmayı bekler, iptalde durur."""
        while self.job.pause_event.is_set():
            if self.job.cancel_event.is_set():
                raise CancelledError()
            self.job.status = "paused"
            time.sleep(0.15)
        if self.job.status == "paused":
            self.job.status = "processing"
        if self.job.cancel_event.is_set():
            raise CancelledError()


@dataclass
class Job:
    tool_id: str
    params: dict
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])
    status: str = "queued"  # queued | processing | paused | completed | failed | cancelled
    progress: float = 0.0
    progress_message: str = ""
    result: dict | None = None
    error: dict | None = None
    created_at: float = field(default_factory=time.time)
    finished_at: float | None = None
    cancel_event: threading.Event = field(default_factory=threading.Event)
    pause_event: threading.Event = field(default_factory=threading.Event)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "tool_id": self.tool_id,
            "status": self.status,
            "progress": round(self.progress, 4),
            "progress_message": self.progress_message,
            "result": self.result,
            "error": self.error,
            "created_at": self.created_at,
            "finished_at": self.finished_at,
        }


class JobManager:
    def __init__(self) -> None:
        workers = int(settings.load().get("worker_count", 3))
        self._executor = ThreadPoolExecutor(
            max_workers=max(1, workers), thread_name_prefix="pdfjob"
        )
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def submit(self, tool_id: str, handler, params: dict) -> Job:
        job = Job(tool_id=tool_id, params=params)
        with self._lock:
            self._jobs[job.id] = job
        self._executor.submit(self._run, job, handler)
        return job

    def _run(self, job: Job, handler) -> None:
        job.status = "processing"
        ctx = JobContext(job)
        try:
            result = handler(ctx, job.params)
            job.result = result or {}
            job.status = "completed"
            job.progress = 1.0
        except CancelledError as exc:
            job.status = "cancelled"
            job.error = exc.to_dict()
        except PdfToolError as exc:
            job.status = "failed"
            job.error = exc.to_dict()
        except Exception as exc:  # noqa: BLE001 — her hata kullanıcı dostu forma iner
            job.status = "failed"
            friendly = user_friendly(exc)
            friendly.detail = f"{friendly.detail}\n{traceback.format_exc(limit=4)}"
            job.error = friendly.to_dict()
        finally:
            job.finished_at = time.time()

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def cancel(self, job_id: str) -> bool:
        job = self._jobs.get(job_id)
        if job and job.status in ("queued", "processing", "paused"):
            job.cancel_event.set()
            job.pause_event.clear()
            return True
        return False

    def pause(self, job_id: str) -> bool:
        job = self._jobs.get(job_id)
        if job and job.status == "processing":
            job.pause_event.set()
            return True
        return False

    def resume(self, job_id: str) -> bool:
        job = self._jobs.get(job_id)
        if job and job.status in ("paused", "processing"):
            job.pause_event.clear()
            return True
        return False

    def snapshot(self, ids: list[str] | None = None) -> list[dict]:
        with self._lock:
            jobs = self._jobs.values()
        if ids is not None:
            wanted = set(ids)
            jobs = [j for j in jobs if j.id in wanted]
        return [j.to_dict() for j in sorted(jobs, key=lambda j: j.created_at)]


manager = JobManager()
