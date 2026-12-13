# SoundStick

**一句話，變成一張會說話的 WhatsApp 貼圖。**

[![Deploy static app](https://github.com/jackyt9561/SoundStick/actions/workflows/pages.yml/badge.svg)](https://github.com/jackyt9561/SoundStick/actions/workflows/pages.yml)
[![Deploy API to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/jackyt9561/SoundStick)

SoundStick is a mobile-first web app that turns one sentence into a WhatsApp-ready audio sticker (`.mp4`, 512×512, H.264 + AAC, ≤480 KB). It offers two complete workflows:

1. **AI 直接生成** — plan a concept, generate a 1:1 sticker illustration, synthesize a voice line + SFX, animate it, and package it.
2. **全網搜片挑選** — expand the sentence into search queries, search YouTube + a meme source in parallel, preview candidates in a two-column grid, trim a 1–5 second moment with a dual-handle mobile scrubber, add a caption, and package it.

Both flows end in a simulated WhatsApp chat bubble with a tap-to-unmute speaker badge and `navigator.share({ files })` export.

![SoundStick mobile UI — input, clip search, trimmer, and WhatsApp preview](docs/screenshots/overview.jpg)

---

## Quick start

### Prerequisites

- Node.js 20+
- Python 3.11+
- FFmpeg + ffprobe on `PATH` (the packager calls them directly)

### One command

```bash
npm run dev
```

On the first run this automatically creates `.env`, a Python virtual environment, installs backend/frontend dependencies, then starts both services.

Open **http://localhost:3000**. The API docs are at **http://127.0.0.1:8000/docs**.

For a phone on the same Wi-Fi, use the LAN URL printed by `npm run dev` (e.g. `http://192.168.1.10:3000`). Next.js proxies `/api` to FastAPI, so one origin is enough.

> Windows PowerShell may block npm scripts depending on ExecutionPolicy. If so, use `npm.cmd run dev`, or run `powershell -ExecutionPolicy Bypass -File .\start.ps1`.

### Explicit setup

```bash
npm run setup
npm run dev
```

The default configuration is **zero-key demo mode**: `MOCK_AI=true`, `SEARCH_MODE=mock`. Everything — mock illustration, synthetic voice, SFX, FFmpeg animation, clip trimming, size guard, and WhatsApp packaging — is real and runs locally.

---

## Public hosting: GitHub Pages + Render

**GitHub Pages can only host static files.** It cannot run FastAPI, FFmpeg, yt-dlp, or the job queue. The repository therefore splits the public deployment:

- **GitHub Pages** hosts the static Next.js export at `https://jackyt9561.github.io/SoundStick/`.
- **Render** hosts the containerized media API at `https://soundstick-jackyt9561-api.onrender.com`.

The API is a one-click Blueprint from this repository:

[![Deploy API to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/jackyt9561/SoundStick)

After the API is live, the Pages workflow builds the UI with the API URL baked in. Full instructions, including how to change the API URL if Render assigns a different one, are in [DEPLOYMENT.md](DEPLOYMENT.md).

> The GitHub Pages URL shows the app UI immediately after deployment, but AI generation only works once the Render API is running. Render's free instance sleeps after inactivity, so the first request can take 30–60 seconds while it wakes.

---

## What is mocked, and what is real?

In demo mode:

| Part | Behavior |
| --- | --- |
| Planning | Deterministic local planner with bilingual theme detection |
| Image | Procedural die-cut mascot illustrations rendered with Pillow |
| Voice | Local synth “speech” tones (offline fallback; no paid key) |
| SFX | Local synthesized boom/rimshot/alarm/chime |
| Clip search | Six bundled animated demo clips with unique art, audio, titles |
| FFmpeg pipeline | **100% real** — the same pipeline used in production |

The six demo clips are generated procedurally at first use and are not third-party copyrighted material.

Switch to live providers by editing `.env`:

```dotenv
MOCK_AI=false
SEARCH_MODE=live

LLM_PROVIDER=gemini          # or openai
GEMINI_API_KEY=...
IMAGE_PROVIDER=gemini        # or openai
AUDIO_PROVIDER=edge          # zero-cost Edge TTS
TENOR_API_KEY=...            # meme-source adapter
```

Without API keys, `AUDIO_PROVIDER=edge` still gives zero-cost TTS and any image/LLM failure falls back to the local mock provider.

### YouTube note

YouTube search works without credentials, but YouTube increasingly requires a signed-in session for actual segment downloads (bot checking). Export cookies and set:

```dotenv
YTDLP_COOKIES_FILE=C:\path\to\youtube-cookies.txt
# or, only on a trusted local machine:
# YTDLP_COOKIES_FROM_BROWSER=edge
```

`yt-dlp` timeouts and `--max-filesize 30M` are enforced. If a YouTube preview/download is blocked, the UI reports it gracefully. Tenor (with an API key) or the bundled demo library are reliable alternatives.

---

## Architecture

```
┌────────────────────────┐        same-origin /api rewrite        ┌────────────────────────────┐
│  web/  Next.js 15      │ ─────────────────────────────────────► │  api/  FastAPI 3.11        │
│  App Router + TS       │                                        │  routes + job manager      │
│  Tailwind, PWA manifest│ ◄──────── polling / media stream ───── │  SQLite job store          │
└────────────────────────┘                                        └─────────────┬──────────────┘
                                                                                 │
                         ┌───────────────────────────────────────────────────────┼──────────────────────┐
                         │                        providers/                     │      services/       │
                         │  llm_provider    image_provider    audio_provider    │  media_packager      │
                         │  motion_provider                                    │  clip_search         │
                         └───────────────────────────────────────────────────────┴──────────────────────┘
                                                                                 │
                                                                        FFmpeg / ffprobe / yt-dlp
```

- **Frontend:** `web/` — Next.js App Router, TypeScript, Tailwind CSS, mobile-first 480px shell, PWA manifest, installable icons, safe-area support.
- **API:** `api/app/` — FastAPI, Pydantic, async job execution, SQLite status store, per-IP rate limiting, temp cleanup task.
- **Queue:** `JobManager` is an async in-process queue (2 concurrent jobs) behind a clean interface. Swap for Redis/Celery without changing routes.
- **Media:** `api/app/services/media_packager.py` is the single place that enforces WhatsApp output rules.
- **Provider abstraction:** LLM, image, TTS/SFX, search, and optional I2V hooks are isolated behind factories/adapters.

### Project layout

```
SoundStick/
├─ api/
│  ├─ app/
│  │  ├─ main.py                 REST routes + lifespan
│  │  ├─ config.py               env-driven settings
│  │  ├─ models.py               Pydantic API contracts
│  │  ├─ job_store.py            SQLite job store
│  │  ├─ rate_limit.py           per-IP sliding window
│  │  ├─ security.py             source URL allowlist + DNS checks
│  │  ├─ providers/              llm, image, audio, motion
│  │  └─ services/               media_packager, clip_search, mock_media, job_manager, cleanup
│  ├─ assets/fonts/              bundled Noto Sans TC (OFL)
│  └─ tests/test_media_packager.py
├─ web/
│  ├─ app/                       layout, page, manifest, global styles
│  ├─ components/                home, search, trim sheet, progress, result
│  ├─ lib/                       typed API client, job polling hook
│  └─ public/                    icons + Space Grotesk font
├─ scripts/                      setup, dev, build, test, smoke
├─ .github/workflows/pages.yml   static UI → GitHub Pages
├─ Dockerfile                    FastAPI + FFmpeg API container
├─ render.yaml                   Render Blueprint (free tier)
├─ DEPLOYMENT.md                 public hosting walkthrough
├─ .env.example
└─ README.md
```

---

## API

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Runtime mode + FFmpeg availability |
| `POST` | `/api/plan` | Structured sticker plan |
| `POST` | `/api/generate/ai` | Queue AI pipeline → `{ job_id }` |
| `POST` | `/api/search/clips` | Parallel clip search → candidates |
| `POST` | `/api/generate/from-clip` | Queue clip trim/package → `{ job_id }` |
| `GET` | `/api/jobs/{job_id}` | Poll `status`, `step`, `progress`, result metadata |
| `GET` | `/api/media/{file_id}.mp4` | Stream MP4; `?download=1` forces attachment |
| `GET` | `/api/clips/{id}/preview` | Cached short video preview (YouTube proxy) |
| `GET` | `/api/clips/{id}/thumbnail` | Demo/thumbnail image |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/generate/ai \
  -H "Content-Type: application/json" \
  -d '{"prompt":"老闆又叫我加班了","voice_style":"drama","motion_preset":"pop","include_caption":true}'

# → {"job_id":"job_..."}

curl http://127.0.0.1:8000/api/jobs/job_...
```

The job response includes verified extras: `spec.width`, `spec.height`, `spec.fps`, `spec.video_codec`, `spec.audio_codec`, `file_size_kb`, `duration_sec`, `caption_text`.

---

## Strict WhatsApp media spec

Every exported file is produced by `media_packager.py`:

| Rule | Value |
| --- | --- |
| Container | `.mp4` with `+faststart` |
| Resolution | `512×512` |
| Video | `libx264`, `-profile:v baseline -level 3.0 -pix_fmt yuv420p` |
| Frame rate | 20 fps (fallback 15 fps) |
| Audio | `aac`, 44.1 kHz, stereo 96 kbps (fallback 64 kbps mono) |
| Loudness | `loudnorm=I=-16:TP=-1.5:LRA=11` |
| Duration | Clamped to 1.0–5.0 s (hard cap 8 s) |
| Size | Target ≤480 KB |

**Size guard:** encode at CRF 28 first. If the result exceeds 480 KB, re-encode at CRF 32 / 15 fps / 64 kbps mono; a final safety pass at CRF 36 guarantees the budget. The result is re-probed before the job is marked complete.

**Caption:** rendered as a transparent PNG with a 9px dark stroke and drop shadow (avoids FFmpeg font quoting issues and keeps Traditional Chinese crisp).

**Motion:** `zoompan` pop/zoom/shake presets, caption fade/slide, `-shortest` to the generated audio.

**Optional I2V:** set `MOTION_PROVIDER=http` and `MOTION_API_URL`. The hook accepts multipart `image`, `prompt`, `duration`, and supports direct MP4 responses, `{video_url}`, or `{task_id,status_url}` polling. If it fails, the FFmpeg motion path is used automatically.

---

## Tests & verification

```bash
npm test
```

`api/tests/test_media_packager.py` runs FFmpeg on synthetic media and asserts with ffprobe:

- width/height exactly 512×512
- codec `h264`, pix_fmt `yuv420p`, baseline profile
- audio codec `aac` at 44.1 kHz
- duration ≤5.5 s
- size ≤500 KB
- `+faststart` (moov before mdat)
- motion sticker path + fit-pad packaging

For a live end-to-end check of both modes:

```bash
npm run dev          # terminal 1
npm run smoke        # terminal 2
```

The smoke script creates an AI sticker and a trimmed clip sticker, downloads both, and re-verifies them with ffprobe.

The Playwright mobile QA script (`web/scripts/ui-qa.mjs`) captures 390×844 flows if `playwright-core` and Edge are available.

---

## Security & operations

- **Source URL allowlist:** only `http(s)`, standard ports, approved domains, public DNS addresses; no credentials, private IPs, or loopback.
- **Download caps:** `yt-dlp --max-filesize 30M`; direct downloads stream with a hard 30 MB stop.
- **Hard subprocess timeouts:** 60 s for yt-dlp, 30 s for FFmpeg (media preview allows 45 s).
- **Rate limiting:** per-IP sliding windows on `/plan`, `/search/clips`, and both generation routes.
- **Temp cleanup:** background task deletes `api/data/tmp` items older than 30 minutes every 5 minutes; finished jobs also delete their working directories immediately. Media artifacts expire after 24 hours.
- **No shell interpolation:** all media operations use argument arrays, never `shell=True`.
- **Pydantic validation** on every route; prompts and captions capped.
- **No API keys in the browser.**

---

## Configuration reference

Copy `.env.example` to `.env`. Key options:

| Variable | Default | Notes |
| --- | --- | --- |
| `MOCK_AI` | `true` | Full offline demo pipeline |
| `SEARCH_MODE` | `mock` | `mock`, `live`, `hybrid` |
| `LLM_PROVIDER` | `auto` | `gemini`, `openai`, `mock` |
| `IMAGE_PROVIDER` | `auto` | `gemini`, `openai`, `mock` |
| `AUDIO_PROVIDER` | `auto` | `edge`, `openai`, `elevenlabs`, `mock` |
| `GEMINI_API_KEY` / `OPENAI_API_KEY` | empty | Optional |
| `TENOR_API_KEY` | empty | Meme source API |
| `FREESOUND_API_KEY` | empty | Optional SFX search |
| `ELEVENLABS_API_KEY` | empty | Optional TTS + SFX upgrade |
| `MOTION_PROVIDER` | `none` | `http` enables I2V hook |
| `YTDLP_COOKIES_FILE` | empty | YouTube auth for segment downloads |
| `TARGET_SIZE_KB` | `480` | Size budget |
| `API_PROXY_TARGET` | `http://127.0.0.1:8000` | Next.js server-side proxy |

---

## Known limitations / production path

- **SQLite + in-process queue:** correct for one uvicorn worker. For horizontal scale, move jobs/media to Redis + Celery/RQ and S3-compatible storage.
- **Candidate registry is in memory:** a multi-worker deployment should persist candidate metadata in Redis.
- **YouTube bot checks:** use authorized cookies or a compliant YouTube Data API integration for production.
- **Web Share API** requires a secure context (HTTPS/localhost). On a plain LAN HTTP address, the UI gracefully falls back to downloading the MP4.
- **WhatsApp sticker support:** importing video stickers is mobile-only and requires a recent WhatsApp version; the in-app guide covers the exact steps.
- Users are responsible for having rights to any clip they trim. The UI displays this notice.

---

## Credits & licenses

- Noto Sans CJK TC Bold — SIL Open Font License (`api/assets/fonts/OFL.txt`)
- Space Grotesk — SIL Open Font License (`web/public/fonts/OFL.txt`)
- Built with Next.js, FastAPI, FFmpeg, yt-dlp, Pillow, edge-tts.

SoundStick is a working reference implementation, not affiliated with WhatsApp or Meta.
