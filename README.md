# GurukulAI

Monorepo for the GurukulAI learning/study platform.

## Structure

- `frontend/` - SvelteKit web app (UI)
- `backend/services/api/` - FastAPI gateway service (auth, DB, S3)
- `backend/services/planner/` - study-plan/lesson generation service (authenticated, queued worker; no Celery)
- `backend/services/video/` - (planned) video generation service
- `backend/services/teacher/` - (planned) LiveKit AI teacher service

## Backend (API service)

The first backend service is the core FastAPI gateway. It is responsible for:
- **Auth** (JWT register/login/me)
- **Postgres** (SQLAlchemy async) for core/auth/relational data
- **MongoDB** (Motor) for document/flexible data
- **RustFS/S3-compatible object storage** (boto3)

Other services should use this service's **GraphQL API** for DB/S3 operations (and auth), instead of connecting to databases/storage directly.

### Prerequisites

- Python 3.11+
- Docker (for local Postgres/Mongo/RustFS) or existing local containers

This workspace already had local containers available:
- Postgres: `localhost:5432` (container `mushak-db`)
- MongoDB: `localhost:27017` (container `mongodb`)
- RustFS (S3): `localhost:9000` (container `mushak-rustfs`)

### Quick start (one command)

```bash
cp .env.example .env   # once, at the repo root; fill in your API keys
./start.sh             # api :8000 + planner :8001 + frontend :5173
```

- Partial startups: `./start.sh --backend-only`, `--frontend-only`, `--no-install` (or `SKIP_INSTALL=1`).
- All configuration lives in the root `.env` (see `.env.example`) and is exported automatically.
- Running a service without the script: first `set -a; source .env; set +a` from the repo root.

API docs: http://localhost:8000/docs

### Quick authority Test

```bash
# register
curl -X POST http://localhost:8000/api/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"student@example.com","password":"password123","full_name":"Rohan"}'

# login
curl -X POST http://localhost:8000/api/auth/login \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -d 'username=student@example.com&password=password123'
```

## Notes

- This is a local/dev monorepo boilerplate (no Vercel deployment config).
- Secrets go in the root `.env` (not committed). See `.env.example`.
