"""Add deployments table.

Revision ID: 0003_deployments
Revises: 0002_projects_and_quotas
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_deployments"
down_revision: str | None = "0002_projects_and_quotas"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "deployments",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=36),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="queued"),
        sa.Column("framework", sa.String(length=40), nullable=True),
        sa.Column("port", sa.Integer(), nullable=False, server_default="8080"),
        sa.Column("image_ref", sa.String(length=255), nullable=True),
        sa.Column("secret_findings_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("container_id", sa.String(length=128), nullable=True),
        sa.Column("live_url", sa.String(length=255), nullable=True),
        sa.Column("build_logs", sa.Text(), nullable=False, server_default=""),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_deployments_project_id", "deployments", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_deployments_project_id", table_name="deployments")
    op.drop_table("deployments")
