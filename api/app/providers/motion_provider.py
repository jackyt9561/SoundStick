from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class MotionProvider:
    """Optional Image-to-Video hook.

    ``MOTION_PROVIDER=http`` enables a small vendor-neutral contract:
    POST multipart ``image``, ``prompt`` and ``duration`` to MOTION_API_URL.
    The endpoint may return an MP4 body, ``{"video_url": "..."}`` or
    ``{"task_id": "...", "status_url": "..."}``. For the latter we poll until
    ``status`` is completed/failed. This keeps Kling/Veo/Wan integrations out of
    the media pipeline; swap in a dedicated adapter when a vendor is chosen.
    """

    def __init__(self) -> None:
        self.enabled = settings.motion_provider == "http" and bool(settings.motion_api_url)

    async def animate(self, image_path: Path, prompt: str, duration: float, output_path: Path) -> Path | None:
        if not self.enabled:
            return None
        headers = {"Authorization": f"Bearer {settings.motion_api_key}"} if settings.motion_api_key else {}
        try:
            async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
                with image_path.open("rb") as handle:
                    response = await client.post(
                        settings.motion_api_url,
                        headers=headers,
                        data={
                            "prompt": prompt,
                            "duration": str(duration),
                            "model": settings.motion_model,
                        },
                        files={"image": (image_path.name, handle, "image/png")},
                    )
                response.raise_for_status()
                content_type = response.headers.get("content-type", "")
                if content_type.startswith("video/"):
                    output_path.write_bytes(response.content)
                    return output_path
                payload: dict[str, Any] = response.json()
                if payload.get("video_url"):
                    await self._download(client, payload["video_url"], output_path)
                    return output_path
                task_id = payload.get("task_id") or payload.get("id")
                status_url = payload.get("status_url")
                if not task_id or not status_url:
                    logger.warning("Motion provider returned an unsupported response")
                    return None
                deadline = asyncio.get_running_loop().time() + settings.motion_poll_seconds
                while asyncio.get_running_loop().time() < deadline:
                    await asyncio.sleep(3)
                    poll = await client.get(status_url, headers=headers)
                    poll.raise_for_status()
                    body = poll.json()
                    status = str(body.get("status", "")).lower()
                    if status in {"completed", "succeeded", "success", "done"}:
                        video_url = body.get("video_url") or body.get("output")
                        if not video_url:
                            return None
                        await self._download(client, video_url, output_path)
                        return output_path
                    if status in {"failed", "error", "cancelled"}:
                        logger.warning("Motion provider task failed: %s", body)
                        return None
        except Exception as exc:
            logger.warning("I2V motion provider failed, falling back to FFmpeg motion: %s", exc)
        return None

    async def _download(self, client: httpx.AsyncClient, url: str, output_path: Path) -> None:
        async with client.stream("GET", url) as response:
            response.raise_for_status()
            total = 0
            with output_path.open("wb") as handle:
                async for chunk in response.aiter_bytes():
                    total += len(chunk)
                    if total > settings.max_download_mb * 1024 * 1024:
                        raise RuntimeError("Motion video exceeded the download cap")
                    handle.write(chunk)


motion_provider = MotionProvider()

