from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthenticatedUser, get_current_user
from app.db import get_db
from app.models import PlannerJob
from app.schemas import DoubtAskRequest, DoubtAnswerResponse
from app.services.tutor import get_tutor_service

router = APIRouter(prefix="/jobs", tags=["doubts"])


def _find_lesson(job: PlannerJob, lesson_order: int) -> dict:
    result = job.result_json or {}
    syllabus = result.get("syllabus") or {}
    lessons = result.get("lessons") or syllabus.get("lessons") or []
    for lesson in lessons:
        if int(lesson.get("order") or 0) == lesson_order:
            return lesson
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Lesson {lesson_order} was not found in this study plan",
    )


def _teacher_name(job: PlannerJob) -> str:
    options = job.options_json or {}
    teacher = str(options.get("teacher") or "").strip()
    return teacher or "Prof. Aarav"


@router.post("/{job_id}/lessons/{lesson_order}/doubts/ask", response_model=DoubtAnswerResponse)
async def ask_doubt(
    job_id: UUID,
    lesson_order: int,
    payload: DoubtAskRequest,
    db: AsyncSession = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> DoubtAnswerResponse:
    job = await db.get(PlannerJob, job_id)
    if job is None or job.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if job.status != "completed" or not job.result_json:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This study plan is still being generated. Try again once it completes.",
        )

    lesson = _find_lesson(job, lesson_order)
    teacher = _teacher_name(job)

    tutor = get_tutor_service()
    history = [turn.model_dump() for turn in payload.history]
    try:
        answer = await tutor.ask(
            lesson=lesson,
            question=payload.question,
            teacher_name=teacher,
            history=history,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return DoubtAnswerResponse(question=payload.question, answer=answer, teacher=teacher)
