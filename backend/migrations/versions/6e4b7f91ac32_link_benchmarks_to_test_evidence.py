"""Link benchmark results to owned runs and test results.

Revision ID: 6e4b7f91ac32
Revises: 2c5e8a41b7d3
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "6e4b7f91ac32"
down_revision: Union[str, None] = "2c5e8a41b7d3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    run_columns = {column["name"] for column in inspector.get_columns("agent_runs")}
    if "benchmark_task_id" not in run_columns:
        op.add_column(
            "agent_runs",
            sa.Column("benchmark_task_id", sa.String(length=10), nullable=True),
        )

    benchmark_columns = {
        column["name"] for column in inspector.get_columns("benchmark_results")
    }
    benchmark_foreign_keys = inspector.get_foreign_keys("benchmark_results")
    run_fk_exists = any(
        foreign_key["constrained_columns"] == ["run_id"]
        and foreign_key["referred_table"] == "agent_runs"
        for foreign_key in benchmark_foreign_keys
    )
    test_result_fk_exists = any(
        foreign_key["constrained_columns"] == ["test_result_id"]
        and foreign_key["referred_table"] == "test_results"
        for foreign_key in benchmark_foreign_keys
    )
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("benchmark_results") as batch:
            if "run_id" not in benchmark_columns:
                batch.add_column(
                    sa.Column("run_id", sa.String(length=36), nullable=True)
                )
            if "test_result_id" not in benchmark_columns:
                batch.add_column(
                    sa.Column("test_result_id", sa.String(length=36), nullable=True)
                )
            if not run_fk_exists:
                batch.create_foreign_key(
                    "fk_benchmark_results_run_id_agent_runs",
                    "agent_runs",
                    ["run_id"],
                    ["id"],
                )
            if not test_result_fk_exists:
                batch.create_foreign_key(
                    "fk_benchmark_results_test_result_id_test_results",
                    "test_results",
                    ["test_result_id"],
                    ["id"],
                )
    else:
        if "run_id" not in benchmark_columns:
            op.add_column(
                "benchmark_results",
                sa.Column("run_id", sa.String(length=36), nullable=True),
            )
        if "test_result_id" not in benchmark_columns:
            op.add_column(
                "benchmark_results",
                sa.Column("test_result_id", sa.String(length=36), nullable=True),
            )
        if not run_fk_exists:
            op.create_foreign_key(
                "fk_benchmark_results_run_id_agent_runs",
                "benchmark_results",
                "agent_runs",
                ["run_id"],
                ["id"],
            )
        if not test_result_fk_exists:
            op.create_foreign_key(
                "fk_benchmark_results_test_result_id_test_results",
                "benchmark_results",
                "test_results",
                ["test_result_id"],
                ["id"],
            )

    index_names = {
        index["name"]
        for index in sa.inspect(op.get_bind()).get_indexes("benchmark_results")
    }
    if "ix_benchmark_results_run_id" not in index_names:
        op.create_index("ix_benchmark_results_run_id", "benchmark_results", ["run_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    index_names = {
        index["name"] for index in inspector.get_indexes("benchmark_results")
    }
    if "ix_benchmark_results_run_id" in index_names:
        op.drop_index("ix_benchmark_results_run_id", table_name="benchmark_results")

    benchmark_columns = {
        column["name"] for column in inspector.get_columns("benchmark_results")
    }
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("benchmark_results") as batch:
            if "test_result_id" in benchmark_columns:
                batch.drop_column("test_result_id")
            if "run_id" in benchmark_columns:
                batch.drop_column("run_id")
    else:
        if "test_result_id" in benchmark_columns:
            op.drop_column("benchmark_results", "test_result_id")
        if "run_id" in benchmark_columns:
            op.drop_column("benchmark_results", "run_id")

    run_columns = {column["name"] for column in inspector.get_columns("agent_runs")}
    if "benchmark_task_id" in run_columns:
        op.drop_column("agent_runs", "benchmark_task_id")
