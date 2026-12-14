from __future__ import annotations

import html
import logging
import re
import uuid
from typing import Any
from urllib.parse import quote

import httpx

from app.core.config import get_settings
from app.s3 import upload_bytes

logger = logging.getLogger(__name__)

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
COMMONS_FILE_PAGE = "https://commons.wikimedia.org/wiki/File:"
ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}
EXT_BY_MIME = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}

# ![alt](img:search query) — emitted by the lesson prompt.
PLACEHOLDER_RE = re.compile(r"!\[([^\]]*)\]\(\s*img:\s*([^)]+?)\s*\)")
TAG_RE = re.compile(r"<[^>]+>")


def _clean(value: str | None, limit: int = 160) -> str:
    if not value:
        return ""
    text = html.unescape(TAG_RE.sub(" ", value))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit].rstrip()


def _safe_alt(value: str) -> str:
    return _clean(value, 120).replace("[", "").replace("]", "").replace('"', "'") or "Lesson illustration"


def _safe_caption(value: str) -> str:
    return _clean(value, 160).replace('"', "'")


def _search_commons(client: httpx.Client, query: str, *, limit: int, thumb_width: int) -> list[dict[str, Any]]:
    params = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": "6",
        "gsrlimit": str(limit),
        "prop": "imageinfo",
        "iiprop": "url|mime|size|extmetadata",
        "iiurlwidth": str(thumb_width),
    }
    response = client.get(COMMONS_API, params=params)
    response.raise_for_status()
    payload = response.json()
    pages = (payload.get("query") or {}).get("pages") or []
    pages.sort(key=lambda page: page.get("index") or 0)
    return pages


def _search_with_fallback(
    client: httpx.Client,
    query: str,
    *,
    limit: int,
    thumb_width: int,
) -> list[dict[str, Any]]:
    """Commons search is strict; retry with fewer words before giving up."""
    words = [word for word in query.split() if len(word) > 2]
    attempts = [query]
    if len(words) > 5:
        attempts.append(" ".join(words[:5]))
    if len(words) > 3:
        attempts.append(" ".join(words[:3]))
    seen: set[str] = set()
    for attempt in attempts:
        if attempt in seen:
            continue
        seen.add(attempt)
        try:
            pages = _search_commons(client, attempt, limit=limit, thumb_width=thumb_width)
        except Exception as exc:
            logger.warning("Commons search failed for %r: %s", attempt, exc)
            continue
        if pages:
            return pages
    return []


def _pick_image(pages: list[dict[str, Any]], *, min_width: int) -> dict[str, Any] | None:
    for page in pages:
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        mime = str(info.get("mime") or "").lower()
        if mime not in ALLOWED_MIME:
            continue
        width = int(info.get("thumbwidth") or info.get("width") or 0)
        height = int(info.get("thumbheight") or info.get("height") or 0)
        if width < min_width or height <= 0:
            continue
        ratio = width / height
        if ratio < 0.42 or ratio > 2.6:
            continue
        thumb_url = info.get("thumburl") or info.get("url")
        if not thumb_url:
            continue
        metadata = info.get("extmetadata") or {}
        license_name = _clean((metadata.get("LicenseShortName") or {}).get("value"), 60)
        author = _clean(
            (metadata.get("Artist") or {}).get("value") or (metadata.get("Credit") or {}).get("value"),
            90,
        )
        return {
            "mime": mime,
            "thumb_url": thumb_url,
            "width": width,
            "height": height,
            "license": license_name or "Wikimedia Commons",
            "author": author,
            "source_url": info.get("descriptionurl") or COMMONS_FILE_PAGE + quote(str(page.get("title") or "").removeprefix("File:")),
            "title": str(page.get("title") or ""),
        }
    return None


def _store_image(
    *,
    job_id: Any,
    lesson_order: int,
    image: dict[str, Any],
    alt: str,
    caption: str,
    query: str,
    client: httpx.Client,
    settings,
) -> dict[str, Any] | None:
    try:
        download = client.get(image["thumb_url"])
        download.raise_for_status()
        data = download.content
    except Exception as exc:  # network hiccup: the lesson still renders without the figure
        logger.warning("Image download failed for %r: %s", query, exc)
        return None

    if not data or len(data) > int(settings.image_max_bytes):
        logger.warning("Image skipped for %r: %s bytes", query, len(data))
        return None

    image_id = uuid.uuid4().hex[:12]
    ext = EXT_BY_MIME.get(image["mime"], "jpg")
    key = f"generated/planner/jobs/{job_id}/lessons/lesson-{lesson_order:02d}/images/{image_id}.{ext}"
    stored = upload_bytes(
        key=key,
        data=data,
        content_type=image["mime"],
        bucket=settings.s3_bucket_name,
    )
    return {
        "id": image_id,
        "query": query,
        "alt": alt,
        "caption": caption,
        "license": image["license"],
        "author": image["author"],
        "source_url": image["source_url"],
        "key": stored["key"],
        "bucket": stored["bucket"],
        "content_type": image["mime"],
        "width": image["width"],
        "height": image["height"],
        "size": stored["size"],
    }


def _attribution(asset: dict[str, Any]) -> str:
    credit = asset.get("author") or "Wikimedia Commons"
    credit = credit.replace("[", "").replace("]", "")
    source = asset.get("source_url") or COMMONS_FILE_PAGE
    license_name = asset.get("license") or "Wikimedia Commons"
    return f"*Photo: {credit} · [Wikimedia Commons]({source}) · {license_name}*"


def source_lesson_images(
    markdown: str,
    *,
    job_id: Any,
    lesson_order: int,
    max_images: int | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Replace `img:` placeholders with stored images and their attribution.

    The markdown keeps an `imagekey:<id>` reference so the API gateway can sign a
    fresh object URL on every read; lesson metadata carries the licence details.
    """
    settings = get_settings()
    if not markdown or "img:" not in markdown:
        return markdown, []

    budget = max_images if max_images is not None else int(settings.images_max_per_lesson)
    if budget <= 0:
        return PLACEHOLDER_RE.sub("", markdown), []

    assets: list[dict[str, Any]] = []
    by_query: dict[str, dict[str, Any] | None] = {}
    headers = {
        "User-Agent": settings.images_user_agent
        or "GurukulAI/0.1 (educational study planner; contact: support@gurukulai.local)",
        "Accept": "application/json",
    }

    with httpx.Client(timeout=float(settings.images_timeout_seconds), headers=headers, follow_redirects=True) as client:

        def replace(match: re.Match[str]) -> str:
            alt = _safe_alt(match.group(1))
            query = _clean(match.group(2), 160)
            if not query:
                return ""
            if query not in by_query:
                if len(assets) >= budget:
                    by_query[query] = None
                else:
                    by_query[query] = None
                    try:
                        pages = _search_with_fallback(
                            client,
                            query,
                            limit=int(settings.images_search_limit),
                            thumb_width=int(settings.images_thumb_width),
                        )
                        picked = _pick_image(
                            pages,
                            min_width=int(settings.images_min_width),
                        )
                        if picked:
                            asset = _store_image(
                                job_id=job_id,
                                lesson_order=lesson_order,
                                image=picked,
                                alt=alt,
                                caption=alt,
                                query=query,
                                client=client,
                                settings=settings,
                            )
                            if asset:
                                by_query[query] = asset
                                assets.append(asset)
                    except Exception as exc:
                        logger.warning("Image search failed for %r: %s", query, exc)
            asset = by_query.get(query)
            if not asset:
                return ""
            caption = _safe_caption(asset.get("caption") or alt)
            title = f' "{caption}"' if caption else ""
            return f"![{alt}](imagekey:{asset['id']}{title})\n\n{_attribution(asset)}"

        rewritten = PLACEHOLDER_RE.sub(replace, markdown)

    rewritten = re.sub(r"\n{3,}", "\n\n", rewritten).strip() + "\n"
    return rewritten, assets
