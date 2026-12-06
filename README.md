# CODELITH STUDIO

Human-supervised, multi-agent software development workspace based on the supplied CODELITH STUDIO documentation.

## Stack

- React + TypeScript + TanStack Query
- FastAPI + Pydantic + SQLAlchemy
- PostgreSQL (Docker) or SQLite (local fallback)
- LangGraph-compatible explicit run-state workflow
- MCP-ready execution gateway architecture

## Run locally

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:4173`.

## Run with Docker

Copy `.env.example` to `.env`, then:

```bash
docker compose up --build
```

## Implemented

- JWT authentication and owner-scoped project/run access
- Project registration and run configuration
- Public HTTPS GitHub, GitLab, and Bitbucket checkouts into per-run workspaces
- Hosted Gemma planner with offline fallback
- Plan approval, version invalidation and revision requests
- Constrained workspace patches with traversal protection
- Deterministic test execution, one diagnosis per failed cycle, and a three-cycle repair limit
- SSE run status updates
- MCP registry, permissions, redaction, budgets and audit records
- MCP connection checks, JSON-schema validation, and human approval before gated tool calls
- Docker sandbox execution controls
- Benchmark runs with results linked to owned test evidence, plus Vercel/Render deployment manifests

Repository checkout accepts public HTTPS URLs from GitHub, GitLab, or Bitbucket only.
Credential-bearing URLs, private repositories, SSH URLs, and submodules are not supported.
Checkout happens after plan approval; repository hooks, Git LFS downloads, and redirects are disabled.
MCP permissions default to deny. Approval-gated calls retain only redacted arguments; approving
them requires resubmitting the original arguments, which are not stored in the audit record.

## Validation

```bash
cd backend
source .venv/bin/activate
pytest -q
ruff check app tests

cd ../frontend
npm run lint
npm run build
```

## Deploy

Test-command execution is disabled by default in local and deployed environments.
Set `SANDBOX_MODE=host` only for trusted projects because it runs commands directly on the host.
`SANDBOX_MODE=docker` supports Python and Node.js/TypeScript runtime images. Build the images
before enabling the runner:

```bash
docker build -f backend/sandbox/python.Dockerfile -t codelith-sandbox-python:3.13 backend/sandbox
docker build -f backend/sandbox/node.Dockerfile -t codelith-sandbox-node:22 backend/sandbox
```

The runner uses only preloaded images (`--pull=never`), disables container networking, and does
not install project dependencies. Dependencies must already be present in the curated image or
workspace; untrusted manifests are not installed automatically. The Render blueprint keeps
execution disabled until a dedicated isolated runner is configured.

Evaluation results are recorded from completed benchmark-tagged runs with a final test result.
Older evaluation records without linked test evidence are displayed as unverified. Changed-file
downloads are authenticated, scoped to the owning run, and limited to 20 MiB per file.

### Backend on Render

1. Push the repository to GitHub.
2. In Render, choose **New > Blueprint** and select this repository.
3. Render reads the root `render.yaml` and creates the API plus PostgreSQL database.
4. Set `GOOGLE_API_KEY` only if hosted Gemma generation is enabled.
5. After deploying the Vercel frontend, set `FRONTEND_URL` to the exact Vercel origin.
   Additional origins can be comma-separated in `FRONTEND_URLS`.

The Render start command runs `alembic upgrade head` before starting the API.
The initial migration adopts existing tables without dropping data, so its
downgrade is intentionally unsupported; use a database backup for rollback.

The API health endpoint is `/api/health`.

### Frontend on Vercel

1. Import the repository in Vercel.
2. Set the root directory to `frontend`.
3. Add `VITE_API_URL` with your Render API URL, for example
   `https://codelith-studio-api.onrender.com`.
4. Deploy. `frontend/vercel.json` routes React pages through the SPA entry point.

