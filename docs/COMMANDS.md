# HORRORVERSE AI — Copy/Paste Commands

A quick command reference for Ubuntu on WSL. Commands are intended to be copied directly into the Ubuntu terminal.

## 1. First-time clone

Run this only if you have not cloned the repository yet:

```bash
git clone https://github.com/mahi80/horrorverse-ai.git
cd ~/horrorverse-ai
```

If the clone was created in a different folder, `cd` to that folder instead.

## 2. Update and install / repair dependencies

Run this whenever you want the latest committed code and to install or refresh the required Ubuntu and Python dependencies:

```bash
cd ~/horrorverse-ai && git pull && chmod +x scripts/install-ubuntu.sh && ./scripts/install-ubuntu.sh
```

The installer installs system dependencies, starts PostgreSQL, provisions the local database and application role, writes the database connection string to the ignored local `.env` file, installs Python dependencies, verifies the database connection, and runs tests.

It may ask for your Ubuntu sudo password. At the end, it asks whether you want to commit and push the timestamped installation log.

## 3. Start the application

Run in Ubuntu:

```bash
cd ~/horrorverse-ai
source .venv/bin/activate
uvicorn horrorverse.api:app --reload
```

Keep this terminal open while the API is running.

## 4. Open the local API

Open these addresses in your Windows browser:

- API documentation: http://127.0.0.1:8000/docs
- Application health: http://127.0.0.1:8000/health
- PostgreSQL connection health: http://127.0.0.1:8000/health/database

## 5. Apply database migrations

After pulling a version that adds or changes the database schema, run:

```bash
cd ~/horrorverse-ai
source .venv/bin/activate
alembic upgrade head
```

Check the current migration:

```bash
alembic current
```

## 6. Run tests

Open another Ubuntu terminal:

```bash
cd ~/horrorverse-ai
source .venv/bin/activate
pytest
```

## 7. Run the system diagnostic

```bash
cd ~/horrorverse-ai
./scripts/ubuntu-system-check.sh
```

## 8. Publish a diagnostic report to GitHub

The report may contain your machine hostname, database names, and hardware details. Review it before confirming:

```bash
cd ~/horrorverse-ai
./scripts/ubuntu-system-check.sh --publish
```

## 9. Git status and push your own changes

Review what changed:

```bash
cd ~/horrorverse-ai
git status
git diff
```

Stage, commit, and push only files you intend to publish:

```bash
git add .
git commit -m "Describe your change"
git push
```

Do not commit `.env`, passwords, API keys, model weights, or generated media.

## 10. Troubleshooting: PostgreSQL service

```bash
sudo service postgresql status
sudo service postgresql start
pg_isready
```

## 11. Troubleshooting: GPU visibility

```bash
nvidia-smi
```

The Ubuntu installer does not install PyTorch/CUDA model dependencies. Those should be installed separately using a compatible PyTorch CUDA wheel for the NVIDIA driver.

---

**Project rule:** For future project changes, commit the code and update this command reference whenever the normal setup or run commands change.
