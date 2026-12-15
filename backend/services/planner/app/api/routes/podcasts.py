from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.config import get_settings
from app.db import get_db
from app.models import LessonPodcast, PlannerJob
from app.schemas import PodcastStatusResponse
from app.services.podcast import estimate_remaining_seconds

router = APIRouter(prefix="/jobs", tags=["podcasts"])


def _serialize(row: LessonPodcast) -> PodcastStatusResponse:
    return PodcastStatusResponse(
        job_id=row.job_id,
        lesson_order=row.lesson_order,
        status=row.status,
        stage=row.stage,
        stage_detail=row.stage_detail,
        script=row.script_json,
        audio_key=row.audio_key,
        mime_type=row.mime_type,
        duration_seconds=row.duration_seconds,
        eta_seconds=estimate_remaining_seconds(
            status=row.status, stage=row.stage, updated_at=row.updated_at
        ),
        voice_a=row.voice_a,
        voice_b=row.voice_b,
        error=row.error,
        created_at=row.created_at,
        updated_at=row.updated_at,
        finished_at=row.finished_at,
    )


def _load_owned_job_or_404(job: PlannerJob | None, current_user: AuthenticatedUser) -> PlannerJob:
    if job is None or job.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.get("/{job_id}/lessons/{lesson_order}/podcast", response_model=PodcastStatusResponse)
async def get_podcast(
    job_id: UUID,
    lesson_order: int,
    db: AsyncSession = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> PodcastStatusResponse:
    job = await db.get(PlannerJob, job_id)
    _load_owned_job_or_404(job, current_user)

    stmt = select(LessonPodcast).where(
        LessonPodcast.job_id == job_id, LessonPodcast.lesson_order == lesson_order
    )
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        return PodcastStatusResponse(
            job_id=job_id,
            lesson_order=lesson_order,
            status="not_requested",
            stage="not_requested",
        )
    return _serialize(row)


@router.get("/{job_id}/podcasts", response_model=list[PodcastStatusResponse])
async def list_podcasts(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[PodcastStatusResponse]:
    job = await db.get(PlannerJob, job_id)
    _load_owned_job_or_404(job, current_user)

    stmt = select(LessonPodcast).where(LessonPodcast.job_id == job_id)
    rows = (await db.execute(stmt)).scalars().all()
    return [_serialize(row) for row in rows]


@router.post("/{job_id}/lessons/{lesson_order}/podcast", response_model=PodcastStatusResponse)
async def request_podcast(
    job_id: UUID,
    lesson_order: int,
    db: AsyncSession = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> PodcastStatusResponse:
    settings = get_settings()
    if not settings.podcast_enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Podcast generation is disabled on this deployment",
        )

    job = await db.get(PlannerJob, job_id)
    _load_owned_job_or_404(job, current_user)
    if job.status != "completed" or not job.result_json:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This study plan is still being generated. Try again once it completes.",
        )

    stmt = select(LessonPodcast).where(
        LessonPodcast.job_id == job_id, LessonPodcast.lesson_order == lesson_order
    )
    row = (await db.execute(stmt)).scalar_one_or_none()

    if row is None:
        row = LessonPodcast(
            job_id=job_id,
            lesson_order=lesson_order,
            user_id=current_user.id,
            status="queued",
            stage="queued",
            max_attempts=2,
        )
        db.add(row)
        try:
            await db.commit()
            await db.refresh(row)
            return _serialize(row)
        except IntegrityError:
            # lost a create race; fall through to re-read below
            await db.rollback()

    # Existing row: re-request if finished/failed; leave in-flight rows untouched.
    await db.refresh(row)
    if row.status in {"queued", "processing"}:
        return _serialize(row)

    row.status = "queued"
    row.stage = "queued"
    row.stage_detail = None
    row.error = None
    row.attempts = 0
    row.finished_at = None
    await db.commit()
    await db.refresh(row)
    return _serialize(row)
