from __future__ import annotations

import asyncio
import contextlib
import logging
import shutil
import time
from pathlib import Path

from app.config import settings

logger = logging.getLogger(__name__)


def _prune_tree(root: Path, max_age_seconds: float) -> int:
    if not root.exists():
        return 0
    cutoff = time.time() - max_age_seconds
    removed = 0
    for item in root.iterdir():
        try:
            if item.stat().st_mtime >= cutoff:
                continue
            if item.is_dir():
                shutil.rmtree(item, ignore_errors=True)
            else:
                item.unlink(missing_ok=True)
            removed += 1
        except OSError:
            continue
    return removed


async def cleanup_once() -> dict[str, int]:
    result = {
        "temp_removed": _prune_tree(settings.temp_dir, settings.temp_ttl_minutes * 60),
        "media_removed": _prune_tree(settings.media_dir, settings.media_ttl_hours * 3600),
        "cache_removed": _prune_tree(settings.cache_dir, settings.media_ttl_hours * 3600),
    }
    if any(result.values()):
        logger.info("Cleaned expired media: %s", result)
    return result


async def cleanup_loop() -> None:
    while True:
        try:
            await cleanup_once()
        except Exception:
            logger.exception("Background cleanup failed")
        try:
            await asyncio.sleep(300)
        except asyncio.CancelledError:
            raise


def start_cleanup_task() -> asyncio.Task:
    return asyncio.create_task(cleanup_loop(), name="soundstick-cleanup")


async def stop_task(task: asyncio.Task | None) -> None:
    if task is None:
        return
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task

