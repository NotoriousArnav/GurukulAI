import re
from dataclasses import field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

import strawberry
from sqlalchemy import select
from strawberry.types import Info

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    get_password_hash,
    verify_password,
)
from app.db.mongo import get_mongo_db
from app.db.s3 import ensure_bucket_exists, get_s3_client
from app.models.user import User
from app.schemas.user import UserRead
from app.services import attempts, doubts, materials, planner_client, progress
from app.services.dashboard import dashboard_summary as build_dashboard_summary
from app.services.planner_mapper import (
    job_options,
    lesson_fields,
    material_refs,
    result_lessons,
    summary_fields,
    syllabus_fields,
)


def _db(info: Info):
    return info.context["db"]


def _settings(info: Info):
    return info.context["settings"]


def _authorization(info: Info) -> str:
    request = info.context["request"]
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise Exception("Not authenticated")
    return auth


async def _current_user(info: Info) -> User:
    request = info.context["request"]
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise Exception("Not authenticated")
    token = auth.split(" ", 1)[1].strip()
    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except Exception as exc:
        raise Exception("Invalid or expired token") from exc

    result = await _db(info).execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise Exception("User not found or inactive")
    return user


@strawberry.enum
class JobStatus(Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@strawberry.enum
class LessonStatus(Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


def _job_status(value: str) -> JobStatus:
    try:
        return JobStatus(value)
    except ValueError:
        return JobStatus.QUEUED


def _lesson_status(value: str) -> LessonStatus:
    try:
        return LessonStatus(value)
    except ValueError:
        return LessonStatus.NOT_STARTED


@strawberry.type
class UserType:
    id: int
    email: str
    full_name: Optional[str]
    is_active: bool
    is_superuser: bool
    created_at: datetime
    updated_at: datetime


@strawberry.type
class AuthPayload:
    access_token: str
    token_type: str
    user: UserType


@strawberry.type
class PresignedUpload:
    bucket: str
    key: str
    upload_url: str
    expires_in: int
    content_type: str


@strawberry.type
class S3Object:
    bucket: str
    key: str
    url: Optional[str] = None
    content_type: Optional[str] = None
    size: Optional[int] = None


@strawberry.type
class MongoInsertResult:
    collection: str
    inserted_id: str


@strawberry.type
class MongoDocument:
    collection: str
    id: str
    data_json: str


@strawberry.type
class PlanOptionsType:
    level: str
    time_minutes: int
    language: str
    style: str
    teacher: Optional[str] = None


@strawberry.input
class PlanOptionsInput:
    level: str = "beginner"
    time_minutes: int = 20
    language: str = "english"
    style: str = "concept_first"
    teacher: Optional[str] = None


@strawberry.type
class MaterialRef:
    key: str
    id: Optional[str] = None
    filename: Optional[str] = None
    content_type: Optional[str] = None
    size: Optional[int] = None


@strawberry.type
class StudyMaterial:
    id: str
    key: str
    filename: str
    status: str
    chapters: list[str]
    created_at: datetime
    content_type: Optional[str] = None
    size: Optional[int] = None


@strawberry.type
class PlannerJobSummary:
    id: str
    status: JobStatus
    stage: str
    title: str
    prompt: str
    lesson_count: int
    quiz_set_count: int
    options: PlanOptionsType
    materials: list[MaterialRef]
    created_at: datetime
    progress_percent: int = 0
    stage_detail: Optional[str] = None
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@strawberry.type
class QuizQuestion:
    id: str
    question: str
    options: list[str]


@strawberry.type
class QuizSet:
    set_number: int
    question_count: int
    questions: list[QuizQuestion]


@strawberry.type
class LessonProgress:
    job_id: str
    lesson_order: int
    status: LessonStatus
    time_spent_seconds: int
    position_seconds: int
    updated_at: datetime


@strawberry.type
class PodcastTurn:
    speaker: str
    text: str


PODCAST_AUDIO_URL_TTL = 6 * 3600


@strawberry.type
class LessonPodcast:
    job_id: str
    lesson_order: int
    status: str
    stage: str
    stage_detail: Optional[str] = None
    audio_url: Optional[str] = None
    mime_type: Optional[str] = None
    duration_seconds: Optional[int] = None
    eta_seconds: Optional[int] = None
    transcript: list[PodcastTurn] = field(default_factory=list)
    error: Optional[str] = None
    updated_at: Optional[datetime] = None


@strawberry.type
class Lesson:
    order: int
    title: str
    summary: str
    objectives: list[str]
    duration_minutes: int
    markdown: str
    quiz_sets: list[QuizSet]
    progress: Optional[LessonProgress] = None
    best_score: Optional[int] = None
    podcast: Optional[LessonPodcast] = None


@strawberry.type
class PlannerJobDetail:
    job: PlannerJobSummary
    syllabus_title: str
    syllabus_overview: str
    total_minutes: int
    lessons: list[Lesson]


@strawberry.type
class QuizQuestionResult:
    question_id: str
    selected_index: int
    correct_index: int
    is_correct: bool
    explanation: str


@strawberry.type
class QuizAttempt:
    id: str
    job_id: str
    lesson_order: int
    set_number: int
    score: int
    total: int
    results: list[QuizQuestionResult]
    created_at: datetime


@strawberry.type
class DoubtMessage:
    id: str
    job_id: str
    lesson_order: int
    role: str
    content: str
    created_at: datetime


@strawberry.type
class DoubtExchange:
    question: DoubtMessage
    answer: DoubtMessage


@strawberry.type
class LearningStats:
    lessons_completed: int
    quizzes_taken: int
    average_score: int
    minutes_learned: int
    streak_days: int


@strawberry.type
class DashboardSummary:
    recent_jobs: list[PlannerJobSummary]
    stats: LearningStats
    active_job: Optional[PlannerJobSummary] = None
    continue_learning: Optional[LessonProgress] = None


def _to_user_type(user: User) -> UserType:
    data = UserRead.model_validate(user)
    return UserType(**data.model_dump())


def _plan_options(data: dict) -> PlanOptionsType:
    return PlanOptionsType(
        level=str(data.get("level") or "beginner"),
        time_minutes=int(data.get("time_minutes") or 20),
        language=str(data.get("language") or "english"),
        style=str(data.get("style") or "concept_first"),
        teacher=data.get("teacher"),
    )


def _job_summary_type(data: dict) -> PlannerJobSummary:
    return PlannerJobSummary(
        id=str(data.get("id") or ""),
        status=_job_status(str(data.get("status") or "queued")),
        stage=str(data.get("stage") or "queued"),
        stage_detail=data.get("stage_detail"),
        progress_percent=int(data.get("progress_percent") or 0),
        title=str(data.get("title") or "Untitled study plan"),
        prompt=str(data.get("prompt") or ""),
        lesson_count=int(data.get("lesson_count") or 0),
        quiz_set_count=int(data.get("quiz_set_count") or 0),
        options=_plan_options(data.get("options") or {}),
        materials=[MaterialRef(**ref) for ref in material_refs(data.get("materials"))],
        error=data.get("error"),
        created_at=data.get("created_at") or datetime.now(timezone.utc),
        started_at=data.get("started_at"),
        finished_at=data.get("finished_at"),
        updated_at=data.get("updated_at"),
    )


def _progress_type(data: dict) -> LessonProgress:
    return LessonProgress(
        job_id=str(data.get("job_id") or ""),
        lesson_order=int(data.get("lesson_order") or 0),
        status=_lesson_status(str(data.get("status") or "not_started")),
        time_spent_seconds=int(data.get("time_spent_seconds") or 0),
        position_seconds=int(data.get("position_seconds") or 0),
        updated_at=data.get("updated_at") or datetime.now(timezone.utc),
    )


_IMAGE_KEY_RE = re.compile(r'!\[([^\]]*)\]\(\s*imagekey:([A-Za-z0-9_-]+)\s*((?:"[^"]*")?)\s*\)')
LESSON_IMAGE_URL_TTL = 6 * 3600


def _with_image_urls(markdown: str, images: list[dict]) -> str:
    """Swap stable `imagekey:` refs for freshly signed object URLs.

    Presigning happens on every read, so lessons never serve an expired link
    even when a study plan was generated days ago.
    """
    if not markdown or "imagekey:" not in markdown:
        return markdown
    assets = {str(image.get("id")): image for image in images or [] if isinstance(image, dict)}
    if not assets:
        return markdown

    bucket = ensure_bucket_exists()
    client = get_s3_client()
    signed: dict[str, str] = {}

    def replace(match: re.Match[str]) -> str:
        asset = assets.get(match.group(2))
        key = asset.get("key") if asset else None
        if not key:
            return ""
        if key not in signed:
            signed[key] = client.generate_presigned_url(
                "get_object",
                Params={"Bucket": bucket, "Key": key},
                ExpiresIn=LESSON_IMAGE_URL_TTL,
            )
        title = f" {match.group(3).strip()}" if match.group(3).strip() else ""
        return f"![{match.group(1)}]({signed[key]}{title})"

    return _IMAGE_KEY_RE.sub(replace, markdown)


def _lesson_type(
    lesson: dict,
    *,
    progress_map: dict[int, dict],
    best_scores: dict[int, int],
    podcast: Optional[LessonPodcast] = None,
) -> Lesson:
    fields = lesson_fields(lesson)
    order = int(fields.get("order") or 0)
    quiz_sets = [
        QuizSet(
            set_number=int(quiz_set.get("set_number") or 0),
            question_count=int(quiz_set.get("question_count") or 0),
            questions=[
                QuizQuestion(
                    id=str(question.get("id") or ""),
                    question=str(question.get("question") or ""),
                    options=[str(option) for option in (question.get("options") or [])],
                )
                for question in (quiz_set.get("questions") or [])
            ],
        )
        for quiz_set in (fields.get("quiz_sets") or [])
    ]

    progress_data = progress_map.get(order)
    return Lesson(
        order=order,
        title=str(fields.get("title") or "Lesson"),
        summary=str(fields.get("summary") or ""),
        objectives=[str(objective) for objective in (fields.get("objectives") or [])],
        duration_minutes=int(fields.get("duration_minutes") or 10),
        markdown=_with_image_urls(
            str(fields.get("markdown") or ""),
            lesson.get("images") or [],
        ),
        quiz_sets=quiz_sets,
        progress=_progress_type(progress_data) if progress_data else None,
        best_score=best_scores.get(order),
        podcast=podcast,
    )


def _attempt_type(doc: dict) -> QuizAttempt:
    return QuizAttempt(
        id=str(doc.get("id") or ""),
        job_id=str(doc.get("job_id") or ""),
        lesson_order=int(doc.get("lesson_order") or 0),
        set_number=int(doc.get("set_number") or 0),
        score=int(doc.get("score") or 0),
        total=int(doc.get("total") or 0),
        results=[
            QuizQuestionResult(
                question_id=str(result.get("question_id") or ""),
                selected_index=int(result.get("selected_index") or 0),
                correct_index=int(result.get("correct_index") or 0),
                is_correct=bool(result.get("is_correct")),
                explanation=str(result.get("explanation") or ""),
            )
            for result in (doc.get("results") or [])
        ],
        created_at=doc.get("created_at") or datetime.now(timezone.utc),
    )


def _doubt_message_type(doc: dict) -> DoubtMessage:
    return DoubtMessage(
        id=str(doc.get("id") or ""),
        job_id=str(doc.get("job_id") or ""),
        lesson_order=int(doc.get("lesson_order") or 0),
        role=str(doc.get("role") or "user"),
        content=str(doc.get("content") or ""),
        created_at=doc.get("created_at") or datetime.now(timezone.utc),
    )


def _parse_iso_datetime(value: Any) -> Optional[datetime]:
    """Planner payloads carry datetimes as ISO strings over HTTP."""
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _podcast_type(row: dict) -> LessonPodcast:
    audio_url = None
    audio_key = str(row.get("audio_key") or "")
    if audio_key:
        bucket = ensure_bucket_exists()
        client = get_s3_client()
        audio_url = client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": audio_key},
            ExpiresIn=PODCAST_AUDIO_URL_TTL,
        )
    transcript = [
        PodcastTurn(
            speaker=str(turn.get("speaker") or "Host"),
            text=str(turn.get("text") or ""),
        )
        for turn in (row.get("script") or [])
        if isinstance(turn, dict)
    ]
    return LessonPodcast(
        job_id=str(row.get("job_id") or ""),
        lesson_order=int(row.get("lesson_order") or 0),
        # Planner statuses are lowercase; GraphQL JobStatus enums expose UPPERCASE names,
        # so normalize here to keep the API surface consistent.
        status=str(row.get("status") or "not_requested").upper(),
        stage=str(row.get("stage") or "not_requested"),
        stage_detail=row.get("stage_detail"),
        audio_url=audio_url,
        mime_type=row.get("mime_type"),
        duration_seconds=row.get("duration_seconds"),
        eta_seconds=row.get("eta_seconds"),
        transcript=transcript,
        error=row.get("error"),
        updated_at=_parse_iso_datetime(row.get("updated_at")),
    )


@strawberry.type
class Query:
    @strawberry.field
    def health(self) -> str:
        return "ok"

    @strawberry.field
    async def me(self, info: Info) -> UserType:
        user = await _current_user(info)
        return _to_user_type(user)

    @strawberry.field
    async def mongo_document(self, info: Info, collection: str, id: str) -> Optional[MongoDocument]:
        await _current_user(info)
        from bson import ObjectId
        from bson.errors import InvalidId

        try:
            oid = ObjectId(id)
        except (InvalidId, Exception):
            return None

        db = get_mongo_db()
        doc = await db[collection].find_one({"_id": oid})
        if not doc:
            return None
        doc_id = str(doc.pop("_id"))
        # store as JSON-ish string to keep schema simple in boilerplate
        import json

        def _default(v):
            if isinstance(v, datetime):
                return v.isoformat()
            return str(v)

        return MongoDocument(collection=collection, id=doc_id, data_json=json.dumps(doc, default=_default))

    @strawberry.field
    async def s3_object_url(self, info: Info, key: str, expires_in: int = 3600) -> str:
        await _current_user(info)
        bucket = ensure_bucket_exists()
        client = get_s3_client()
        return client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=expires_in,
        )

    @strawberry.field
    async def planner_jobs(
        self,
        info: Info,
        status: Optional[JobStatus] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[PlannerJobSummary]:
        await _current_user(info)
        jobs = await planner_client.list_jobs(
            _authorization(info),
            status=status.value if status else None,
            limit=max(1, min(limit, 100)),
            offset=max(0, offset),
        )
        return [_job_summary_type(summary_fields(job)) for job in jobs]

    @strawberry.field
    async def planner_job(self, info: Info, id: str) -> Optional[PlannerJobDetail]:
        user = await _current_user(info)
        job = await planner_client.get_job(_authorization(info), id)
        if job is None:
            return None

        progress_map = await progress.progress_for_job(user.id, id)
        best_scores = await attempts.best_scores(user.id, id)
        podcast_map = {
            int(row.get("lesson_order") or 0): _podcast_type(row)
            for row in await planner_client.list_podcasts(_authorization(info), id)
        }
        syllabus = syllabus_fields(job)
        lessons = [
            _lesson_type(
                lesson,
                progress_map=progress_map,
                best_scores=best_scores,
                podcast=podcast_map.get(int(lesson_fields(lesson).get("order") or 0)),
            )
            for lesson in result_lessons(job)
        ]

        return PlannerJobDetail(
            job=_job_summary_type(summary_fields(job)),
            syllabus_title=syllabus["title"],
            syllabus_overview=syllabus["overview"],
            total_minutes=syllabus["total_minutes"],
            lessons=lessons,
        )

    @strawberry.field
    async def study_materials(self, info: Info) -> list[StudyMaterial]:
        user = await _current_user(info)
        docs = await materials.list_materials(user.id)
        return [
            StudyMaterial(
                id=str(doc["id"]),
                key=str(doc["key"]),
                filename=str(doc["filename"]),
                content_type=doc.get("content_type"),
                size=doc.get("size"),
                status=str(doc["status"]),
                chapters=[str(chapter) for chapter in (doc.get("chapters") or [])],
                created_at=doc["created_at"],
            )
            for doc in docs
        ]

    @strawberry.field
    async def quiz_attempts(
        self,
        info: Info,
        job_id: Optional[str] = None,
        lesson_order: Optional[int] = None,
        limit: int = 20,
    ) -> list[QuizAttempt]:
        user = await _current_user(info)
        docs = await attempts.list_attempts(
            user.id,
            job_id=job_id,
            lesson_order=lesson_order,
            limit=max(1, min(limit, 100)),
        )
        return [_attempt_type(doc) for doc in docs]

    @strawberry.field
    async def doubt_messages(
        self,
        info: Info,
        job_id: str,
        lesson_order: int,
        limit: int = 60,
    ) -> list[DoubtMessage]:
        user = await _current_user(info)
        docs = await doubts.list_messages(
            user.id,
            job_id=job_id,
            lesson_order=lesson_order,
            limit=max(1, min(limit, 200)),
        )
        return [_doubt_message_type(doc) for doc in docs]

    @strawberry.field
    async def dashboard_summary(self, info: Info) -> DashboardSummary:
        user = await _current_user(info)
        data = await build_dashboard_summary(user.id, _authorization(info))
        continue_learning = data.get("continue_learning")
        active_job = data.get("active_job")
        stats = data.get("stats") or {}
        return DashboardSummary(
            active_job=_job_summary_type(active_job) if active_job else None,
            continue_learning=_progress_type(continue_learning) if continue_learning else None,
            recent_jobs=[_job_summary_type(job) for job in (data.get("recent_jobs") or [])],
            stats=LearningStats(
                lessons_completed=int(stats.get("lessons_completed") or 0),
                quizzes_taken=int(stats.get("quizzes_taken") or 0),
                average_score=int(stats.get("average_score") or 0),
                minutes_learned=int(stats.get("minutes_learned") or 0),
                streak_days=int(stats.get("streak_days") or 0),
            ),
        )


@strawberry.type
class Mutation:
    @strawberry.mutation
    async def register(
        self, info: Info, email: str, password: str, full_name: Optional[str] = None
    ) -> AuthPayload:
        db = _db(info)
        email_norm = email.lower().strip()
        existing = await db.execute(select(User).where(User.email == email_norm))
        if existing.scalar_one_or_none() is not None:
            raise Exception("Email already registered")
        user = User(email=email_norm, full_name=full_name, hashed_password=get_password_hash(password))
        db.add(user)
        await db.commit()
        await db.refresh(user)
        token = create_access_token(
            subject=user.id,
            email=user.email,
            full_name=user.full_name,
            is_superuser=user.is_superuser,
        )
        return AuthPayload(access_token=token, token_type="bearer", user=_to_user_type(user))

    @strawberry.mutation
    async def login(self, info: Info, email: str, password: str) -> AuthPayload:
        db = _db(info)
        result = await db.execute(select(User).where(User.email == email.lower().strip()))
        user = result.scalar_one_or_none()
        if user is None or not verify_password(password, user.hashed_password):
            raise Exception("Incorrect email or password")
        if not user.is_active:
            raise Exception("Inactive user")
        token = create_access_token(
            subject=user.id,
            email=user.email,
            full_name=user.full_name,
            is_superuser=user.is_superuser,
        )
        return AuthPayload(access_token=token, token_type="bearer", user=_to_user_type(user))

    @strawberry.mutation
    async def create_presigned_upload(
        self,
        info: Info,
        filename: str,
        content_type: str = "application/octet-stream",
        folder: str = "uploads",
        expires_in: int = 900,
    ) -> PresignedUpload:
        user = await _current_user(info)
        bucket = ensure_bucket_exists()
        safe_name = filename.replace("/", "_").replace("\\", "_")
        key = f"{folder.strip('/')}/users/{user.id}/{uuid4().hex}-{safe_name}"
        client = get_s3_client()
        url = client.generate_presigned_url(
            "put_object",
            Params={"Bucket": bucket, "Key": key, "ContentType": content_type},
            ExpiresIn=expires_in,
        )
        return PresignedUpload(
            bucket=bucket, key=key, upload_url=url, expires_in=expires_in, content_type=content_type
        )

    @strawberry.mutation
    async def confirm_s3_upload(
        self, info: Info, key: str
    ) -> S3Object:
        """Verify an uploaded object exists and return its metadata (used after presigned PUT)."""
        await _current_user(info)
        settings = _settings(info)
        bucket = ensure_bucket_exists()
        client = get_s3_client()
        try:
            head = client.head_object(Bucket=bucket, Key=key)
        except Exception as exc:
            raise Exception(f"Object not found: {key}") from exc
        return S3Object(
            bucket=bucket,
            key=key,
            url=f"{settings.s3_endpoint_url.rstrip('/')}/{bucket}/{key}",
            content_type=head.get("ContentType"),
            size=head.get("ContentLength"),
        )

    @strawberry.mutation
    async def mongo_insert_one(
        self, info: Info, collection: str, data_json: str
    ) -> MongoInsertResult:
        await _current_user(info)
        import json

        try:
            data = json.loads(data_json)
        except Exception as exc:
            raise Exception("data_json must be valid JSON") from exc
        if not isinstance(data, dict):
            raise Exception("data_json must encode a JSON object")

        data.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        db = get_mongo_db()
        res = await db[collection].insert_one(data)
        return MongoInsertResult(collection=collection, inserted_id=str(res.inserted_id))

    @strawberry.mutation
    async def register_study_material(self, info: Info, key: str) -> StudyMaterial:
        user = await _current_user(info)
        doc = await materials.register_material(user.id, key)
        return StudyMaterial(
            id=str(doc["id"]),
            key=str(doc["key"]),
            filename=str(doc["filename"]),
            content_type=doc.get("content_type"),
            size=doc.get("size"),
            status=str(doc["status"]),
            chapters=[str(chapter) for chapter in (doc.get("chapters") or [])],
            created_at=doc["created_at"],
        )

    @strawberry.mutation
    async def delete_study_material(self, info: Info, id: str) -> bool:
        user = await _current_user(info)
        return await materials.delete_material(user.id, id)

    @strawberry.mutation
    async def create_planner_job(
        self,
        info: Info,
        prompt: str,
        material_ids: list[str],
        options: Optional[PlanOptionsInput] = None,
    ) -> PlannerJobSummary:
        user = await _current_user(info)
        prompt = (prompt or "").strip()
        if not prompt:
            raise Exception("Prompt is required")

        selected = await materials.get_materials_by_ids(user.id, list(material_ids or []))
        settings = get_settings()
        material_payload = [
            {
                "id": material["id"],
                "bucket": settings.s3_bucket_name,
                "key": material["key"],
                "filename": material["filename"],
                "content_type": material.get("content_type"),
                "size": material.get("size"),
            }
            for material in selected
        ]

        options = options or PlanOptionsInput()
        payload = {
            "prompt": prompt,
            "materials": material_payload,
            "options": {
                "level": options.level,
                "time_minutes": options.time_minutes,
                "language": options.language,
                "style": options.style,
                "teacher": options.teacher,
            },
        }

        authorization = _authorization(info)
        created = await planner_client.create_job(authorization, payload)
        job_id = str(created.get("job_id") or "")
        if not job_id:
            raise Exception("Planner service did not return a job id")

        job = await planner_client.get_job(authorization, job_id)
        if job is None:
            raise Exception("Planner job was created but could not be read back")
        return _job_summary_type(summary_fields(job))

    @strawberry.mutation
    async def submit_quiz_attempt(
        self,
        info: Info,
        job_id: str,
        lesson_order: int,
        set_number: int,
        answers: list[int],
    ) -> QuizAttempt:
        user = await _current_user(info)
        job = await planner_client.get_job(_authorization(info), job_id)
        if job is None:
            raise Exception("Study plan not found")

        graded = attempts.grade(job, lesson_order, set_number, answers)
        doc = await attempts.submit_attempt(
            user.id,
            job_id=job_id,
            lesson_order=lesson_order,
            set_number=set_number,
            answers=answers,
            graded=graded,
        )
        return _attempt_type(doc)

    @strawberry.mutation
    async def ask_doubt(
        self,
        info: Info,
        job_id: str,
        lesson_order: int,
        question: str,
    ) -> DoubtExchange:
        user = await _current_user(info)
        question = (question or "").strip()[:1000]
        if not question:
            raise Exception("Question must not be empty")

        job = await planner_client.get_job(_authorization(info), job_id)
        if job is None:
            raise Exception("Study plan not found")

        recent = await doubts.list_messages(
            user.id,
            job_id=job_id,
            lesson_order=lesson_order,
            limit=12,
        )
        history = [
            {"role": str(doc.get("role") or "user"), "content": str(doc.get("content") or "")}
            for doc in recent[-6:]
        ]

        payload = await planner_client.ask_doubt(
            _authorization(info),
            job_id=job_id,
            lesson_order=lesson_order,
            question=question,
            history=history,
        )
        answer = str(payload.get("answer") or "").strip()
        if not answer:
            raise Exception("The tutor could not answer right now. Please try again.")

        question_doc, answer_doc = await doubts.append_pair(
            user.id,
            job_id=job_id,
            lesson_order=lesson_order,
            question=question,
            answer=answer,
        )
        return DoubtExchange(
            question=_doubt_message_type(question_doc),
            answer=_doubt_message_type(answer_doc),
        )

    @strawberry.mutation
    async def generate_lesson_podcast(
        self,
        info: Info,
        job_id: str,
        lesson_order: int,
    ) -> LessonPodcast:
        user = await _current_user(info)
        row = await planner_client.request_podcast(
            _authorization(info),
            job_id=job_id,
            lesson_order=lesson_order,
        )
        return _podcast_type(row)

    @strawberry.mutation
    async def update_lesson_progress(
        self,
        info: Info,
        job_id: str,
        lesson_order: int,
        status: LessonStatus,
        time_spent_seconds: int = 0,
        position_seconds: int = 0,
    ) -> LessonProgress:
        user = await _current_user(info)
        doc = await progress.update_progress(
            user.id,
            job_id=job_id,
            lesson_order=lesson_order,
            status=status.value,
            time_spent_seconds=time_spent_seconds,
            position_seconds=position_seconds,
        )
        return _progress_type(doc)


schema = strawberry.Schema(query=Query, mutation=Mutation)
