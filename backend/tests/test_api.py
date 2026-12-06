from fastapi.testclient import TestClient
from alembic import command
from alembic.config import Config
from pathlib import Path
from app.main import app
from app.agents.developer import (
    MAX_WORKSPACE_CONTEXT_BYTES,
    MAX_WORKSPACE_CONTEXT_FILES,
    PatchProposal,
    build_workspace_context,
)
from app.agents.debugger import RepairDiagnosis
from app.core.config import settings
from app.mcp.manager import MCPManager


alembic_config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
command.upgrade(alembic_config, "head")

client = TestClient(app)
registered = client.post(
    "/api/auth/register",
    json={
        "email": "test@codelith.local",
        "display_name": "Test User",
        "password": "test-password",
    },
)
if registered.status_code == 201:
    auth = registered.json()
else:
    auth = client.post(
        "/api/auth/login",
        json={
            "email": "test@codelith.local",
            "password": "test-password",
        },
    ).json()
client.headers.update({"Authorization": f"Bearer {auth['access_token']}"})


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    ready = client.get("/api/health/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"


def test_project_and_plan_approval_flow():
    project = client.post(
        "/api/projects",
        json={
            "name": "Test API",
            "description": "A focused test project",
            "source_type": "repository",
            "language": "Python",
            "framework": "FastAPI",
            "test_command": "pytest",
        },
    )
    assert project.status_code == 201
    project_id = project.json()["id"]

    run = client.post(
        "/api/runs",
        json={
            "project_id": project_id,
            "title": "Add pagination",
            "task_description": "Add cursor pagination to the users endpoint.",
            "acceptance_criteria": ["Invalid cursors return 422"],
        },
    )
    assert run.status_code == 201
    run_data = run.json()
    assert run_data["status"] == "Awaiting Approval"
    assert run_data["plan"]
    assert run_data["plan_hash"]

    approved = client.post(
        f"/api/runs/{run_data['id']}/approval",
        json={
            "decision": "approved",
            "comment": "Proceed",
        },
    )
    assert approved.status_code == 200
    assert approved.json()["run"]["status"] == "Approved"


def test_mcp_discovery_permission_and_redaction(monkeypatch):
    async def connected_tools(_manager, _server):
        return []

    async def executed_tool(_manager, _server, _tool_name, _arguments):
        return {"content": [{"type": "text", "text": "ok"}], "isError": False}

    monkeypatch.setattr(MCPManager, "discover_tools", connected_tools)
    monkeypatch.setattr(MCPManager, "execute_tool", executed_tool)
    server = client.post(
        "/api/mcp/servers",
        json={
            "name": "Local tools",
            "description": "Read-only test tools",
            "transport": "stdio",
            "command": "python",
            "enabled": True,
        },
    )
    assert server.status_code == 201
    server_id = server.json()["id"]
    assert client.post(f"/api/mcp/servers/{server_id}/connect").status_code == 200

    discovered = client.post(
        f"/api/mcp/servers/{server_id}/discover",
        json={
            "tools": [
                {
                    "name": "read_file",
                    "description": "Read an approved file",
                    "inputSchema": {
                        "type": "object",
                        "required": ["path"],
                        "properties": {"path": {"type": "string"}},
                    },
                    "risk_level": "read",
                }
            ]
        },
    )
    assert discovered.status_code == 200
    tool_id = discovered.json()[0]["id"]

    disabled = client.post(
        f"/api/mcp/servers/{server_id}/tools/{tool_id}/execute",
        json={"agent_name": "Developer", "arguments": {"path": "README.md"}},
    )
    assert disabled.status_code == 409
    enabled_tool = client.patch(
        f"/api/mcp/tools/{tool_id}",
        json={"enabled": True},
    )
    assert enabled_tool.status_code == 200

    denied = client.post(
        f"/api/mcp/servers/{server_id}/tools/{tool_id}/execute",
        json={
            "agent_name": "Developer",
            "arguments": {"path": "README.md", "token": "sensitive"},
        },
    )
    assert denied.status_code == 200
    assert denied.json()["status"] == "Denied"
    assert denied.json()["arguments_redacted"]["token"] == "[REDACTED]"

    allowed = client.put(
        f"/api/mcp/tools/{tool_id}/permissions",
        json={
            "agent_name": "Developer",
            "permission_effect": "allow",
            "requires_approval": True,
            "max_calls_per_run": 0,
        },
    )
    assert allowed.status_code == 200

    invalid_arguments = client.post(
        f"/api/mcp/servers/{server_id}/tools/{tool_id}/execute",
        json={"agent_name": "Developer", "arguments": {"path": 7}},
    )
    assert invalid_arguments.status_code == 200
    assert invalid_arguments.json()["status"] == "Denied"
    assert invalid_arguments.json()["error_code"] == "INVALID_TOOL_SCHEMA_OR_ARGUMENTS"

    paused = client.post(
        f"/api/mcp/servers/{server_id}/tools/{tool_id}/execute",
        json={
            "agent_name": "Developer",
            "arguments": {"path": "README.md", "token": "sensitive"},
        },
    )
    assert paused.status_code == 200
    assert paused.json()["status"] == "Awaiting Approval"
    assert paused.json()["arguments_redacted"]["path"] == "README.md"
    assert paused.json()["arguments_redacted"]["token"] == "[REDACTED]"
    assert "arguments_fingerprint" not in paused.json()

    execution_id = paused.json()["id"]
    mismatched = client.post(
        f"/api/mcp/executions/{execution_id}/decision",
        json={
            "decision": "approved",
            "arguments": {"path": "OTHER.md", "token": "sensitive"},
        },
    )
    assert mismatched.status_code == 409

    approved_execution = client.post(
        f"/api/mcp/executions/{execution_id}/decision",
        json={
            "decision": "approved",
            "arguments": {"path": "README.md", "token": "sensitive"},
        },
    )
    assert approved_execution.status_code == 200
    assert approved_execution.json()["status"] == "Completed"
    assert approved_execution.json()["arguments_redacted"]["token"] == "[REDACTED]"
    history = client.get("/api/mcp/executions").json()
    approved_record = next(item for item in history if item["id"] == execution_id)
    assert "arguments_fingerprint" not in approved_record

    pending_rejection = client.post(
        f"/api/mcp/servers/{server_id}/tools/{tool_id}/execute",
        json={"agent_name": "Developer", "arguments": {"path": "README.md"}},
    )
    rejected = client.post(
        f"/api/mcp/executions/{pending_rejection.json()['id']}/decision",
        json={"decision": "rejected"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "Rejected"


def test_mcp_connection_failure_remains_disconnected(monkeypatch):
    async def unavailable(_manager, _server):
        raise OSError("the configured process is unavailable")

    monkeypatch.setattr(MCPManager, "discover_tools", unavailable)
    server = client.post(
        "/api/mcp/servers",
        json={"name": "Unavailable MCP", "command": "missing-server", "enabled": True},
    )
    assert server.status_code == 201
    server_id = server.json()["id"]

    response = client.post(f"/api/mcp/servers/{server_id}/connect")
    assert response.status_code == 502
    saved = next(
        item
        for item in client.get("/api/mcp/servers").json()
        if item["id"] == server_id
    )
    assert saved["connection_status"] == "Disconnected"


def test_execution_requires_plan_approval():
    project = client.post(
        "/api/projects", json={"name": "Approval test", "test_command": "pytest"}
    )
    assert project.status_code == 201
    run = client.post(
        "/api/runs",
        json={
            "project_id": project.json()["id"],
            "title": "Protected implementation",
            "task_description": "Implement without bypassing approval.",
        },
    )
    assert run.status_code == 201
    execution = client.post(f"/api/runs/{run.json()['id']}/execute")
    assert execution.status_code == 409


def test_unavailable_sandbox_blocks_execution_without_repairing_code(monkeypatch):
    project = client.post(
        "/api/projects",
        json={
            "name": "Sandbox unavailable",
            "test_command": "pytest",
        },
    )
    run = client.post(
        "/api/runs",
        json={
            "project_id": project.json()["id"],
            "title": "Wait for sandbox",
            "task_description": "Run tests only in an isolated sandbox.",
        },
    )
    run_id = run.json()["id"]
    client.post(f"/api/runs/{run_id}/approval", json={"decision": "approved"})
    monkeypatch.setattr(settings, "sandbox_mode", "disabled")

    response = client.post(f"/api/runs/{run_id}/execute")

    assert response.status_code == 200
    assert response.json()["status"] == "Needs Attention"
    assert response.json()["failure_code"] == "SANDBOX_UNAVAILABLE"
    test_results = client.get(f"/api/runs/{run_id}/tests").json()
    assert test_results[0]["status"] == "Blocked"


def test_repair_loop_allows_three_diagnoses_and_then_stops(monkeypatch, tmp_path):
    project = client.post(
        "/api/projects",
        json={"name": "Bounded repair", "test_command": "pytest"},
    )
    run = client.post(
        "/api/runs",
        json={
            "project_id": project.json()["id"],
            "title": "Bounded repair loop",
            "task_description": "Fix the failing regression test.",
        },
    )
    run_id = run.json()["id"]
    client.post(f"/api/runs/{run_id}/approval", json={"decision": "approved"})
    monkeypatch.setattr(settings, "workspace_root", str(tmp_path))
    monkeypatch.setattr(
        "app.api.routes.TestRunner.run",
        lambda *_args, **_kwargs: (1, "", "assertion failed", 5),
    )
    diagnosis_calls = []

    async def diagnose(**_kwargs):
        diagnosis_calls.append(True)
        return RepairDiagnosis(
            root_cause="A regression remains.",
            evidence=["The targeted assertion failed."],
            repair_request="Correct the regression and keep the change minimal.",
        )

    monkeypatch.setattr("app.api.routes.diagnose_test_failure", diagnose)

    for cycle in range(1, 4):
        execution = client.post(f"/api/runs/{run_id}/execute")
        assert execution.status_code == 200
        assert execution.json()["status"] == "Repairing"
        assert execution.json()["repair_cycles"] == cycle

        diagnosed = client.post(f"/api/runs/{run_id}/repair")
        assert diagnosed.status_code == 200
        assert diagnosed.json()["run_status"] == "Repairing"
        assert diagnosed.json()["diagnosis"]["stop_reason"] is None

        duplicate = client.post(f"/api/runs/{run_id}/repair")
        assert duplicate.status_code == 409

    final_execution = client.post(f"/api/runs/{run_id}/execute")
    assert final_execution.status_code == 200
    assert final_execution.json()["status"] == "Needs Attention"
    assert final_execution.json()["failure_code"] == "REPAIR_LIMIT_REACHED"

    stop = client.post(f"/api/runs/{run_id}/repair")
    assert stop.status_code == 200
    assert stop.json()["stop_reason"] == "Global repair cycle limit reached"
    assert len(diagnosis_calls) == 3


def test_repair_diagnosis_stop_reason_is_honored(monkeypatch, tmp_path):
    project = client.post(
        "/api/projects",
        json={"name": "Diagnosis stop", "test_command": "pytest"},
    )
    run = client.post(
        "/api/runs",
        json={
            "project_id": project.json()["id"],
            "title": "Stop failed diagnosis",
            "task_description": "Diagnose a controlled failure.",
        },
    )
    run_id = run.json()["id"]
    client.post(f"/api/runs/{run_id}/approval", json={"decision": "approved"})
    monkeypatch.setattr(settings, "workspace_root", str(tmp_path))
    monkeypatch.setattr(
        "app.api.routes.TestRunner.run",
        lambda *_args, **_kwargs: (1, "", "assertion failed", 5),
    )

    async def diagnose(**_kwargs):
        return RepairDiagnosis(
            root_cause="Provider unavailable.",
            evidence=["The diagnosis provider failed."],
            repair_request="Do not make an automated repair.",
            stop_reason="Provider diagnosis failed.",
        )

    monkeypatch.setattr("app.api.routes.diagnose_test_failure", diagnose)
    assert client.post(f"/api/runs/{run_id}/execute").json()["status"] == "Repairing"

    response = client.post(f"/api/runs/{run_id}/repair")

    assert response.status_code == 200
    assert response.json()["run_status"] == "Needs Attention"
    assert response.json()["stop_reason"] == "Provider diagnosis failed."
    saved_run = client.get(f"/api/runs/{run_id}").json()
    assert saved_run["failure_code"] == "DIAGNOSIS_FAILED"


def test_execute_checks_out_repository_before_running_tests(tmp_path, monkeypatch):
    project = client.post(
        "/api/projects",
        json={
            "name": "Checkout before test",
            "repository_url": "https://github.com/example/test-project.git",
            "test_command": "pytest",
        },
    )
    run = client.post(
        "/api/runs",
        json={
            "project_id": project.json()["id"],
            "title": "Test checked out source",
            "task_description": "Run tests from the project repository.",
        },
    )
    run_id = run.json()["id"]
    client.post(f"/api/runs/{run_id}/approval", json={"decision": "approved"})

    workspace_root = tmp_path / "workspaces"
    monkeypatch.setattr(settings, "workspace_root", str(workspace_root))
    checkout_calls = []

    def fake_checkout_repository(repository_url, workspace):
        checkout_calls.append(repository_url)
        workspace.mkdir(parents=True, exist_ok=True)
        (workspace / "README.md").write_text("repository source", encoding="utf-8")
        return True

    def fake_test_run(_runner, command, workspace, **_kwargs):
        assert command == "pytest"
        assert (workspace / "README.md").read_text(
            encoding="utf-8"
        ) == "repository source"
        return 0, "tests passed", "", 5

    monkeypatch.setattr(
        "app.api.routes.checkout_public_repository", fake_checkout_repository
    )
    monkeypatch.setattr("app.api.routes.TestRunner.run", fake_test_run)

    response = client.post(f"/api/runs/{run_id}/execute")

    assert response.status_code == 200
    assert response.json()["status"] == "Completed"
    assert checkout_calls == ["https://github.com/example/test-project.git"]


def test_plan_changes_create_a_new_pending_version():
    project = client.post("/api/projects", json={"name": "Plan revision"})
    run = client.post(
        "/api/runs",
        json={
            "project_id": project.json()["id"],
            "title": "Revise implementation",
            "task_description": "Implement a revised feature.",
        },
    )
    run_id = run.json()["id"]
    original_version = run.json()["plan_version"]
    revised = client.post(
        f"/api/runs/{run_id}/approval",
        json={
            "decision": "changes_requested",
            "comment": "Limit changes to the API package.",
        },
    )
    assert revised.status_code == 200
    assert revised.json()["run"]["status"] == "Awaiting Approval"
    assert revised.json()["run"]["plan_version"] == original_version + 1


def test_mcp_permission_budget_is_enforced(monkeypatch):
    async def connected_tools(_manager, _server):
        return []

    async def executed_tool(_manager, _server, _tool_name, _arguments):
        return {"content": [], "isError": False}

    monkeypatch.setattr(MCPManager, "discover_tools", connected_tools)
    monkeypatch.setattr(MCPManager, "execute_tool", executed_tool)
    server = client.post(
        "/api/mcp/servers",
        json={
            "name": "Budget tools",
            "command": "python",
            "enabled": True,
        },
    )
    assert server.status_code == 201
    server_id = server.json()["id"]
    assert client.post(f"/api/mcp/servers/{server_id}/connect").status_code == 200
    discovered = client.post(
        f"/api/mcp/servers/{server_id}/discover",
        json={"tools": [{"name": "read_code", "inputSchema": {"type": "object"}}]},
    )
    tool_id = discovered.json()[0]["id"]
    assert (
        client.patch(
            f"/api/mcp/tools/{tool_id}",
            json={"enabled": True},
        ).status_code
        == 200
    )
    client.put(
        f"/api/mcp/tools/{tool_id}/permissions",
        json={
            "agent_name": "Planner",
            "permission_effect": "allow",
            "requires_approval": False,
            "max_calls_per_run": 1,
        },
    )
    project = client.post("/api/projects", json={"name": "Budget project"})
    run = client.post(
        "/api/runs",
        json={
            "project_id": project.json()["id"],
            "title": "Budgeted tool call",
            "task_description": "Use the tool within its configured call budget.",
        },
    )
    run_id = run.json()["id"]
    first = client.post(
        f"/api/mcp/servers/{server_id}/tools/{tool_id}/execute",
        json={"run_id": run_id, "agent_name": "Planner", "arguments": {}},
    )
    assert first.status_code == 200
    assert first.json()["status"] == "Completed"
    second = client.post(
        f"/api/mcp/servers/{server_id}/tools/{tool_id}/execute",
        json={"run_id": run_id, "agent_name": "Planner", "arguments": {}},
    )
    assert second.status_code == 200
    assert second.json()["status"] == "Denied"
    assert second.json()["error_code"] == "BUDGET_EXCEEDED"


def test_constrained_patch_and_traversal_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "workspace_root", str(tmp_path))
    project = client.post("/api/projects", json={"name": "Patch project"})
    run = client.post(
        "/api/runs",
        json={
            "project_id": project.json()["id"],
            "title": "Apply a patch",
            "task_description": "Add a constrained implementation file.",
        },
    )
    run_id = run.json()["id"]
    client.post(f"/api/runs/{run_id}/approval", json={"decision": "approved"})

    patch = client.post(
        f"/api/runs/{run_id}/changes",
        json={
            "file_path": "src/example.py",
            "content": "def example():\n    return True\n",
        },
    )
    assert patch.status_code == 201
    assert patch.json()["file_path"] == "src/example.py"
    assert patch.json()["additions"] == 2
    assert "patch_reference" not in patch.json()

    diff = client.get(f"/api/runs/{run_id}/diff")
    assert diff.status_code == 200
    artifact = diff.json()["files"][0]
    assert "patch_reference" not in artifact
    assert (
        artifact["download_url"] == f"/api/runs/{run_id}/artifacts/{patch.json()['id']}"
    )
    downloaded = client.get(artifact["download_url"])
    assert downloaded.status_code == 200
    assert downloaded.content == b"def example():\n    return True\n"

    unauthenticated = client.get(
        artifact["download_url"], headers={"Authorization": ""}
    )
    assert unauthenticated.status_code == 401

    other_run = client.post(
        "/api/runs",
        json={
            "project_id": project.json()["id"],
            "title": "Different artifact owner",
            "task_description": "Confirm artifacts cannot cross run boundaries.",
        },
    )
    cross_run = client.get(
        f"/api/runs/{other_run.json()['id']}/artifacts/{patch.json()['id']}"
    )
    assert cross_run.status_code == 404

    artifact_path = tmp_path / run_id / "src" / "example.py"
    outside_path = tmp_path / "outside.py"
    outside_path.write_text("outside workspace", encoding="utf-8")
    artifact_path.unlink()
    artifact_path.symlink_to(outside_path)
    symlink = client.get(artifact["download_url"])
    assert symlink.status_code == 404

    traversal = client.post(
        f"/api/runs/{run_id}/changes",
        json={
            "file_path": "../outside.py",
            "content": "unsafe",
        },
    )
    assert traversal.status_code == 422


def test_evaluation_registry(monkeypatch, tmp_path):
    evaluations = client.get("/api/evaluations")
    assert evaluations.status_code == 200
    assert len(evaluations.json()) == 5
    assert {item["task_id"] for item in evaluations.json()} == {
        "B1",
        "B2",
        "B3",
        "B4",
        "B5",
    }

    project = client.post(
        "/api/projects",
        json={"name": "Benchmark evidence", "test_command": "pytest"},
    )
    run = client.post(
        "/api/runs",
        json={
            "project_id": project.json()["id"],
            "title": "B1: CRUD endpoint",
            "task_description": "Implement and test a CRUD endpoint.",
            "benchmark_task_id": "B1",
        },
    )
    run_id = run.json()["id"]
    client.post(f"/api/runs/{run_id}/approval", json={"decision": "approved"})
    monkeypatch.setattr(settings, "workspace_root", str(tmp_path))
    monkeypatch.setattr(
        "app.api.routes.TestRunner.run",
        lambda *_args, **_kwargs: (0, "tests passed", "", 5),
    )
    execution = client.post(f"/api/runs/{run_id}/execute")
    assert execution.status_code == 200
    assert execution.json()["status"] == "Completed"

    wrong_task = client.post("/api/evaluations/B2/record", json={"run_id": run_id})
    assert wrong_task.status_code == 409
    recorded = client.post("/api/evaluations/B1/record", json={"run_id": run_id})
    assert recorded.status_code == 200
    b1 = next(
        item
        for item in client.get("/api/evaluations").json()
        if item["task_id"] == "B1"
    )
    assert b1["status"] == "Passed"
    assert b1["run_id"] == run_id
    test_result = client.get(f"/api/runs/{run_id}/tests").json()[0]
    assert b1["test_result_id"] == test_result["id"]


def test_model_developer_fallback_does_not_write_files():
    project = client.post("/api/projects", json={"name": "Developer fallback"})
    run = client.post(
        "/api/runs",
        json={
            "project_id": project.json()["id"],
            "title": "Generate implementation",
            "task_description": "Implement the approved feature.",
        },
    )
    run_id = run.json()["id"]
    client.post(f"/api/runs/{run_id}/approval", json={"decision": "approved"})
    proposal = client.post(f"/api/runs/{run_id}/developer")
    assert proposal.status_code == 200
    assert proposal.json()["applied_files"] == []


def test_workspace_context_is_bounded_and_excludes_secrets_and_generated_files(
    tmp_path,
):
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    (source_dir / "main.py").write_text("print('workspace source')", encoding="utf-8")
    generated_dir = tmp_path / "node_modules"
    generated_dir.mkdir()
    outside_file = generated_dir / "outside.py"
    outside_file.write_text("outside workspace", encoding="utf-8")
    (source_dir / "linked.py").symlink_to(outside_file)
    (tmp_path / ".env").write_text("API_KEY=not-for-context", encoding="utf-8")
    (source_dir / "credentials.json").write_text(
        '{"access_token":"not-for-context"}',
        encoding="utf-8",
    )
    (generated_dir / "dependency.js").write_text("not source context", encoding="utf-8")
    for index in range(MAX_WORKSPACE_CONTEXT_FILES + 2):
        (source_dir / f"module_{index}.py").write_text(
            f"value = {index}", encoding="utf-8"
        )
    (source_dir / "large.py").write_text("x" * 9_000, encoding="utf-8")

    context = build_workspace_context(tmp_path)

    assert "src/main.py" in context
    assert "workspace source" in context
    assert "API_KEY" not in context
    assert "access_token" not in context
    assert "dependency.js" not in context
    assert "outside workspace" not in context
    assert "large.py" not in context
    assert context.count("--- ") <= MAX_WORKSPACE_CONTEXT_FILES
    assert len(context.encode("utf-8")) <= MAX_WORKSPACE_CONTEXT_BYTES


def test_developer_receives_current_run_workspace_context(tmp_path, monkeypatch):
    project = client.post(
        "/api/projects",
        json={
            "name": "Workspace context",
            "repository_url": "https://github.com/example/context.git",
        },
    )
    run = client.post(
        "/api/runs",
        json={
            "project_id": project.json()["id"],
            "title": "Use workspace context",
            "task_description": "Improve the existing module.",
        },
    )
    run_id = run.json()["id"]
    client.post(f"/api/runs/{run_id}/approval", json={"decision": "approved"})

    workspace_root = tmp_path / "workspaces"
    monkeypatch.setattr(settings, "workspace_root", str(workspace_root))

    def fake_checkout_repository(repository_url, workspace):
        assert repository_url == "https://github.com/example/context.git"
        source_file = workspace / "src" / "existing.py"
        source_file.parent.mkdir(parents=True)
        source_file.write_text(
            "def existing():\n    return 'current source'\n",
            encoding="utf-8",
        )
        return True

    captured = {}

    async def fake_generate_patch_proposal(
        task,
        plan,
        test_evidence="",
        repair_context="",
        workspace_context="",
    ):
        captured["workspace_context"] = workspace_context
        return PatchProposal(summary="Context received", patches=[])

    monkeypatch.setattr(
        "app.api.routes.checkout_public_repository",
        fake_checkout_repository,
    )
    monkeypatch.setattr(
        "app.api.routes.generate_patch_proposal", fake_generate_patch_proposal
    )

    response = client.post(f"/api/runs/{run_id}/developer")

    assert response.status_code == 200
    assert response.json()["summary"] == "Context received"
    assert "src/existing.py" in captured["workspace_context"]
    assert "current source" in captured["workspace_context"]


def test_invalid_repository_url_is_rejected_at_project_creation():
    response = client.post(
        "/api/projects",
        json={
            "name": "Invalid source",
            "repository_url": "http://github.com/example/project.git",
        },
    )

    assert response.status_code == 422


def test_project_owner_cannot_be_cross_account_read():
    project = client.post("/api/projects", json={"name": "Private project"})
    project_id = project.json()["id"]

    other = TestClient(app)
    registered = other.post(
        "/api/auth/register",
        json={
            "email": "other@codelith.local",
            "display_name": "Other User",
            "password": "other-password",
        },
    )
    if registered.status_code == 201:
        auth = registered.json()
    else:
        assert registered.status_code == 409
        auth = other.post(
            "/api/auth/login",
            json={
                "email": "other@codelith.local",
                "password": "other-password",
            },
        ).json()
    other.headers.update({"Authorization": f"Bearer {auth['access_token']}"})

    forbidden = other.get(f"/api/projects/{project_id}")
    assert forbidden.status_code == 404
