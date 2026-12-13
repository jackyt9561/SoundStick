from __future__ import annotations

import asyncio
import json
import math
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from PIL import Image, ImageDraw, ImageFont

from app.config import settings

FPS = 20
SIZE = 512
MIN_DURATION = 1.0
MAX_DURATION = 5.0
HARD_MAX_DURATION = 8.0


class MediaError(RuntimeError):
    pass


@dataclass
class ProbeResult:
    duration: float
    size_bytes: int
    width: int | None
    height: int | None
    video_codec: str | None
    audio_codec: str | None
    pix_fmt: str | None
    fps: float | None
    has_audio: bool

    def as_spec(self) -> dict[str, Any]:
        return {
            "width": self.width,
            "height": self.height,
            "fps": round(self.fps or 0, 2),
            "video_codec": self.video_codec,
            "audio_codec": self.audio_codec,
            "pix_fmt": self.pix_fmt,
        }


def ffmpeg_bin() -> str:
    return os.getenv("FFMPEG_BINARY", "ffmpeg")


def ffprobe_bin() -> str:
    return os.getenv("FFPROBE_BINARY", "ffprobe")


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


async def _run(args: list[str], timeout: int) -> tuple[int, str, str]:
    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise MediaError(f"Media process timed out after {timeout}s") from None
    return (
        proc.returncode or 0,
        stdout.decode("utf-8", errors="replace"),
        stderr.decode("utf-8", errors="replace"),
    )


async def probe_media(path: str | Path) -> ProbeResult:
    path = Path(path)
    if not path.exists() or path.stat().st_size == 0:
        raise MediaError("Media file is missing or empty")
    code, stdout, stderr = await _run(
        [
            ffprobe_bin(),
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        15,
    )
    if code != 0:
        raise MediaError(f"ffprobe failed: {stderr.strip()[-500:]}")
    payload = json.loads(stdout or "{}")
    streams = payload.get("streams") or []
    video = next((item for item in streams if item.get("codec_type") == "video"), None)
    audio = next((item for item in streams if item.get("codec_type") == "audio"), None)
    fmt = payload.get("format") or {}
    duration = _as_float(fmt.get("duration"), 0.0)
    if duration <= 0 and video:
        duration = _as_float(video.get("duration"), 0.0)
    fps = None
    if video:
        raw_rate = video.get("avg_frame_rate") or "0/0"
        try:
            numerator, denominator = raw_rate.split("/")
            fps = float(numerator) / float(denominator) if float(denominator) else None
        except (ValueError, ZeroDivisionError):
            fps = None
    return ProbeResult(
        duration=duration,
        size_bytes=int(_as_float(fmt.get("size"), path.stat().st_size)),
        width=video.get("width") if video else None,
        height=video.get("height") if video else None,
        video_codec=video.get("codec_name") if video else None,
        audio_codec=audio.get("codec_name") if audio else None,
        pix_fmt=video.get("pix_fmt") if video else None,
        fps=fps,
        has_audio=audio is not None,
    )


async def has_audio_stream(path: str | Path) -> bool:
    probe = await probe_media(path)
    return probe.has_audio


async def media_duration(path: str | Path) -> float:
    return (await probe_media(path)).duration


def clamp_duration(value: float) -> float:
    return max(MIN_DURATION, min(MAX_DURATION, float(value)))


def _caption_font_path() -> str | None:
    candidates = [
        settings.caption_font,
        str(Path(__file__).resolve().parent.parent.parent / "assets" / "fonts" / "NotoSansTC-Bold.otf"),
        str(Path(__file__).resolve().parent.parent.parent / "assets" / "fonts" / "NotoSansTC-Bold.ttf"),
        r"C:\Windows\Fonts\msjhbd.ttc",
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return None


def _wrap_caption(text: str, font: ImageFont.FreeTypeFont | ImageFont.ImageFont, max_width: int) -> list[str]:
    text = " ".join(text.split())
    if not text:
        return []
    lines: list[str] = []
    current = ""
    for char in text:
        candidate = current + char
        try:
            width = font.getbbox(candidate)[2]
        except (AttributeError, TypeError):
            width = len(candidate) * 34
        if width <= max_width or not current:
            current = candidate
        else:
            lines.append(current.strip())
            current = char.strip()
    if current:
        lines.append(current.strip())
    if len(lines) <= 2:
        return lines
    return [lines[0], "".join(lines[1:])]


def render_caption_png(
    text: str,
    output_path: str | Path,
    *,
    size: int = SIZE,
    accent: str = "#C8FF4D",
) -> Path:
    """Render a bold, outlined meme caption with a soft drop shadow.

    Rendering to a transparent PNG avoids shell quoting and font discovery
    problems inside drawtext, and keeps Chinese text crisp on every platform.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    text = " ".join((text or "").split())[:24]
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    if not text:
        canvas.save(output_path)
        return output_path

    font_path = _caption_font_path()
    font_size = 62 if len(text) <= 10 else 54
    max_width = size - 44
    for _ in range(7):
        try:
            font = ImageFont.truetype(font_path, font_size) if font_path else ImageFont.load_default(font_size)
        except (OSError, TypeError):
            font = ImageFont.load_default()
        lines = _wrap_caption(text, font, max_width)
        if len(lines) <= 2:
            break
        font_size -= 5
    if not lines:
        canvas.save(output_path)
        return output_path

    # Generous padding gives every glyph room for its 9px stroke.
    bbox = font.getbbox("Ag國")
    line_height = max(int((bbox[3] - bbox[1]) * 1.32), font_size + 8)
    block_height = line_height * len(lines)
    start_y = size - 34 - block_height
    draw = ImageDraw.Draw(canvas)

    # A lime marker tab keeps the caption feeling like a sticker, not a subtitle.
    tab_width = 58
    tab_y = start_y - 17
    draw.rounded_rectangle(
        ((size - tab_width) // 2, tab_y, (size + tab_width) // 2, tab_y + 8),
        radius=4,
        fill=accent,
    )

    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow)
    for index, line in enumerate(lines):
        line_width = draw.textlength(line, font=font)
        x = (size - line_width) / 2
        y = start_y + index * line_height
        shadow_draw.text((x, y + 5), line, font=font, fill=(0, 0, 0, 170), stroke_width=8, stroke_fill=(0, 0, 0, 170))
    canvas.alpha_composite(shadow)

    for index, line in enumerate(lines):
        line_width = draw.textlength(line, font=font)
        x = (size - line_width) / 2
        y = start_y + index * line_height
        draw.text(
            (x, y),
            line,
            font=font,
            fill=(255, 255, 255, 255),
            stroke_width=9,
            stroke_fill=(7, 9, 8, 255),
        )

    canvas.save(output_path)
    return output_path


def _encode_args(fps: int, crf: int, audio_bitrate: str, audio_channels: int) -> list[str]:
    return [
        "-c:v",
        "libx264",
        "-profile:v",
        "baseline",
        "-level",
        "3.0",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        str(crf),
        "-preset",
        "veryfast",
        "-threads",
        "2",
        "-r",
        str(fps),
        "-c:a",
        "aac",
        "-ar",
        "44100",
        "-ac",
        str(audio_channels),
        "-b:a",
        audio_bitrate,
        "-movflags",
        "+faststart",
        "-max_muxing_queue_size",
        "1024",
    ]


def _video_filter(crop_mode: str, fps: int) -> str:
    if crop_mode == "fit_pad":
        return (
            "[0:v]scale=512:512:force_original_aspect_ratio=increase,crop=512:512,"
            "boxblur=luma_radius=24:luma_power=2:chroma_radius=12:chroma_power=2[bg];"
            "[0:v]scale=512:512:force_original_aspect_ratio=decrease:flags=lanczos[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,fps={fps},setsar=1[base]"
        )
    return (
        "[0:v]crop='min(iw,ih)':'min(iw,ih)',scale=512:512:flags=lanczos,"
        f"fps={fps},setsar=1[base]"
    )


async def _encode_clip_attempt(
    *,
    input_path: Path,
    output_path: Path,
    start_sec: float,
    duration: float,
    crop_mode: str,
    caption_path: Path | None,
    include_source_audio: bool,
    audio_override_path: Path | None,
    fps: int,
    crf: int,
    audio_bitrate: str,
    audio_channels: int,
) -> None:
    args = [
        ffmpeg_bin(),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{max(0.0, start_sec):.3f}",
        "-t",
        f"{duration:.3f}",
        "-i",
        str(input_path),
    ]
    caption_index: int | None = None
    if caption_path is not None:
        caption_index = 1
        args += ["-loop", "1", "-framerate", str(fps), "-t", f"{duration:.3f}", "-i", str(caption_path)]
    replacement_audio_index: int | None = None
    if audio_override_path is not None:
        replacement_audio_index = 2 if caption_path is not None else 1
        args += ["-i", str(audio_override_path)]
    elif not include_source_audio:
        replacement_audio_index = 2 if caption_path is not None else 1
        args += [
            "-f",
            "lavfi",
            "-t",
            f"{duration:.3f}",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=44100",
        ]

    filter_parts = [_video_filter(crop_mode, fps)]
    if caption_path is not None and caption_index is not None:
        filter_parts.append(
            f"[{caption_index}:v]format=rgba,fps={fps},scale=512:512,"
            "trim=duration=6,setpts=PTS-STARTPTS,"
            "fade=t=in:st=0:d=0.18:alpha=1[cap]"
        )
        filter_parts.append("[base][cap]overlay=0:0:format=auto:shortest=1[v]")
    else:
        filter_parts.append("[base]null[v]")
    filter_complex = ";".join(filter_parts)

    if include_source_audio:
        audio_map = "0:a:0"
    else:
        audio_map = f"{replacement_audio_index}:a:0"
    args += [
        "-filter_complex",
        filter_complex,
        "-map",
        "[v]",
        "-map",
        audio_map,
        "-t",
        f"{duration:.3f}",
        "-af",
        "loudnorm=I=-16:TP=-1.5:LRA=11",
        *_encode_args(fps, crf, audio_bitrate, audio_channels),
        "-metadata",
        "title=SoundStick",
        str(output_path),
    ]
    code, _, stderr = await _run(args, settings.ffmpeg_timeout)
    if code != 0 or not output_path.exists():
        raise MediaError(f"FFmpeg packaging failed: {stderr.strip()[-800:]}")


async def _enforce_size_guard(producer, output_path: Path) -> ProbeResult:
    """Two-pass guard: CRF 28 first, then CRF 32 / 15 fps / mono if needed."""
    attempts = [
        {"fps": FPS, "crf": 28, "audio_bitrate": "96k", "audio_channels": 2},
        {"fps": 15, "crf": 32, "audio_bitrate": "64k", "audio_channels": 1},
        {"fps": 15, "crf": 36, "audio_bitrate": "48k", "audio_channels": 1},
    ]
    target_bytes = settings.target_size_kb * 1024
    last_error: Exception | None = None
    for index, attempt in enumerate(attempts):
        candidate = output_path.with_name(f"{output_path.stem}.pass{index + 1}.mp4")
        try:
            await producer(candidate, **attempt)
            probe = await probe_media(candidate)
            if probe.size_bytes <= target_bytes:
                shutil.move(str(candidate), str(output_path))
                return await probe_media(output_path)
            last_error = MediaError(
                f"Output is {math.ceil(probe.size_bytes / 1024)} KB, over the {settings.target_size_kb} KB target"
            )
        except Exception as exc:  # try the safer preset before surfacing an error
            last_error = exc
        finally:
            if candidate.exists() and candidate != output_path:
                candidate.unlink(missing_ok=True)
    raise MediaError(f"Could not meet the sticker size budget: {last_error}")


async def package_video_clip(
    input_path: str | Path,
    output_path: str | Path,
    *,
    start_sec: float = 0.0,
    duration_sec: float = 4.0,
    crop_mode: Literal["center_crop", "fit_pad"] = "center_crop",
    caption_text: str | None = None,
    audio_override_path: str | Path | None = None,
    work_dir: str | Path | None = None,
) -> ProbeResult:
    input_path = Path(input_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not input_path.exists():
        raise MediaError("Source clip was not found")
    duration = clamp_duration(duration_sec)
    work_dir = Path(work_dir) if work_dir else output_path.parent
    work_dir.mkdir(parents=True, exist_ok=True)
    caption_path = None
    if caption_text:
        caption_path = render_caption_png(caption_text, work_dir / "caption.png")
    include_audio = await has_audio_stream(input_path) and audio_override_path is None
    override_path = Path(audio_override_path) if audio_override_path else None

    async def producer(candidate: Path, **kwargs: Any) -> None:
        await _encode_clip_attempt(
            input_path=input_path,
            output_path=candidate,
            start_sec=start_sec,
            duration=duration,
            crop_mode=crop_mode,
            caption_path=caption_path,
            include_source_audio=include_audio,
            audio_override_path=override_path,
            **kwargs,
        )

    return await _enforce_size_guard(producer, output_path)


def _motion_expression(preset: str, frames: int, fps: int) -> tuple[str, str, str]:
    if preset == "zoom":
        zoom = f"1.02+0.055*on/{max(frames - 1, 1)}"
        x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)"
    elif preset == "shake":
        zoom = "1.09"
        x = "iw/2-(iw/zoom/2)+7*sin(on*1.75)"
        y = "ih/2-(ih/zoom/2)+6*sin(on*1.41+1.2)"
    else:  # pop
        settle_frame = max(8, int(fps * 0.48))
        zoom = f"if(lte(on,{settle_frame}),1+0.085*sin(PI*on/{settle_frame}),1.015)"
        x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)"
    return zoom, x, y


async def _encode_motion_attempt(
    *,
    image_path: Path,
    audio_path: Path,
    output_path: Path,
    duration: float,
    caption_path: Path | None,
    preset: str,
    fps: int,
    crf: int,
    audio_bitrate: str,
    audio_channels: int,
) -> None:
    frames = max(1, int(duration * fps))
    zoom, x_expr, y_expr = _motion_expression(preset, frames, fps)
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
    ]
    if caption_path is not None:
        args += ["-loop", "1", "-framerate", str(fps), "-t", f"{duration:.3f}", "-i", str(caption_path)]

    filter_parts = [
        "[0:v]scale=1024:1024:force_original_aspect_ratio=increase,crop=1024:1024,"
        f"zoompan=z='{zoom}':x='{x_expr}':y='{y_expr}':d={frames}:s=512x512:fps={fps},"
        "setsar=1[base]"
    ]
    if caption_path is not None:
        filter_parts.append(
            f"[2:v]format=rgba,fps={fps},scale=512:512,trim=duration=6,setpts=PTS-STARTPTS,"
            "fade=t=in:st=0:d=0.2:alpha=1[cap]"
        )
        filter_parts.append(
            "[base][cap]overlay=x=0:y='18*max(0,1-t/0.24)':format=auto:shortest=1[v]"
        )
    else:
        filter_parts.append("[base]null[v]")
    args += [
        "-filter_complex",
        ";".join(filter_parts),
        "-map",
        "[v]",
        "-map",
        "1:a:0",
        "-t",
        f"{duration:.3f}",
        "-af",
        f"loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=out:st={max(0.0, duration - 0.12):.3f}:d=0.1",
        "-shortest",
        *_encode_args(fps, crf, audio_bitrate, audio_channels),
        "-metadata",
        "title=SoundStick",
        str(output_path),
    ]
    code, _, stderr = await _run(args, settings.ffmpeg_timeout)
    if code != 0 or not output_path.exists():
        raise MediaError(f"Motion sticker packaging failed: {stderr.strip()[-800:]}")


async def package_motion_sticker(
    image_path: str | Path,
    audio_path: str | Path,
    output_path: str | Path,
    *,
    caption_text: str | None = None,
    motion_preset: str = "pop",
    work_dir: str | Path | None = None,
) -> ProbeResult:
    image_path = Path(image_path)
    audio_path = Path(audio_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not image_path.exists() or not audio_path.exists():
        raise MediaError("Generated image or audio is missing")
    duration = clamp_duration(await media_duration(audio_path))
    work_dir = Path(work_dir) if work_dir else output_path.parent
    caption_path = None
    if caption_text:
        caption_path = render_caption_png(caption_text, work_dir / "caption.png")

    async def producer(candidate: Path, **kwargs: Any) -> None:
        await _encode_motion_attempt(
            image_path=image_path,
            audio_path=audio_path,
            output_path=candidate,
            duration=duration,
            caption_path=caption_path,
            preset=motion_preset,
            **kwargs,
        )

    return await _enforce_size_guard(producer, output_path)


def assert_sticker_spec(probe: ProbeResult, *, max_duration: float = 5.5) -> None:
    if probe.width != 512 or probe.height != 512:
        raise MediaError(f"Expected 512x512, got {probe.width}x{probe.height}")
    if probe.video_codec != "h264":
        raise MediaError(f"Expected h264, got {probe.video_codec}")
    if probe.pix_fmt != "yuv420p":
        raise MediaError(f"Expected yuv420p, got {probe.pix_fmt}")
    if probe.audio_codec != "aac":
        raise MediaError(f"Expected aac, got {probe.audio_codec}")
    if not (MIN_DURATION - 0.05 <= probe.duration <= max_duration):
        raise MediaError(f"Duration {probe.duration:.2f}s is outside the sticker range")
    if probe.size_bytes > 500 * 1024:
        raise MediaError(f"File is too large: {probe.size_bytes / 1024:.0f} KB")


async def convert_to_wav(input_path: str | Path, output_path: str | Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    code, _, stderr = await _run(
        [
            ffmpeg_bin(),
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(input_path),
            "-vn",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(output_path),
        ],
        settings.ffmpeg_timeout,
    )
    if code != 0:
        raise MediaError(f"Audio conversion failed: {stderr.strip()[-600:]}")
    return output_path


async def mix_audio_tracks(
    voice_path: str | Path,
    sfx_path: str | Path | None,
    output_path: str | Path,
    *,
    duration: float,
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    args = [ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(voice_path)]
    if sfx_path:
        args += ["-i", str(sfx_path)]
        filter_complex = (
            "[0:a]volume=1.0,apad[v];"
            "[1:a]volume=0.22,adelay=120|120,apad[s];"
            f"[v][s]amix=inputs=2:duration=longest:normalize=0,atrim=0:{duration:.3f},"
            "afade=t=out:st=" + f"{max(0.0, duration - 0.12):.3f}:d=0.1[a]"
        )
        args += ["-filter_complex", filter_complex, "-map", "[a]"]
    else:
        args += [
            "-af",
            f"apad,atrim=0:{duration:.3f},afade=t=out:st={max(0.0, duration - 0.12):.3f}:d=0.1",
        ]
    args += [
        "-t",
        f"{duration:.3f}",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        str(output_path),
    ]
    code, _, stderr = await _run(args, settings.ffmpeg_timeout)
    if code != 0:
        raise MediaError(f"Audio mix failed: {stderr.strip()[-600:]}")
    return output_path
