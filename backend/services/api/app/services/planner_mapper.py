from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

# Coarse progress for polling. The planner stage is authoritative; the gateway
# only translates it into a percentage the UI can render.
STAGE_PROGRESS: dict[str, int] = {
    "queued": 0,
    "queued_retry": 5,
    "starting": 5,
    "loading_materials": 12,
    "building_syllabus": 22,
    "generating_lesson": 45,
    "generating_images": 62,
    "generating_quizzes": 78,
    "done": 100,
    "failed": 0,
}


def parse_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _fallback_title(prompt: str) -> str:
    first_line = next((line.strip() for line in (prompt or "").splitlines() if line.strip()), "")
    return first_line[:80] or "Untitled study plan"


def progress_percent(status: str | None, stage: str | None) -> int:
    if status == "completed":
        return 100
    if status == "failed":
        return 0
    return STAGE_PROGRESS.get(stage or "", 0)


def job_options(options_json: dict[str, Any] | None) -> dict[str, Any]:
    options = options_json or {}
    return {
        "level": str(options.get("level") or "beginner"),
        "time_minutes": int(options.get("time_minutes") or 20),
        "language": str(options.get("language") or "english"),
        "style": str(options.get("style") or "concept_first"),
        "teacher": options.get("teacher"),
    }


def material_refs(materials_json: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    refs = []
    for material in materials_json or []:
        if not isinstance(material, dict):
            continue
        refs.append(
            {
                "id": material.get("id"),
                "key": material.get("key") or "",
                "filename": material.get("filename"),
                "content_type": material.get("content_type"),
                "size": material.get("size"),
            }
        )
    return refs


def summary_fields(job: dict[str, Any]) -> dict[str, Any]:
    """Build summary fields from either a planner list item or a full job."""
    result = job.get("result_json") or {}
    syllabus = result.get("syllabus") or {}
    lessons = result.get("lessons") or syllabus.get("lessons") or []

    quiz_set_count = 0
    for lesson in lessons:
        if not isinstance(lesson, dict):
            continue
        quiz_sets = lesson.get("quiz_sets")
        if isinstance(quiz_sets, list):
            quiz_set_count += len(quiz_sets)
        else:
            quiz_set_count += int(lesson.get("quiz_set_count") or 0)

    status = str(job.get("status") or "queued")
    stage = str(job.get("stage") or "queued")
    prompt = str(job.get("prompt") or "")

    return {
        "id": str(job.get("id") or job.get("job_id") or ""),
        "status": status,
        "stage": stage,
        "stage_detail": job.get("stage_detail"),
        "progress_percent": int(job.get("progress_percent") or progress_percent(status, stage)),
        "title": str(job.get("title") or syllabus.get("title") or _fallback_title(prompt)),
        "prompt": prompt,
        "lesson_count": int(job.get("lesson_count") or len(lessons)),
        "quiz_set_count": int(job.get("quiz_set_count") or quiz_set_count),
        "options": job_options(job.get("options_json")),
        "materials": material_refs(job.get("materials_json")),
        "error": job.get("error"),
        "created_at": parse_datetime(job.get("created_at")),
        "started_at": parse_datetime(job.get("started_at")),
        "finished_at": parse_datetime(job.get("finished_at")),
        "updated_at": parse_datetime(job.get("updated_at")),
    }


def lesson_quiz_sets(lesson: dict[str, Any]) -> list[dict[str, Any]]:
    sets = lesson.get("quiz_sets") or []
    sanitized: list[dict[str, Any]] = []
    for quiz_set in sets:
        if not isinstance(quiz_set, dict):
            continue
        raw_questions = quiz_set.get("questions") or []
        questions = []
        for question in raw_questions:
            if not isinstance(question, dict):
                continue
            questions.append(
                {
                    "id": str(question.get("id") or ""),
                    "question": str(question.get("question") or ""),
                    "options": [str(option) for option in (question.get("options") or [])],
                }
            )
        sanitized.append(
            {
                "set_number": int(quiz_set.get("set_number") or len(sanitized) + 1),
                "question_count": int(quiz_set.get("question_count") or len(questions)),
                "questions": questions,
            }
        )
    return sanitized


def lesson_fields(lesson: dict[str, Any]) -> dict[str, Any]:
    return {
        "order": int(lesson.get("order") or 0),
        "title": str(lesson.get("title") or "Lesson"),
        "summary": str(lesson.get("summary") or ""),
        "objectives": [str(objective) for objective in (lesson.get("objectives") or [])],
        "duration_minutes": int(lesson.get("duration_minutes") or 10),
        "markdown": str(lesson.get("markdown") or ""),
        "quiz_sets": lesson_quiz_sets(lesson),
    }


def syllabus_fields(job: dict[str, Any]) -> dict[str, Any]:
    result = job.get("result_json") or {}
    syllabus = result.get("syllabus") or {}
    return {
        "title": str(syllabus.get("title") or _fallback_title(str(job.get("prompt") or ""))),
        "overview": str(syllabus.get("overview") or ""),
        "total_minutes": int(syllabus.get("total_minutes") or 0),
    }


def result_lessons(job: dict[str, Any]) -> list[dict[str, Any]]:
    result = job.get("result_json") or {}
    syllabus = result.get("syllabus") or {}
    return result.get("lessons") or syllabus.get("lessons") or []
