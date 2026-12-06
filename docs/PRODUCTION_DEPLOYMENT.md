# Production Deployment

## Render API

1. Push this repository to GitHub.
2. In Render, select **New > Blueprint** and choose the repository.
3. Confirm the `codelith-studio-api` service and `codelith-studio-db` PostgreSQL database.
4. Set `GOOGLE_API_KEY` if hosted planning and patch generation are enabled.
5. Set `FRONTEND_URL` to the final Vercel origin.
6. Set `FRONTEND_URLS` to comma-separated preview origins if required.
7. Use `/api/health/ready` for readiness checks.

Render generates `JWT_SECRET` through the blueprint. Do not reuse the local development secret.
The blueprint disables test-command execution because the Render Python service does not provide
the Docker daemon required by the isolated runner. Do not enable host-mode execution in production;
connect a dedicated sandbox runner before enabling project tests.

## Vercel frontend

1. Import the repository in Vercel.
2. Set the project root directory to `frontend`.
3. Set `VITE_API_URL` to the public Render API origin.
4. Build command: `npm run build`.
5. Output directory: `dist`.
6. Deployment is a React SPA; `frontend/vercel.json` rewrites routes to `index.html`.

## Pre-deployment checks

- Never commit `.env`.
- Confirm PostgreSQL `DATABASE_URL` is injected by Render.
- Confirm CORS origins match Vercel exactly.
- Confirm JWT secret is generated, not the sample value.
- Confirm MCP credentials are stored server-side.
- Run backend tests and frontend build before promoting.
