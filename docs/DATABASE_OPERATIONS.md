# HORRORVERSE AI — Local PostgreSQL Operations

The application stores structured project/workflow metadata in PostgreSQL. Generated images, audio and video remain on the local filesystem and are not included in a database dump.

## Apply migrations

From the repository root:

```bash
source .venv/bin/activate
alembic upgrade head
alembic current
```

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
