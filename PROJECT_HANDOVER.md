# CODELITH STUDIO — Project Handover

**Reviewed:** 2026-12-05  
**State:** Core local workflows are implemented and validated. Production deployment has not been performed.

## Overview

CODELITH STUDIO is a human-supervised AI software-development workspace. Users create projects and runs, review generated plans, approve work, inspect code changes, and use test results to guide bounded repairs. The frontend is served on **4173**; the API defaults to **8000**.

## Tech stack and architecture

- **Frontend:** React 19, TypeScript 7, Vite 8, React Router, TanStack Query, and Lucide icons.
- **Backend:** FastAPI, Pydantic 2, SQLAlchemy 2, Alembic, JWT, and bcrypt.
- **Database:** SQLite by default for local development; PostgreSQL is configured for Docker Compose and Render.
- **AI:** Google GenAI with `gemma-3-27b-it` for planning, patch proposals, and failure diagnosis when configured. Offline fallbacks are present.
- **Execution/integrations:** Explicit FastAPI/SQLAlchemy run-state orchestration (LangGraph-compatible; LangGraph is not a dependency), MCP integration, and Docker-based test execution.

The frontend is a React SPA in `frontend/src/App.tsx`; it calls the `/api` endpoints and stores the access token in browser local storage. The API routes and run workflow are primarily in `backend/app/api/routes.py`. SQLAlchemy models live in `backend/app/db/models.py`, with schema history in `backend/migrations/versions/`.

Typical run flow: create project/run → generate and approve plan → checkout an allowed public repository → propose/apply constrained changes → run tests → diagnose failures and perform at most three repair cycles. Run events are available over SSE. MCP tools have connection/discovery, schema validation, permissions, per-run budgets, redaction, and approval handling.

## Folder map

```text
backend/
  app/api/          API routes and request schemas
  app/agents/       planner, developer, debugger
  app/core/         application configuration
  app/db/           SQLAlchemy models and database setup
  app/mcp/          MCP manager
  app/tools/        repository checkout and test runner
  migrations/       Alembic configuration and revisions
  sandbox/          Python and Node sandbox Dockerfiles
  tests/            API, migrations, repository, and runner tests
frontend/
  src/              SPA, routes/components, and styles
  public/           logo and static assets
docs/               product specifications and deployment guide
render.yaml         Render API/database blueprint
docker-compose.yml  local PostgreSQL/backend/frontend setup
```

## Local setup

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### Frontend (another terminal)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:4173`. The frontend defaults to `http://localhost:8000` for its API. For containerized local development, the documented path is `docker compose up --build` after preparing the root `.env` from `.env.example`.

Run checks:

```bash
cd backend
pytest -q
ruff check app tests migrations

cd ../frontend
npm run lint
npm run build
```

## Environment variables

Backend values below are code defaults unless overridden by the process environment or `.env` in the process working directory. Render supplies/injects the production values as described in `render.yaml`.

| Variable | Default/example | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite+pysqlite:///./codelith.db` | SQLAlchemy database URL; use PostgreSQL in production. |
| `MODEL_PROVIDER` | `google` | Selects hosted model provider. |
| `GEMMA_MODEL_ID` | `gemma-3-27b-it` | Google model identifier. |
| `GOOGLE_API_KEY` | empty | Enables hosted model calls; keep secret. |
| `FRONTEND_URL` | `http://localhost:4173` | Primary CORS origin. |
| `FRONTEND_URLS` | empty | Additional comma-separated CORS origins. |
| `JWT_SECRET` | `change-me-in-production` | Token signing secret; replace for any real deployment. |
| `JWT_ALGORITHM` | `HS256` | JWT signing algorithm. |
| `SANDBOX_MODE` | `disabled` in code | `disabled`, `docker`, or `host`; see safety note below. |
| `WORKSPACE_ROOT` | `../workspace` | Per-run workspace root. |
| `VITE_API_URL` | `http://localhost:8000` in frontend code | Frontend API origin; `frontend/.env.example` shows a Render example. |

**Sandbox safety:** the root `.env.example` currently sets `SANDBOX_MODE=host`, which runs test commands directly on the host. This differs from the code default and Docker/Render configuration. Do not use host mode for untrusted repositories; prefer `disabled` unless a properly isolated runner is configured. Docker mode requires prebuilt `codelith-sandbox-python:3.13` and `codelith-sandbox-node:22` images. The images contain only curated tools and do not install dependencies from project manifests.

## Current progress and validation

- Authentication, owner-scoped projects/runs, approvals, public repository checkout, constrained patches, test evidence, bounded repair, MCP lifecycle, usage, and evaluations are implemented.
- Artifact downloads require authentication, are scoped to the owning run, reject unsafe paths/symlinks, and are limited to 20 MiB per file.
- Evaluation records link a benchmark-tagged run to its final test result. Legacy records without linked evidence are shown as unverified.
- Alembic revisions cover the current schema, including benchmark/test evidence references.
- Most recent local validation: **37 backend tests passed**, Ruff passed, frontend lint/build passed, Alembic reported no schema drift, and both sandbox images were built and smoke-tested locally.
- Render/Vercel manifests are present and parse successfully; **no cloud deployment has been completed**.

## Known limitations and pending work

1. **Deployment:** the workspace is not configured as a Git repository. Publishing to GitHub and access to Render/Vercel are prerequisites for deployment. Configure `GOOGLE_API_KEY`, generated `JWT_SECRET`, PostgreSQL `DATABASE_URL`, CORS origins, and Vercel `VITE_API_URL`.
2. **Production test execution:** Render deliberately sets `SANDBOX_MODE=disabled`. A dedicated isolated runner is needed before enabling production execution; do not switch Render to host mode.
3. **Project dependencies:** sandbox images do not install project-specific dependencies. Curate required packages/tools in trusted images or design an explicitly controlled dependency workflow.
4. **Benchmark depth:** results are tied to real run/test evidence, but there is no independent benchmark-specific grading of acceptance criteria yet; the configured project test command supplies the pass/fail evidence.
5. **Repository scope:** checkout is limited to public HTTPS GitHub, GitLab, and Bitbucket repositories; private/SSH repositories and submodules are unsupported.

## Recommended next steps

1. Resolve the sandbox example mismatch by changing `.env.example` to `SANDBOX_MODE=disabled`.
2. Initialize/publish the project repository, create Render and Vercel projects, set production variables, deploy, and verify `/api/health/ready` plus frontend-to-API CORS.
3. Provision a dedicated isolated runner and curate runtime dependencies before enabling production tests.
4. Add benchmark-specific acceptance/evaluation logic and expand coverage for failed benchmark runs.
