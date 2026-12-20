"""Single-job worker for registered local render handlers."""
from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from horrorverse.models import JobRecord

RenderHandler = Callable[[JobRecord, Callable[[int], None]], None]


class RenderJobWorker:
    """Claim and execute one queued job; handlers own actual media rendering."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        handlers: dict[str, RenderHandler],
    ) -> None:
        self.session_factory = session_factory
        self.handlers = handlers

    def run_once(self) -> int | None:
        """Run one available job and return its ID, or None when the queue is empty."""
        with self.session_factory() as session:
            job = session.scalar(
                select(JobRecord)
                .where(JobRecord.state == "queued")
                .order_by(JobRecord.id)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if job is None:
                return None
            handler = self.handlers.get(job.job_type)
            if handler is None:
                job.state = "failed"
                job.error_summary = f"No handler registered for job type: {job.job_type}"
                job.finished_at = datetime.now(UTC)
                session.commit()
                return job.id
            job.state = "running"
            job.started_at = datetime.now(UTC)
            job.progress_percent = 0
            session.commit()
            job_id = job.id

        def report_progress(value: int) -> None:
            if not 0 <= value <= 99:
                raise ValueError("Worker progress must be between 0 and 99")
            with self.session_factory() as progress_session:
                current = progress_session.get(JobRecord, job_id)
                if current is None or current.state != "running":
                    raise RuntimeError("Render job is no longer running")
                current.progress_percent = max(current.progress_percent, value)
                progress_session.commit()

        try:
            with self.session_factory() as handler_session:
                current = handler_session.get(JobRecord, job_id)
                if current is None:
                    raise RuntimeError("Claimed render job disappeared")
                handler(current, report_progress)
            with self.session_factory() as finish_session:
                current = finish_session.get(JobRecord, job_id)
                if current is not None and current.state == "running":
                    current.state = "completed"
                    current.progress_percent = 100
                    current.finished_at = datetime.now(UTC)
                    finish_session.commit()
        except Exception as exc:  # handler boundary: persist failure, not traceback/secrets
            with self.session_factory() as failure_session:
                current = failure_session.get(JobRecord, job_id)
                if current is not None and current.state == "running":
                    current.state = "failed"
                    current.error_summary = f"{type(exc).__name__}: {str(exc)[:900]}"
                    current.finished_at = datetime.now(UTC)
                    failure_session.commit()
        return job_id
