"""Shared fixtures for the API service test suite.

The service normally talks to Postgres through asyncpg. Tests must not need a
live database, so ``DATABASE_URL`` is pointed at a throwaway SQLite file
*before* ``app`` is imported. That way the module-level engine created in
``app.db.postgres`` is built with the aiosqlite driver instead of asyncpg.

Because the import order matters, the environment setup below has to run
before any ``app.*`` import. Keep it at the top of this file.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from contextlib import asynccontextmanager
from pathlib import Path

_DB_DIR = tempfile.mkdtemp(prefix="gurukul-api-tests-")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{Path(_DB_DIR, 'test.db').as_posix()}"
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-key")

import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.api.routes import auth as auth_routes  # noqa: E402
from app.db.postgres import Base, engine  # noqa: E402
from app.models import user as _user  # noqa: E402,F401  (registers the User table)

API_PREFIX = "/api"


@asynccontextmanager
async def _lifespan(app: FastAPI):
    """Create a clean schema for each test, then tear it down."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield
    finally:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)


def build_test_app() -> FastAPI:
    """A trimmed app exposing only the auth router.

    Building a small app (rather than importing ``app.main``) keeps tests free
    of MongoDB/S3/GraphQL startup work.
    """
    app = FastAPI(lifespan=_lifespan)
    app.include_router(auth_routes.router, prefix=API_PREFIX)
    return app


@pytest.fixture()
def client() -> Iterator[TestClient]:
    with TestClient(build_test_app()) as test_client:
        yield test_client


@pytest.fixture()
def registered_user() -> dict[str, str]:
    return {
        "email": "student@example.com",
        "password": "password123",
        "full_name": "Test Student",
    }


@pytest.fixture()
def auth_token(client: TestClient, registered_user: dict[str, str]) -> str:
    client.post(f"{API_PREFIX}/auth/register", json=registered_user)
    response = client.post(
        f"{API_PREFIX}/auth/login",
        data={"username": registered_user["email"], "password": registered_user["password"]},
    )
    return response.json()["access_token"]
