from datetime import datetime
from typing import Any, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class StudyMaterial(BaseModel):
    bucket: Optional[str] = None
    key: str
    filename: Optional[str] = None
    content_type: Optional[str] = None
    size: Optional[int] = None


class PlanOptions(BaseModel):
    level: Literal["beginner", "intermediate", "advanced"] = "beginner"
    time_minutes: int = Field(default=20, ge=5, le=300)
    language: str = "english"
    style: str = "concept_first"
    teacher: Optional[str] = None


class CreatePlanJobRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=5000)
    materials: list[StudyMaterial] = Field(default_factory=list)
    options: PlanOptions = Field(default_factory=PlanOptions)


class PlanJobSummary(BaseModel):
    id: UUID
    user_id: int
    status: str
    stage: str
    stage_detail: str | None = None
    title: str
    prompt: str
    materials_json: list[dict[str, Any]]
    options_json: dict[str, Any]
    lesson_count: int = 0
    quiz_set_count: int = 0
    error: str | None = None
    attempts: int
    max_attempts: int
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    updated_at: datetime


class PlanJobRead(BaseModel):
    id: UUID
    user_id: int
    status: str
    stage: str
    stage_detail: str | None = None
    prompt: str
    materials_json: list[dict[str, Any]]
    options_json: dict[str, Any]
    result_json: dict[str, Any] | None = None
    error: str | None = None
    attempts: int
    max_attempts: int
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    updated_at: datetime

    class Config:
        from_attributes = True


class JobAcceptedResponse(BaseModel):
    job_id: UUID
    status: str


class DoubtHistoryTurn(BaseModel):
    role: Literal["user", "assistant"] = "user"
    content: str = Field(min_length=1, max_length=4000)


class DoubtAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[DoubtHistoryTurn] = Field(default_factory=list)


class DoubtAnswerResponse(BaseModel):
    question: str
    answer: str
    teacher: str


class PodcastStatusResponse(BaseModel):
    job_id: UUID
    lesson_order: int
    status: str
    stage: str
    stage_detail: str | None = None
    script: list[dict[str, Any]] | None = None
    audio_key: str | None = None
    mime_type: str | None = None
    duration_seconds: int | None = None
    eta_seconds: int | None = None
    voice_a: str | None = None
    voice_b: str | None = None
    error: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    finished_at: datetime | None = None
