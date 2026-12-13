from __future__ import annotations

import asyncio
import glob
import json
import logging
import shutil
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

import httpx

from app.config import settings
from app.models import ClipCandidate
from app.providers.llm_provider import LLMProvider, llm_provider
from app.security import UnsafeURLError, validate_source_url
from app.services import mock_media
from app.services.media_packager import _run, ffmpeg_bin, has_audio_stream

logger = logging.getLogger(__name__)


@dataclass
class CandidateRecord:
    candidate: ClipCandidate
    source_url: str
    kind: str
    preview_path: Path | None = None
    local_key: str | None = None
    extra: dict = field(default_factory=dict)

    def public(self) -> ClipCandidate:
        return self.candidate


class CandidateRegistry:
    """Process-local candidate metadata cache.

    The MVP runs one uvicorn worker. The interface is intentionally simple to
    replace with Redis when horizontal scaling is needed.
    """

    def __init__(self) -> None:
        self._items: dict[str, CandidateRecord] = {}
        self._lock = asyncio.Lock()
        self._preview_locks: dict[str, asyncio.Lock] = {}

    async def add(self, record: CandidateRecord) -> None:
        async with self._lock:
            self._items[record.candidate.id] = record

    def get(self, candidate_id: str) -> CandidateRecord | None:
        return self._items.get(candidate_id)

    def preview_lock(self, candidate_id: str) -> asyncio.Lock:
        if candidate_id not in self._preview_locks:
            self._preview_locks[candidate_id] = asyncio.Lock()
        return self._preview_locks[candidate_id]

    def clear(self) -> None:
        self._items.clear()


registry = CandidateRegistry()


def _clip_id(source: str, raw: str) -> str:
    token = "".join(char for char in raw if char.isalnum() or char in "_-")[:36]
    return f"{source}_{token}_{uuid.uuid4().hex[:6]}"


def _suggest_window(duration: float) -> tuple[float, float]:
    duration = max(1.0, duration)
    if duration <= 3.5:
        return 0.0, min(3.0, duration)
    start = min(max(duration * 0.12, 0.4), max(duration - 3.4, 0.0))
    return round(start, 2), round(min(start + 3.2, duration), 2)


async def _run_ytdlp(args: list[str], timeout: int) -> tuple[int, str, str]:
    common = ["--no-warnings", "--no-progress"]
    if settings.ytdlp_js_runtime and shutil.which(settings.ytdlp_js_runtime):
        common += ["--js-runtimes", settings.ytdlp_js_runtime]
    if settings.ytdlp_cookies_file:
        common += ["--cookies", settings.ytdlp_cookies_file]
    elif settings.ytdlp_cookies_from_browser:
        common += ["--cookies-from-browser", settings.ytdlp_cookies_from_browser]
    return await _run([sys.executable, "-m", "yt_dlp", *common, *args], timeout)


async def search_youtube(query: str, per_query: int = 4) -> list[CandidateRecord]:
    args = [
        "--flat-playlist",
        "--dump-single-json",
        "--socket-timeout",
        "12",
        "--extractor-args",
        "youtube:player_client=android,web",
        f"ytsearch{per_query}:{query}",
    ]
    try:
        code, stdout, stderr = await _run_ytdlp(args, 30)
    except Exception as exc:
        logger.warning("YouTube search failed for %r: %s", query, exc)
        return []
    if code != 0:
        logger.warning("YouTube search exited %s: %s", code, stderr[-300:])
        return []
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError:
        logger.warning("YouTube search returned invalid JSON")
        return []
    entries = data.get("entries") or []
    records: list[CandidateRecord] = []
    for entry in entries:
        video_id = entry.get("id")
        if not video_id:
            continue
        duration = float(entry.get("duration") or 0)
        if duration < 2 or duration > 300:
            continue
        if entry.get("live_status") in {"is_live", "is_upcoming"}:
            continue
        title = (entry.get("title") or "YouTube clip").strip()
        start, end = _suggest_window(duration)
        candidate_id = _clip_id("yt", str(video_id))
        candidate = ClipCandidate(
            id=candidate_id,
            source="youtube",
            title=title[:120],
            thumbnail_url=f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
            preview_url=f"/api/clips/{candidate_id}/preview",
            duration_sec=round(duration, 2),
            suggested_start_sec=start,
            suggested_end_sec=end,
            preview_duration_sec=min(duration, 12.0),
            source_url=f"https://www.youtube.com/watch?v={video_id}",
            attribution="YouTube",
        )
        records.append(
            CandidateRecord(
                candidate=candidate,
                source_url=candidate.source_url or "",
                kind="youtube",
                extra={"video_id": video_id},
            )
        )
    return records


async def search_tenor(query: str, limit: int = 4) -> list[CandidateRecord]:
    if not settings.tenor_api_key:
        return []
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(
                "https://tenor.googleapis.com/v2/search",
                params={
                    "q": query,
                    "key": settings.tenor_api_key,
                    "limit": min(limit, 8),
                    "media_filter": "mp4,tinygif",
                    "contentfilter": "high",
                    "locale": "zh_TW",
                },
            )
            response.raise_for_status()
            data = response.json()
    except Exception as exc:
        logger.warning("Tenor search failed: %s", exc)
        return []
    records: list[CandidateRecord] = []
    for item in data.get("results") or []:
        formats = item.get("media_formats") or {}
        mp4 = formats.get("mp4") or formats.get("tinygif")
        if not mp4 or not mp4.get("url"):
            continue
        duration = float(mp4.get("duration") or 0)
        if duration <= 0.5 or duration > 60:
            continue
        source_url = str(mp4["url"])
        try:
            await validate_source_url(source_url)
        except UnsafeURLError:
            continue
        thumbnail = (formats.get("tinygif") or {}).get("url") or source_url
        start, end = _suggest_window(duration)
        candidate_id = _clip_id("tenor", str(item.get("id") or uuid.uuid4().hex))
        candidate = ClipCandidate(
            id=candidate_id,
            source="meme_db",
            title=(item.get("content_description") or item.get("title") or "Meme clip")[:120],
            thumbnail_url=str(thumbnail),
            preview_url=source_url,
            duration_sec=round(duration, 2),
            suggested_start_sec=start,
            suggested_end_sec=end,
            preview_duration_sec=round(duration, 2),
            source_url=source_url,
            attribution="Tenor",
        )
        records.append(
            CandidateRecord(
                candidate=candidate,
                source_url=source_url,
                kind="tenor",
            )
        )
    return records


async def search_mock(prompt: str, limit: int) -> list[CandidateRecord]:
    records: list[CandidateRecord] = []
    for key in mock_media.ordered_mock_keys(prompt)[:limit]:
        spec = mock_media.MOCK_CLIPS[key]
        candidate_id = f"mock_{key}"
        candidate = ClipCandidate(
            id=candidate_id,
            source="meme_db",
            title=str(spec["title"]),
            thumbnail_url=f"/api/clips/{candidate_id}/thumbnail",
            preview_url=f"/api/clips/{candidate_id}/preview",
            duration_sec=10.0,
            suggested_start_sec=1.0,
            suggested_end_sec=4.0,
            preview_duration_sec=10.0,
            source_url=f"soundstick://mock/{key}",
            attribution="SoundStick demo library",
        )
        record = CandidateRecord(
            candidate=candidate,
            source_url=candidate.source_url or "",
            kind="mock",
            local_key=key,
        )
        await registry.add(record)
        records.append(record)
    return records


async def search_clips(
    prompt: str,
    queries: list[str] | None,
    limit: int,
    *,
    planner: LLMProvider = llm_provider,
) -> tuple[list[ClipCandidate], list[str], list[str], bool]:
    mode = settings.search_mode
    queries_used = [item.strip()[:100] for item in (queries or []) if item.strip()]
    if not queries_used:
        queries_used = await planner.expand_queries(prompt, "auto", limit=3)
    queries_used = queries_used[:3] or [prompt[:80]]

    if mode == "mock":
        records = await search_mock(prompt, limit)
        return [r.public() for r in records], queries_used, ["demo_library"], True

    jobs: list[asyncio.Future] = []
    provider_names: list[str] = []
    for query in queries_used:
        jobs.append(asyncio.create_task(search_youtube(query, per_query=max(2, min(4, limit // max(len(queries_used), 1) + 1)))))
        provider_names.append("youtube")
        if settings.tenor_api_key:
            jobs.append(asyncio.create_task(search_tenor(query, limit=3)))
            provider_names.append("tenor")
    grouped = await asyncio.gather(*jobs, return_exceptions=True)
    live_records: list[CandidateRecord] = []
    seen: set[str] = set()
    for group in grouped:
        if isinstance(group, Exception):
            logger.warning("Clip provider failed: %s", group)
            continue
        for record in group:
            key = f"{record.candidate.source}:{record.source_url}"
            if key in seen:
                continue
            seen.add(key)
            live_records.append(record)
    for record in live_records:
        await registry.add(record)

    if mode == "hybrid":
        extra = await search_mock(prompt, max(2, limit // 2))
        for record in extra:
            key = f"{record.candidate.source}:{record.source_url}"
            if key not in seen:
                seen.add(key)
                live_records.append(record)

    if not live_records:
        return [], queries_used, sorted(set(provider_names)), False
    providers = sorted(set(provider_names))
    if any(record.kind == "mock" for record in live_records):
        providers.append("demo_library")
    return [record.public() for record in live_records[:limit]], queries_used, providers, all(record.kind == "mock" for record in live_records)


async def _preview_from_youtube(record: CandidateRecord) -> Path:
    cache = settings.cache_dir / "previews"
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / f"{record.candidate.id}.mp4"
    if target.exists() and target.stat().st_size > 1000:
        return target
    async with registry.preview_lock(record.candidate.id):
        if target.exists() and target.stat().st_size > 1000:
            return target
        work = settings.temp_dir / f"preview_{record.candidate.id}"
        if work.exists():
            shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True, exist_ok=True)
        out_template = str(work / "source.%(ext)s")
        args = [
            "-f",
            "bv*[height<=480][ext=mp4]+ba[ext=m4a]/b[height<=480][ext=mp4]/b[height<=480]/b",
            "--merge-output-format",
            "mp4",
            "--download-sections",
            "*0-12",
            "--force-keyframes-at-cuts",
            "--max-filesize",
            "20M",
            "--no-playlist",
            "--socket-timeout",
            "15",
            "-o",
            out_template,
            record.source_url,
        ]
        code, _, stderr = await _run_ytdlp(args, 60)
        source_files = [Path(item) for item in glob.glob(str(work / "source.*")) if not item.endswith(".part")]
        if code != 0 or not source_files:
            shutil.rmtree(work, ignore_errors=True)
            raise RuntimeError(f"Could not load this YouTube preview: {stderr[-300:]}")
        source = max(source_files, key=lambda path: path.stat().st_size)
        has_audio = await has_audio_stream(source)
        inputs = ["-i", str(source)]
        if not has_audio:
            inputs += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
        audio_map = "0:a:0" if has_audio else "1:a:0"
        ffmpeg_args = [
            ffmpeg_bin(),
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            *inputs,
            "-t",
            "12",
            "-vf",
            "crop='min(iw,ih)':'min(iw,ih)',scale=512:512:flags=lanczos,fps=24,setsar=1",
            "-map",
            "0:v:0",
            "-map",
            audio_map,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "28",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-b:a",
            "96k",
            "-movflags",
            "+faststart",
            str(target),
        ]
        code, _, stderr = await _run(ffmpeg_args, 45)
        shutil.rmtree(work, ignore_errors=True)
        if code != 0 or not target.exists():
            raise RuntimeError(f"Could not prepare this preview: {stderr[-300:]}")
        return target


async def ensure_preview(candidate_id: str) -> tuple[Path | None, CandidateRecord]:
    record = registry.get(candidate_id)
    if record is None:
        raise KeyError("Candidate not found")
    if record.kind == "mock":
        if record.local_key is None:
            raise KeyError("Invalid demo candidate")
        video, _ = await mock_media.ensure_mock_clip(record.local_key)
        return video, record
    if record.kind == "youtube":
        return await _preview_from_youtube(record), record
    return None, record


async def ensure_thumbnail(candidate_id: str) -> Path:
    record = registry.get(candidate_id)
    if record is None or record.kind != "mock" or record.local_key is None:
        raise KeyError("Thumbnail not found")
    return await mock_media.ensure_mock_thumbnail(record.local_key)


async def _download_direct(url: str, destination: Path) -> Path:
    current = url
    async with httpx.AsyncClient(timeout=60, follow_redirects=False) as client:
        for _ in range(6):
            await validate_source_url(current)
            async with client.stream("GET", current) as response:
                if response.status_code in {301, 302, 303, 307, 308}:
                    location = response.headers.get("location")
                    if not location:
                        raise RuntimeError("Media redirect had no target")
                    current = str(response.url.join(location))
                    continue
                response.raise_for_status()
                total = 0
                with destination.open("wb") as handle:
                    async for chunk in response.aiter_bytes():
                        total += len(chunk)
                        if total > settings.max_download_mb * 1024 * 1024:
                            raise RuntimeError("Clip exceeded the 30 MB download limit")
                        handle.write(chunk)
                return destination
    raise RuntimeError("Too many media redirects")


async def download_clip(record: CandidateRecord | None, source_url: str, start: float, duration: float, work_dir: Path) -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    effective_url = record.source_url if record is not None else source_url
    parsed_source = urlparse(effective_url)
    is_youtube = (
        record.kind == "youtube"
        if record is not None
        else parsed_source.hostname is not None
        and (
            parsed_source.hostname.lower() in {"youtu.be", "www.youtube.com", "youtube.com", "m.youtube.com"}
            or parsed_source.hostname.lower().endswith(".youtube.com")
        )
    )
    if record and record.kind == "mock":
        if record.local_key is None:
            raise RuntimeError("Invalid demo clip")
        source, _ = await mock_media.ensure_mock_clip(record.local_key)
        target = work_dir / "source.mp4"
        shutil.copy2(source, target)
        return target
    if is_youtube:
        end = start + duration
        args = [
            "-f",
            "bv*[height<=720][ext=mp4]+ba[ext=m4a]/b[height<=720][ext=mp4]/b[height<=720]/b",
            "--merge-output-format",
            "mp4",
            "--download-sections",
            f"*{max(0.0, start):.3f}-{end:.3f}",
            "--force-keyframes-at-cuts",
            "--max-filesize",
            f"{settings.max_download_mb}M",
            "--no-playlist",
            "--socket-timeout",
            "15",
            "--retries",
            "2",
            "-o",
            str(work_dir / "source.%(ext)s"),
            effective_url,
        ]
        code, _, stderr = await _run_ytdlp(args, settings.ytdlp_timeout)
        files = [Path(item) for item in glob.glob(str(work_dir / "source.*")) if not item.endswith(".part")]
        if code != 0 or not files:
            raise RuntimeError(f"Clip download failed: {stderr[-400:]}")
        return max(files, key=lambda path: path.stat().st_size)
    if urlparse(source_url).scheme not in {"http", "https"}:
        raise RuntimeError("Unsupported clip source")
    destination = work_dir / "source.mp4"
    await _download_direct(source_url, destination)
    return destination
