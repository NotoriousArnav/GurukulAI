# GurukulAI API Service (GraphQL)

This service is the **core backend gateway** for GurukulAI. It owns:

- **Auth** (JWT, user accounts in Postgres)
- **Postgres** access (core relational data)
- **MongoDB** access (document/flexible data)
- **S3/RustFS** access (file/object storage)

Other backend services should call this service via **GraphQL** for DB/S3 operations instead of connecting to storage directly.

## Endpoints

- `POST /api/graphql` - GraphQL endpoint (main interface for other services)
- `GET /api/graphql` - GraphQL IDE (GraphiQL) in dev
- `GET /api/health` - health/status
- REST auth endpoints also exist (`/api/auth/*`) for convenience/debugging

## GraphQL (starter)

### Auth
- `mutation register(email, password, fullName)`
- `mutation login(email, password)`
- `query me` (Bearer token)

### S3 (RustFS)
- `mutation createPresignedUpload(filename, contentType, folder)` -> returns `uploadUrl` + `key`
- `mutation confirmS3Upload(key)` -> verifies object exists and returns metadata
- `query s3ObjectUrl(key)` -> presigned download URL

### MongoDB
- `mutation mongoInsertOne(collection, dataJson)` -> inserts a JSON object
- `query mongoDocument(collection, id)` -> fetches a document by ObjectId

> This is a boilerplate schema. As the platform grows, add typed domain mutations/queries (plans, lessons, uploads metadata, jobs) instead of generic passthroughs.

## Run (uv)

```bash
# From the repo root
cp .env.example .env   # once; fill in your API keys
./start.sh             # starts api + planner + frontend together

# Or run this service alone:
set -a; source .env; set +a            # from the repo root
cd backend/services/api && uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Tests

```bash
uv sync --group dev
uv run pytest
```

The suite does not need Postgres, MongoDB or RustFS: `tests/conftest.py` points
the database at a throwaway SQLite file, so tests run anywhere (including CI).

## Auth header for GraphQL

```http
Authorization: Bearer <access_token>
```
