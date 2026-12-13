from __future__ import annotations

import asyncio
import logging
import shutil
from contextlib import asynccontextmanager
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings
from app.job_store import JobStore, new_job_id, public_job
from app.models import (
    GenerateAIRequest,
    GenerateFromClipRequest,
    JobCreated,
    PlanRequest,
    PlanResponse,
    SearchClipsRequest,
    SearchClipsResponse,
)
from app.providers.llm_provider import llm_provider
from app.rate_limit import RateLimitMiddleware
from app.security import UnsafeURLError, safe_media_filename, validate_source_url
from app.services.cleanup import start_cleanup_task, stop_task
from app.services.clip_search import (
    ensure_preview,
    ensure_thumbnail,
    registry,
    search_clips,
)
from app.services.job_manager import ClipJobPayload, JobManager
from app.services.mock_media import warm_mock_library

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("soundstick")

store = JobStore(str(settings.jobs_db))
manager = JobManager(store)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await store.init()
    cleanup_task = start_cleanup_task()
    app.state.cleanup_task = cleanup_task
    if settings.search_mode in {"mock", "hybrid"}:
        asyncio.create_task(warm_mock_library(), name="soundstick-demo-warmup")
    logger.info(
        "SoundStick API ready | mock_ai=%s search_mode=%s ffmpeg=%s",
        settings.mock_ai,
        settings.search_mode,
        shutil.which("ffmpeg"),
    )
    try:
        yield
    finally:
        await stop_task(cleanup_task)


app = FastAPI(
    title="SoundStick API",
    description="WhatsApp audio sticker AI generator and web clip packager",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(RateLimitMiddleware)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        return response


app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Range"],
    expose_headers=["Content-Length", "Content-Range", "Accept-Ranges", "Content-Disposition"],
)


@app.exception_handler(UnsafeURLError)
async def unsafe_url_handler(_: Request, exc: UnsafeURLError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled request error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "伺服器暫時無法處理這個請求，請再試一次。"})


@app.get("/api/health")
async def health() -> dict:
    return {
        "ok": True,
        "mock_ai": settings.mock_ai,
        "search_mode": settings.search_mode,
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "ffprobe": bool(shutil.which("ffprobe")),
        "limits": {
            "size_kb": settings.target_size_kb,
            "duration_sec": [1, 5],
            "resolution": "512x512",
        },
    }


@app.post("/api/plan", response_model=PlanResponse)
async def plan(request: PlanRequest) -> PlanResponse:
    return await llm_provider.plan(request.prompt, request.language)


@app.post("/api/generate/ai", response_model=JobCreated, status_code=202)
async def generate_ai(request: GenerateAIRequest) -> JobCreated:
    job_id = new_job_id()
    await store.create(
        job_id,
        "ai_generate",
        meta={
            "prompt": request.prompt,
            "caption_text": request.caption_text,
            "voice_style": request.voice_style,
            "motion_preset": request.motion_preset,
        },
    )
    manager.schedule_ai(job_id, request)
    return JobCreated(job_id=job_id)


@app.post("/api/search/clips", response_model=SearchClipsResponse)
async def find_clips(request: SearchClipsRequest) -> SearchClipsResponse:
    candidates, queries, providers, is_mock = await search_clips(
        request.prompt,
        request.queries,
        request.limit,
    )
    return SearchClipsResponse(
        queries_used=queries,
        candidates=candidates,
        providers_used=providers,
        is_mock=is_mock,
    )


@app.post("/api/generate/from-clip", response_model=JobCreated, status_code=202)
async def generate_from_clip(request: GenerateFromClipRequest) -> JobCreated:
    record = registry.get(request.candidate_id)
    if record is not None:
        if request.source_url != record.source_url:
            raise HTTPException(status_code=400, detail="片段來源與候選資料不一致。")
        if request.start_sec + request.duration_sec > record.candidate.duration_sec + 0.35:
            raise HTTPException(status_code=422, detail="選取範圍超出片段長度。")
        if record.kind == "mock":
            if not request.source_url.startswith("soundstick://mock/"):
                raise HTTPException(status_code=400, detail="無效的示範片段來源。")
        else:
            await validate_source_url(request.source_url)
    else:
        if request.source_url.startswith("soundstick://"):
            raise HTTPException(status_code=404, detail="找不到這個示範片段，請重新搜尋。")
        await validate_source_url(request.source_url)

    job_id = new_job_id()
    await store.create(
        job_id,
        "web_clip",
        meta={
            "candidate_id": request.candidate_id,
            "start_sec": request.start_sec,
            "duration_sec": request.duration_sec,
            "caption_text": request.caption_text,
            "source": "web_clip",
        },
    )
    manager.schedule_clip(job_id, ClipJobPayload(request=request, record=record))
    return JobCreated(job_id=job_id)


@app.get("/api/jobs/{job_id}")
async def get_job(job_id: str) -> dict:
    row = await store.get(job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="找不到這個任務。")
    return public_job(row)


@app.get("/api/media/{file_name}")
async def get_media(file_name: str, download: bool = Query(default=False)):
    if not safe_media_filename(file_name):
        raise HTTPException(status_code=404, detail="找不到這個檔案。")
    path = settings.media_dir / file_name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="檔案已過期，請重新生成。")
    disposition = "attachment" if download else "inline"
    headers = {
        "Content-Disposition": f'{disposition}; filename="{quote(file_name)}"',
        "Cache-Control": "private, max-age=3600",
        "Accept-Ranges": "bytes",
    }
    return FileResponse(path, media_type="video/mp4", headers=headers)


@app.get("/api/clips/{candidate_id}/preview")
async def clip_preview(candidate_id: str):
    try:
        path, record = await ensure_preview(candidate_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="找不到這個候選片段。") from None
    except Exception as exc:
        logger.warning("Preview failed for %s: %s", candidate_id, exc)
        raise HTTPException(status_code=502, detail="這個候選片段暫時無法預覽，仍可嘗試直接製作。") from None
    if path is None:
        return RedirectResponse(record.candidate.preview_url, status_code=307)
    return FileResponse(
        path,
        media_type="video/mp4",
        headers={"Cache-Control": "public, max-age=3600", "Accept-Ranges": "bytes"},
    )


@app.get("/api/clips/{candidate_id}/thumbnail")
async def clip_thumbnail(candidate_id: str):
    try:
        path = await ensure_thumbnail(candidate_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="找不到縮圖。") from None
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/")
async def root() -> dict:
    return {"name": "SoundStick API", "docs": "/docs", "health": "/api/health"}
