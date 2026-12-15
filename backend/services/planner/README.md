# GurukulAI Planner Service

Receives a study prompt + uploaded study material references and processes them into a study plan (background worker, no Celery).

## What it does

- Accepts authenticated requests only
- Verifies bearer tokens by calling the main API GraphQL service (`query { me { ... } }`)
- Queues a planner job in Postgres
- Background async worker (no Celery) runs a LangChain-based planner agent pipeline:
  1. build syllabus from prompt + uploaded material references
  2. generate lesson markdown content per lesson
  3. generate 3-5 quiz sets (30 MCQ questions each) per lesson
- LLM provider is configurable via env (`mock` default; `google` / `openai` / `openai-compatible` / `sarvam` via base URL)

## Endpoints

- `GET /api/v1/health`
- `POST /api/v1/jobs` (auth required) - queue a plan-generation job
- `GET /api/v1/jobs/{job_id}` (auth required)
- `GET /api/v1/jobs` (auth required)

## Run (uv)

```bash
# From the repo root
cp .env.example .env   # once; fill in your API keys
./start.sh             # starts api + planner + frontend together

# Or run this service alone:
set -a; source .env; set +a            # from the repo root
cd backend/services/planner && uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

Requires the main API service running (for token verification), e.g. on `http://localhost:8000`.

## Example

```bash
curl -X POST http://localhost:8001/api/v1/jobs \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Teach chapter 4 in 20 minutes in simple Hindi",
    "materials": [{"bucket":"gurukulai","key":"uploads/users/1/file.pdf","filename":"chapter4.pdf"}],
    "options": {"level":"beginner","time_minutes":20,"language":"hinglish","style":"concept_first"}
  }'
```
