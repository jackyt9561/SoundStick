"""End-to-end smoke test against a running SoundStick API.

Usage:
    .venv/Scripts/python.exe scripts/e2e_smoke.py
    SOUNDSTICK_API=http://127.0.0.1:8000 .venv/bin/python scripts/e2e_smoke.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

BASE = os.getenv("SOUNDSTICK_API", "http://127.0.0.1:8000").rstrip("/")
PROMPT = "老闆又叫我加班了"


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)
    print(f"  ✓ {message}")


def poll_job(client: httpx.Client, job_id: str, timeout: int = 120) -> dict:
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        last = client.get(f"{BASE}/api/jobs/{job_id}").json()
        print(f"    {last.get('status')} · {last.get('step')} · {last.get('progress')}%")
        if last.get("status") in {"completed", "failed"}:
            break
        time.sleep(1)
    check(last.get("status") == "completed", f"job {job_id} completed")
    return last


def verify_mp4(path: Path) -> dict:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(result.stdout)
    video = next(stream for stream in payload["streams"] if stream["codec_type"] == "video")
    audio = next(stream for stream in payload["streams"] if stream["codec_type"] == "audio")
    size_kb = path.stat().st_size / 1024
    duration = float(payload["format"]["duration"])
    check(video["width"] == 512 and video["height"] == 512, "512×512 output")
    check(video["codec_name"] == "h264" and video["pix_fmt"] == "yuv420p", "H.264 / yuv420p")
    check(audio["codec_name"] == "aac" and audio["sample_rate"] == "44100", "AAC / 44.1 kHz")
    check(1.0 <= duration <= 5.5, f"duration {duration:.2f}s in 1–5.5s range")
    check(size_kb <= 500, f"file size {size_kb:.0f} KB ≤ 500 KB")
    return {"duration": duration, "size_kb": round(size_kb), "fps": video.get("avg_frame_rate")}


def download(client: httpx.Client, url: str, destination: Path) -> Path:
    response = client.get(f"{BASE}{url}", timeout=60)
    response.raise_for_status()
    destination.write_bytes(response.content)
    return destination


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="soundstick-smoke-") as temp:
        work = Path(temp)
        with httpx.Client(timeout=90) as client:
            print("\n[1/4] Health & planning")
            health = client.get(f"{BASE}/api/health")
            health.raise_for_status()
            check(health.json().get("ok") is True, "API healthy")
            plan_response = client.post(
                f"{BASE}/api/plan",
                json={"prompt": PROMPT, "language": "auto"},
            )
            plan_response.raise_for_status()
            plan = plan_response.json()
            check(bool(plan.get("visual_prompt")), "plan returns visual prompt")
            check(len(plan.get("caption_text", "")) <= 10, "caption ≤ 10 chars")
            check(len(plan.get("search_queries", [])) == 3, "3 search queries")

            print("\n[2/4] Mode A — AI direct generation")
            created = client.post(
                f"{BASE}/api/generate/ai",
                json={
                    "prompt": PROMPT,
                    "voice_style": "drama",
                    "motion_preset": "pop",
                    "include_caption": True,
                },
            )
            created.raise_for_status()
            ai_job = poll_job(client, created.json()["job_id"])
            ai_file = download(client, ai_job["result_url"], work / "ai.mp4")
            ai_spec = verify_mp4(ai_file)
            print(f"    AI sticker: {ai_spec}")

            print("\n[3/4] Mode B — search and preview candidates")
            search = client.post(
                f"{BASE}/api/search/clips",
                json={"prompt": PROMPT, "limit": 8},
                timeout=120,
            )
            search.raise_for_status()
            results = search.json()
            candidates = results.get("candidates") or []
            check(len(candidates) > 0, f"found {len(candidates)} clip candidates")
            candidate = candidates[0]
            check(candidate.get("source_url") is not None, "candidate has a source URL")
            preview = client.get(f"{BASE}{candidate['preview_url']}", timeout=120)
            if preview.status_code in {301, 302, 307, 308}:
                preview = client.get(preview.headers["location"], timeout=120)
            preview.raise_for_status()
            check(len(preview.content) > 10_000, "candidate preview is playable media")

            print("\n[4/4] Mode B — trim and package")
            start = float(candidate["suggested_start_sec"])
            duration = max(1.0, min(3.0, float(candidate["suggested_end_sec"]) - start))
            created = client.post(
                f"{BASE}/api/generate/from-clip",
                json={
                    "candidate_id": candidate["id"],
                    "source_url": candidate["source_url"],
                    "start_sec": start,
                    "duration_sec": duration,
                    "crop_mode": "center_crop",
                    "caption_text": "又加班？",
                },
            )
            created.raise_for_status()
            clip_job = poll_job(client, created.json()["job_id"])
            clip_file = download(client, clip_job["result_url"], work / "clip.mp4")
            clip_spec = verify_mp4(clip_file)
            print(f"    Clip sticker: {clip_spec}")

    print("\nPASS — Mode A and Mode B both produced valid WhatsApp audio stickers.\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nFAIL — {exc}\n", file=sys.stderr)
        raise

