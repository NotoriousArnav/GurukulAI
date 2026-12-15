from __future__ import annotations

import logging
from typing import Any

from app.core.config import get_settings
from app.services.agent import _get_llm

logger = logging.getLogger(__name__)

# Keep the grounded context bounded so doubt answers stay fast and cheap.
MAX_CONTEXT_CHARS = 24_000
MAX_QUESTION_CHARS = 1_000
MAX_HISTORY_TURNS = 6

MOCK_ANSWER = (
    "Mock tutor mode: I received your question \"{question}\" about \"{title}\". "
    "Configure an LLM provider key in the planner service to enable real answers."
)


class TutorService:
    """Answers student doubts grounded in a single lesson's content."""

    def __init__(self) -> None:
        self.llm = _get_llm()
        self.settings = get_settings()

    def _lesson_context(self, lesson: dict[str, Any]) -> str:
        title = str(lesson.get("title") or "Untitled lesson")
        summary = str(lesson.get("summary") or "")
        objectives = lesson.get("objectives") or []
        markdown = str(lesson.get("markdown") or "")

        objective_lines = "\n".join(f"- {item}" for item in objectives[:8] if str(item).strip())
        context_parts = [f"Title: {title}"]
        if summary:
            context_parts.append(f"Summary: {summary}")
        if objective_lines:
            context_parts.append(f"Learning objectives:\n{objective_lines}")
        context_parts.append("Lesson content:")
        context_parts.append(markdown[:MAX_CONTEXT_CHARS])
        if len(markdown) > MAX_CONTEXT_CHARS:
            context_parts.append("…(content truncated)")
        return "\n\n".join(context_parts)

    def _history_block(self, history: list[dict[str, Any]] | None) -> str:
        if not history:
            return ""
        turns = history[-MAX_HISTORY_TURNS:]
        lines: list[str] = []
        for turn in turns:
            role = "Student" if str(turn.get("role")) == "user" else "Tutor"
            text = str(turn.get("content") or "").strip()
            if text:
                lines.append(f"{role}: {text[:600]}")
        if not lines:
            return ""
        return "### EARLIER CONVERSATION\n" + "\n".join(lines) + "\n\n"

    def build_prompt(
        self,
        lesson: dict[str, Any],
        question: str,
        teacher_name: str,
        history: list[dict[str, Any]] | None = None,
    ) -> str:
        return f"""You are {teacher_name}, a patient AI tutor for this specific lesson.
Answer the student's question using ONLY the lesson material below.

### LESSON CONTEXT
{self._lesson_context(lesson)}

{self._history_block(history)}### STUDENT QUESTION
"{question}"

### INSTRUCTIONS
1. Be concise, warm and encouraging. Answer in at most ~180 words.
2. Use LaTeX for any formula: inline $...$ or display $$...$$.
3. Reply in the same language the student used (Hindi, Hinglish or English).
4. If the answer is not covered by this lesson, say so plainly and point to the closest idea the lesson does cover.
5. Never invent facts outside the lesson material. No filler like "As an AI...".

### ANSWER"""

    async def ask(
        self,
        lesson: dict[str, Any],
        question: str,
        teacher_name: str = "Prof. Aarav",
        history: list[dict[str, Any]] | None = None,
    ) -> str:
        question = (question or "").strip()[:MAX_QUESTION_CHARS]
        if not question:
            raise ValueError("Question must not be empty")

        lesson_title = str(lesson.get("title") or "this lesson")
        if self.llm is None:
            return MOCK_ANSWER.format(question=question, title=lesson_title)

        prompt = self.build_prompt(lesson, question, teacher_name or "Prof. Aarav", history)
        try:
            response = await self.llm.ainvoke(prompt)
            content = getattr(response, "content", "") or ""
            if isinstance(content, list):  # some providers return content blocks
                content = "".join(
                    part.get("text", "") if isinstance(part, dict) else str(part)
                    for part in content
                )
            answer = str(content).strip()
            return answer or "I could not generate an answer for that. Please try again."
        except Exception as exc:  # noqa: BLE001 - surface a friendly message, log details
            logger.error("Tutor LLM invocation failed: %s", exc, exc_info=True)
            raise ValueError("The tutor could not answer right now. Please try again.") from exc


_tutor_service: TutorService | None = None


def get_tutor_service() -> TutorService:
    global _tutor_service
    if _tutor_service is None:
        _tutor_service = TutorService()
    return _tutor_service
