from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from horrorverse.models import Base, JobRecord, ProjectRecord
from horrorverse.worker import RenderJobWorker


def _worker_session_factory(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'worker.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        project = ProjectRecord(
            title="Worker test",
            premise="A render worker processes a queued horror short.",
            target_platforms=["youtube"],
        )
        session.add(project)
        session.flush()
        session.add(JobRecord(project_id=project.id, job_type="demo_render"))
        session.commit()
    return engine, factory


def test_worker_runs_one_job_and_reports_monotonic_progress(tmp_path):
    engine, factory = _worker_session_factory(tmp_path)
    observed = []

    def handler(job, progress):
        observed.append(job.id)
        progress(20)
        progress(10)
        progress(85)

    worker = RenderJobWorker(factory, {"demo_render": handler})
    job_id = worker.run_once()
    with factory() as session:
        job = session.get(JobRecord, job_id)
        assert job.state == "completed"
        assert job.progress_percent == 100
        assert job.started_at is not None
        assert job.finished_at is not None
    assert observed == [job_id]
    assert worker.run_once() is None
    engine.dispose()


def test_worker_persists_handler_failure_without_traceback(tmp_path):
    engine, factory = _worker_session_factory(tmp_path)

    def handler(job, progress):
        raise RuntimeError("encoder unavailable")

    job_id = RenderJobWorker(factory, {"demo_render": handler}).run_once()
    with factory() as session:
        job = session.get(JobRecord, job_id)
        assert job.state == "failed"
        assert "encoder unavailable" in job.error_summary
        assert job.finished_at is not None
    engine.dispose()


def test_worker_marks_unregistered_handler_failed(tmp_path):
    engine, factory = _worker_session_factory(tmp_path)
    job_id = RenderJobWorker(factory, {}).run_once()
    with factory() as session:
        job = session.get(JobRecord, job_id)
        assert job.state == "failed"
        assert "No handler registered" in job.error_summary
    engine.dispose()
