"""Verify Alembic migrations apply cleanly from scratch and match SQLAlchemy models."""

from __future__ import annotations

from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from alembic import command
from app import models  # noqa: F401
from app.db import Base

BACKEND_DIR = Path(__file__).resolve().parents[1]


def test_alembic_upgrade_head_matches_models(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert {"users", "audit_events", "projects", "quotas", "deployments", "env_vars"} <= tables

    deployment_cols = {c["name"] for c in inspector.get_columns("deployments")}
    assert {"commit_sha", "duration_seconds", "restart_count"} <= deployment_cols

    with engine.connect() as conn:
        mc = MigrationContext.configure(conn, opts={"compare_type": True})
        diffs = compare_metadata(mc, Base.metadata)

    # Ignore SQLite server_default formatting noise while catching missing tables/columns
    real_diffs = [
        d for d in diffs
        if d[0] in {"add_table", "remove_table", "add_column", "remove_column"}
    ]
    assert not real_diffs, f"Models and Alembic migrations are out of sync: {real_diffs}"
