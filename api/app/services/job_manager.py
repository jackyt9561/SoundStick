from __future__ import annotations

import asyncio
import json
import logging
import math
import shutil
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable

from app.config import settings
from app.job_store import JobStore
from app.models import GenerateAIRequest, GenerateFromClipRequest
from app.providers.audio_provider import audio_provider
from app.providers.image_provider import image_provider
from app.providers.llm_provider import detect_language, llm_provider
from app.providers.motion_provider import motion_provider
from app.services import media_packager
from app.services.clip_search import CandidateRecord, download_clip

logger = logging.getLogger(__name__)

UpdateFn = Callable[..., Awaitable[None]]


@dataclass
class JobOutput:
    path: Path
    caption_text: str | None
    source: str
    providers: dict[str, Any] = field(default_factory=dict)


@dataclass
class ClipJobPayload:
    request: GenerateFromClipRequest
    record: CandidateRecord | None


class JobManager:
    """In-process async execution with a SQLite status store.

    Redis/Celery can replace this class without changing the API contract.
    """

    def __init__(self, store: JobStore) -> None:
        self.store = store
        self.semaphore = asyncio.Semaphore(max(1, settings.max_concurrent_jobs))
        self.tasks: set[asyncio.Task] = set()

    def schedule_ai(self, job_id: str, request: GenerateAIRequest) -> None:
        task = asyncio.create_task(self._run_ai(job_id, request), name=f"ai-{job_id}")
        self._track(task)

    def schedule_clip(self, job_id: str, payload: ClipJobPayload) -> None:
        task = asyncio.create_task(self._run_clip(job_id, payload), name=f"clip-{job_id}")
        self._track(task)

    def _track(self, task: asyncio.Task) -> None:
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def _run_ai(self, job_id: str, request: GenerateAIRequest) -> None:
        await self._execute(job_id, lambda update: self._ai_pipeline(job_id, request, update))

    async def _run_clip(self, job_id: str, payload: ClipJobPayload) -> None:
        await self._execute(job_id, lambda update: self._clip_pipeline(job_id, payload, update))

    async def _execute(self, job_id: str, pipeline: Callable[[UpdateFn], Awaitable[JobOutput]]) -> None:
        async with self.semaphore:
            meta: dict[str, Any] = {}

            async def update(step: str, progress: int, **extra: Any) -> None:
                if extra:
                    meta.update(extra)
                await self.store.update(
                    job_id,
                    status="processing",
                    step=step,
                    progress=max(0, min(99, int(progress))),
                    meta_json=json.dumps(meta, ensure_ascii=False),
                )

            job_dir = settings.temp_dir / job_id
            try:
                await self.store.update(job_id, status="processing", step="starting", progress=3)
                output = await pipeline(update)
                file_id = f"sticker_{uuid.uuid4().hex[:16]}.mp4"
                media_path = settings.media_dir / file_id
                shutil.move(str(output.path), str(media_path))
                probe = await media_packager.probe_media(media_path)
                media_packager.assert_sticker_spec(probe)
                meta.update(
                    {
                        "caption_text": output.caption_text,
                        "source": output.source,
                        "providers": output.providers,
                        "spec": probe.as_spec(),
                    }
                )
                await self.store.update(
                    job_id,
                    status="completed",
                    step="done",
                    progress=100,
                    result_url=f"/api/media/{file_id}",
                    file_size_kb=int(math.ceil(probe.size_bytes / 1024)),
                    duration_sec=round(probe.duration, 2),
                    meta_json=json.dumps(meta, ensure_ascii=False),
                )
            except asyncio.CancelledError:
                await self.store.update(
                    job_id, status="failed", step="cancelled", progress=100, error="任務已取消"
                )
                raise
            except Exception as exc:
                logger.exception("Job %s failed", job_id)
                message = str(exc).strip() or exc.__class__.__name__
                await self.store.update(
                    job_id,
                    status="failed",
                    step="failed",
                    progress=100,
                    error=message[:500],
                    meta_json=json.dumps(meta, ensure_ascii=False),
                )
            finally:
                shutil.rmtree(job_dir, ignore_errors=True)

    async def _ai_pipeline(self, job_id: str, request: GenerateAIRequest, update: UpdateFn) -> JobOutput:
        work = settings.temp_dir / job_id
        work.mkdir(parents=True, exist_ok=True)
        await update("planning", 8)
        plan = await llm_provider.plan(request.prompt, request.language)
        language = detect_language(request.prompt, request.language)
        caption = request.caption_text or (plan.caption_text if request.include_caption else None)
        if caption:
            caption = " ".join(caption.split())[:24]
        await update(
            "planning",
            14,
            caption_text=caption,
            plan=plan.model_dump(),
        )

        await update("image", 32)
        image_path = await image_provider.generate(plan.visual_prompt, work / "sticker.png")

        await update("audio", 56)
        audio = await audio_provider.generate(
            plan.speech_script,
            language=language,
            voice_style=request.voice_style,
            sfx_keyword=plan.sfx_keyword,
            output_path=work / "audio.wav",
            temp_dir=work,
        )

        await update("motion", 74)
        duration = media_packager.clamp_duration(audio.duration)
        output_path = work / "sticker.mp4"
        if motion_provider.enabled:
            i2v_path = work / "i2v.mp4"
            generated = await motion_provider.animate(
                image_path,
                plan.visual_prompt,
                duration,
                i2v_path,
            )
            if generated is not None:
                await update("packaging", 86)
                probe = await media_packager.package_video_clip(
                    generated,
                    output_path,
                    start_sec=0.0,
                    duration_sec=duration,
                    caption_text=caption,
                    audio_override_path=audio.path,
                    work_dir=work,
                )
                return JobOutput(
                    path=output_path,
                    caption_text=caption,
                    source="ai_generate",
                    providers={
                        "llm": "remote",
                        "image": image_provider.vendor,
                        "motion": "i2v_http",
                        "voice": audio.voice_provider,
                        "sfx": audio.sfx_provider,
                    },
                )
        await update("packaging", 84)
        await media_packager.package_motion_sticker(
            image_path,
            audio.path,
            output_path,
            caption_text=caption,
            motion_preset=request.motion_preset,
            work_dir=work,
        )
        return JobOutput(
            path=output_path,
            caption_text=caption,
            source="ai_generate",
            providers={
                "llm": "mock" if llm_provider.mock else llm_provider.vendor,
                "image": "mock" if image_provider.mock else image_provider.vendor,
                "motion": request.motion_preset,
                "voice": audio.voice_provider,
                "sfx": audio.sfx_provider,
            },
        )

    async def _clip_pipeline(self, job_id: str, payload: ClipJobPayload, update: UpdateFn) -> JobOutput:
        work = settings.temp_dir / job_id
        work.mkdir(parents=True, exist_ok=True)
        request = payload.request
        await update("downloading", 16, caption_text=request.caption_text, source="web_clip")
        source_path = await download_clip(
            payload.record,
            request.source_url,
            request.start_sec,
            request.duration_sec,
            work,
        )
        source_probe = await media_packager.probe_media(source_path)
        available = max(1.0, source_probe.duration - min(request.start_sec, max(source_probe.duration - 1, 0)))
        duration = max(1.0, min(request.duration_sec, available, 5.0))
        audio_override = None
        sfx_provider = "source"
        if not source_probe.has_audio:
            await update("trimming", 42, caption_text=request.caption_text)
            audio_override = await audio_provider.generate_sfx(
                "vine boom",
                work / "clip_sfx.wav",
                work,
            )
            sfx_provider = "mock"
        await update("trimming", 54, caption_text=request.caption_text)
        await update("packaging", 82)
        output_path = work / "sticker.mp4"
        await media_packager.package_video_clip(
            source_path,
            output_path,
            start_sec=request.start_sec,
            duration_sec=duration,
            crop_mode=request.crop_mode,
            caption_text=request.caption_text,
            audio_override_path=audio_override,
            work_dir=work,
        )
        return JobOutput(
            path=output_path,
            caption_text=request.caption_text,
            source="web_clip",
            providers={
                "search": "web",
                "caption": "burned-in" if request.caption_text else "none",
                "audio": sfx_provider,
            },
        )
