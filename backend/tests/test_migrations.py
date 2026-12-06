from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text


BACKEND_DIR = Path(__file__).resolve().parents[1]


def upgrade_database(database_url: str) -> None:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")


def test_migrations_create_the_current_schema(tmp_path):
    database_url = f"sqlite+pysqlite:///{tmp_path / 'fresh.db'}"
    upgrade_database(database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert {
        "users",
        "projects",
        "agent_runs",
        "mcp_servers",
        "mcp_tools",
        "mcp_permissions",
        "mcp_executions",
        "agent_steps",
        "approvals",
        "test_results",
        "code_changes",
        "run_events",
        "benchmark_results",
        "alembic_version",
    }.issubset(set(inspector.get_table_names()))
    assert "repair_cycles" in {
        column["name"] for column in inspector.get_columns("agent_runs")
    }
    assert "arguments_fingerprint" in {
        column["name"] for column in inspector.get_columns("mcp_executions")
    }
    assert "benchmark_task_id" in {
        column["name"] for column in inspector.get_columns("agent_runs")
    }
    assert {"run_id", "test_result_id"}.issubset(
        {column["name"] for column in inspector.get_columns("benchmark_results")}
    )
    benchmark_foreign_keys = {
        (foreign_key["constrained_columns"][0], foreign_key["referred_table"])
        for foreign_key in inspector.get_foreign_keys("benchmark_results")
    }
    assert ("run_id", "agent_runs") in benchmark_foreign_keys
    assert ("test_result_id", "test_results") in benchmark_foreign_keys
    engine.dispose()


def test_migrations_adopt_existing_tables_and_add_legacy_columns(tmp_path):
    database_url = f"sqlite+pysqlite:///{tmp_path / 'legacy.db'}"
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE projects (id VARCHAR(36) PRIMARY KEY)")
        connection.exec_driver_sql(
            "INSERT INTO projects (id) VALUES ('preserved-project')"
        )
        connection.exec_driver_sql(
            "CREATE TABLE agent_runs (id VARCHAR(36) PRIMARY KEY)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE mcp_servers (id VARCHAR(36) PRIMARY KEY)"
        )
    engine.dispose()

    upgrade_database(database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "owner_id" in {
        column["name"] for column in inspector.get_columns("projects")
    }
    assert "repair_cycles" in {
        column["name"] for column in inspector.get_columns("agent_runs")
    }
    assert {"owner_id", "command", "arguments"}.issubset(
        {column["name"] for column in inspector.get_columns("mcp_servers")}
    )
    with engine.connect() as connection:
        existing = connection.execute(
            text("SELECT id FROM projects WHERE id = 'preserved-project'")
        ).scalar_one()
    assert existing == "preserved-project"
    engine.dispose()
