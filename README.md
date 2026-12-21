# TraceGuard
Parses logs, groups recurring errors, flags spikes, spots flaky tests and drafts incident reports. No paid APIs or Redis.

## Architecture
```mermaid
flowchart LR
  UI[React + Vite] --> API[FastAPI]
  API --> P[Parsers] --> G[Grouping: TF-IDF] --> DB[(PostgreSQL / SQLite)]
  DB --> A[Anomaly detection] --> DB
  API --> T[JUnit analysis] --> DB
  API --> I[Incident reports] --> DB
```
A single modular service keeps free-tier deployment simple; heavy uploads block a worker, the trade-off for having no queue.

## Database
- A project owns services, uploads, log entries, error groups, anomalies, test suites and incidents.
- Error groups have hourly occurrence counts; suites have cases, cases have executions; incidents have evidence.
- Schema: `backend/alembic/versions`.

## API (under /api/v1)
| Area | Routes |
|---|---|
| Logs | `POST /logs/upload`, `GET /logs`, `/logs/{id}`, `/logs/summary` |
| Errors | `GET /errors/groups`, `/errors/groups/{id}`, `/errors/trends` |
| Anomalies | `GET /anomalies`, `POST /anomalies/detect` |
| Tests | `POST /tests/upload`, `GET /tests`, `/tests/flaky` |
| Incidents | `GET, POST /incidents`, `GET /incidents/{id}/report` |
| Other | `/projects`, `/health`, `/demo/status`, `POST /demo/reset` |

## Run locally
    cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload
    cd frontend && npm ci && npm run dev
API docs: http://localhost:8000/docs. Tests: `pytest` (backend), `npm test` (frontend).

## Deploy
1. Create a PostgreSQL database (Neon or Supabase).
2. Render: new Blueprint from this repo; set `DATABASE_URL` and `CORS_ORIGINS` (your Vercel URL).
3. Vercel: root `frontend`; set `VITE_API_BASE_URL=https://<your-api>/api/v1`.

## Demo mode
Synthetic, deterministic data is seeded on startup. Reset: `POST /api/v1/demo/reset`.
The demo has no authentication: anyone can upload or reset, so don't put real logs in a public deployment.

## Retention
Set `LOG_RETENTION_DAYS` to delete older log entries at startup (0, the default, keeps everything). Demo data is exempt. Error group totals are not reduced.

## Method notes
See [error grouping](docs/error-grouping.md) and [anomaly and flaky scoring](docs/detection-and-scoring.md).

## Limitations
Free tiers have quotas and may sleep, causing cold starts. Check the providers' current terms.
