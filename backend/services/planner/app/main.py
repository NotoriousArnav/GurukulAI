import asyncio
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.auth import get_current_user

from app.api.routes import doubts, health, jobs, podcasts
from app.core.config import get_settings
from app.db import Base, engine
from app.worker import worker_loop

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    stop_event = asyncio.Event()
    task = asyncio.create_task(worker_loop(stop_event))
    app.state.worker_stop_event = stop_event
    app.state.worker_task = task
    yield

    stop_event.set()
    try:
        await task
    except Exception:
        pass
    await engine.dispose()


app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Planner endpoints require a valid bearer token verified via the main API GraphQL service.
auth_deps = [Depends(get_current_user)]
app.include_router(health.router, prefix=settings.api_prefix)  # unauthenticated for probes
app.include_router(jobs.router, prefix=settings.api_prefix, dependencies=auth_deps)
app.include_router(doubts.router, prefix=settings.api_prefix, dependencies=auth_deps)
app.include_router(podcasts.router, prefix=settings.api_prefix, dependencies=auth_deps)


@app.get("/")
async def root() -> dict:
    return {"service": settings.app_name, "health": f"{settings.api_prefix}/health"}
