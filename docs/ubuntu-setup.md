# Ubuntu / WSL setup

## One-command update, install and database provisioning

After the initial clone, run:

```bash
cd ~/horrorverse-ai && git pull && chmod +x scripts/install-ubuntu.sh && ./scripts/install-ubuntu.sh
```

For a fresh machine:

```bash
git clone https://github.com/mahi80/horrorverse-ai.git
cd horrorverse-ai
chmod +x scripts/install-ubuntu.sh
./scripts/install-ubuntu.sh
```

The installer installs system packages, starts PostgreSQL, provisions the local `horrorverse` database and `horrorverse_app` login role, creates or updates the local `.env` connection setting with a generated password, creates the Python virtual environment, installs project dependencies, tests the real database connection, and runs pytest.

The generated database password is stored only in `.env` with owner-only permissions. It is not printed or committed. Do not share the file.

At the end, the installer asks whether to commit and push the timestamped installation log. The log does not contain the database password. Review it before approving.

## PostgreSQL connection

The application reads `DATABASE_URL` from `.env` and uses SQLAlchemy with Psycopg 3. The `/health/database` endpoint runs a simple `SELECT 1` check. Project CRUD persistence and schema migrations are separate implementation work; provisioning the connection does not mean project records are stored yet.

## Run the API

```bash
source .venv/bin/activate
uvicorn horrorverse.api:app --reload
```

Open http://127.0.0.1:8000/docs and check http://127.0.0.1:8000/health/database.

## GPU environment

The NVIDIA driver is provided by the Windows host for WSL GPU access. Do not install a Linux NVIDIA kernel driver inside WSL.

The installer does not install PyTorch, CUDA toolkits, Diffusers, or model weights. After base setup, inspect:

```bash
nvidia-smi
```

Install a matching PyTorch CUDA wheel using the official selector at https://pytorch.org/get-started/locally/ and verify:

```bash
source .venv/bin/activate
python -c "import torch; print(torch.__version__); print('CUDA available:', torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
```
