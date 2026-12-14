from __future__ import annotations

import asyncio
import json
import logging
import re
import subprocess
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.config import get_settings
from app.db import AsyncSessionLocal
from app.models import PlannerJob
from app.services.agent import _get_llm, _safe_json
from app.s3 import upload_bytes

logger = logging.getLogger(__name__)

GEMINI_TTS_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

TEACHER_SPEAKER = "Teacher"
STUDENT_SPEAKER = "Student"

# Rough per-stage durations (seconds) used for the ETA shown in the UI.
PODCAST_STAGE_ORDER = ("writing_script", "synthesizing_audio", "uploading_audio")
PODCAST_STAGE_ESTIMATES = {
    "writing_script": 15,
    "synthesizing_audio": 90,
    "uploading_audio": 10,
}


def estimate_remaining_seconds(
    *, status: str, stage: str, updated_at: datetime | None
) -> int | None:
    """Seconds remaining for an in-flight podcast; None once finished/failed."""
    if status == "queued":
        return sum(PODCAST_STAGE_ESTIMATES.values())
    if status != "processing":
        return None

    total = sum(PODCAST_STAGE_ESTIMATES.values())
    if updated_at is None:
        return total

    updated = updated_at if updated_at.tzinfo else updated_at.replace(tzinfo=timezone.utc)
    elapsed = max(0.0, (datetime.now(timezone.utc) - updated).total_seconds())

    try:
        index = PODCAST_STAGE_ORDER.index(stage)
    except ValueError:
        index = 0
    current = PODCAST_STAGE_ESTIMATES[PODCAST_STAGE_ORDER[index]]
    remaining = max(current - elapsed, 5)
    remaining += sum(PODCAST_STAGE_ESTIMATES[s] for s in PODCAST_STAGE_ORDER[index + 1 :])
    return int(round(remaining))


def _find_lesson(job: PlannerJob, lesson_order: int) -> dict[str, Any]:
    result = job.result_json or {}
    syllabus = result.get("syllabus") or {}
    lessons = result.get("lessons") or syllabus.get("lessons") or []
    for lesson in lessons:
        if int(lesson.get("order") or 0) == lesson_order:
            return lesson
    raise ValueError(f"Lesson {lesson_order} was not found in this study plan")


def _strip_markdown_for_speech(text: str) -> str:
    """Keep only prose a voice can read naturally."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)  # images
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)  # links -> label
    text = re.sub(r"[$]+([^$]*)[$]+", r"\1", text)  # keep LaTeX payload, drop $ marks
    text = re.sub(r"\\\((.*?)\\\)", r"\1", text, flags=re.S)
    text = re.sub(r"\\\[ (.*?) \\\]", r"\1", text, flags=re.S)
    text = re.sub(r"```.*?```", " ", text, flags=re.S)  # code blocks
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)  # headings
    text = re.sub(r"[*_>#|]+", " ", text)
    text = re.sub(r"\s*\n\s*", ". ", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def _fallback_script(lesson: dict[str, Any], max_turns: int) -> list[dict[str, str]]:
    """Deterministic dialogue when no LLM is configured, so the flow still works in mock mode."""
    title = str(lesson.get("title") or "this lesson")
    summary = str(lesson.get("summary") or "")
    objectives = [str(item) for item in (lesson.get("objectives") or [])][:4]
    body = _strip_markdown_for_speech(str(lesson.get("markdown") or ""))
    chunks: list[str] = []
    if summary:
        chunks.append(summary)
    chunks.extend(objectives)
    # split body into readable sentence groups
    for sentence in re.split(r"(?<=[.!?])\s+", body):
        if len(chunks) >= max_turns:
            break
        if 40 <= len(sentence) <= 400:
            chunks.append(sentence)
    if not chunks:
        chunks = [f"Let's talk about {title}."]

    dialogue: list[dict[str, str]] = [
        {
            "speaker": TEACHER_SPEAKER,
            "text": f"Welcome back! Today we are exploring {title}. I'm excited to walk you through it.",
        }
    ]
    for index, chunk in enumerate(chunks[: max_turns - 2]):
        dialogue.append(
            {
                "speaker": STUDENT_SPEAKER if index % 2 == 0 else TEACHER_SPEAKER,
                "text": chunk[:320],
            }
        )
    dialogue.append(
        {
            "speaker": TEACHER_SPEAKER,
            "text": "That's a wrap for this episode. Review the lesson notes and try the quick check quiz!",
        }
    )
    return dialogue


def _normalize_dialogue(raw: Any, min_turns: int, max_turns: int) -> list[dict[str, str]]:
    if isinstance(raw, dict):
        raw = raw.get("dialogue") or raw.get("turns") or raw.get("lines")
    if not isinstance(raw, list):
        raise ValueError("Podcast script must be a list of turns")

    dialogue: list[dict[str, str]] = []
    for turn in raw:
        if not isinstance(turn, dict):
            continue
        speaker = str(turn.get("speaker") or "").strip().lower()
        text = str(turn.get("text") or turn.get("line") or "").strip()
        if not text:
            continue
        is_teacher = speaker.startswith(("teach", "aarav", "host", "host_a", "a"))
        if not speaker:
            is_teacher = len(dialogue) % 2 == 1  # alternate when speaker missing
        dialogue.append(
            {
                "speaker": TEACHER_SPEAKER if is_teacher else STUDENT_SPEAKER,
                "text": text[:400],
            }
        )
        if len(dialogue) >= max_turns:
            break
    if len(dialogue) < min(min_turns, 2):
        raise ValueError(f"Podcast script had too few usable turns ({len(dialogue)})")
    return dialogue


async def generate_script(
    lesson: dict[str, Any],
    teacher_name: str,
    language: str,
    progress_cb=None,
) -> list[dict[str, str]]:
    settings = get_settings()
    min_turns = max(2, int(settings.podcast_script_min_turns))
    max_turns = max(min_turns + 2, int(settings.podcast_script_max_turns))
    title = str(lesson.get("title") or "this lesson")

    if progress_cb:
        await progress_cb("writing_script", "Drafting the two-host dialogue")

    llm = _get_llm()
    if llm is None:
        return _fallback_script(lesson, max_turns)

    context_chars = max(2_000, int(settings.podcast_context_max_chars))
    lesson_context = _strip_markdown_for_speech(str(lesson.get("markdown") or ""))[:context_chars]
    summary = str(lesson.get("summary") or "")
    objectives = "; ".join(str(item) for item in (lesson.get("objectives") or [])[:6])

    prompt = f"""Write a podcast dialogue between two hosts for a student studying this lesson.

Hosts:
- {TEACHER_SPEAKER}: {teacher_name}, a patient expert tutor.
- {STUDENT_SPEAKER}: Maya, a curious student who asks good questions.

Lesson title: {title}
Lesson summary: {summary}
Learning objectives: {objectives}

Lesson material:
{lesson_context}

Rules:
1. Two-host conversation, {min_turns}-{max_turns} alternating turns, each turn 1-3 sentences (max ~60 words).
2. {TEACHER_SPEAKER} opens the episode and closes it with encouragement.
3. {STUDENT_SPEAKER} asks what a beginner would genuinely wonder; {TEACHER_SPEAKER} explains clearly with vivid everyday examples.
4. Natural spoken language only: no markdown, no LaTeX, no formulas or symbols — describe maths in words (say "one half" not "1/2").
5. Language: {language}. Keep it faithful to the lesson material; do not invent new topics.
6. Reply with ONLY a JSON array like: [{{"speaker": "{TEACHER_SPEAKER}", "text": "..."}}, {{"speaker": "{STUDENT_SPEAKER}", "text": "..."}}]
"""
    try:
        response = await llm.ainvoke(prompt)
        content = getattr(response, "content", "") or ""
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part) for part in content
            )
        dialogue = _normalize_dialogue(_safe_json(str(content)), min_turns, max_turns)
        return dialogue
    except Exception as exc:  # noqa: BLE001 - fall back instead of failing the whole podcast
        logger.warning("Podcast script LLM generation failed, using fallback: %s", exc)
        return _fallback_script(lesson, max_turns)


def _parse_tts_mime(mime: str | None) -> tuple[str, int]:
    """Return (input_format, sample_rate) from the Gemini audio mimeType."""
    mime = mime or ""
    rate_match = re.search(r"rate=(\d+)", mime)
    rate = int(rate_match.group(1)) if rate_match else 24000
    fmt = "wav" if mime.lower().startswith("audio/wav") else "s16le"
    return fmt, rate


def pcm_to_mp3(
    audio: bytes,
    *,
    input_format: str = "s16le",
    sample_rate: int = 24000,
    channels: int = 1,
    kbps: int = 64,
) -> bytes:
    """Convert raw PCM (or WAV) bytes to MP3 with ffmpeg, entirely in memory."""
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        input_format,
        "-ar",
        str(sample_rate),
        "-ac",
        str(channels),
        "-i",
        "pipe:0",
        "-codec:a",
        "libmp3lame",
        "-b:a",
        f"{kbps}k",
        "-f",
        "mp3",
        "pipe:1",
    ]
    proc = subprocess.run(cmd, input=audio, capture_output=True)  # noqa: S603
    if proc.returncode != 0 or not proc.stdout:
        detail = proc.stderr.decode("utf-8", "replace")[:300]
        raise ValueError(f"ffmpeg MP3 conversion failed: {detail}")
    return proc.stdout


def estimate_duration_seconds(pcm_size: int, sample_rate: int = 24000, channels: int = 1) -> int:
    bytes_per_sample = 2  # 16-bit
    if sample_rate <= 0 or channels <= 0:
        return 0
    return max(0, round(pcm_size / (sample_rate * channels * bytes_per_sample)))


def _tts_parts(dialogue: list[dict[str, str]], model: str) -> list[dict[str, Any]]:
    """Build request parts for the model generation.

    Gemini 3.x TTS models accept per-part `speech_metadata`; the 2.5 preview TTS
    models only accept a single prompt naming the speakers.
    """
    use_speech_metadata = bool(re.match(r"gemini-[3-9]", model or ""))
    if use_speech_metadata:
        return [
            {
                "text": turn["text"],
                "speech_metadata": {"speaker": turn["speaker"]},
            }
            for turn in dialogue
        ]
    script_text = (
        f"TTS the following conversation between {TEACHER_SPEAKER} and {STUDENT_SPEAKER}:\n\n"
        + "\n".join(f"{turn['speaker']}: {turn['text']}" for turn in dialogue)
    )
    return [{"text": script_text}]


async def synthesize_dialogue(
    dialogue: list[dict[str, str]],
    voice_a: str,
    voice_b: str,
) -> tuple[bytes, int]:
    """Call Gemini multi-speaker TTS; returns (mp3_bytes, duration_seconds)."""
    settings = get_settings()
    api_key = settings.google_api_key or settings.llm_api_key
    if not api_key:
        raise ValueError(
            "Gemini TTS is not configured: set GOOGLE_API_KEY in the planner environment."
        )

    voice_b = voice_b or settings.podcast_voice_b
    parts = _tts_parts(dialogue, settings.podcast_tts_model)
    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "multiSpeakerVoiceConfig": {
                    "speakerVoiceConfigs": [
                        {
                            "speaker": TEACHER_SPEAKER,
                            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_a}},
                        },
                        {
                            "speaker": STUDENT_SPEAKER,
                            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_b}},
                        },
                    ]
                }
            },
        },
    }
    url = f"{GEMINI_TTS_BASE_URL}/{settings.podcast_tts_model}:generateContent"
    timeout = httpx.Timeout(max(30.0, float(settings.podcast_tts_timeout_seconds)))

    def _call() -> httpx.Response:
        return httpx.post(
            url,
            params={"key": api_key},
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=timeout,
        )

    response = await asyncio.to_thread(_call)
    if response.status_code != 200:
        detail = response.text[:300]
        raise ValueError(f"Gemini TTS request failed ({response.status_code}): {detail}")

    try:
        body = response.json()
        candidate = (body.get("candidates") or [{}])[0]
        inline = None
        for part in (candidate.get("content") or {}).get("parts") or []:
            if isinstance(part, dict) and part.get("inlineData"):
                inline = part["inlineData"]
                break
        if not inline:
            raise ValueError("Gemini TTS response contained no audio data")
    except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
        raise ValueError("Gemini TTS returned an unreadable response") from exc

    import base64

    audio = base64.b64decode(inline.get("data") or "")
    if not audio:
        raise ValueError("Gemini TTS returned empty audio")

    input_format, sample_rate = _parse_tts_mime(inline.get("mimeType"))
    duration = estimate_duration_seconds(len(audio), sample_rate=sample_rate)
    mp3 = await asyncio.to_thread(
        pcm_to_mp3,
        audio,
        input_format=input_format,
        sample_rate=sample_rate,
        kbps=max(32, int(settings.podcast_audio_kbps)),
    )
    return mp3, duration


async def generate_podcast(
    job_id: str,
    lesson_order: int,
    progress_cb=None,
) -> dict[str, Any]:
    """Full podcast pipeline for one lesson. Raises on unrecoverable errors."""
    settings = get_settings()
    async with AsyncSessionLocal() as session:
        job = await session.get(PlannerJob, uuid.UUID(job_id))
    if job is None:
        raise ValueError("Study plan not found")
    if job.status != "completed" or not job.result_json:
        raise ValueError("Study plan is still being generated")

    lesson = _find_lesson(job, lesson_order)
    options = job.options_json or {}
    teacher_name = str(options.get("teacher") or "").strip() or "Prof. Aarav"
    language = str(options.get("language") or "english")

    voice_a = settings.podcast_voice_a
    voice_b = settings.podcast_voice_b

    dialogue = await generate_script(lesson, teacher_name, language, progress_cb=progress_cb)
    if progress_cb:
        await progress_cb(
            "synthesizing_audio",
            f"Voicing {len(dialogue)} dialogue turns with Gemini TTS",
        )
    mp3, duration = await synthesize_dialogue(dialogue, voice_a, voice_b)

    if progress_cb:
        await progress_cb("uploading_audio", "Saving the episode to storage")
    audio_key = f"{settings.s3_generated_prefix}/planner/jobs/{job_id}/lessons/lesson-{lesson_order:02d}/podcast.mp3"
    upload_bytes(key=audio_key, data=mp3, content_type="audio/mpeg")

    return {
        "script": dialogue,
        "audio_bucket": settings.s3_bucket_name,
        "audio_key": audio_key,
        "mime_type": "audio/mpeg",
        "duration_seconds": duration,
        "voice_a": voice_a,
        "voice_b": voice_b,
    }
