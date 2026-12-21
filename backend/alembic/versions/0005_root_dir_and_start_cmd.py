"""Add root_directory and start_command_override to projects.

Revision ID: 0005_root_dir_and_start_cmd
Revises: 0004_env_vars_and_history
Create Date: 2026-12-21
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_root_dir_and_start_cmd"
down_revision: str | None = "0004_env_vars_and_history"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "projects",
        sa.Column("root_directory", sa.String(length=200), nullable=False, server_default="/"),
    )
    op.add_column(
        "projects",
        sa.Column("start_command_override", sa.String(length=200), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("projects", "start_command_override")
    op.drop_column("projects", "root_directory")
