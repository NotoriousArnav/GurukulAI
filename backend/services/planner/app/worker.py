import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from app.core.config import get_settings
from app.db import AsyncSessionLocal
from app.models import LessonPodcast, PlannerJob
from app.services.podcast import generate_podcast
from app.services.processor import process_job

logger = logging.getLogger(__name__)


async def _claim_next_job() -> PlannerJob | None:
    async with AsyncSessionLocal() as session:
        async with session.begin():
            stmt = (
                select(PlannerJob)
                .where(PlannerJob.status == "queued")
                .order_by(PlannerJob.created_at.asc())
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            result = await session.execute(stmt)
            job = result.scalar_one_or_none()
            if job is None:
                return None
            job.status = "processing"
            job.stage = "starting"
            job.stage_detail = "Preparing the planner worker"
            job.started_at = datetime.now(timezone.utc)
            job.attempts += 1
            job.error = None
            # return detached data by refreshing before session closes
            await session.flush()
            job_id = job.id
        # load fresh instance
    async with AsyncSessionLocal() as session:
        return await session.get(PlannerJob, job_id)


async def _mark_job(
    job_id,
    *,
    status: str,
    stage: str,
    stage_detail: str | None = None,
    result: dict | None = None,
    error: str | None = None,
):
    async with AsyncSessionLocal() as session:
        async with session.begin():
            job = await session.get(PlannerJob, job_id)
            if not job:
                return
            job.status = status
            job.stage = stage
            job.stage_detail = stage_detail
            if result is not None:
                job.result_json = result
            job.error = error
            if status in {"completed", "failed"}:
                job.finished_at = datetime.now(timezone.utc)


async def _run_one(job: PlannerJob) -> None:
    settings = get_settings()

    async def progress(stage: str, detail: str = ""):
        logger.info("Planner job %s stage=%s %s", job.id, stage, detail)
        await _mark_job(
            job.id,
            status="processing",
            stage=stage,
            stage_detail=detail or None,
        )

    try:
        await progress("loading_materials", "Loading uploaded study materials")
        result = await process_job(job, progress_cb=progress)
        await _mark_job(
            job.id,
            status="completed",
            stage="done",
            stage_detail="Your study plan is ready",
            result=result,
        )
        logger.info("Planner job %s completed", job.id)
    except Exception as exc:
        logger.exception("Planner job %s failed: %s", job.id, exc)
        # retry by requeueing if attempts remain
        async with AsyncSessionLocal() as session:
            async with session.begin():
                fresh = await session.get(PlannerJob, job.id)
                if not fresh:
                    return
                fresh.error = str(exc)
                fresh.finished_at = datetime.now(timezone.utc)
                if fresh.attempts < max(fresh.max_attempts, settings.worker_max_attempts):
                    fresh.status = "queued"
                    fresh.stage = "queued_retry"
                    fresh.stage_detail = f"Retrying after error: {str(exc)[:180]}"
                    fresh.finished_at = None
                else:
                    fresh.status = "failed"
                    fresh.stage = "failed"
                    fresh.stage_detail = str(exc)[:500]


async def _claim_next_podcast() -> LessonPodcast | None:
    async with AsyncSessionLocal() as session:
        async with session.begin():
            stmt = (
                select(LessonPodcast)
                .where(LessonPodcast.status == "queued")
                .order_by(LessonPodcast.created_at.asc())
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            result = await session.execute(stmt)
            row = result.scalar_one_or_none()
            if row is None:
                return None
            row.status = "processing"
            row.stage = "starting"
            row.stage_detail = "Preparing the podcast worker"
            row.attempts += 1
            row.error = None
            await session.flush()
            row_id = row.id
    async with AsyncSessionLocal() as session:
        return await session.get(LessonPodcast, row_id)


async def _mark_podcast(
    row_id,
    *,
    status: str,
    stage: str,
    stage_detail: str | None = None,
    script: list | None = None,
    audio_bucket: str | None = None,
    audio_key: str | None = None,
    mime_type: str | None = None,
    duration_seconds: int | None = None,
    voice_a: str | None = None,
    voice_b: str | None = None,
    error: str | None = None,
):
    async with AsyncSessionLocal() as session:
        async with session.begin():
            row = await session.get(LessonPodcast, row_id)
            if not row:
                return
            row.status = status
            row.stage = stage
            row.stage_detail = stage_detail
            if script is not None:
                row.script_json = script
            if audio_bucket is not None:
                row.audio_bucket = audio_bucket
            if audio_key is not None:
                row.audio_key = audio_key
            if mime_type is not None:
                row.mime_type = mime_type
            if duration_seconds is not None:
                row.duration_seconds = duration_seconds
            if voice_a is not None:
                row.voice_a = voice_a
            if voice_b is not None:
                row.voice_b = voice_b
            row.error = error
            if status in {"completed", "failed"}:
                row.finished_at = datetime.now(timezone.utc)


async def _run_podcast(row: LessonPodcast) -> None:
    row_id = row.id

    async def progress(stage: str, detail: str = ""):
        logger.info("Podcast %s/%s stage=%s %s", row.job_id, row.lesson_order, stage, detail)
        await _mark_podcast(
            row_id,
            status="processing",
            stage=stage,
            stage_detail=detail or None,
        )

    try:
        outcome: dict[str, Any] = await generate_podcast(
            str(row.job_id), int(row.lesson_order), progress_cb=progress
        )
        await _mark_podcast(
            row_id,
            status="completed",
            stage="done",
            stage_detail="Your podcast is ready",
            script=outcome.get("script"),
            audio_bucket=outcome.get("audio_bucket"),
            audio_key=outcome.get("audio_key"),
            mime_type=outcome.get("mime_type"),
            duration_seconds=outcome.get("duration_seconds"),
            voice_a=outcome.get("voice_a"),
            voice_b=outcome.get("voice_b"),
        )
        logger.info("Podcast %s/%s completed", row.job_id, row.lesson_order)
    except Exception as exc:
        logger.exception("Podcast %s/%s failed: %s", row.job_id, row.lesson_order, exc)
        settings = get_settings()
        async with AsyncSessionLocal() as session:
            async with session.begin():
                fresh = await session.get(LessonPodcast, row_id)
                if not fresh:
                    return
                fresh.error = str(exc)
                fresh.finished_at = datetime.now(timezone.utc)
                if fresh.attempts < max(fresh.max_attempts, settings.worker_max_attempts):
                    fresh.status = "queued"
                    fresh.stage = "queued_retry"
                    fresh.stage_detail = f"Retrying after error: {str(exc)[:180]}"
                    fresh.finished_at = None
                else:
                    fresh.status = "failed"
                    fresh.stage = "failed"
                    fresh.stage_detail = str(exc)[:500]


async def worker_loop(stop_event: asyncio.Event) -> None:
    settings = get_settings()
    poll = max(0.2, float(settings.worker_poll_interval_seconds))
    logger.info("Planner worker started (poll=%ss)", poll)
    while not stop_event.is_set():
        job = await _claim_next_job()
        if job is None:
            podcast = await _claim_next_podcast()
            if podcast is None:
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=poll)
                except asyncio.TimeoutError:
                    pass
                continue
            await _run_podcast(podcast)
            continue
        await _run_one(job)
    logger.info("Planner worker stopped")
