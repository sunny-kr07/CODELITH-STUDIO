"""Bind MCP approval decisions to their requested arguments.

Revision ID: 2c5e8a41b7d3
Revises: 72a3772c13f8
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "2c5e8a41b7d3"
down_revision: Union[str, None] = "72a3772c13f8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    columns = {
        column["name"]
        for column in sa.inspect(op.get_bind()).get_columns("mcp_executions")
    }
    if "arguments_fingerprint" not in columns:
        op.add_column(
            "mcp_executions",
            sa.Column("arguments_fingerprint", sa.String(length=64), nullable=True),
        )


def downgrade() -> None:
    columns = {
        column["name"]
        for column in sa.inspect(op.get_bind()).get_columns("mcp_executions")
    }
    if "arguments_fingerprint" in columns:
        op.drop_column("mcp_executions", "arguments_fingerprint")
