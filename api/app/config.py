from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

API_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = API_DIR.parent

load_dotenv(REPO_DIR / ".env")
load_dotenv(API_DIR / ".env", override=False)


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def _csv(name: str, default: str) -> tuple[str, ...]:
    return tuple(part.strip().lower() for part in os.getenv(name, default).split(",") if part.strip())


@dataclass(frozen=True)
class Settings:
    app_name: str = "SoundStick API"
    mock_ai: bool = field(default_factory=lambda: _bool("MOCK_AI", True))
    search_mode: str = field(default_factory=lambda: os.getenv("SEARCH_MODE", "mock" if _bool("MOCK_AI", True) else "live").lower())

    llm_provider: str = field(default_factory=lambda: os.getenv("LLM_PROVIDER", "auto").lower())
    image_provider: str = field(default_factory=lambda: os.getenv("IMAGE_PROVIDER", "auto").lower())
    audio_provider: str = field(default_factory=lambda: os.getenv("AUDIO_PROVIDER", "auto").lower())
    motion_provider: str = field(default_factory=lambda: os.getenv("MOTION_PROVIDER", "none").lower())

    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    gemini_llm_model: str = field(default_factory=lambda: os.getenv("GEMINI_LLM_MODEL", "gemini-2.5-flash"))
    gemini_image_model: str = field(default_factory=lambda: os.getenv("GEMINI_IMAGE_MODEL", "imagen-4.0-generate-001"))
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", "").strip())
    openai_llm_model: str = field(default_factory=lambda: os.getenv("OPENAI_LLM_MODEL", "gpt-4o-mini"))
    openai_image_model: str = field(default_factory=lambda: os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1"))
    openai_tts_model: str = field(default_factory=lambda: os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts"))
    elevenlabs_api_key: str = field(default_factory=lambda: os.getenv("ELEVENLABS_API_KEY", "").strip())
    elevenlabs_voice_id: str = field(
        default_factory=lambda: os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM").strip()
    )
    elevenlabs_tts_model: str = field(
        default_factory=lambda: os.getenv("ELEVENLABS_TTS_MODEL", "eleven_multilingual_v2").strip()
    )
    freesound_api_key: str = field(default_factory=lambda: os.getenv("FREESOUND_API_KEY", "").strip())
    tenor_api_key: str = field(default_factory=lambda: os.getenv("TENOR_API_KEY", "").strip())

    motion_api_url: str = field(default_factory=lambda: os.getenv("MOTION_API_URL", "").strip())
    motion_api_key: str = field(default_factory=lambda: os.getenv("MOTION_API_KEY", "").strip())
    motion_model: str = field(default_factory=lambda: os.getenv("MOTION_MODEL", "i2v-v1"))
    motion_poll_seconds: int = field(default_factory=lambda: _int("MOTION_POLL_SECONDS", 120))

    data_dir: Path = field(default_factory=lambda: Path(os.getenv("DATA_DIR", str(API_DIR / "data"))).resolve())
    media_dir: Path = field(default_factory=lambda: Path(os.getenv("MEDIA_DIR", str(API_DIR / "data" / "media"))).resolve())
    temp_dir: Path = field(default_factory=lambda: Path(os.getenv("TEMP_DIR", str(API_DIR / "data" / "tmp"))).resolve())
    cache_dir: Path = field(default_factory=lambda: Path(os.getenv("CACHE_DIR", str(API_DIR / "data" / "cache"))).resolve())
    jobs_db: Path = field(default_factory=lambda: Path(os.getenv("JOBS_DB", str(API_DIR / "data" / "jobs.db"))).resolve())

    target_size_kb: int = field(default_factory=lambda: _int("TARGET_SIZE_KB", 480))
    max_concurrent_jobs: int = field(default_factory=lambda: _int("MAX_CONCURRENT_JOBS", 1))
    max_download_mb: int = field(default_factory=lambda: _int("MAX_DOWNLOAD_MB", 30))
    ytdlp_timeout: int = field(default_factory=lambda: _int("YTDLP_TIMEOUT", 60))
    ytdlp_cookies_file: str = field(default_factory=lambda: os.getenv("YTDLP_COOKIES_FILE", "").strip())
    ytdlp_cookies_from_browser: str = field(
        default_factory=lambda: os.getenv("YTDLP_COOKIES_FROM_BROWSER", "").strip()
    )
    ytdlp_js_runtime: str = field(default_factory=lambda: os.getenv("YTDLP_JS_RUNTIME", "node").strip())
    ffmpeg_timeout: int = field(default_factory=lambda: _int("FFMPEG_TIMEOUT", 30))
    temp_ttl_minutes: int = field(default_factory=lambda: _int("TEMP_TTL_MINUTES", 30))
    media_ttl_hours: int = field(default_factory=lambda: _int("MEDIA_TTL_HOURS", 24))
    trust_proxy: bool = field(default_factory=lambda: _bool("TRUST_PROXY", False))
    caption_font: str = field(default_factory=lambda: os.getenv("CAPTION_FONT", "").strip())
    allowed_source_domains: tuple[str, ...] = field(
        default_factory=lambda: _csv(
            "ALLOWED_SOURCE_DOMAINS",
            "youtube.com,youtu.be,googlevideo.com,ytimg.com,tenor.com,giphy.com,"
            "media.tenor.com,media.giphy.com,cdn.tenor.com,archive.org,cdn.freesound.org",
        )
    )
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: _csv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001,"
            "https://jackyt9561.github.io",
        )
    )

    def ensure_dirs(self) -> None:
        for path in (self.data_dir, self.media_dir, self.temp_dir, self.cache_dir):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
