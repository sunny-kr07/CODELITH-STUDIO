from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy import func, text
from sqlalchemy.orm import Session
from jsonschema import SchemaError, ValidationError
from jsonschema.validators import validator_for
from app.db.database import get_db
from app.db.models import (
    Project,
    AgentRun,
    Approval,
    AgentStep,
    TestResult,
    MCPServer,
    MCPTool,
    MCPPermission,
    MCPExecution,
    CodeChange,
    User,
    BenchmarkResult,
)
from app.api.schemas import (
    ProjectCreate,
    ProjectUpdate,
    RunCreate,
    ApprovalCreate,
    MCPServerCreate,
    MCPServerUpdate,
    MCPToolDiscover,
    MCPToolUpdate,
    MCPPermissionUpdate,
    MCPExecutionRequest,
    MCPExecutionDecision,
    CodePatch,
    BenchmarkRecord,
    RegisterRequest,
    LoginRequest,
)
from app.agents.planner import generate_plan, plan_hash
from app.tools.test_runner import SANDBOX_EXECUTION_BLOCKED_EXIT_CODE, TestRunner
from app.tools.repository import RepositoryCheckoutError, checkout_public_repository
from pathlib import Path
from datetime import datetime, timezone
from app.core.config import settings
from fastapi.responses import FileResponse, StreamingResponse
import asyncio
import hashlib
import hmac
import json
import logging
import uuid
from typing import Any
from app.db.database import SessionLocal
import bcrypt
import jwt
from app.agents.developer import build_workspace_context, generate_patch_proposal
from app.agents.debugger import diagnose_test_failure
from app.mcp.manager import MCPManager

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)
MAX_REPAIR_CYCLES = 3


def create_access_token(user_id: str) -> str:
    expires = datetime.now(timezone.utc).timestamp() + 60 * 60 * 24
    return jwt.encode(
        {"sub": user_id, "exp": int(expires)},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


def require_user(
    authorization: str | None = Header(default=None), db: Session = Depends(get_db)
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Authentication required")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired session")
    user = db.get(User, payload["sub"])
    if not user:
        raise HTTPException(401, "User not found")
    return user


def get_owned_run(run_id: str, db: Session, user: User) -> AgentRun:
    run = db.get(AgentRun, run_id)
    project = db.get(Project, run.project_id) if run else None
    if not run or not project or project.owner_id != user.id:
        raise HTTPException(404, "Run not found")
    return run


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/health/ready")
def readiness(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "connected"}


@router.post("/auth/register", status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "An account with this email already exists")
    password_hash = bcrypt.hashpw(payload.password.encode(), bcrypt.gensalt()).decode()
    user = User(
        email=email,
        display_name=payload.display_name.strip(),
        password_hash=password_hash,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {
        "access_token": create_access_token(user.id),
        "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
    }


@router.post("/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not bcrypt.checkpw(
        payload.password.encode(), user.password_hash.encode()
    ):
        raise HTTPException(401, "Invalid email or password")
    return {
        "access_token": create_access_token(user.id),
        "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
    }


@router.get("/auth/me")
def auth_me(user: User = Depends(require_user)):
    return {"id": user.id, "email": user.email, "display_name": user.display_name}


@router.get("/projects")
def list_projects(db: Session = Depends(get_db), user: User = Depends(require_user)):
    return (
        db.query(Project)
        .filter(Project.owner_id == user.id)
        .order_by(Project.updated_at.desc())
        .all()
    )


@router.post("/projects", status_code=201)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    project = Project(**payload.model_dump(), owner_id=user.id)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/projects/{project_id}")
def get_project(
    project_id: str, db: Session = Depends(get_db), user: User = Depends(require_user)
):
    project = db.get(Project, project_id)
    if not project or project.owner_id != user.id:
        raise HTTPException(404, "Project not found")
    return project


@router.patch("/projects/{project_id}")
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    project = db.get(Project, project_id)
    if not project or project.owner_id != user.id:
        raise HTTPException(404, "Project not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(project, key, value)
    db.commit()
    db.refresh(project)
    return project


@router.post("/runs", status_code=201)
async def create_run(
    payload: RunCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    project = db.get(Project, payload.project_id)
    if not project or project.owner_id != user.id:
        raise HTTPException(404, "Project not found")
    run = AgentRun(**payload.model_dump())
    run.status = "Planning"
    db.add(run)
    db.commit()
    db.refresh(run)

    plan, version = await generate_plan(
        payload.task_description, payload.acceptance_criteria, project.name
    )
    run.plan = plan.model_dump()
    run.plan_version = version
    run.plan_hash = plan_hash(plan)
    run.status = "Awaiting Approval"
    db.commit()
    db.refresh(run)
    return run


@router.get("/runs")
def list_runs(db: Session = Depends(get_db), user: User = Depends(require_user)):
    return (
        db.query(AgentRun)
        .join(Project, Project.id == AgentRun.project_id)
        .filter(Project.owner_id == user.id)
        .order_by(AgentRun.created_at.desc())
        .all()
    )


@router.get("/runs/{run_id}")
def get_run(
    run_id: str, db: Session = Depends(get_db), user: User = Depends(require_user)
):
    run = db.get(AgentRun, run_id)
    project = db.get(Project, run.project_id) if run else None
    if not run or not project or project.owner_id != user.id:
        raise HTTPException(404, "Run not found")
    return run


@router.get("/runs/{run_id}/events")
async def run_events(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    get_owned_run(run_id, db, user)

    async def stream():
        last_status = None
        while True:
            with SessionLocal() as event_db:
                current = event_db.get(AgentRun, run_id)
                if current and current.status != last_status:
                    event_id = str(uuid.uuid4())
                    last_status = current.status
                    yield f"id: {event_id}\n"
                    yield "event: status\n"
                    yield f"data: {json.dumps({'run_id': run_id, 'status': current.status})}\n\n"
                if current and current.status in {
                    "Completed",
                    "Rejected",
                    "Cancelled",
                    "Failed",
                    "Timed Out",
                }:
                    break
            await asyncio.sleep(1)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/runs/{run_id}/approval")
async def decide_approval(
    run_id: str,
    payload: ApprovalCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    run = get_owned_run(run_id, db, user)
    if run.status != "Awaiting Approval":
        raise HTTPException(409, "This run is not awaiting plan approval")
    approval = Approval(
        run_id=run.id,
        approval_type="plan",
        target_version=run.plan_version,
        target_hash=run.plan_hash,
        decision=payload.decision,
        comment=payload.comment,
    )
    db.add(approval)
    if payload.decision == "approved":
        run.status = "Approved"
    elif payload.decision == "rejected":
        run.status = "Rejected"
    else:
        run.plan_version += 1
        run.status = "Planning"
        db.commit()
        plan, version = await generate_plan(
            f"{run.task_description}\n\nRequested plan changes: {payload.comment}",
            run.acceptance_criteria,
            project_name=db.get(Project, run.project_id).name,
        )
        run.plan = plan.model_dump()
        run.plan_version += version - 1
        run.plan_hash = plan_hash(plan)
        run.status = "Awaiting Approval"
    db.commit()
    db.refresh(run)
    return {"run": run, "approval": approval}


@router.post("/runs/{run_id}/cancel")
def cancel_run(
    run_id: str, db: Session = Depends(get_db), user: User = Depends(require_user)
):
    run = get_owned_run(run_id, db, user)
    if run.status not in {"Completed", "Rejected", "Cancelled", "Failed", "Timed Out"}:
        run.status = "Cancelled"
    db.commit()
    db.refresh(run)
    return run


@router.get("/usage")
def usage(db: Session = Depends(get_db), user: User = Depends(require_user)):
    owned_runs = (
        db.query(AgentRun)
        .join(Project, Project.id == AgentRun.project_id)
        .filter(Project.owner_id == user.id)
    )
    total_runs = owned_runs.count()
    completed = owned_runs.filter(AgentRun.status == "Completed").count()
    test_results = (
        db.query(TestResult)
        .join(AgentRun, AgentRun.id == TestResult.run_id)
        .join(Project, Project.id == AgentRun.project_id)
        .filter(Project.owner_id == user.id)
    )
    test_count = test_results.count()
    passed_tests = test_results.filter(TestResult.status == "Passed").count()
    test_pass_rate = round((passed_tests / test_count) * 100, 1) if test_count else None

    elapsed_seconds = 0
    for run in owned_runs.all():
        if run.started_at:
            end = run.completed_at or datetime.now(timezone.utc)
            elapsed_seconds += max(0, int((end - run.started_at).total_seconds()))
    return {
        "model_calls": total_runs,
        "output_tokens": 0,
        "elapsed_seconds": elapsed_seconds,
        "test_pass_rate": test_pass_rate,
        "configured_limits": {"llm_calls": 20, "repair_cycles": 3, "run_minutes": 15},
        "completed_runs": completed,
    }


BENCHMARKS = {
    "B1": ("Add a CRUD API endpoint", "Endpoint behavior, validation and persistence"),
    "B2": ("Add pagination and filtering", "Query correctness, limits and edge cases"),
    "B3": ("Fix a validation bug", "Bug reproduction and regression"),
    "B4": ("Add password hashing", "Hash format, verification and security"),
    "B5": ("Recover database integration", "Failure diagnosis and test recovery"),
}


@router.get("/evaluations")
def list_evaluations(db: Session = Depends(get_db), user: User = Depends(require_user)):
    latest = {}
    for result in (
        db.query(BenchmarkResult)
        .filter(BenchmarkResult.owner_id == user.id)
        .order_by(BenchmarkResult.created_at.desc())
        .all()
    ):
        latest.setdefault(result.task_id, result)
    response = []
    for task_id, (name, focus) in BENCHMARKS.items():
        result = latest.get(task_id)
        response.append(
            {
                "task_id": task_id,
                "name": name,
                "focus": focus,
                "status": result.status
                if result and result.run_id
                else ("Unverified" if result else "Pending"),
                "passed": result.passed if result and result.run_id else None,
                "summary": (
                    result.summary
                    if result and result.run_id
                    else "No linked test evidence."
                    if result
                    else ""
                ),
                "run_id": result.run_id if result else None,
                "test_result_id": result.test_result_id if result else None,
            }
        )
    return response


@router.post("/evaluations/{task_id}/record")
def record_evaluation(
    task_id: str,
    payload: BenchmarkRecord,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    if task_id not in BENCHMARKS:
        raise HTTPException(404, "Benchmark task not found")
    run = get_owned_run(payload.run_id, db, user)
    if run.benchmark_task_id != task_id:
        raise HTTPException(409, "Run was not created for this benchmark task")
    if run.status not in {"Completed", "Needs Attention"}:
        raise HTTPException(409, "Benchmark run has not completed")
    test_result = (
        db.query(TestResult)
        .filter(TestResult.run_id == run.id)
        .order_by(TestResult.created_at.desc())
        .first()
    )
    if not test_result or test_result.status not in {"Passed", "Failed"}:
        raise HTTPException(409, "Benchmark run has no final test result")
    if (run.status == "Completed") != (test_result.status == "Passed"):
        raise HTTPException(409, "Run status does not match its final test result")
    result = BenchmarkResult(
        owner_id=user.id,
        task_id=task_id,
        run_id=run.id,
        test_result_id=test_result.id,
        status=test_result.status,
        passed=test_result.status == "Passed",
        duration_ms=test_result.duration_ms,
        summary=json.dumps(
            {
                "run_id": run.id,
                "test_result_id": test_result.id,
                "cycle_number": test_result.cycle_number,
                "exit_code": test_result.exit_code,
            }
        ),
    )
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


@router.post("/runs/{run_id}/execute")
def execute_run(
    run_id: str, db: Session = Depends(get_db), user: User = Depends(require_user)
):
    run = get_owned_run(run_id, db, user)
    if run.status not in {"Approved", "Repairing"}:
        raise HTTPException(409, "The run must be approved and not already terminal")

    project = db.get(Project, run.project_id)
    command = project.test_command if project and project.test_command else ""
    workspace = Path(settings.workspace_root).resolve() / run_id
    if (
        command
        and project
        and project.source_type == "repository"
        and project.repository_url
    ):
        try:
            checkout_public_repository(project.repository_url, workspace)
        except RepositoryCheckoutError as exc:
            raise HTTPException(502, str(exc)) from exc

    if not run.started_at:
        run.started_at = datetime.now(timezone.utc)
    run.status = "Implementing"
    step = AgentStep(
        run_id=run.id,
        step_key="developer",
        agent_name="Developer",
        status="Running",
        input_reference=f"plan:{run.plan_hash}",
    )
    db.add(step)
    db.commit()

    step.status = "Completed"
    step.completed_at = datetime.now(timezone.utc)
    run.status = "Testing"
    db.commit()

    if not command:
        run.status = "Needs Attention"
        run.failure_code = "TEST_COMMAND_REQUIRED"
        db.commit()
        db.refresh(run)
        return run

    runner = TestRunner()
    exit_code, stdout, stderr, duration_ms = runner.run(
        command, workspace, language=project.language or project.framework or "python"
    )
    previous_cycles = (
        db.query(func.count(TestResult.id)).filter(TestResult.run_id == run_id).scalar()
    )
    cycle_number = previous_cycles + 1
    test = TestResult(
        run_id=run.id,
        cycle_number=cycle_number,
        command=command,
        exit_code=exit_code,
        status=(
            "Blocked"
            if exit_code == SANDBOX_EXECUTION_BLOCKED_EXIT_CODE
            else "Passed"
            if exit_code == 0
            else "Failed"
        ),
        duration_ms=duration_ms,
        summary={
            "stdout_lines": len(stdout.splitlines()),
            "stderr_lines": len(stderr.splitlines()),
            "stdout": stdout[:4000],
            "stderr": stderr[:4000],
        },
        stdout_reference=str(
            Path(settings.workspace_root).resolve() / run.id / "stdout.log"
        ),
        stderr_reference=str(
            Path(settings.workspace_root).resolve() / run.id / "stderr.log"
        ),
    )
    db.add(test)
    if exit_code == SANDBOX_EXECUTION_BLOCKED_EXIT_CODE:
        run.status = "Needs Attention"
        run.failure_code = "SANDBOX_UNAVAILABLE"
    elif exit_code == 0:
        run.status = "Completed"
        run.completed_at = datetime.now(timezone.utc)
        run.failure_code = None
    elif cycle_number < 4:
        run.status = "Repairing"
        run.repair_cycles = cycle_number
        run.failure_code = "TEST_FAILURE"
    else:
        run.status = "Needs Attention"
        run.repair_cycles = 3
        run.failure_code = "REPAIR_LIMIT_REACHED"
    db.commit()
    db.refresh(run)
    return run


@router.get("/runs/{run_id}/tests")
def run_tests(
    run_id: str, db: Session = Depends(get_db), user: User = Depends(require_user)
):
    get_owned_run(run_id, db, user)
    return (
        db.query(TestResult)
        .filter(TestResult.run_id == run_id)
        .order_by(TestResult.cycle_number)
        .all()
    )


@router.get("/runs/{run_id}/diff")
def run_diff(
    run_id: str, db: Session = Depends(get_db), user: User = Depends(require_user)
):
    run = get_owned_run(run_id, db, user)
    changes = db.query(CodeChange).filter(CodeChange.run_id == run_id).all()
    files = [
        {
            "file_path": change.file_path,
            "change_type": change.change_type,
            "additions": change.additions,
            "deletions": change.deletions,
            "download_url": f"/api/runs/{run_id}/artifacts/{change.id}",
        }
        for change in changes
    ]
    return {
        "run_id": run_id,
        "status": run.status,
        "files": files,
        "summary": f"{len(files)} file(s) changed.",
    }


@router.get("/runs/{run_id}/artifacts/{change_id}")
def download_run_artifact(
    run_id: str,
    change_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    run = get_owned_run(run_id, db, user)
    change = db.get(CodeChange, change_id)
    if not change or change.run_id != run.id:
        raise HTTPException(404, "Run artifact not found")

    workspace = (Path(settings.workspace_root).resolve() / run_id).resolve()
    relative = Path(change.file_path)
    if relative.is_absolute() or ".." in relative.parts:
        raise HTTPException(404, "Run artifact not found")
    candidate = workspace / relative
    try:
        target = candidate.resolve(strict=True)
        target.relative_to(workspace)
    except (OSError, ValueError):
        raise HTTPException(404, "Run artifact not found")
    if candidate.is_symlink() or not target.is_file():
        raise HTTPException(404, "Run artifact not found")
    if target.stat().st_size > 20 * 1024 * 1024:
        raise HTTPException(413, "Run artifact exceeds the download size limit")
    return FileResponse(
        target,
        filename=relative.name,
        media_type="application/octet-stream",
    )


@router.post("/runs/{run_id}/developer")
async def generate_developer_patches(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    run = get_owned_run(run_id, db, user)
    if run.status not in {"Approved", "Implementing", "Repairing"}:
        raise HTTPException(
            409, "Developer patches require an approved or repairing run"
        )

    latest_test = (
        db.query(TestResult)
        .filter(TestResult.run_id == run_id)
        .order_by(TestResult.cycle_number.desc())
        .first()
    )
    test_evidence = ""
    if latest_test:
        test_evidence = json.dumps(latest_test.summary, ensure_ascii=True)
    latest_diagnosis = (
        db.query(AgentStep)
        .filter(
            AgentStep.run_id == run_id,
            AgentStep.step_key == "debugger",
            AgentStep.status == "Completed",
        )
        .order_by(AgentStep.started_at.desc())
        .first()
    )

    project = db.get(Project, run.project_id)
    workspace = (Path(settings.workspace_root).resolve() / run_id).resolve()
    if project and project.source_type == "repository" and project.repository_url:
        try:
            await asyncio.to_thread(
                checkout_public_repository, project.repository_url, workspace
            )
        except RepositoryCheckoutError as exc:
            raise HTTPException(502, str(exc)) from exc
    else:
        workspace.mkdir(parents=True, exist_ok=True)

    proposal = await generate_patch_proposal(
        task=run.task_description,
        plan=run.plan or {},
        test_evidence=test_evidence,
        repair_context=(
            latest_diagnosis.output_reference
            if latest_diagnosis
            else run.failure_code or ""
        ),
        workspace_context=build_workspace_context(workspace),
    )

    existing_count = (
        db.query(func.count(CodeChange.id)).filter(CodeChange.run_id == run_id).scalar()
    )
    applied = []

    for patch in proposal.patches:
        if len(applied) + existing_count >= 20:
            break
        relative = Path(patch.file_path)
        if relative.is_absolute() or ".." in relative.parts:
            continue
        target = (workspace / relative).resolve()
        if workspace not in target.parents and target != workspace:
            continue

        existing_change = (
            db.query(CodeChange)
            .filter(
                CodeChange.run_id == run_id,
                CodeChange.file_path == patch.file_path,
            )
            .first()
        )
        existing = target.read_text(encoding="utf-8") if target.is_file() else ""
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(patch.content, encoding="utf-8")

        import difflib

        diff = "".join(
            difflib.unified_diff(
                existing.splitlines(keepends=True),
                patch.content.splitlines(keepends=True),
                fromfile=f"a/{patch.file_path}",
                tofile=f"b/{patch.file_path}",
            )
        )
        change = existing_change or CodeChange(run_id=run_id, file_path=patch.file_path)
        if not existing_change:
            db.add(change)
        change.change_type = "added" if not existing else "modified"
        change.additions = len(
            [
                line
                for line in diff.splitlines()
                if line.startswith("+") and not line.startswith("+++")
            ]
        )
        change.deletions = len(
            [
                line
                for line in diff.splitlines()
                if line.startswith("-") and not line.startswith("---")
            ]
        )
        change.patch_reference = str(target)
        db.commit()
        db.refresh(change)
        applied.append(change.file_path)

    step = AgentStep(
        run_id=run_id,
        step_key="developer",
        agent_name="Developer",
        status="Completed",
        input_reference=f"plan:{run.plan_hash}",
        output_reference=proposal.summary,
        completed_at=datetime.now(timezone.utc),
    )
    db.add(step)
    db.commit()
    return {"summary": proposal.summary, "applied_files": applied}


@router.post("/runs/{run_id}/repair")
async def diagnose_repair(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    run = get_owned_run(run_id, db, user)
    if run.status not in {"Repairing", "Needs Attention"}:
        raise HTTPException(409, "The run is not awaiting repair diagnosis")
    latest_test = (
        db.query(TestResult)
        .filter(TestResult.run_id == run_id)
        .order_by(TestResult.cycle_number.desc())
        .first()
    )
    if not latest_test:
        raise HTTPException(409, "No test evidence is available to diagnose")
    if latest_test.status != "Failed":
        raise HTTPException(409, "The latest test result did not fail")
    if latest_test.cycle_number > MAX_REPAIR_CYCLES:
        run.status = "Needs Attention"
        run.failure_code = "REPAIR_LIMIT_REACHED"
        db.commit()
        db.refresh(run)
        return {
            "status": run.status,
            "stop_reason": "Global repair cycle limit reached",
        }
    existing_diagnosis = (
        db.query(AgentStep)
        .filter(
            AgentStep.run_id == run_id,
            AgentStep.step_key == "debugger",
            AgentStep.input_reference == f"test:{latest_test.id}",
        )
        .first()
    )
    if existing_diagnosis:
        raise HTTPException(409, "This failed test cycle has already been diagnosed")

    diagnosis = await diagnose_test_failure(
        task=run.task_description,
        test_command=latest_test.command,
        stdout=str(latest_test.summary.get("stdout", "")),
        stderr=str(latest_test.summary.get("stderr", "")),
        repair_cycles=run.repair_cycles,
    )
    stopped = bool(diagnosis.stop_reason)
    step = AgentStep(
        run_id=run_id,
        step_key="debugger",
        agent_name="Debugger",
        status="Failed" if stopped else "Completed",
        input_reference=f"test:{latest_test.id}",
        output_reference=diagnosis.repair_request[:500],
        completed_at=datetime.now(timezone.utc),
    )
    db.add(step)
    run.status = "Needs Attention" if stopped else "Repairing"
    run.failure_code = "DIAGNOSIS_FAILED" if stopped else "REPAIR_READY"
    db.commit()
    db.refresh(run)
    return {
        "run_status": run.status,
        "stop_reason": diagnosis.stop_reason,
        "diagnosis": diagnosis.model_dump(),
    }


@router.post("/runs/{run_id}/changes", status_code=201)
def apply_run_patch(
    run_id: str,
    payload: CodePatch,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    run = get_owned_run(run_id, db, user)
    if run.status not in {"Approved", "Implementing", "Repairing"}:
        raise HTTPException(409, "Code patches require an approved implementation run")

    workspace = (Path(settings.workspace_root).resolve() / run_id).resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    relative = Path(payload.file_path)
    if relative.is_absolute() or ".." in relative.parts:
        raise HTTPException(422, "Path traversal is not allowed")

    target = (workspace / relative).resolve()
    if workspace not in target.parents and target != workspace:
        raise HTTPException(422, "File path is outside the isolated workspace")

    existing_change = (
        db.query(CodeChange)
        .filter(
            CodeChange.run_id == run_id,
            CodeChange.file_path == payload.file_path,
        )
        .first()
    )
    existing_count = (
        db.query(func.count(CodeChange.id)).filter(CodeChange.run_id == run_id).scalar()
    )
    if not existing_change and existing_count >= 20:
        raise HTTPException(422, "Maximum of 20 changed files reached")

    existing = target.read_text(encoding="utf-8") if target.is_file() else ""
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(payload.content, encoding="utf-8")

    import difflib

    diff = "".join(
        difflib.unified_diff(
            existing.splitlines(keepends=True),
            payload.content.splitlines(keepends=True),
            fromfile=f"a/{payload.file_path}",
            tofile=f"b/{payload.file_path}",
        )
    )
    change = existing_change
    additions = len(
        [
            line
            for line in diff.splitlines()
            if line.startswith("+") and not line.startswith("+++")
        ]
    )
    deletions = len(
        [
            line
            for line in diff.splitlines()
            if line.startswith("-") and not line.startswith("---")
        ]
    )
    if not change:
        change = CodeChange(run_id=run_id, file_path=payload.file_path)
        db.add(change)
    change.change_type = "added" if not existing else "modified"
    change.additions = additions
    change.deletions = deletions
    change.patch_reference = str(target)
    db.commit()
    db.refresh(change)
    return {
        "id": change.id,
        "run_id": change.run_id,
        "file_path": change.file_path,
        "change_type": change.change_type,
        "additions": change.additions,
        "deletions": change.deletions,
        "download_url": f"/api/runs/{run_id}/artifacts/{change.id}",
    }


@router.get("/mcp/servers")
def list_mcp_servers(db: Session = Depends(get_db), user: User = Depends(require_user)):
    return (
        db.query(MCPServer)
        .filter(MCPServer.owner_id == user.id)
        .order_by(MCPServer.created_at.desc())
        .all()
    )


@router.post("/mcp/servers", status_code=201)
def create_mcp_server(
    payload: MCPServerCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    server = MCPServer(**payload.model_dump(), owner_id=user.id)
    db.add(server)
    db.commit()
    db.refresh(server)
    return server


@router.patch("/mcp/servers/{server_id}")
def update_mcp_server(
    server_id: str,
    payload: MCPServerUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    server = db.get(MCPServer, server_id)
    if not server or server.owner_id != user.id:
        raise HTTPException(404, "MCP server not found")
    updates = payload.model_dump(exclude_unset=True)
    if any(
        key in updates
        for key in ("transport", "endpoint_reference", "command", "arguments")
    ):
        server.connection_status = "Disconnected"
    if updates.get("enabled") is False:
        server.connection_status = "Disconnected"
    for key, value in updates.items():
        setattr(server, key, value)
    db.commit()
    db.refresh(server)
    return server


@router.post("/mcp/servers/{server_id}/connect")
async def connect_mcp_server(
    server_id: str, db: Session = Depends(get_db), user: User = Depends(require_user)
):
    server = db.get(MCPServer, server_id)
    if not server or server.owner_id != user.id:
        raise HTTPException(404, "MCP server not found")
    if not server.enabled:
        raise HTTPException(409, "Enable the MCP server before connecting")
    if not _mcp_server_is_configured(server):
        raise HTTPException(409, "Configure the MCP server transport before connecting")
    server.connection_status = "Connecting"
    server.last_health_check_at = datetime.now(timezone.utc)
    db.commit()
    try:
        await MCPManager().discover_tools(server)
    except Exception as exc:
        server.connection_status = "Disconnected"
        server.last_health_check_at = datetime.now(timezone.utc)
        db.commit()
        logger.warning(
            "MCP server connection failed (server_id=%s, error_type=%s)",
            server_id,
            type(exc).__name__,
        )
        raise HTTPException(
            502,
            f"MCP server connection failed ({type(exc).__name__})",
        ) from exc
    server.connection_status = "Connected"
    server.last_health_check_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(server)
    return server


@router.post("/mcp/servers/{server_id}/disconnect")
def disconnect_mcp_server(
    server_id: str, db: Session = Depends(get_db), user: User = Depends(require_user)
):
    server = db.get(MCPServer, server_id)
    if not server or server.owner_id != user.id:
        raise HTTPException(404, "MCP server not found")
    server.connection_status = "Disconnected"
    server.last_health_check_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(server)
    return server


@router.get("/mcp/servers/{server_id}/tools")
def list_mcp_tools(
    server_id: str, db: Session = Depends(get_db), user: User = Depends(require_user)
):
    server = db.get(MCPServer, server_id)
    if not server or server.owner_id != user.id:
        raise HTTPException(404, "MCP server not found")
    return db.query(MCPTool).filter(MCPTool.server_id == server_id).all()


@router.patch("/mcp/tools/{tool_id}")
def update_mcp_tool(
    tool_id: str,
    payload: MCPToolUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    tool = db.get(MCPTool, tool_id)
    server = db.get(MCPServer, tool.server_id) if tool else None
    if not tool or not server or server.owner_id != user.id:
        raise HTTPException(404, "MCP tool not found")
    tool.enabled = payload.enabled
    db.commit()
    db.refresh(tool)
    return tool


@router.post("/mcp/servers/{server_id}/discover")
async def discover_mcp_tools(
    server_id: str,
    payload: MCPToolDiscover | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    server = db.get(MCPServer, server_id)
    if not server or server.owner_id != user.id:
        raise HTTPException(404, "MCP server not found")
    if not server.enabled:
        raise HTTPException(409, "Enable the MCP server before tool discovery")

    tools = (
        payload.tools
        if payload and payload.tools
        else await MCPManager().discover_tools(server)
    )
    discovered = []
    for item in tools:
        name = str(item.get("name", "")).strip()
        if not name:
            raise HTTPException(422, "Discovered tool name is required")
        tool = (
            db.query(MCPTool)
            .filter(
                MCPTool.server_id == server_id,
                MCPTool.tool_name == name,
            )
            .first()
        )
        if not tool:
            tool = MCPTool(server_id=server_id)
            db.add(tool)
        tool.tool_name = name
        tool.description = str(item.get("description", ""))
        tool.input_schema = item.get(
            "inputSchema", item.get("input_schema", {"type": "object"})
        )
        tool.risk_level = str(item.get("risk_level", "read"))
        discovered.append(tool)
    db.commit()
    return [
        {
            "id": tool.id,
            "tool_name": tool.tool_name,
            "description": tool.description,
            "input_schema": tool.input_schema,
            "risk_level": tool.risk_level,
            "enabled": tool.enabled,
        }
        for tool in discovered
    ]


@router.put("/mcp/tools/{tool_id}/permissions")
def update_mcp_permission(
    tool_id: str,
    payload: MCPPermissionUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    tool = db.get(MCPTool, tool_id)
    if not tool:
        raise HTTPException(404, "MCP tool not found")
    server = db.get(MCPServer, tool.server_id)
    if not server or server.owner_id != user.id:
        raise HTTPException(404, "MCP tool not found")
    permission = (
        db.query(MCPPermission)
        .filter(
            MCPPermission.tool_id == tool_id,
            MCPPermission.agent_name == payload.agent_name,
        )
        .first()
    )
    if not permission:
        permission = MCPPermission(
            server_id=tool.server_id,
            tool_id=tool_id,
            agent_name=payload.agent_name,
        )
        db.add(permission)
    permission.permission_effect = payload.permission_effect
    permission.requires_approval = payload.requires_approval
    permission.max_calls_per_run = payload.max_calls_per_run
    db.commit()
    db.refresh(permission)
    return permission


@router.get("/mcp/tools/{tool_id}/permissions")
def list_mcp_permissions(
    tool_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    tool = db.get(MCPTool, tool_id)
    if not tool:
        raise HTTPException(404, "MCP tool not found")
    server = db.get(MCPServer, tool.server_id)
    if not server or server.owner_id != user.id:
        raise HTTPException(404, "MCP tool not found")
    return db.query(MCPPermission).filter(MCPPermission.tool_id == tool_id).all()


@router.get("/mcp/executions")
def list_mcp_executions(
    db: Session = Depends(get_db), user: User = Depends(require_user)
):
    executions = (
        db.query(MCPExecution)
        .join(MCPServer, MCPServer.id == MCPExecution.server_id)
        .filter(MCPServer.owner_id == user.id)
        .order_by(MCPExecution.started_at.desc())
        .all()
    )
    return [_mcp_execution_response(execution) for execution in executions]


def redact_arguments(arguments: Any) -> Any:
    sensitive = (
        "password",
        "token",
        "secret",
        "key",
        "authorization",
        "credential",
        "private",
    )
    if isinstance(arguments, dict):
        return {
            key: (
                "[REDACTED]"
                if any(marker in key.lower() for marker in sensitive)
                else redact_arguments(value)
            )
            for key, value in arguments.items()
        }
    if isinstance(arguments, list):
        return [redact_arguments(value) for value in arguments]
    return arguments


def _mcp_server_is_configured(server: MCPServer) -> bool:
    if server.transport == "stdio":
        return bool(server.command)
    if server.transport in {"streamable_http", "sse"}:
        return bool(server.endpoint_reference)
    return False


def _arguments_fingerprint(arguments: dict) -> str:
    key = hmac.new(
        settings.jwt_secret.encode(),
        b"codelith-mcp-approval",
        hashlib.sha256,
    ).digest()
    canonical = json.dumps(
        arguments, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hmac.new(key, canonical.encode(), hashlib.sha256).hexdigest()


def _mcp_execution_response(execution: MCPExecution) -> dict:
    return {
        "id": execution.id,
        "run_id": execution.run_id,
        "server_id": execution.server_id,
        "tool_id": execution.tool_id,
        "requested_by_agent": execution.requested_by_agent,
        "arguments_redacted": execution.arguments_redacted,
        "status": execution.status,
        "error_code": execution.error_code,
        "started_at": execution.started_at,
    }


def _validate_mcp_arguments(tool: MCPTool, arguments: dict) -> bool:
    schema = tool.input_schema if isinstance(tool.input_schema, dict) else {}
    try:
        validator = validator_for(schema)
        validator.check_schema(schema)
        validator(schema).validate(arguments)
    except (SchemaError, ValidationError):
        return False
    return True


async def _run_mcp_execution(
    execution: MCPExecution,
    server: MCPServer,
    tool: MCPTool,
    arguments: dict,
    db: Session,
) -> MCPExecution:
    execution.status = "Running"
    execution.error_code = None
    execution.arguments_fingerprint = None
    db.commit()
    try:
        result = await MCPManager().execute_tool(server, tool.tool_name, arguments)
    except Exception as exc:
        execution.status = "Failed"
        execution.error_code = "MCP_EXECUTION_FAILED"
        db.commit()
        logger.error(
            "MCP tool execution failed (execution_id=%s, error_type=%s)",
            execution.id,
            type(exc).__name__,
        )
        raise HTTPException(
            502,
            {
                "message": "MCP tool execution failed",
                "execution_id": execution.id,
                "error_code": execution.error_code,
            },
        ) from exc
    if result.get("isError"):
        execution.status = "Failed"
        execution.error_code = "TOOL_ERROR"
    else:
        execution.status = "Completed"
    db.commit()
    db.refresh(execution)
    return execution


@router.post("/mcp/servers/{server_id}/tools/{tool_id}/execute", status_code=200)
async def execute_mcp_tool(
    server_id: str,
    tool_id: str,
    payload: MCPExecutionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    server = db.get(MCPServer, server_id)
    tool = db.get(MCPTool, tool_id)
    if (
        not server
        or server.owner_id != user.id
        or not tool
        or tool.server_id != server_id
    ):
        raise HTTPException(404, "MCP server or tool not found")
    if not server.enabled or server.connection_status != "Connected":
        raise HTTPException(409, "MCP server is not connected")
    if not tool.enabled:
        raise HTTPException(409, "Enable the MCP tool before executing it")
    if not _mcp_server_is_configured(server):
        raise HTTPException(409, "MCP server transport is not configured")
    if payload.run_id:
        get_owned_run(payload.run_id, db, user)

    permission = (
        db.query(MCPPermission)
        .filter(
            MCPPermission.tool_id == tool_id,
            MCPPermission.agent_name == payload.agent_name,
        )
        .first()
    )
    denied = permission is None or permission.permission_effect != "allow"
    if not denied and permission.max_calls_per_run > 0:
        if not payload.run_id:
            raise HTTPException(422, "A run ID is required for this tool's call budget")
        prior_calls = (
            db.query(func.count(MCPExecution.id))
            .filter(
                MCPExecution.run_id == payload.run_id,
                MCPExecution.tool_id == tool_id,
                MCPExecution.requested_by_agent == payload.agent_name,
            )
            .scalar()
        )
        if prior_calls >= permission.max_calls_per_run:
            denied = True
            budget_denied = True
        else:
            budget_denied = False
    else:
        budget_denied = False
    schema_denied = not denied and not _validate_mcp_arguments(tool, payload.arguments)
    denied = denied or schema_denied
    status = "Denied"
    if schema_denied:
        error_code = "INVALID_TOOL_SCHEMA_OR_ARGUMENTS"
    elif budget_denied:
        error_code = "BUDGET_EXCEEDED"
    else:
        error_code = "PERMISSION_DENIED"
    execution = MCPExecution(
        run_id=payload.run_id,
        server_id=server_id,
        tool_id=tool_id,
        requested_by_agent=payload.agent_name,
        arguments_redacted=redact_arguments(payload.arguments),
        status=status,
        error_code=error_code,
    )
    if not denied:
        status = "Awaiting Approval" if permission.requires_approval else "Running"
        error_code = "APPROVAL_REQUIRED" if permission.requires_approval else None
        execution.status = status
        execution.error_code = error_code
        if permission.requires_approval:
            execution.arguments_fingerprint = _arguments_fingerprint(payload.arguments)
    db.add(execution)
    db.commit()
    db.refresh(execution)
    if execution.status == "Running":
        execution = await _run_mcp_execution(
            execution, server, tool, payload.arguments, db
        )
    return _mcp_execution_response(execution)


@router.post("/mcp/executions/{execution_id}/decision")
async def decide_mcp_execution(
    execution_id: str,
    payload: MCPExecutionDecision,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    execution = db.get(MCPExecution, execution_id)
    server = db.get(MCPServer, execution.server_id) if execution else None
    tool = db.get(MCPTool, execution.tool_id) if execution else None
    if not execution or not server or server.owner_id != user.id or not tool:
        raise HTTPException(404, "MCP execution not found")
    if execution.status != "Awaiting Approval":
        raise HTTPException(409, "MCP execution is not awaiting approval")
    if execution.run_id:
        get_owned_run(execution.run_id, db, user)
    if payload.decision == "rejected":
        execution.status = "Rejected"
        execution.error_code = "HUMAN_REJECTED"
        execution.arguments_fingerprint = None
        db.commit()
        db.refresh(execution)
        return _mcp_execution_response(execution)

    if not execution.arguments_fingerprint or not hmac.compare_digest(
        execution.arguments_fingerprint,
        _arguments_fingerprint(payload.arguments),
    ):
        raise HTTPException(409, "Approval arguments do not match the pending request")
    if not server.enabled or server.connection_status != "Connected":
        raise HTTPException(409, "MCP server is not connected")
    if not tool.enabled or not _mcp_server_is_configured(server):
        raise HTTPException(409, "MCP server or tool is not enabled")
    permission = (
        db.query(MCPPermission)
        .filter(
            MCPPermission.tool_id == tool.id,
            MCPPermission.agent_name == execution.requested_by_agent,
        )
        .first()
    )
    if not permission or permission.permission_effect != "allow":
        execution.status = "Denied"
        execution.error_code = "PERMISSION_REVOKED"
        execution.arguments_fingerprint = None
        db.commit()
        raise HTTPException(409, "MCP permission was revoked before approval")
    if not _validate_mcp_arguments(tool, payload.arguments):
        execution.status = "Denied"
        execution.error_code = "INVALID_TOOL_SCHEMA_OR_ARGUMENTS"
        execution.arguments_fingerprint = None
        db.commit()
        raise HTTPException(422, "Arguments do not match the MCP tool schema")
    if permission.max_calls_per_run > 0:
        prior_calls = (
            db.query(func.count(MCPExecution.id))
            .filter(
                MCPExecution.run_id == execution.run_id,
                MCPExecution.tool_id == execution.tool_id,
                MCPExecution.requested_by_agent == execution.requested_by_agent,
                MCPExecution.id != execution.id,
            )
            .scalar()
        )
        if prior_calls >= permission.max_calls_per_run:
            execution.status = "Denied"
            execution.error_code = "BUDGET_EXCEEDED"
            execution.arguments_fingerprint = None
            db.commit()
            raise HTTPException(409, "MCP tool call budget was exceeded")
    execution = await _run_mcp_execution(execution, server, tool, payload.arguments, db)
    return _mcp_execution_response(execution)
