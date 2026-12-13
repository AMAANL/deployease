"""Add projects and quotas tables.

Revision ID: 0002_projects_and_quotas
Revises: 0001_initial_auth
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_projects_and_quotas"
down_revision: str | None = "0001_initial_auth"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "owner_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("repo_url", sa.String(length=500), nullable=False),
        sa.Column("branch", sa.String(length=100), nullable=False, server_default="main"),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="not_deployed"),
        sa.Column("sleep_policy", sa.String(length=30), nullable=False, server_default="smart"),
        sa.Column(
            "isolation_level",
            sa.String(length=40),
            nullable=False,
            server_default="strongest-available",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_id", "slug", name="uq_projects_owner_slug"),
    )
    op.create_index("ix_projects_owner_id", "projects", ["owner_id"])

    op.create_table(
        "quotas",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("max_projects", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_quotas_user_id", "quotas", ["user_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_quotas_user_id", table_name="quotas")
    op.drop_table("quotas")
    op.drop_index("ix_projects_owner_id", table_name="projects")
    op.drop_table("projects")
