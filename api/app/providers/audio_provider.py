from __future__ import annotations

import logging
import math
import random
import re
import wave
from dataclasses import dataclass
from pathlib import Path

import httpx

from app.config import settings
from app.services import media_packager

logger = logging.getLogger(__name__)

SAMPLE_RATE = 44100


@dataclass
class AudioResult:
    path: Path
    duration: float
    voice_provider: str
    sfx_provider: str
    sfx_used: str | None


def _write_wav(path: Path, samples: list[float]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for sample in samples:
            clipped = max(-1.0, min(1.0, sample))
            value = int(clipped * 32767)
            frames += value.to_bytes(2, "little", signed=True) * 2
        handle.writeframes(bytes(frames))
    return path


def _tone(samples: list[float], start: float, duration: float, freq: float, volume: float, glide: float = 0.0) -> None:
    begin = int(start * SAMPLE_RATE)
    total = int(duration * SAMPLE_RATE)
    for index in range(total):
        position = begin + index
        if position >= len(samples):
            break
        t = index / SAMPLE_RATE
        envelope = min(1.0, t / 0.012) * max(0.0, 1.0 - t / max(duration, 0.01))
        frequency = freq + glide * (index / max(total, 1))
        value = math.sin(math.tau * frequency * t)
        value += 0.24 * math.sin(math.tau * frequency * 2.01 * t)
        value += 0.11 * math.sin(math.tau * frequency * 3.97 * t)
        samples[position] += value * envelope * volume


def _mock_voice(script: str, path: Path) -> Path:
    language_is_zh = bool(re.search(r"[\u3400-\u9fff]", script))
    syllables = max(5, min(15, len(script) // (2 if language_is_zh else 5)))
    duration = max(1.15, min(4.7, syllables * (0.28 if language_is_zh else 0.22) + 0.25))
    samples = [0.0] * int(duration * SAMPLE_RATE)
    rng = random.Random(script[:40])
    cursor = 0.08
    base = 175 if language_is_zh else 150
    for index in range(syllables):
        note_duration = min(duration - cursor, rng.uniform(0.14, 0.3))
        if note_duration <= 0.02:
            break
        contour = [0, 4, 7, 5, 2, 0, -2][index % 7]
        freq = base * (2 ** (contour / 12)) * (1.12 if index % 3 == 0 else 1.0)
        _tone(samples, cursor, note_duration, freq, 0.22, glide=18 if index % 2 else -14)
        cursor += note_duration + rng.uniform(0.02, 0.07)
    # Gently band-limited breath noise makes the synthesized line feel less like a test tone.
    for index in range(int(0.04 * SAMPLE_RATE)):
        samples[index] += rng.uniform(-0.03, 0.03) * (1 - index / (0.04 * SAMPLE_RATE))
    return _write_wav(path, samples)


def _mock_sfx(keyword: str, path: Path) -> Path:
    keyword = (keyword or "pop").lower()
    if "boom" in keyword or "bass" in keyword or "thud" in keyword:
        duration = 0.85
        samples = [0.0] * int(duration * SAMPLE_RATE)
        _tone(samples, 0, 0.75, 82, 0.65, glide=-52)
        _tone(samples, 0, 0.38, 47, 0.45, glide=-8)
        rng = random.Random(2)
        for index in range(int(0.16 * SAMPLE_RATE)):
            samples[index] += rng.uniform(-0.2, 0.2) * (1 - index / (0.16 * SAMPLE_RATE))
        return _write_wav(path, samples)
    if "rim" in keyword or "drum" in keyword or "hit" in keyword:
        duration = 0.5
        samples = [0.0] * int(duration * SAMPLE_RATE)
        for offset in (0.0, 0.12, 0.24):
            _tone(samples, offset, 0.09, 820, 0.35, glide=-620)
        _tone(samples, 0.35, 0.13, 180, 0.35, glide=-90)
        return _write_wav(path, samples)
    if "alarm" in keyword or "clock" in keyword:
        duration = 0.9
        samples = [0.0] * int(duration * SAMPLE_RATE)
        for offset in (0.0, 0.22, 0.44):
            _tone(samples, offset, 0.11, 1046, 0.25)
            _tone(samples, offset + 0.06, 0.11, 1318, 0.19)
        return _write_wav(path, samples)
    if "cash" in keyword or "coin" in keyword:
        duration = 0.65
        samples = [0.0] * int(duration * SAMPLE_RATE)
        _tone(samples, 0, 0.35, 1660, 0.25, glide=420)
        _tone(samples, 0.16, 0.4, 2210, 0.2, glide=-180)
        return _write_wav(path, samples)
    duration = 0.55
    samples = [0.0] * int(duration * SAMPLE_RATE)
    _tone(samples, 0, 0.42, 523, 0.28, glide=260)
    _tone(samples, 0.08, 0.4, 784, 0.18, glide=180)
    return _write_wav(path, samples)


async def _edge_tts(script: str, language: str, voice_style: str, output: Path) -> Path:
    import edge_tts

    voices_zh = {
        "cute": "zh-TW-HsiaoChenNeural",
        "drama": "zh-TW-YunJheNeural",
        "deadpan": "zh-TW-YunJheNeural",
        "radio": "zh-TW-HsiaoYuNeural",
    }
    voices_en = {
        "cute": "en-US-AnaNeural",
        "drama": "en-US-GuyNeural",
        "deadpan": "en-US-AriaNeural",
        "radio": "en-US-ChristopherNeural",
    }
    voice = (voices_zh if language == "zh-TW" else voices_en).get(voice_style, voices_zh["cute"] if language == "zh-TW" else voices_en["cute"])
    rate = "+10%" if voice_style == "cute" else "-4%" if voice_style == "deadpan" else "+2%"
    pitch = "+14Hz" if voice_style == "cute" else "-6Hz" if voice_style == "drama" else "+0Hz"
    communicate = edge_tts.Communicate(script, voice, rate=rate, pitch=pitch)
    await communicate.save(str(output))
    return output


async def _openai_tts(script: str, language: str, voice_style: str, output: Path) -> Path:
    voice = {
        "cute": "coral",
        "drama": "ash",
        "deadpan": "ballad",
        "radio": "verse",
    }.get(voice_style, "coral")
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            "https://api.openai.com/v1/audio/speech",
            headers={"Authorization": f"Bearer {settings.openai_api_key}"},
            json={
                "model": settings.openai_tts_model,
                "voice": voice,
                "input": script,
                "response_format": "mp3",
                "instructions": "Warm, playful meme voice. Snappy delivery, clear diction, no long pauses.",
            },
        )
        response.raise_for_status()
        output.write_bytes(response.content)
    return output


async def _elevenlabs_tts(script: str, output: Path) -> Path:
    voice_id = settings.elevenlabs_voice_id
    async with httpx.AsyncClient(timeout=75) as client:
        response = await client.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
            params={"output_format": "mp3_44100_128"},
            headers={
                "xi-api-key": settings.elevenlabs_api_key,
                "Accept": "audio/mpeg",
                "Content-Type": "application/json",
            },
            json={
                "text": script,
                "model_id": settings.elevenlabs_tts_model,
                "voice_settings": {
                    "stability": 0.4,
                    "similarity_boost": 0.72,
                    "style": 0.35,
                    "use_speaker_boost": True,
                },
            },
        )
        response.raise_for_status()
        output.write_bytes(response.content)
    return output


async def _elevenlabs_sfx(keyword: str, output: Path) -> Path:
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            "https://api.elevenlabs.io/v1/sound-generation",
            headers={"xi-api-key": settings.elevenlabs_api_key, "Accept": "audio/mpeg"},
            json={
                "text": f"short cartoon meme sound effect: {keyword}",
                "duration_seconds": 1.2,
                "prompt_influence": 0.7,
            },
        )
        response.raise_for_status()
        output.write_bytes(response.content)
    return output


async def _freesound_sfx(keyword: str, output: Path, temp_dir: Path) -> Path:
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(
            "https://freesound.org/apiv2/search/text/",
            params={
                "query": keyword,
                "fields": "id,name,previews,duration",
                "page_size": 8,
                "filter": "duration:[0.2 TO 3.5]",
                "token": settings.freesound_api_key,
            },
        )
        response.raise_for_status()
        results = response.json().get("results") or []
    if not results:
        raise RuntimeError("No Freesound result")
    url = results[0].get("previews", {}).get("preview-hq-mp3")
    if not url:
        raise RuntimeError("No Freesound preview")
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        audio = await client.get(url)
        audio.raise_for_status()
        if len(audio.content) > 6 * 1024 * 1024:
            raise RuntimeError("SFX download too large")
        raw = temp_dir / "sfx.mp3"
        raw.write_bytes(audio.content)
    return await media_packager.convert_to_wav(raw, output)


class AudioProvider:
    def __init__(self) -> None:
        self.vendor = settings.audio_provider
        if self.vendor == "auto":
            self.vendor = "edge" if not settings.mock_ai else "mock"
        if self.vendor not in {"edge", "openai", "mock", "elevenlabs"}:
            self.vendor = "edge"
        if self.vendor == "elevenlabs" and not settings.elevenlabs_api_key:
            logger.warning("ELEVENLABS_API_KEY is missing; using Edge TTS")
            self.vendor = "edge"
        self.mock = settings.mock_ai or self.vendor == "mock"

    async def generate(
        self,
        script: str,
        *,
        language: str,
        voice_style: str,
        sfx_keyword: str,
        output_path: str | Path,
        temp_dir: str | Path,
    ) -> AudioResult:
        output_path = Path(output_path)
        temp_dir = Path(temp_dir)
        temp_dir.mkdir(parents=True, exist_ok=True)
        voice_provider = "mock"
        sfx_provider = "mock"

        voice_raw = temp_dir / "voice.mp3"
        sfx_raw = temp_dir / "sfx.mp3"
        voice_path: Path | None = None
        sfx_path: Path | None = None

        if script.strip():
            if self.mock:
                voice_path = _mock_voice(script, temp_dir / "voice.wav")
            else:
                try:
                    if self.vendor == "openai":
                        await _openai_tts(script, language, voice_style, voice_raw)
                        voice_provider = "openai"
                    elif self.vendor == "elevenlabs":
                        await _elevenlabs_tts(script, voice_raw)
                        voice_provider = "elevenlabs"
                    else:
                        await _edge_tts(script, language, voice_style, voice_raw)
                        voice_provider = "edge-tts"
                    voice_path = await media_packager.convert_to_wav(voice_raw, temp_dir / "voice.wav")
                except Exception as exc:
                    logger.warning("TTS failed, using local synth voice: %s", exc)
                    voice_path = _mock_voice(script, temp_dir / "voice.wav")
                    voice_provider = "mock"

        if sfx_keyword.strip():
            if settings.elevenlabs_api_key and not self.mock:
                try:
                    await _elevenlabs_sfx(sfx_keyword, sfx_raw)
                    sfx_path = await media_packager.convert_to_wav(sfx_raw, temp_dir / "sfx.wav")
                    sfx_provider = "elevenlabs"
                except Exception as exc:
                    logger.warning("ElevenLabs SFX failed: %s", exc)
            if sfx_path is None and settings.freesound_api_key and not self.mock:
                try:
                    sfx_path = await _freesound_sfx(sfx_keyword, temp_dir / "sfx.wav", temp_dir)
                    sfx_provider = "freesound"
                except Exception as exc:
                    logger.warning("Freesound SFX failed: %s", exc)
            if sfx_path is None:
                sfx_path = _mock_sfx(sfx_keyword, temp_dir / "sfx.wav")
                sfx_provider = "mock"

        if voice_path is None and sfx_path is None:
            voice_path = _mock_voice("嗯", temp_dir / "voice.wav")
            voice_provider = "mock"

        if voice_path is not None:
            voice_duration = await media_packager.media_duration(voice_path)
        else:
            voice_duration = 0.0
        duration = max(1.15, min(5.0, voice_duration if voice_duration > 0 else 1.4))

        if voice_path is None:
            voice_path = _write_wav(temp_dir / "silence.wav", [0.0] * int(duration * SAMPLE_RATE))

        await media_packager.mix_audio_tracks(
            voice_path,
            sfx_path,
            output_path,
            duration=duration,
        )
        return AudioResult(
            path=output_path,
            duration=duration,
            voice_provider=voice_provider,
            sfx_provider=sfx_provider if sfx_path else "none",
            sfx_used=sfx_keyword if sfx_path else None,
        )

    async def generate_sfx(self, keyword: str, output_path: str | Path, temp_dir: str | Path) -> Path:
        """Generate a standalone SFX bed for silent web clips."""
        output_path = Path(output_path)
        temp_dir = Path(temp_dir)
        temp_dir.mkdir(parents=True, exist_ok=True)
        sfx_path = temp_dir / "clip_sfx.wav"
        if settings.elevenlabs_api_key and not self.mock:
            try:
                raw = temp_dir / "clip_sfx.mp3"
                await _elevenlabs_sfx(keyword, raw)
                sfx_path = await media_packager.convert_to_wav(raw, sfx_path)
            except Exception:
                sfx_path = _mock_sfx(keyword, sfx_path)
        else:
            sfx_path = _mock_sfx(keyword, sfx_path)
        # Loop the short hit into a gentle 5 second bed.
        await media_packager.mix_audio_tracks(
            _write_wav(temp_dir / "silent_bed.wav", [0.0] * SAMPLE_RATE),
            sfx_path,
            output_path,
            duration=5.2,
        )
        return output_path


audio_provider = AudioProvider()
