from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.s3 import download_bytes, upload_bytes
from app.services.extract import extract_material
from app.services.images import source_lesson_images

logger = logging.getLogger(__name__)


# ---------- structured outputs ----------

class SyllabusLesson(BaseModel):
    order: int
    title: str
    summary: str
    objectives: list[str] = Field(default_factory=list)
    duration_minutes: int = 10


class Syllabus(BaseModel):
    title: str
    overview: str
    total_minutes: int
    lessons: list[SyllabusLesson]


class QuizQuestion(BaseModel):
    id: str
    type: str = "mcq"
    question: str
    options: list[str]
    answer_index: int
    explanation: str = ""


class QuizSet(BaseModel):
    set_number: int
    questions: list[QuizQuestion]


class LessonQuizzes(BaseModel):
    lesson_order: int
    lesson_title: str
    quiz_sets: list[QuizSet] = Field(default_factory=list)


def _get_llm():
    """Pick LLM based on env. Falls back to None (mock mode) if no key/config."""
    settings = get_settings()
    provider = (getattr(settings, "llm_provider", None) or "mock").lower()
    model = getattr(settings, "llm_model", None)
    max_tokens = min(int(getattr(settings, "llm_max_tokens", 8000) or 8000), 8000)
    temperature = float(getattr(settings, "llm_temperature", 0.4))

    try:
        if provider == "google":
            from langchain_google_genai import ChatGoogleGenerativeAI
            api_key = getattr(settings, "google_api_key", None) or getattr(settings, "llm_api_key", None)
            kwargs: dict[str, Any] = {"model": model or "gemini-2.0-flash", "temperature": temperature, "max_output_tokens": max_tokens}
            if api_key:
                kwargs["google_api_key"] = api_key
            return ChatGoogleGenerativeAI(**kwargs)
        if provider in ("openai", "sarvam", "openai-compatible", "groq"):
            from langchain_openai import ChatOpenAI
            kwargs: dict[str, Any] = {"model": model or "gpt-4o-mini", "temperature": temperature, "max_tokens": max_tokens}
            base_url = getattr(settings, "llm_base_url", None)
            api_key = getattr(settings, "llm_api_key", None) or getattr(settings, "groq_api_key", None)
            if base_url:
                kwargs["base_url"] = base_url
            if api_key:
                kwargs["api_key"] = api_key
            return ChatOpenAI(**kwargs)
    except Exception as e:
        logger.warning("LLM init failed (%s), using mock: %s", provider, e)
    return None


def _escape_latex_backslashes(text: str) -> str:
    r"""Turn single LaTeX backslashes inside JSON strings into `\\`.

    Models routinely emit `"$\frac{1}{2}$"` as `"$\frac{1}{2}$"` in raw JSON,
    where `\f` becomes a form feed or `\c` makes the document invalid. Escaping
    every backslash that is not a structural JSON escape keeps formulas intact.
    """
    out: list[str] = []
    in_string = False
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if char == '"':
            in_string = not in_string
            out.append(char)
            index += 1
            continue
        if char != "\\" or not in_string:
            out.append(char)
            index += 1
            continue
        nxt = text[index + 1] if index + 1 < length else ""
        if nxt in ('"', "\\", "/"):
            out.append(char)
            out.append(nxt)
            index += 2
            continue
        if nxt == "u" and re.fullmatch(r"[0-9a-fA-F]{4}", text[index + 2 : index + 6] or ""):
            out.append(char)
            index += 1
            continue
        out.append("\\\\")
        index += 1
    return "".join(out)


def _safe_json(text: str) -> Any:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        # remove possible language tag
        lines = text.splitlines()
        if lines and lines[0].lower() in ("json", ""):
            text = "\n".join(lines[1:])
    # Always normalise: `json.loads` would silently turn "\frac" into a form
    # feed even when the document itself parses.
    return json.loads(_escape_latex_backslashes(text))


async def _llm_invoke_json(llm, system: str, human: str) -> Any:
    prompt = ChatPromptTemplate.from_messages([("system", system), ("human", "{input}")])
    msg = await (prompt | llm).ainvoke({"input": human})
    content = msg.content if isinstance(msg.content, str) else json.dumps(msg.content)
    return _safe_json(content)


def _mock_syllabus(job) -> dict:
    opts = job.options_json or {}
    time_minutes = int(opts.get("time_minutes", 20))
    language = opts.get("language", "english")
    level = opts.get("level", "beginner")
    materials = job.materials_json or []
    names = [m.get("filename") or m.get("key") for m in materials] or ["uploaded material"]
    n = max(3, min(6, round(time_minutes / 10)))
    lessons = []
    for i in range(n):
        lessons.append({
            "order": i + 1,
            "title": f"Lesson {i+1}: Core Topic {i+1}",
            "summary": f"Learn core topic {i+1} from the material.",
            "objectives": [f"Understand topic {i+1}", "Apply concept with an example"],
            "duration_minutes": max(5, round(time_minutes / n)),
        })
    return {
        "title": f"Study Plan: {names[0]}",
        "overview": f"{level.title()} plan in {language} based on prompt: {job.prompt[:120]}",
        "total_minutes": time_minutes,
        "lessons": lessons,
    }


def _mock_lesson_markdown(lesson: dict, syllabus: dict, job) -> str:
    opts = job.options_json or {}
    language = opts.get("language", "english")
    level = opts.get("level", "beginner")
    objectives = "\n".join([f"- {o}" for o in lesson.get("objectives", [])]) or "- Understand the concept"
    return f"""# {lesson.get('title')}

## Overview
{lesson.get('summary','')}

**Level:** {level}  
**Language:** {language}  
**Duration:** {lesson.get('duration_minutes', 10)} minutes

## Learning Objectives
{objectives}

## Concept Explanation
This lesson covers **{lesson.get('title')}** based on your uploaded material and prompt: "{job.prompt}".

### Key Ideas
- Start with intuition and a simple real-world example.
- Break the concept into small steps.
- Highlight common mistakes.

## Worked Example
1. Identify the given information.
2. Apply the concept step by step.
3. Verify the result.

## Quick Recap
- {lesson.get('summary','')}
- You should now be able to explain the concept in your own words.

## Practice Prompt
Write 3 sentences explaining what you learned in this lesson.
"""


def _mock_quiz_sets(lesson: dict, count: int = 3) -> list[dict]:
    sets = []
    for s in range(1, count + 1):
        questions = []
        for q in range(1, 31):
            correct = (q + s) % 4
            questions.append({
                "id": f"L{lesson.get('order')}-S{s}-Q{q}",
                "type": "mcq",
                "question": f"[Set {s} Q{q}] What is correct about {lesson.get('title')} concept {q}?",
                "options": [
                    f"Correct statement {q} for {lesson.get('title')}",
                    f"Common misconception {q}",
                    f"Partially correct statement {q}",
                    f"Unrelated statement {q}",
                ],
                "answer_index": correct,
                "explanation": f"The correct choice explains concept {q} for this lesson.",
            })
        sets.append({"set_number": s, "questions": questions})
    return sets


class PlannerAgent:
    """LangChain-powered planner agent.

    Pipeline:
    1. Load study materials from S3 (uploaded files)
    2. Build syllabus from prompt + material content
    3. Generate lesson markdown per lesson and store in S3
    4. Generate N quiz sets (30 questions each) per lesson and store in S3
    """

    def __init__(self):
        self.llm = _get_llm()
        self.settings = get_settings()

    def _job_prefix(self, job) -> str:
        return f"{self.settings.s3_generated_prefix}/planner/jobs/{job.id}"

    async def _load_materials(self, job) -> list[dict[str, Any]]:
        loaded: list[dict[str, Any]] = []
        max_materials = max(1, int(self.settings.max_materials_per_job))
        max_per_material = max(1_000, int(self.settings.max_chars_per_material))
        max_total = max(1_000, int(self.settings.max_total_material_chars))
        used_chars = 0
        materials = (job.materials_json or [])[:max_materials]

        for m in materials:
            key = m.get("key")
            bucket = m.get("bucket") or self.settings.s3_bucket_name
            filename = m.get("filename") or (key.split("/")[-1] if key else "material")
            content_type = m.get("content_type")
            item: dict[str, Any] = {
                "bucket": bucket,
                "key": key,
                "filename": filename,
                "content_type": content_type,
            }
            if not key:
                item.update(status="missing_key", text_preview="", error="Upload has no storage key")
                loaded.append(item)
                continue

            try:
                data = download_bytes(key=key, bucket=bucket)
                item["size"] = len(data)
                remaining = max(0, max_total - used_chars)
                if remaining == 0:
                    item.update(
                        status="skipped",
                        text_preview="",
                        error="Material context budget exhausted",
                    )
                    loaded.append(item)
                    continue

                extracted = extract_material(
                    filename=filename,
                    content_type=content_type,
                    data=data,
                )
                text = extracted.capped(min(max_per_material, remaining))
                used_chars += len(text)
                item.update(
                    status=extracted.status,
                    text_preview=text,
                    pages=extracted.pages,
                    extracted_chars=len(text),
                )
                if extracted.error:
                    item["error"] = extracted.error
            except Exception as e:
                logger.warning("Failed to load material %s: %s", key, e)
                item.update(status="error", error=str(e)[:300], text_preview="")
            loaded.append(item)
        return loaded

    async def run(self, job, progress_cb=None) -> dict[str, Any]:
        async def progress(stage: str, detail: str = ""):
            if progress_cb:
                await progress_cb(stage, detail)

        prefix = self._job_prefix(job)

        await progress("loading_materials", "Loading and reading your study materials")
        materials = await self._load_materials(job)

        await progress("building_syllabus", "Designing a syllabus from your prompt and materials")
        syllabus = await self._build_syllabus(job, materials)
        planned_lessons = syllabus.get("lessons", [])

        # Persist syllabus
        syllabus_key = f"{prefix}/syllabus.json"
        syllabus_obj = upload_bytes(
            key=syllabus_key,
            data=json.dumps(syllabus, ensure_ascii=False, indent=2).encode("utf-8"),
            content_type="application/json",
            bucket=self.settings.s3_bucket_name,
        )

        lessons_out = []
        for index, lesson in enumerate(planned_lessons, start=1):
            order = int(lesson.get("order", index))
            slug = f"lesson-{order:02d}"

            await progress(
                "generating_lesson",
                f"Writing lesson {index} of {len(planned_lessons)}: {lesson.get('title')}",
            )
            markdown = await self._generate_lesson_markdown(lesson, syllabus, job, materials)

            lesson_images: list[dict[str, Any]] = []
            if self.settings.images_enabled and "img:" in markdown:
                await progress(
                    "generating_images",
                    f"Finding illustrations for lesson {index} of {len(planned_lessons)}: {lesson.get('title')}",
                )
                try:
                    markdown, lesson_images = source_lesson_images(
                        markdown,
                        job_id=job.id,
                        lesson_order=order,
                    )
                except Exception as exc:
                    logger.warning("Image sourcing failed for lesson %s: %s", order, exc)

            lesson_key = f"{prefix}/lessons/{slug}.md"
            lesson_file = upload_bytes(
                key=lesson_key,
                data=markdown.encode("utf-8"),
                content_type="text/markdown; charset=utf-8",
                bucket=self.settings.s3_bucket_name,
            )

            await progress(
                "generating_quizzes",
                f"Building quiz sets for lesson {index} of {len(planned_lessons)}",
            )
            quiz_sets = await self._generate_quiz_sets(lesson, syllabus, job, materials)
            quiz_key = f"{prefix}/quizzes/{slug}.quizzes.json"
            quiz_file = upload_bytes(
                key=quiz_key,
                data=json.dumps({"lesson_order": order, "lesson_title": lesson.get("title"), "quiz_sets": quiz_sets}, ensure_ascii=False, indent=2).encode("utf-8"),
                content_type="application/json",
                bucket=self.settings.s3_bucket_name,
            )

            lessons_out.append({
                **lesson,
                "markdown_filename": f"{slug}.md",
                "markdown": markdown,
                "markdown_s3": lesson_file,
                "images": lesson_images,
                "quiz_sets": quiz_sets,
                "quiz_set_count": len(quiz_sets),
                "questions_per_set": 30,
                "quizzes_s3": quiz_file,
            })

        result = {
            "version": 3,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "status": "completed",
            "input": {
                "prompt": job.prompt,
                "materials": job.materials_json,
                "options": job.options_json,
            },
            "materials_loaded": [{k: v for k, v in m.items() if k != "text_preview"} | {"text_preview_chars": len(m.get("text_preview",""))} for m in materials],
            "storage": {
                "bucket": self.settings.s3_bucket_name,
                "job_prefix": prefix,
                "syllabus": syllabus_obj,
            },
            "syllabus": syllabus,
            "lessons": lessons_out,
            "stats": {
                "lesson_count": len(lessons_out),
                "quiz_sets_per_lesson": max(3, min(5, int(self.settings.quiz_sets_per_lesson))),
                "questions_per_quiz": 30,
            },
        }

        manifest_key = f"{prefix}/manifest.json"
        manifest_obj = upload_bytes(
            key=manifest_key,
            data=json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8"),
            content_type="application/json",
            bucket=self.settings.s3_bucket_name,
        )
        result["storage"]["manifest"] = manifest_obj
        return result

    async def _build_syllabus(self, job, materials: list[dict] | None = None) -> dict:
        materials = materials or []
        if not self.llm:
            return _mock_syllabus(job)
        opts = job.options_json or {}
        material_context = [{"filename": m.get("filename"), "key": m.get("key"), "status": m.get("status"), "text_preview": m.get("text_preview", "")[:4000]} for m in materials]
        system = "You are an expert curriculum planner. Return ONLY valid JSON."
        human = f"""Create a study syllabus.
Prompt: {job.prompt}
Materials metadata: {json.dumps(job.materials_json, ensure_ascii=False)}
Materials extracted content/previews: {json.dumps(material_context, ensure_ascii=False)}
Options: {json.dumps(opts, ensure_ascii=False)}

Return JSON with keys:
title, overview, total_minutes, lessons:[{{order,title,summary,objectives:[...],duration_minutes}}]
Make 3-8 lessons depending on time."""
        try:
            data = await _llm_invoke_json(self.llm, system, human)
            data.setdefault("title", "Personalized Study Plan")
            data.setdefault("overview", "")
            data.setdefault("lessons", [])
            return data
        except Exception as e:
            logger.warning("Syllabus LLM failed, fallback to mock: %s", e)
            return _mock_syllabus(job)

    async def _generate_lesson_markdown(self, lesson: dict, syllabus: dict, job, materials: list[dict] | None = None) -> str:
        materials = materials or []
        if not self.llm:
            return _mock_lesson_markdown(lesson, syllabus, job)
        material_context = [{"filename": m.get("filename"), "text_preview": m.get("text_preview", "")[:3000]} for m in materials]
        system = "You are an expert teacher. Write clear lesson content in markdown."
        human = f"""Write a complete lesson markdown file.
Syllabus: {json.dumps(syllabus, ensure_ascii=False)}
Lesson: {json.dumps(lesson, ensure_ascii=False)}
Prompt: {job.prompt}
Options: {json.dumps(job.options_json, ensure_ascii=False)}
Materials: {json.dumps(material_context, ensure_ascii=False)}

Include: title, overview, objectives, explanation, examples, recap, practice questions.

Formatting rules:
- Write every mathematical expression in LaTeX. Inline math uses $...$ and display math uses $$...$$ on its own lines. Never write formulas as plain text.
- Include 2 to 4 images only where a visual genuinely helps (diagrams, labelled figures, apparatus, graphs, maps). Emit each image on its own line as ![short description](img:precise image search query), placed directly after the paragraph that introduces it. Never invent image URLs.
- Use ## and ### headings, short paragraphs, bullet lists and tables where they aid understanding."""
        try:
            prompt = ChatPromptTemplate.from_messages([("system", system), ("human", "{input}")])
            msg = await (prompt | self.llm).ainvoke({"input": human})
            return msg.content if isinstance(msg.content, str) else str(msg.content)
        except Exception as e:
            logger.warning("Lesson markdown LLM failed, fallback to mock: %s", e)
            return _mock_lesson_markdown(lesson, syllabus, job)

    def _normalize_question_chunk(
        self,
        raw_questions: Any,
        *,
        lesson_order: int,
        set_number: int,
        start_index: int,
        limit: int,
    ) -> list[dict]:
        normalized: list[dict] = []
        if not isinstance(raw_questions, list):
            return normalized

        for item in raw_questions:
            if len(normalized) >= limit:
                break
            if not isinstance(item, dict):
                continue
            question = str(item.get("question") or "").strip()
            options_raw = item.get("options")
            if not question or not isinstance(options_raw, list):
                continue
            options = [str(option).strip() for option in options_raw if str(option).strip()]
            if len(options) != 4:
                continue
            try:
                answer_index = int(item.get("answer_index"))
            except (TypeError, ValueError):
                continue
            if answer_index not in range(4):
                continue

            number = start_index + len(normalized)
            normalized.append(
                {
                    "id": f"L{lesson_order}-S{set_number}-Q{number}",
                    "type": "mcq",
                    "question": question,
                    "options": options,
                    "answer_index": answer_index,
                    "explanation": str(item.get("explanation") or "").strip(),
                }
            )
        return normalized

    def _fallback_questions(
        self,
        lesson: dict,
        *,
        set_number: int,
        start_index: int,
        count: int,
    ) -> list[dict]:
        lesson_order = int(lesson.get("order", 1))
        title = lesson.get("title", "this topic")
        questions: list[dict] = []
        for offset in range(count):
            number = start_index + offset
            correct = (number + set_number) % 4
            options = [
                f"Correct statement {number} for {title}",
                f"Common misconception {number}",
                f"Partially correct statement {number}",
                f"Unrelated statement {number}",
            ]
            questions.append(
                {
                    "id": f"L{lesson_order}-S{set_number}-Q{number}",
                    "type": "mcq",
                    "question": f"[Set {set_number} Q{number}] What is correct about {title}?",
                    "options": options,
                    "answer_index": correct,
                    "explanation": f"The correct choice explains concept {number} for this lesson.",
                }
            )
        return questions

    async def _generate_quiz_set(
        self,
        lesson: dict,
        syllabus: dict,
        job,
        materials: list[dict],
        *,
        set_number: int,
        per_call: int,
    ) -> dict:
        lesson_order = int(lesson.get("order", 1))
        material_context = [
            {"filename": m.get("filename"), "text_preview": m.get("text_preview", "")[:2000]}
            for m in materials
        ]
        system = "You are an exam generator. Return ONLY valid JSON."
        questions: list[dict] = []
        max_attempts = 6

        while len(questions) < 30 and max_attempts > 0:
            max_attempts -= 1
            want = min(per_call, 30 - len(questions))
            start_index = len(questions) + 1
            end_index = start_index + want - 1
            existing = [q["question"] for q in questions[-20:]]
            human = f"""Generate exactly {want} multiple-choice questions for set {set_number} of this lesson.
These are questions {start_index} through {end_index} of a 30-question set.
Syllabus: {json.dumps(syllabus, ensure_ascii=False)}
Lesson: {json.dumps(lesson, ensure_ascii=False)}
Options: {json.dumps(job.options_json, ensure_ascii=False)}
Materials: {json.dumps(material_context, ensure_ascii=False)}
Previously generated questions to avoid repeating: {json.dumps(existing, ensure_ascii=False)}

Return JSON: {{"questions":[{{"question": "...", "options": ["A","B","C","D"], "answer_index": 0, "explanation": "..."}}]}}
answer_index is 0-based. Every question must have exactly four options.
Write every mathematical expression in the question, options and explanation as inline LaTeX between $...$ (for example $v^2 = u^2 + 2as$). Keep each option short.
Inside JSON strings write each LaTeX backslash twice so the JSON stays valid (for example $\\\\frac{1}{2}mv^2$)."""
            try:
                data = await _llm_invoke_json(self.llm, system, human)
                raw = data.get("questions", []) if isinstance(data, dict) else []
                chunk = self._normalize_question_chunk(
                    raw,
                    lesson_order=lesson_order,
                    set_number=set_number,
                    start_index=start_index,
                    limit=want,
                )
                if not chunk:
                    logger.warning(
                        "Quiz chunk for lesson %s set %s returned no valid questions",
                        lesson_order,
                        set_number,
                    )
                    continue
                questions.extend(chunk)
            except Exception as e:
                logger.warning(
                    "Quiz chunk failed for lesson %s set %s: %s",
                    lesson_order,
                    set_number,
                    e,
                )

        if len(questions) < 30:
            questions.extend(
                self._fallback_questions(
                    lesson,
                    set_number=set_number,
                    start_index=len(questions) + 1,
                    count=30 - len(questions),
                )
            )

        return {"set_number": set_number, "questions": questions[:30]}

    async def _generate_quiz_sets(self, lesson: dict, syllabus: dict, job, materials: list[dict] | None = None) -> list[dict]:
        materials = materials or []
        count = max(3, min(5, int(self.settings.quiz_sets_per_lesson)))
        if not self.llm:
            return _mock_quiz_sets(lesson, count=count)

        per_call = max(5, min(30, int(self.settings.quiz_questions_per_call)))
        sets = []
        for set_number in range(1, count + 1):
            sets.append(
                await self._generate_quiz_set(
                    lesson,
                    syllabus,
                    job,
                    materials,
                    set_number=set_number,
                    per_call=per_call,
                )
            )
        return sets
