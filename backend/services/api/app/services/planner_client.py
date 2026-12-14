from __future__ import annotations

from typing import Any

import httpx

from app.core.config import get_settings


class PlannerServiceError(Exception):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def _base_url() -> str:
    settings = get_settings()
    return (
        settings.planner_service_url.rstrip("/")
        + settings.planner_service_api_prefix.rstrip("/")
    )


def _headers(authorization: str) -> dict[str, str]:
    return {
        "Authorization": authorization,
        "Content-Type": "application/json",
    }


def _error_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except Exception:
        return response.text[:500] or f"HTTP {response.status_code}"
    if isinstance(payload, dict):
        detail = payload.get("detail")
        if isinstance(detail, str) and detail:
            return detail
    return response.text[:500] or f"HTTP {response.status_code}"


async def _request(
    method: str,
    path: str,
    *,
    authorization: str,
    json_body: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
    allow_not_found: bool = False,
) -> dict[str, Any] | list[dict[str, Any]] | None:
    settings = get_settings()
    url = f"{_base_url()}{path}"
    try:
        async with httpx.AsyncClient(timeout=settings.planner_service_timeout_seconds) as client:
            response = await client.request(
                method,
                url,
                headers=_headers(authorization),
                json=json_body,
                params={k: v for k, v in (params or {}).items() if v is not None},
            )
    except httpx.HTTPError as exc:
        raise PlannerServiceError(f"Planner service unavailable: {exc}") from exc

    if response.status_code == 404 and allow_not_found:
        return None
    if response.status_code >= 400:
        raise PlannerServiceError(
            f"Planner service error ({response.status_code}): {_error_detail(response)}",
            status_code=response.status_code,
        )
    try:
        return response.json()
    except Exception as exc:
        raise PlannerServiceError("Planner service returned an invalid response") from exc


async def create_job(authorization: str, payload: dict[str, Any]) -> dict[str, Any]:
    data = await _request("POST", "/jobs", authorization=authorization, json_body=payload)
    if not isinstance(data, dict):
        raise PlannerServiceError("Planner service returned an invalid job response")
    return data


async def list_jobs(
    authorization: str,
    *,
    status: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict[str, Any]]:
    data = await _request(
        "GET",
        "/jobs",
        authorization=authorization,
        params={"status": status, "limit": limit, "offset": offset},
    )
    if not isinstance(data, list):
        raise PlannerServiceError("Planner service returned an invalid job list")
    return data


async def get_job(authorization: str, job_id: str) -> dict[str, Any] | None:
    data = await _request(
        "GET",
        f"/jobs/{job_id}",
        authorization=authorization,
        allow_not_found=True,
    )
    if data is None:
        return None
    if not isinstance(data, dict):
        raise PlannerServiceError("Planner service returned an invalid job response")
    return data


async def ask_doubt(
    authorization: str,
    *,
    job_id: str,
    lesson_order: int,
    question: str,
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    data = await _request(
        "POST",
        f"/jobs/{job_id}/lessons/{lesson_order}/doubts/ask",
        authorization=authorization,
        json_body={"question": question, "history": history},
    )
    if not isinstance(data, dict) or "answer" not in data:
        raise PlannerServiceError("Planner service returned an invalid doubt response")
    return data


async def list_podcasts(authorization: str, job_id: str) -> list[dict[str, Any]]:
    data = await _request(
        "GET",
        f"/jobs/{job_id}/podcasts",
        authorization=authorization,
        allow_not_found=True,
    )
    if data is None:
        return []
    if not isinstance(data, list):
        raise PlannerServiceError("Planner service returned an invalid podcast list")
    return data


async def get_podcast(
    authorization: str,
    *,
    job_id: str,
    lesson_order: int,
) -> dict[str, Any] | None:
    data = await _request(
        "GET",
        f"/jobs/{job_id}/lessons/{lesson_order}/podcast",
        authorization=authorization,
        allow_not_found=True,
    )
    if data is None:
        return None
    if not isinstance(data, dict):
        raise PlannerServiceError("Planner service returned an invalid podcast response")
    return data


async def request_podcast(
    authorization: str,
    *,
    job_id: str,
    lesson_order: int,
) -> dict[str, Any]:
    data = await _request(
        "POST",
        f"/jobs/{job_id}/lessons/{lesson_order}/podcast",
        authorization=authorization,
        json_body={},
    )
    if not isinstance(data, dict) or "status" not in data:
        raise PlannerServiceError("Planner service returned an invalid podcast response")
    return data
