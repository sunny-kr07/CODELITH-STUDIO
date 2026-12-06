from pydantic import BaseModel, Field, field_validator
from typing import Literal
from app.tools.repository import validate_public_repository_url


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    source_type: Literal["repository", "archive", "workspace"] = "repository"
    repository_url: str | None = Field(default=None, max_length=500)
    language: str = ""
    framework: str = ""
    test_command: str = ""
    lint_command: str = ""

    @field_validator("repository_url")
    @classmethod
    def validate_repository_url(cls, value: str | None) -> str | None:
        return validate_public_repository_url(value)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    repository_url: str | None = Field(default=None, max_length=500)
    language: str | None = None
    framework: str | None = None
    test_command: str | None = None
    lint_command: str | None = None
    status: Literal["active", "archived"] | None = None

    @field_validator("repository_url")
    @classmethod
    def validate_repository_url(cls, value: str | None) -> str | None:
        return validate_public_repository_url(value)


class RunCreate(BaseModel):
    project_id: str
    title: str = Field(min_length=1, max_length=300)
    task_description: str = Field(min_length=1)
    acceptance_criteria: list[str] = []
    constraints: list[str] = []
    benchmark_task_id: Literal["B1", "B2", "B3", "B4", "B5"] | None = None


class BenchmarkRecord(BaseModel):
    run_id: str = Field(min_length=1, max_length=36)


class Plan(BaseModel):
    objective: str
    assumptions: list[str] = []
    impacted_files: list[str] = []
    steps: list[str]
    risks: list[str] = []
    test_strategy: str


class ApprovalCreate(BaseModel):
    decision: Literal["approved", "changes_requested", "rejected"]
    comment: str = ""


class MCPServerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    transport: Literal["stdio", "streamable_http", "sse"] = "stdio"
    endpoint_reference: str | None = None
    command: str | None = None
    arguments: list[str] = []
    enabled: bool = False


class MCPServerUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    description: str | None = None
    transport: Literal["stdio", "streamable_http", "sse"] | None = None
    endpoint_reference: str | None = None
    command: str | None = None
    arguments: list[str] | None = None
    enabled: bool | None = None


class MCPToolDiscover(BaseModel):
    tools: list[dict] = []


class MCPPermissionUpdate(BaseModel):
    permission_effect: Literal["allow", "deny"]
    agent_name: str
    requires_approval: bool = False
    max_calls_per_run: int = Field(default=0, ge=0)


class MCPToolUpdate(BaseModel):
    enabled: bool


class MCPExecutionRequest(BaseModel):
    run_id: str | None = None
    agent_name: str
    arguments: dict = {}


class MCPExecutionDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    arguments: dict = {}


class CodePatch(BaseModel):
    file_path: str = Field(min_length=1, max_length=500)
    content: str


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    display_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str
