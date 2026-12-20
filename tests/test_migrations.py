"""Verify Alembic migrations against an isolated temporary SQLite database."""
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect

from horrorverse.models import Base

REPO_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_TABLES = {"projects", "characters", "scenes", "assets", "jobs"}


def _run_alembic(db_url: str, *args: str) -> None:
    env = os.environ.copy()
    env["DATABASE_URL"] = db_url
    src_dir = str(REPO_ROOT / "src")
    env["PYTHONPATH"] = src_dir + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def _inspector(db_url: str):
    engine = create_engine(db_url)
    return engine, inspect(engine)


def test_upgrade_downgrade_cycle_on_empty_sqlite_database(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'migration.db'}"

    _run_alembic(db_url, "upgrade", "head")
    engine, inspector = _inspector(db_url)
    assert EXPECTED_TABLES <= set(inspector.get_table_names())
    engine.dispose()

    _run_alembic(db_url, "downgrade", "base")
    engine, inspector = _inspector(db_url)
    assert not EXPECTED_TABLES & set(inspector.get_table_names())
    engine.dispose()

    _run_alembic(db_url, "upgrade", "head")
    engine, inspector = _inspector(db_url)
    assert EXPECTED_TABLES <= set(inspector.get_table_names())
    engine.dispose()


def test_migrated_schema_matches_models(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'schema.db'}"
    _run_alembic(db_url, "upgrade", "head")

    engine, inspector = _inspector(db_url)
    for table in sorted(EXPECTED_TABLES):
        migrated_columns = {col["name"] for col in inspector.get_columns(table)}
        model_columns = set(Base.metadata.tables[table].columns.keys())
        assert migrated_columns == model_columns, table
    engine.dispose()
