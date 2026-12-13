"""Add env_vars table and deployment history columns.

Revision ID: 0004_env_vars_and_history
Revises: 0003_deployments
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_env_vars_and_history"
down_revision: str | None = "0003_deployments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("deployments", sa.Column("commit_sha", sa.String(length=40), nullable=True))
    op.add_column("deployments", sa.Column("duration_seconds", sa.Integer(), nullable=True))
    op.add_column(
        "deployments",
        sa.Column("restart_count", sa.Integer(), nullable=False, server_default="0"),
    )

    op.create_table(
        "env_vars",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=36),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("encrypted_value", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "key", name="uq_env_vars_project_key"),
    )
    op.create_index("ix_env_vars_project_id", "env_vars", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_env_vars_project_id", table_name="env_vars")
    op.drop_table("env_vars")
    op.drop_column("deployments", "restart_count")
    op.drop_column("deployments", "duration_seconds")
    op.drop_column("deployments", "commit_sha")
