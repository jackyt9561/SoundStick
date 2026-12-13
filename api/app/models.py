from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

Language = Literal["zh-TW", "en", "auto"]
Mode = Literal["ai_generate", "web_search"]
CropMode = Literal["center_crop", "fit_pad"]
MotionPreset = Literal["pop", "zoom", "shake"]


class PlanRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=280)
    language: Language = "auto"

    @field_validator("prompt")
    @classmethod
    def clean_prompt(cls, value: str) -> str:
        value = " ".join(value.split()).strip()
        if not value:
            raise ValueError("Prompt cannot be empty")
        return value


class PlanResponse(BaseModel):
    recommended_mode: Mode
    visual_prompt: str
    caption_text: str
    speech_script: str
    sfx_keyword: str
    search_queries: list[str]


class GenerateAIRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=280)
    caption_text: str | None = Field(default=None, max_length=24)
    voice_style: str = Field(default="cute", max_length=24)
    motion_preset: MotionPreset = "pop"
    include_caption: bool = True
    language: Language = "auto"

    @field_validator("prompt")
    @classmethod
    def clean_prompt(cls, value: str) -> str:
        value = " ".join(value.split()).strip()
        if not value:
            raise ValueError("Prompt cannot be empty")
        return value

    @field_validator("caption_text")
    @classmethod
    def clean_caption(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split()).strip()
        return value or None


class SearchClipsRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=280)
    queries: list[str] | None = Field(default=None, max_length=6)
    limit: int = Field(default=8, ge=2, le=20)
    language: Language = "auto"

    @field_validator("prompt")
    @classmethod
    def clean_prompt(cls, value: str) -> str:
        value = " ".join(value.split()).strip()
        if not value:
            raise ValueError("Prompt cannot be empty")
        return value


class ClipCandidate(BaseModel):
    id: str
    source: Literal["youtube", "meme_db"]
    title: str
    thumbnail_url: str
    preview_url: str
    duration_sec: float
    suggested_start_sec: float
    suggested_end_sec: float
    preview_duration_sec: float | None = None
    source_url: str | None = None
    attribution: str | None = None


class SearchClipsResponse(BaseModel):
    queries_used: list[str]
    candidates: list[ClipCandidate]
    providers_used: list[str] = []
    is_mock: bool = False


class GenerateFromClipRequest(BaseModel):
    candidate_id: str = Field(min_length=1, max_length=120)
    source_url: str = Field(min_length=1, max_length=2048)
    start_sec: float = Field(ge=0, le=480)
    duration_sec: float = Field(ge=1, le=5)
    crop_mode: CropMode = "center_crop"
    caption_text: str | None = Field(default=None, max_length=24)

    @field_validator("caption_text")
    @classmethod
    def clean_caption(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split()).strip()
        return value or None


class JobCreated(BaseModel):
    job_id: str


class JobPublic(BaseModel):
    job_id: str
    status: Literal["queued", "processing", "completed", "failed"]
    step: str
    progress: int = Field(ge=0, le=100)
    result_url: str | None = None
    file_size_kb: int | None = None
    duration_sec: float | None = None
    error: str | None = None
    spec: dict | None = None
    caption_text: str | None = None
    source: str | None = None
    kind: str | None = None
    created_at: str | None = None

