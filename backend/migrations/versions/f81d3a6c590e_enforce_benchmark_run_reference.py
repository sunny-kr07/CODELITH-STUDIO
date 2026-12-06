"""Ensure benchmark run references are enforced.

Revision ID: f81d3a6c590e
Revises: 6e4b7f91ac32
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f81d3a6c590e"
down_revision: Union[str, None] = "6e4b7f91ac32"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    foreign_keys = inspector.get_foreign_keys("benchmark_results")
    if any(
        foreign_key["constrained_columns"] == ["run_id"]
        and foreign_key["referred_table"] == "agent_runs"
        for foreign_key in foreign_keys
    ):
        return

    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("benchmark_results") as batch:
            batch.create_foreign_key(
                "fk_benchmark_results_run_id_agent_runs",
                "agent_runs",
                ["run_id"],
                ["id"],
            )
    else:
        op.create_foreign_key(
            "fk_benchmark_results_run_id_agent_runs",
            "benchmark_results",
            "agent_runs",
            ["run_id"],
            ["id"],
        )


def downgrade() -> None:
    foreign_keys = sa.inspect(op.get_bind()).get_foreign_keys("benchmark_results")
    constraint_name = next(
        (
            foreign_key["name"]
            for foreign_key in foreign_keys
            if foreign_key["constrained_columns"] == ["run_id"]
            and foreign_key["referred_table"] == "agent_runs"
        ),
        None,
    )
    if not constraint_name:
        return

    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("benchmark_results") as batch:
            batch.drop_constraint(constraint_name, type_="foreignkey")
    else:
        op.drop_constraint(constraint_name, "benchmark_results", type_="foreignkey")
