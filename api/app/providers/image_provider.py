from __future__ import annotations

import base64
import io
import logging
import math
import random
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from app.config import settings
from app.providers.llm_provider import _select_theme

logger = logging.getLogger(__name__)

PALETTES: dict[str, tuple[str, str, str, str, str]] = {
    "work": ("#F2FF9F", "#C8FF4D", "#FF785A", "#171B14", "#FFF9E8"),
    "tired": ("#F8DCCB", "#B9B1EA", "#FFB18D", "#25222D", "#FFF8F0"),
    "coffee": ("#F4E6D1", "#B97C4B", "#6B8E5E", "#2A1A12", "#FFF9EF"),
    "angry": ("#FFD4C5", "#FF6E5B", "#FFD447", "#28140F", "#FFF6ED"),
    "money": ("#FFE79A", "#36B9A7", "#F89B45", "#132A27", "#FFF7DF"),
    "food": ("#FFD8B0", "#F1493F", "#FFD447", "#2B140D", "#FFF7E8"),
    "sleep": ("#C6D9FF", "#8FA8E8", "#FFB562", "#19233B", "#F9FAFF"),
    "love": ("#FFD2E6", "#FF6F9F", "#FF3D68", "#37121F", "#FFF6FA"),
    "gaming": ("#D8C8FF", "#6B4CF5", "#52F3D2", "#170F2E", "#F7F3FF"),
    "thanks": ("#DDE8CE", "#97B47D", "#FF5C9A", "#1B2619", "#FAFFF4"),
}

EXPRESSIONS = {
    "work": ("tired", "sweat"),
    "tired": ("sleepy", "zzz"),
    "coffee": ("focused", "coffee"),
    "angry": ("angry", "steam"),
    "money": ("worried", "coin"),
    "food": ("hangry", "sparkle"),
    "sleep": ("sleepy", "zzz"),
    "love": ("love", "hearts"),
    "gaming": ("focused", "sparkle"),
    "thanks": ("deadpan", "sparkle"),
}


def _hex(color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    color = color.lstrip("#")
    return (int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16), alpha)


def _vertical_gradient(size: int, top: str, bottom: str) -> Image.Image:
    image = Image.new("RGBA", (size, size))
    top_rgb = _hex(top)
    bottom_rgb = _hex(bottom)
    draw = ImageDraw.Draw(image)
    for y in range(size):
        t = y / max(size - 1, 1)
        color = tuple(int(top_rgb[i] * (1 - t) + bottom_rgb[i] * t) for i in range(3))
        draw.line((0, y, size, y), fill=(*color, 255))
    return image


def _sparkle(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float, fill: str) -> None:
    points = [
        (cx, cy - radius),
        (cx + radius * 0.24, cy - radius * 0.24),
        (cx + radius, cy),
        (cx + radius * 0.24, cy + radius * 0.24),
        (cx, cy + radius),
        (cx - radius * 0.24, cy + radius * 0.24),
        (cx - radius, cy),
        (cx - radius * 0.24, cy - radius * 0.24),
    ]
    draw.polygon(points, fill=_hex(fill))


def _heart(draw: ImageDraw.ImageDraw, cx: float, cy: float, size: float, fill: str) -> None:
    draw.ellipse((cx - size, cy - size * 0.65, cx, cy + size * 0.45), fill=_hex(fill))
    draw.ellipse((cx, cy - size * 0.65, cx + size, cy + size * 0.45), fill=_hex(fill))
    draw.polygon(
        [(cx - size * 0.96, cy + size * 0.08), (cx + size * 0.96, cy + size * 0.08), (cx, cy + size * 1.2)],
        fill=_hex(fill),
    )


def _zed(draw: ImageDraw.ImageDraw, x: float, y: float, size: float, fill: str, width: int) -> None:
    draw.line((x, y, x + size, y), fill=fill, width=width, joint="curve")
    draw.line((x + size, y, x, y + size), fill=fill, width=width, joint="curve")
    draw.line((x, y + size, x + size, y + size), fill=fill, width=width, joint="curve")


def render_mock_illustration(prompt: str, output_path: str | Path) -> Path:
    """Render a deterministic, die-cut sticker illustration with no API key.

    This is intentionally a real illustration (not a gray placeholder): the
    zero-key demo should still show the full motion/caption pipeline.
    """
    theme = _select_theme(prompt)
    palette = PALETTES[theme.key]
    bg_a, bg_b, accent, ink, paper = palette
    expression, prop = EXPRESSIONS[theme.key]
    rng = random.Random(theme.key + prompt[:30])

    # 1.5x supersampling keeps edges clean at 512px without the 200MB+ peak
    # footprint of a 2048px canvas on a 512MB free-tier container.
    scale = 1.5
    size = int(1024 * scale)
    canvas = _vertical_gradient(size, bg_a, bg_b)
    draw = ImageDraw.Draw(canvas, "RGBA")

    # Comic sunburst.
    cx, cy = size // 2, int(size * 0.46)
    for index in range(20):
        angle = (math.tau / 20) * index
        spread = 0.065
        radius = size
        draw.polygon(
            [
                (cx, cy),
                (cx + radius * math.cos(angle - spread), cy + radius * math.sin(angle - spread)),
                (cx + radius * math.cos(angle + spread), cy + radius * math.sin(angle + spread)),
            ],
            fill=_hex("#FFFFFF", 25) if index % 2 == 0 else _hex(accent, 13),
        )

    # Halftone dots.
    for gy in range(0, size, 72):
        for gx in range(0, size, 72):
            radius = 2.6 if (gx // 72 + gy // 72) % 2 else 4.2
            draw.ellipse((gx, gy, gx + radius, gy + radius), fill=_hex(ink, 42))

    # Paint strokes framing the mascot.
    draw.rounded_rectangle(
        (int(size * 0.055), int(size * 0.06), int(size * 0.945), int(size * 0.94)),
        radius=int(size * 0.065),
        outline=_hex("#FFFFFF", 95),
        width=int(size * 0.009),
    )
    draw.arc(
        (int(size * 0.08), int(size * 0.09), int(size * 0.91), int(size * 0.91)),
        start=205,
        end=322,
        fill=_hex(accent, 160),
        width=int(size * 0.014),
    )

    # Sticker shadow + die-cut paper outline.
    body_box = (
        int(size * 0.255),
        int(size * 0.245),
        int(size * 0.745),
        int(size * 0.73),
    )
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow)
    shadow_draw.ellipse(
        (body_box[0] - 20, body_box[1] + int(size * 0.035), body_box[2] + 20, body_box[3] + int(size * 0.06)),
        fill=(0, 0, 0, 85),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(18 * scale))
    canvas.alpha_composite(shadow)

    outline_pad = int(size * 0.034)
    draw.ellipse(
        (
            body_box[0] - outline_pad,
            body_box[1] - outline_pad,
            body_box[2] + outline_pad,
            body_box[3] + outline_pad,
        ),
        fill=_hex(paper),
    )
    draw.ellipse(body_box, fill=_hex(accent), outline=_hex(ink), width=int(size * 0.013))

    # Tiny arms.
    arm_width = int(size * 0.032)
    draw.line(
        (int(size * 0.30), int(size * 0.52), int(size * 0.22), int(size * 0.60)),
        fill=_hex(ink),
        width=arm_width + int(size * 0.012),
    )
    draw.line(
        (int(size * 0.30), int(size * 0.52), int(size * 0.22), int(size * 0.60)),
        fill=_hex(accent),
        width=arm_width,
    )
    draw.line(
        (int(size * 0.70), int(size * 0.52), int(size * 0.79), int(size * 0.61)),
        fill=_hex(ink),
        width=arm_width + int(size * 0.012),
    )
    draw.line(
        (int(size * 0.70), int(size * 0.52), int(size * 0.79), int(size * 0.61)),
        fill=_hex(accent),
        width=arm_width,
    )
    draw.ellipse(
        (int(size * 0.185), int(size * 0.565), int(size * 0.26), int(size * 0.64)),
        fill=_hex(accent),
        outline=_hex(ink),
        width=int(size * 0.008),
    )
    draw.ellipse(
        (int(size * 0.75), int(size * 0.57), int(size * 0.825), int(size * 0.645)),
        fill=_hex(accent),
        outline=_hex(ink),
        width=int(size * 0.008),
    )

    # Eyes and eyebrows.
    left_eye = (int(size * 0.39), int(size * 0.40), int(size * 0.46), int(size * 0.49))
    right_eye = (int(size * 0.54), int(size * 0.40), int(size * 0.61), int(size * 0.49))
    if expression in {"sleepy"}:
        for box in (left_eye, right_eye):
            draw.arc(box, start=12, end=168, fill=_hex(ink), width=int(size * 0.011))
    elif expression == "love":
        for box in (left_eye, right_eye):
            center_x = (box[0] + box[2]) / 2
            center_y = (box[1] + box[3]) / 2
            _heart(draw, center_x, center_y, size * 0.034, "#FF3D68")
    elif expression == "angry":
        for box in (left_eye, right_eye):
            cx2 = (box[0] + box[2]) / 2
            cy2 = (box[1] + box[3]) / 2
            draw.ellipse((cx2 - size * 0.021, cy2 - size * 0.021, cx2 + size * 0.021, cy2 + size * 0.021), fill=_hex(ink))
            draw.ellipse((cx2 - size * 0.008, cy2 - size * 0.017, cx2 + size * 0.004, cy2 - size * 0.005), fill=_hex(paper))
    else:
        for box in (left_eye, right_eye):
            draw.ellipse(box, fill=_hex(ink))
            draw.ellipse(
                (box[0] + size * 0.015, box[1] + size * 0.012, box[0] + size * 0.028, box[1] + size * 0.025),
                fill=_hex(paper),
            )
    if expression == "angry":
        draw.line(
            (int(size * 0.375), int(size * 0.355), int(size * 0.465), int(size * 0.38)),
            fill=_hex(ink),
            width=int(size * 0.012),
        )
        draw.line(
            (int(size * 0.535), int(size * 0.38), int(size * 0.625), int(size * 0.355)),
            fill=_hex(ink),
            width=int(size * 0.012),
        )
    elif expression == "worried":
        draw.line(
            (int(size * 0.375), int(size * 0.37), int(size * 0.465), int(size * 0.355)),
            fill=_hex(ink),
            width=int(size * 0.009),
        )
        draw.line(
            (int(size * 0.535), int(size * 0.355), int(size * 0.625), int(size * 0.37)),
            fill=_hex(ink),
            width=int(size * 0.009),
        )

    # Mouths.
    mouth_box = (int(size * 0.44), int(size * 0.53), int(size * 0.56), int(size * 0.61))
    if expression == "angry":
        draw.arc(mouth_box, start=15, end=165, fill=_hex(ink), width=int(size * 0.011))
    elif expression in {"sleepy", "deadpan"}:
        draw.line((int(size * 0.462), int(size * 0.57), int(size * 0.538), int(size * 0.57)), fill=_hex(ink), width=int(size * 0.009))
    elif expression == "worried":
        draw.arc(mouth_box, start=195, end=345, fill=_hex(ink), width=int(size * 0.011))
    else:
        draw.arc(mouth_box, start=12, end=168, fill=_hex(ink), width=int(size * 0.012))

    # Blush.
    draw.ellipse(
        (int(size * 0.335), int(size * 0.50), int(size * 0.40), int(size * 0.55)),
        fill=_hex("#FF5C7A", 90),
    )
    draw.ellipse(
        (int(size * 0.60), int(size * 0.50), int(size * 0.665), int(size * 0.55)),
        fill=_hex("#FF5C7A", 90),
    )

    # Theme props.
    if prop == "sweat":
        draw.ellipse((int(size * 0.69), int(size * 0.34), int(size * 0.725), int(size * 0.41)), fill=_hex("#F5FBFF"))
        draw.polygon(
            [(int(size * 0.708), int(size * 0.31)), (int(size * 0.69), int(size * 0.365)), (int(size * 0.725), int(size * 0.365))],
            fill=_hex("#F5FBFF"),
        )
        draw.line((int(size * 0.40), int(size * 0.70), int(size * 0.60), int(size * 0.70)), fill=_hex(ink), width=int(size * 0.008))
        draw.rounded_rectangle(
            (int(size * 0.30), int(size * 0.69), int(size * 0.70), int(size * 0.79)),
            radius=int(size * 0.02),
            fill=_hex("#2E3A33"),
        )
        draw.polygon(
            [(int(size * 0.48), int(size * 0.62)), (int(size * 0.52), int(size * 0.62)), (int(size * 0.55), int(size * 0.75)), (int(size * 0.495), int(size * 0.77)), (int(size * 0.45), int(size * 0.75))],
            fill=_hex(accent),
            outline=_hex(ink),
        )
    elif prop == "zzz":
        for index, (x, y, sz) in enumerate([(0.71, 0.28, 0.055), (0.77, 0.20, 0.044), (0.82, 0.13, 0.034)]):
            _zed(
                draw,
                size * x,
                size * y,
                size * sz,
                _hex(ink),
                max(4, int(size * 0.008)),
            )
        draw.rounded_rectangle(
            (int(size * 0.30), int(size * 0.65), int(size * 0.70), int(size * 0.79)),
            radius=int(size * 0.045),
            fill=_hex("#8FB8FF"),
            outline=_hex(ink),
            width=int(size * 0.01),
        )
        for x in (0.36, 0.46, 0.56, 0.66):
            draw.ellipse(
                (int(size * x), int(size * 0.68), int(size * (x + 0.035)), int(size * 0.705)),
                fill=_hex(paper),
            )
    elif prop == "coffee":
        cup = (int(size * 0.39), int(size * 0.65), int(size * 0.61), int(size * 0.78))
        draw.rounded_rectangle(cup, radius=int(size * 0.018), fill=_hex(paper), outline=_hex(ink), width=int(size * 0.008))
        draw.rounded_rectangle(
            (cup[0] + int(size * 0.012), cup[1] + int(size * 0.012), cup[2] - int(size * 0.012), cup[1] + int(size * 0.05)),
            radius=int(size * 0.008),
            fill=_hex("#5A3825"),
        )
        draw.arc(
            (cup[2] - int(size * 0.008), cup[1] + int(size * 0.02), cup[2] + int(size * 0.07), cup[3] - int(size * 0.02)),
            start=270,
            end=90,
            fill=_hex(ink),
            width=int(size * 0.012),
        )
        for x in (0.44, 0.50, 0.56):
            draw.arc(
                (int(size * x), int(size * 0.59), int(size * (x + 0.035)), int(size * 0.64)),
                start=200,
                end=340,
                fill=_hex(paper),
                width=int(size * 0.006),
            )
    elif prop == "steam":
        for x, y, radius in [(0.28, 0.27, 0.035), (0.70, 0.25, 0.042), (0.75, 0.33, 0.026)]:
            draw.ellipse(
                (int(size * x), int(size * y), int(size * (x + radius)), int(size * (y + radius * 0.8))),
                fill=_hex("#FFFFFF", 190),
            )
        draw.line((int(size * 0.70), int(size * 0.34), int(size * 0.75), int(size * 0.37)), fill=_hex("#E53935"), width=int(size * 0.012))
        draw.line((int(size * 0.725), int(size * 0.31), int(size * 0.725), int(size * 0.40)), fill=_hex("#E53935"), width=int(size * 0.012))
    elif prop == "coin":
        draw.rounded_rectangle(
            (int(size * 0.38), int(size * 0.64), int(size * 0.62), int(size * 0.73)),
            radius=int(size * 0.025),
            fill=_hex("#8D5B3E"),
            outline=_hex(ink),
            width=int(size * 0.008),
        )
        draw.ellipse(
            (int(size * 0.48), int(size * 0.72), int(size * 0.55), int(size * 0.77)),
            fill=_hex("#FFD447"),
            outline=_hex(ink),
            width=int(size * 0.005),
        )
    elif prop == "hearts":
        for x, y, hs in [(0.20, 0.28, 0.035), (0.76, 0.26, 0.045), (0.82, 0.42, 0.026)]:
            _heart(draw, size * x, size * y, size * hs, "#FF3D68")
    elif prop == "sparkle":
        for x, y, hs in [(0.19, 0.26, 0.04), (0.79, 0.33, 0.03), (0.74, 0.72, 0.024), (0.25, 0.73, 0.02)]:
            _sparkle(draw, size * x, size * y, size * hs, "#FFF9E8")
    elif prop == "focused":
        draw.rounded_rectangle(
            (int(size * 0.36), int(size * 0.69), int(size * 0.64), int(size * 0.77)),
            radius=int(size * 0.025),
            fill=_hex("#2E254A"),
            outline=_hex(ink),
            width=int(size * 0.007),
        )
        for x in (0.40, 0.60):
            draw.ellipse(
                (int(size * x), int(size * 0.715), int(size * (x + 0.028)), int(size * 0.747)),
                fill=_hex("#52F3D2"),
            )

    # Sticker-like decorative stars.
    for _ in range(7):
        sx, sy = rng.uniform(0.08, 0.92), rng.uniform(0.08, 0.92)
        if 0.20 < sx < 0.80 and 0.20 < sy < 0.78:
            continue
        _sparkle(draw, size * sx, size * sy, size * rng.uniform(0.009, 0.022), "#FFFFFF")

    # Grain + vignette.
    noise = Image.effect_noise((size, size), 22).convert("L")
    noise_rgba = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    noise_rgba.putalpha(noise.point(lambda value: int(value * 0.055)))
    canvas = Image.alpha_composite(canvas, noise_rgba)

    vignette = Image.new("L", (size, size), 0)
    vignette_draw = ImageDraw.Draw(vignette)
    vignette_draw.ellipse(
        (-size * 0.22, -size * 0.22, size * 1.22, size * 1.22),
        fill=175,
    )
    vignette = vignette.filter(ImageFilter.GaussianBlur(size * 0.12))
    dark = Image.new("RGBA", (size, size), (8, 10, 8, 255))
    dark.putalpha(ImageOps.invert(vignette).point(lambda value: int(value * 0.22)))
    canvas = Image.alpha_composite(canvas, dark)

    final = canvas.resize((1024, 1024), Image.Resampling.LANCZOS).convert("RGB")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    final.save(output_path, "PNG", optimize=True)
    return output_path


def _normalize_square(raw: bytes, output_path: Path) -> Path:
    image = Image.open(io.BytesIO(raw)).convert("RGB")
    image = ImageOps.fit(image, (1024, 1024), method=Image.Resampling.LANCZOS, centering=(0.5, 0.45))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, "PNG", optimize=True)
    return output_path


STYLE_SUFFIX = (
    " Die-cut sticker illustration, thick creamy white outline, centered square composition, "
    "bold flat cel shading, playful exaggerated expression, crisp shapes, no text, no letters, no watermark."
)


class ImageProvider:
    def __init__(self) -> None:
        self.vendor = settings.image_provider
        if self.vendor == "auto":
            self.vendor = "gemini" if settings.gemini_api_key else "openai" if settings.openai_api_key else "mock"
        self.mock = settings.mock_ai or self.vendor == "mock"
        if self.vendor not in {"gemini", "openai"}:
            self.mock = True

    async def generate(self, prompt: str, output_path: str | Path) -> Path:
        output_path = Path(output_path)
        if self.mock:
            return render_mock_illustration(prompt, output_path)
        try:
            if self.vendor == "gemini":
                raw = await self._gemini_image(prompt)
            else:
                raw = await self._openai_image(prompt)
            return _normalize_square(raw, output_path)
        except Exception as exc:
            logger.warning("Image generation failed, using local illustration: %s", exc)
            return render_mock_illustration(prompt, output_path)

    async def _gemini_image(self, prompt: str) -> bytes:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_image_model}:predict"
        )
        payload = {
            "instances": [{"prompt": prompt + STYLE_SUFFIX}],
            "parameters": {"sampleCount": 1, "aspectRatio": "1:1", "personGeneration": "allow_adult"},
        }
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(url, params={"key": settings.gemini_api_key}, json=payload)
            response.raise_for_status()
            data = response.json()
        predictions = data.get("predictions") or []
        if not predictions:
            raise RuntimeError("Gemini returned no image")
        encoded = predictions[0].get("bytesBase64Encoded") or predictions[0].get("image", {}).get("bytesBase64Encoded")
        if not encoded:
            raise RuntimeError("Gemini image response was empty")
        return base64.b64decode(encoded)

    async def _openai_image(self, prompt: str) -> bytes:
        payload = {
            "model": settings.openai_image_model,
            "prompt": prompt + STYLE_SUFFIX,
            "size": "1024x1024",
            "n": 1,
        }
        if settings.openai_image_model.startswith("gpt-image"):
            payload["output_format"] = "png"
        else:
            payload["response_format"] = "b64_json"
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                "https://api.openai.com/v1/images/generations",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
        item = (data.get("data") or [{}])[0]
        if item.get("b64_json"):
            return base64.b64decode(item["b64_json"])
        if item.get("url"):
            async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
                image_response = await client.get(item["url"])
                image_response.raise_for_status()
                return image_response.content
        raise RuntimeError("OpenAI image response was empty")


image_provider = ImageProvider()
