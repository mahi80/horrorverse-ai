# Local render worker

`horrorverse.worker.RenderJobWorker` claims and executes one queued job per
`run_once()` call. Register handlers by the persisted `job_type`. A handler
receives the SQLAlchemy job record and a progress callback accepting values
from 0 through 99. Progress is persisted monotonically; successful completion
sets the job to 100 percent. Handler failures become bounded error summaries
without storing tracebacks.

```python
from horrorverse.database import SessionLocal
from horrorverse.worker import RenderJobWorker


def render_episode(job, report_progress):
    report_progress(10)
    # Resolve approved project assets and invoke the renderer here.
    report_progress(90)


worker = RenderJobWorker(
    SessionLocal,
    {"episode_render": render_episode},
)
job_id = worker.run_once()
```

The worker uses a database row lock with `skip_locked` when claiming queued
jobs, so multiple worker processes can avoid claiming the same job on databases
that support row-level locking. The worker is intentionally a single-iteration
primitive; process supervision, polling/backoff, shutdown signals, stale-job
recovery, active FFmpeg process cancellation, and a production handler that
resolves persisted project assets are not included yet. SQLite tests validate
the lifecycle but do not prove concurrent PostgreSQL behavior.
