from __future__ import annotations

import asyncio
from pathlib import Path

from app.config import settings
from app.providers.audio_provider import SAMPLE_RATE, _tone, _write_wav
from app.providers.image_provider import render_mock_illustration
from app.services.media_packager import _run, ffmpeg_bin, render_caption_png

MOCK_CLIPS: dict[str, dict[str, object]] = {
    "overtime": {
        "title": "加班地獄：老闆的愛",
        "subtitle": "又加班？",
        "prompt": "exhausted office worker overtime deadline boss",
        "accent": "#C8FF4D",
    },
    "coffee": {
        "title": "咖啡續命：第三杯",
        "subtitle": "續命一下",
        "prompt": "coffee caffeine latte cozy",
        "accent": "#F0A85A",
    },
    "soul": {
        "title": "靈魂出竅：會議中",
        "subtitle": "我先走了",
        "prompt": "boring meeting soul leaving body tired",
        "accent": "#AEB6FF",
    },
    "wallet": {
        "title": "錢包警報：月底版",
        "subtitle": "錢包好薄",
        "prompt": "broke wallet empty money sad funny",
        "accent": "#5FE0C4",
    },
    "monday": {
        "title": "星期一：不想起床",
        "subtitle": "再睡五分",
        "prompt": "monday morning sleepy alarm bed",
        "accent": "#FF8EAE",
    },
    "rude": {
        "title": "你禮貌嗎：經典反應",
        "subtitle": "你禮貌嗎",
        "prompt": "angry rude reaction excuse me annoyed",
        "accent": "#FF7A59",
    },
}

_locks: dict[str, asyncio.Lock] = {}
_render_semaphore: asyncio.Semaphore | None = None


def _lock_for(key: str) -> asyncio.Lock:
    if key not in _locks:
        _locks[key] = asyncio.Lock()
    return _locks[key]


def _lock_for_thumb(key: str) -> asyncio.Lock:
    lock_key = f"{key}:thumb"
    if lock_key not in _locks:
        _locks[lock_key] = asyncio.Lock()
    return _locks[lock_key]


def _render_gate() -> asyncio.Semaphore:
    global _render_semaphore
    if _render_semaphore is None:
        _render_semaphore = asyncio.Semaphore(1)
    return _render_semaphore


def _make_bed(path: Path, duration: float, accent_note: int) -> Path:
    samples = [0.0] * int(duration * SAMPLE_RATE)
    bars = int(duration / 0.5)
    for bar in range(bars):
        start = bar * 0.5
        base = 92 if bar % 4 else 110
        _tone(samples, start, 0.32, base, 0.10, glide=-12)
        if bar % 2 == 0:
            _tone(samples, start + 0.25, 0.12, 620 + accent_note, 0.035, glide=-95)
        for tick in (0, 0.25):
            _tone(samples, start + tick, 0.028, 1800, 0.018, glide=-400)
    return _write_wav(path, samples)


async def ensure_mock_thumbnail(key: str) -> Path:
    if key not in MOCK_CLIPS:
        raise KeyError("Unknown demo clip")
    cache = settings.cache_dir / "mock"
    cache.mkdir(parents=True, exist_ok=True)
    image_path = cache / f"{key}.png"
    thumb = cache / f"{key}.jpg"
    async with _lock_for_thumb(key):
        if thumb.exists() and thumb.stat().st_size > 1000:
            return thumb
        async with _render_gate():
            if not image_path.exists():
                render_mock_illustration(str(MOCK_CLIPS[key]["prompt"]), image_path)
            from PIL import Image, ImageOps

            with Image.open(image_path) as img:
                ImageOps.fit(img.convert("RGB"), (512, 512)).save(thumb, "JPEG", quality=86)
    return thumb


async def ensure_mock_clip(key: str) -> tuple[Path, Path]:
    if key not in MOCK_CLIPS:
        raise KeyError("Unknown demo clip")
    spec = MOCK_CLIPS[key]
    cache = settings.cache_dir / "mock"
    cache.mkdir(parents=True, exist_ok=True)
    video = cache / f"{key}.mp4"
    thumb = cache / f"{key}.jpg"
    await ensure_mock_thumbnail(key)
    async with _lock_for(key):
        if video.exists() and thumb.exists() and video.stat().st_size > 1000:
            return video, thumb
        async with _render_gate():
            image_path = cache / f"{key}.png"
            if not image_path.exists():
                render_mock_illustration(str(spec["prompt"]), image_path)
            caption_path = render_caption_png(str(spec["subtitle"]), cache / f"{key}-caption.png", accent=str(spec["accent"]))
            audio_path = _make_bed(cache / f"{key}.wav", 10.0, list(MOCK_CLIPS).index(key) * 23)
            frames = 10 * 24
            filter_complex = (
                "[0:v]scale=1024:1024:force_original_aspect_ratio=increase,crop=1024:1024,"
                f"zoompan=z='1.02+0.035*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={frames}:s=512x512:fps=24[base];"
                "[2:v]format=rgba,fps=24,scale=512:512,trim=duration=10,setpts=PTS-STARTPTS[cap];"
                "[base][cap]overlay=0:0:format=auto:shortest=1[v]"
            )
            args = [
                ffmpeg_bin(),
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(image_path),
                "-i",
                str(audio_path),
                "-loop",
                "1",
                "-framerate",
                "24",
                "-i",
                str(caption_path),
                "-filter_complex",
                filter_complex,
                "-map",
                "[v]",
                "-map",
                "1:a:0",
                "-t",
                "10",
                "-c:v",
                "libx264",
                "-profile:v",
                "baseline",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "24",
                "-preset",
                "veryfast",
                "-r",
                "24",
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
                str(video),
            ]
            code, _, stderr = await _run(args, settings.ffmpeg_timeout)
            if code != 0:
                raise RuntimeError(f"Demo clip generation failed: {stderr[-500:]}")
        return video, thumb


def make_mock_queries(prompt: str) -> list[str]:
    if any("\u4e00" <= char <= "\u9fff" for char in prompt):
        return [f"{prompt} 迷因", f"{prompt} 反應 影片", f"{prompt} short meme"]
    return [f"{prompt} meme", f"{prompt} reaction short", f"{prompt} funny clip"]


def ordered_mock_keys(prompt: str) -> list[str]:
    lowered = prompt.lower()
    priority: list[str] = []
    if any(word in lowered for word in ("加班", "老闆", "工作", "overtime", "boss", "work")):
        priority.append("overtime")
    if any(word in lowered for word in ("咖啡", "coffee", "累", "tired")):
        priority.append("coffee")
    if any(word in lowered for word in ("錢", "窮", "money", "broke", "wallet")):
        priority.append("wallet")
    if any(word in lowered for word in ("睡", "起床", "sleep", "monday", "wake")):
        priority.append("monday")
    if any(word in lowered for word in ("氣", "禮貌", "angry", "rude", "煩")):
        priority.append("rude")
    if any(word in lowered for word in ("會", "meeting", "靈魂", "soul")):
        priority.append("soul")
    for key in MOCK_CLIPS:
        if key not in priority:
            priority.append(key)
    return priority


async def warm_mock_library(include_clips: bool = False) -> None:
    for key in MOCK_CLIPS:
        try:
            if include_clips:
                await ensure_mock_clip(key)
            else:
                await ensure_mock_thumbnail(key)
        except Exception:
            pass
