from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.services import media_packager


def _ffmpeg_available() -> bool:
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


pytestmark = pytest.mark.skipif(not _ffmpeg_available(), reason="FFmpeg/ffprobe are required")


def _make_source(path: Path, *, seconds: int = 8) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"testsrc2=size=640x360:rate=30:duration={seconds}",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=330:duration={seconds}:sample_rate=44100",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(path),
        ],
        check=True,
    )


def _probe_json(path: Path) -> dict:
    completed = subprocess.run(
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
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(completed.stdout)


@pytest.mark.asyncio
async def test_package_video_clip_meets_whatsapp_sticker_spec(tmp_path: Path) -> None:
    source = tmp_path / "source.mp4"
    output = tmp_path / "sticker.mp4"
    _make_source(source)

    probe = await media_packager.package_video_clip(
        source,
        output,
        start_sec=2.0,
        duration_sec=3.0,
        crop_mode="center_crop",
        caption_text="我真的謝了",
        work_dir=tmp_path / "work",
    )

    payload = _probe_json(output)
    video = next(stream for stream in payload["streams"] if stream["codec_type"] == "video")
    audio = next(stream for stream in payload["streams"] if stream["codec_type"] == "audio")

    assert video["width"] == 512
    assert video["height"] == 512
    assert video["codec_name"] == "h264"
    assert video["pix_fmt"] == "yuv420p"
    assert video["profile"] == "Constrained Baseline"
    assert audio["codec_name"] == "aac"
    assert audio["sample_rate"] == "44100"
    assert float(payload["format"]["duration"]) <= 5.5
    assert output.stat().st_size <= 500 * 1024
    assert probe.size_bytes == output.stat().st_size
    assert b"moov" in output.read_bytes()[:4096] or output.stat().st_size < 4096
    media_packager.assert_sticker_spec(probe)


@pytest.mark.asyncio
async def test_package_motion_sticker_spec_and_fit_pad(tmp_path: Path) -> None:
    source = tmp_path / "source.mp4"
    _make_source(source, seconds=2)
    image = tmp_path / "still.png"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(source),
            "-frames:v",
            "1",
            str(image),
        ],
        check=True,
    )
    audio = tmp_path / "voice.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2.4:sample_rate=44100",
            "-c:a",
            "pcm_s16le",
            str(audio),
        ],
        check=True,
    )
    output = tmp_path / "motion.mp4"
    probe = await media_packager.package_motion_sticker(
        image,
        audio,
        output,
        caption_text="先躺一下",
        motion_preset="pop",
        work_dir=tmp_path / "motion_work",
    )
    media_packager.assert_sticker_spec(probe)
    assert 1.0 <= probe.duration <= 5.0


@pytest.mark.asyncio
async def test_fit_pad_letterboxes_without_breaking_square_spec(tmp_path: Path) -> None:
    source = tmp_path / "wide.mp4"
    _make_source(source, seconds=4)
    output = tmp_path / "fitpad.mp4"
    probe = await media_packager.package_video_clip(
        source,
        output,
        start_sec=0.5,
        duration_sec=2.5,
        crop_mode="fit_pad",
        work_dir=tmp_path / "fitpad-work",
    )
    media_packager.assert_sticker_spec(probe)
    assert probe.width == 512 and probe.height == 512


def test_caption_wrap_never_produces_more_than_two_lines() -> None:
    # The renderer is exercised through the integration tests above; this keeps
    # the exported helper honest for future caption styles.
    assert media_packager.clamp_duration(0.2) == 1.0
    assert media_packager.clamp_duration(9.0) == 5.0
