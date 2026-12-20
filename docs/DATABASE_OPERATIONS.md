# HORRORVERSE AI — Local PostgreSQL Operations

The application stores structured project/workflow metadata in PostgreSQL. Generated images, audio and video remain on the local filesystem and are not included in a database dump.

## Apply migrations

From the repository root:

```bash
source .venv/bin/activate
alembic upgrade head
alembic current
```

## Downgrade and upgrade (reset schema)

Each migration implements `downgrade()`. To reset the local schema to an empty database and re-apply all migrations:

**Warning:** `alembic downgrade base` drops the `projects`, `characters`, `scenes`, `assets` and `jobs` tables and all data in them. Create a backup first if the database holds data you want to keep.

```bash
cd ~/horrorverse-ai
source .venv/bin/activate
alembic downgrade base
alembic upgrade head
alembic current
```

The downgrade/upgrade cycle is also covered by the automated test `tests/test_migrations.py`, which runs Alembic against a temporary SQLite file and never touches the development PostgreSQL database.

## Create a backup

The installer writes `DATABASE_URL` to the ignored local `.env`. Load it into the current shell without printing it, then create a compressed custom-format dump outside the Git repository:

```bash
cd ~/horrorverse-ai
set -a
source .env
set +a
mkdir -p ~/horrorverse-backups
pg_dump --format=custom --no-owner --file="$HOME/horrorverse-backups/horrorverse-$(date +%Y%m%d-%H%M%S).dump" "$DATABASE_URL"
```

Keep backups private and ensure the destination has enough free disk space. A database dump does not include media files under the project's output directory; back those up separately if needed.

## Restore a backup

**Warning:** the following command replaces objects in the target database. Confirm the database URL and backup file before running it.

```bash
cd ~/horrorverse-ai
set -a
source .env
set +a
pg_restore --clean --if-exists --no-owner --dbname="$DATABASE_URL" "$HOME/horrorverse-backups/REPLACE_WITH_BACKUP_FILENAME.dump"
```

Run `alembic current` after restoring. Never commit `.env`, database dumps, credentials or generated media to Git.
