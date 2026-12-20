# Ubuntu / WSL environment check

Use this checklist before configuring the HORRORVERSE AI development environment.

## 1. Clone or update the repository

If you have already cloned it:

```bash
cd ~/horrorverse-ai
git pull
```

If you have not cloned it yet:

```bash
git clone https://github.com/mahi80/horrorverse-ai.git
cd horrorverse-ai
```

## 2. Run the diagnostic

```bash
chmod +x scripts/ubuntu-system-check.sh
./scripts/ubuntu-system-check.sh
```

The script checks Ubuntu/WSL, PostgreSQL client and readiness, service status, database list, Python, pip, FFmpeg, and NVIDIA GPU visibility. It does not install packages or change services.

## 3. Timestamped report

The report is saved locally under:

```text
logs/system-checks/ubuntu-check-YYYYMMDD_HHMMSS_TIMEZONE.log
```

## 4. Publish the report to GitHub from Ubuntu (optional)

When you are ready to send the report to the repository, run:

```bash
./scripts/ubuntu-system-check.sh --publish
```

The script will:
1. Run the checks and create a fresh timestamped report.
2. Ask you to confirm before publishing.
3. Commit only that report file.
4. Push the current branch to the `origin` remote.

This requires Git to be configured in Ubuntu and the GitHub remote to be authenticated (for example, with GitHub CLI or SSH). If push is rejected because the remote has new commits, run `git pull --rebase` and retry.

**Privacy:** Review the generated log before confirming. It can contain your Ubuntu hostname, database names, and hardware details. It does not intentionally collect passwords, environment variables, or database contents. Do not publish a report if it contains information you do not want public.

## Notes

- A PostgreSQL client being installed does not prove the server is running.
- `pg_isready` checks whether PostgreSQL is accepting connections.
- The database-list command may ask for your Ubuntu sudo password.
- Normal mode keeps the report local. Only the explicit `--publish` option attempts a Git commit and push.
