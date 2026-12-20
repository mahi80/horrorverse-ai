# Persistent render job tracking

Render jobs are stored in the existing PostgreSQL `jobs` table and scoped to
their project. This increment provides lifecycle metadata and API operations;
it does not yet launch FFmpeg in a background worker.

## API

- `POST /api/v1/projects/{project_id}/render-jobs` — create a queued job with
  a short `job_type` such as `episode_render` or `teaser_render`.
- `GET /api/v1/projects/{project_id}/render-jobs` — list jobs newest first.
- `GET /api/v1/projects/{project_id}/render-jobs/{job_id}` — read one job.
- `PATCH /api/v1/projects/{project_id}/render-jobs/{job_id}` — update state
  and progress.

## Lifecycle

Allowed transitions:

- `queued -> running | failed | cancelled`
- `running -> running | completed | failed | cancelled`
- Terminal states cannot be reopened.

Starting a job records `started_at`; terminal states record `finished_at`.
Completed jobs are normalized to 100 percent. Progress is constrained to
0–100. A bounded plain-text `error_summary` is retained only for failed jobs;
do not send tracebacks, secrets, full command lines or private file contents.

## Worker boundary

A separate worker/queue is still required to execute rendering outside the
request lifecycle, report progress, handle cancellation during FFmpeg work,
and recover stale jobs after process restart. Until that exists, clients or a
future worker may use these endpoints to record job state, but must not claim
that a render was executed merely because a job record exists.
