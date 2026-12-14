from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db.mongo import get_mongo_db

COLLECTION = "doubt_messages"


def serialize(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(doc.get("_id")),
        "job_id": str(doc.get("job_id") or ""),
        "lesson_order": int(doc.get("lesson_order") or 0),
        "role": str(doc.get("role") or "user"),
        "content": str(doc.get("content") or ""),
        "created_at": doc.get("created_at") or datetime.now(timezone.utc),
    }


async def list_messages(
    user_id: int,
    *,
    job_id: str,
    lesson_order: int,
    limit: int = 60,
) -> list[dict[str, Any]]:
    db = get_mongo_db()
    cursor = (
        db[COLLECTION]
        .find({"user_id": user_id, "job_id": job_id, "lesson_order": lesson_order})
        .sort("created_at", 1)
        .limit(max(1, min(limit, 200)))
    )
    return [serialize(doc) async for doc in cursor]


async def append_pair(
    user_id: int,
    *,
    job_id: str,
    lesson_order: int,
    question: str,
    answer: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Persist the student question and the tutor answer, returning both messages."""
    now = datetime.now(timezone.utc)
    docs = [
        {
            "user_id": user_id,
            "job_id": job_id,
            "lesson_order": lesson_order,
            "role": "user",
            "content": question,
            "created_at": now,
        },
        {
            "user_id": user_id,
            "job_id": job_id,
            "lesson_order": lesson_order,
            "role": "assistant",
            "content": answer,
            "created_at": now,
        },
    ]
    db = get_mongo_db()
    inserted = await db[COLLECTION].insert_many(docs)
    for doc, inserted_id in zip(docs, inserted.inserted_ids):
        doc["_id"] = inserted_id
    return serialize(docs[0]), serialize(docs[1])
