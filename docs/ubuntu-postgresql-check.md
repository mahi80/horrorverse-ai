# Ubuntu / WSL environment check

Use this checklist before configuring the HORRORVERSE AI development environment.

## 1. Open the repository in WSL Ubuntu

If you have already cloned the repository:

```bash
cd ~/horrorverse-ai
```

If you have not cloned it yet:

```bash
git clone https://github.com/mahi80/horrorverse-ai.git
cd horrorverse-ai
```

## 2. Run the diagnostic script

```bash
chmod +x scripts/ubuntu-system-check.sh
./scripts/ubuntu-system-check.sh
```

The script is read-only: it checks your environment but does not install packages or start, stop, or change services.

## 3. Timestamped report

The script prints each check with a start/finish timestamp and saves the full output under:

```text
logs/system-checks/ubuntu-check-YYYYMMDD_HHMMSS_TIMEZONE.log
```

The log includes:
- Ubuntu / WSL operating-system details
- PostgreSQL client version and server readiness
- PostgreSQL service status and database list (may ask for your sudo password)
- Python and pip versions
- FFmpeg availability
- NVIDIA GPU visibility

## 4. Share the result

After it finishes, share the terminal output or the newest log file. We can then configure the application against the PostgreSQL instance that is actually available in your WSL environment.

## Notes

- A PostgreSQL client being installed does not prove that the PostgreSQL server is running.
- `pg_isready` reports whether a server is accepting connections.
- The database-list command may prompt for your Ubuntu sudo password. If it does, enter it in the terminal.
- The script creates a local `logs/system-checks` directory; add those diagnostic logs to your local ignore rules if you do not want to commit them.
