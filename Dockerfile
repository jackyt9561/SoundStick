# SoundStick media API — single-container deployment for Render/Railway/etc.
FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Debian's FFmpeg build includes libx264 and AAC support.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN ffprobe -version >/dev/null 2>&1 \
    && ffmpeg -hide_banner -version 2>&1 | grep -q libx264

WORKDIR /app

COPY api/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY api/app ./app
COPY api/assets ./assets

RUN mkdir -p /app/data \
    && useradd --create-home --shell /bin/sh appuser \
    && chown -R appuser:appuser /app

USER appuser

ENV DATA_DIR=/app/data \
    MEDIA_DIR=/app/data/media \
    TEMP_DIR=/app/data/tmp \
    CACHE_DIR=/app/data/cache \
    JOBS_DB=/app/data/jobs.db \
    CAPTION_FONT=/app/assets/fonts/NotoSansTC-Bold.otf

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
