# Ubuntu / WSL setup

## One-command update and install

After the initial clone, update the repository and run the installer:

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

The installer uses Ubuntu apt packages, starts PostgreSQL, creates a project-local Python virtual environment, installs the project plus development dependencies, verifies PostgreSQL/FFmpeg/Python database libraries, and runs tests.

## PostgreSQL

The installer installs and starts PostgreSQL but deliberately does not create application roles, databases, or passwords. Those should be configured separately with credentials stored in a local `.env` file, never committed to Git.

## GPU environment

The NVIDIA driver is provided by the Windows host for WSL GPU access. Do not install a Linux NVIDIA kernel driver inside WSL.

The installer does not install PyTorch, CUDA toolkits, Diffusers, or model weights. These packages are large and CUDA wheel compatibility depends on the current PyTorch release and driver. After the base installation, inspect:

```bash
nvidia-smi
```

Then install the matching PyTorch CUDA wheel using the official selector at https://pytorch.org/get-started/locally/ and verify:

```bash
source .venv/bin/activate
python -c "import torch; print(torch.__version__); print('CUDA available:', torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
```

## Common commands

```bash
# Activate Python environment
source .venv/bin/activate

# Run API
uvicorn horrorverse.api:app --reload

# Run tests and lint
pytest
ruff check .

# Check machine and save timestamped local report
./scripts/ubuntu-system-check.sh
```

The diagnostic report may include machine and database metadata. Review it before publishing with `./scripts/ubuntu-system-check.sh --publish`.
