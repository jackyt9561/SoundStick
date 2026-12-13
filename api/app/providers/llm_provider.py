from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import settings
from app.models import PlanResponse

logger = logging.getLogger(__name__)


def detect_language(text: str, requested: str = "auto") -> str:
    if requested in {"zh-TW", "en"}:
        return requested
    return "zh-TW" if re.search(r"[\u3400-\u9fff]", text) else "en"


@dataclass(frozen=True)
class StickerTheme:
    key: str
    caption_zh: str
    caption_en: str
    speech_zh: str
    speech_en: str
    visual: str
    sfx: str
    queries_zh: tuple[str, str, str]
    queries_en: tuple[str, str, str]


THEMES: tuple[StickerTheme, ...] = (
    StickerTheme(
        "work",
        "又加班？",
        "OT AGAIN?",
        "老闆又叫我加班了，我真的謝了。",
        "My boss asked me to work overtime. Again. I am so done.",
        "A comically exhausted office worker mascot in a crooked tie, slumped over a laptop, "
        "with a tiny angry boss cloud floating nearby, thick die-cut sticker outline, flat cel shading, "
        "acid lime and coral palette, dramatic comic burst, no text",
        "vine boom",
        ("老闆 加班 梗 影片", "overtime work meme short", "社畜 反應 迷因"),
        ("overtime work meme short", "boss asking overtime reaction", "office worker funny short"),
    ),
    StickerTheme(
        "tired",
        "先躺一下",
        "GIVE ME 5",
        "我現在只想躺平，誰都別叫我。",
        "I just want to lie down. Nobody call me.",
        "A squishy sleepy blob mascot melting into a puddle on the floor, tiny Zzz floating up, "
        "half-closed eyes, cozy blanket, thick white sticker border, soft pastel peach and lilac palette, "
        "playful flat illustration, no text",
        "soft thud",
        ("躺平 迷因 影片", "so tired meme short", "想睡 反應 影片"),
        ("so tired meme short", "lying down funny animation", "sleepy reaction meme"),
    ),
    StickerTheme(
        "coffee",
        "咖啡續命",
        "COFFEE!",
        "再一杯咖啡，我還能再撐一下。",
        "One more coffee and I can definitely survive this.",
        "A jittery sleepy mascot hugging an oversized takeaway coffee cup, tiny steam swirls and wide awake eyes, "
        "thick die-cut sticker outline, warm caramel and forest green palette, cozy comic illustration, no text",
        "coffee machine",
        ("咖啡 續命 梗", "coffee addiction meme short", "咖啡 反應 影片"),
        ("coffee addiction meme", "coffee lover funny short", "caffeine reaction meme"),
    ),
    StickerTheme(
        "angry",
        "你禮貌嗎",
        "EXCUSE ME?",
        "你禮貌嗎？我真的會被你氣死。",
        "Excuse me? Are you serious right now?",
        "A tiny furious round mascot with steam bursting from its head, crossed arms, one raised eyebrow, "
        "comic anger veins and red burst background, thick die-cut white outline, bold graphic sticker art, "
        "hot coral and cream palette, no text",
        "rimshot",
        ("你禮貌嗎 梗", "angry reaction meme short", "生氣 動畫 迷因"),
        ("angry reaction meme short", "excuse me meme", "furious cartoon reaction"),
    ),
    StickerTheme(
        "money",
        "錢包好薄",
        "BROKE MODE",
        "我的錢包，怎麼又變成透明的了？",
        "Why is my wallet transparent again?",
        "A worried cute mascot holding a moth-eaten wallet upside down, a single coin falling out, "
        "dramatic spotlight, thick sticker outline, retro comic print texture, mustard yellow and teal palette, "
        "no text",
        "cash register",
        ("錢包 空了 迷因", "broke wallet meme short", "月底 吃土 梗"),
        ("broke wallet meme", "no money funny reaction", "payday meme short"),
    ),
    StickerTheme(
        "food",
        "餓到生氣",
        "HANGRY",
        "我餓到現在看誰都像雞排。",
        "I am so hungry I am seeing fried chicken everywhere.",
        "A hangry mascot with a giant rumbling stomach, clutching a fork and knife, floating food doodles, "
        "thick die-cut sticker border, vivid tomato red and butter yellow palette, playful comic illustration, "
        "no text",
        "drum hit",
        ("餓到生氣 梗", "hangry meme short", "想吃飯 反應 影片"),
        ("hangry meme short", "hungry reaction funny", "food craving meme"),
    ),
    StickerTheme(
        "sleep",
        "不想起床",
        "5 MIN MORE",
        "再睡五分鐘，就五分鐘。",
        "Five more minutes. Just five. I promise.",
        "A sleepy mascot wrapped like a burrito in a duvet, alarm clock flying across the room, "
        "morning sun rays, thick white sticker outline, dreamy blue and warm orange palette, cute flat art, "
        "no text",
        "alarm",
        ("不想起床 梗", "five more minutes meme short", "賴床 動畫"),
        ("five more minutes meme", "waking up funny short", "morning alarm meme"),
    ),
    StickerTheme(
        "love",
        "心動警報",
        "HEART!",
        "完蛋，我好像有點心動。",
        "Uh oh. I think I like you.",
        "A flustered mascot with pink cheeks hiding behind its hands, tiny hearts and alarm lights everywhere, "
        "thick die-cut sticker border, bubblegum pink and cherry red palette, glossy playful illustration, no text",
        "sparkle",
        ("心動 警報 梗", "crush reaction meme short", "害羞 動畫 迷因"),
        ("crush reaction meme", "heart alert funny animation", "shy meme short"),
    ),
    StickerTheme(
        "gaming",
        "再一場就好",
        "ONE MORE",
        "再一場就好，真的最後一場。",
        "One more game. This is definitely the last one.",
        "A hyper-focused gamer mascot lit by monitor glow, holding a controller, clock spinning behind, "
        "thick die-cut sticker outline, neon violet and cyan palette, arcade poster energy, no text",
        "arcade",
        ("再一場 遊戲 迷因", "one more game meme short", "打遊戲 反應 影片"),
        ("one more game meme", "gamer reaction funny", "gaming addiction short"),
    ),
    StickerTheme(
        "thanks",
        "我真的謝了",
        "WOW THANKS",
        "我真的謝了，謝謝你喔。",
        "Wow. Thanks. Really. Amazing.",
        "A deadpan mascot giving a slow sarcastic thumbs up, tiny sparkle and a withering stare, "
        "thick die-cut sticker outline, muted sage and hot pink palette, editorial sticker illustration, no text",
        "rimshot",
        ("我真的謝了 梗", "sarcastic thanks meme short", "無言 反應 迷因"),
        ("sarcastic thanks meme", "slow thumbs up reaction", "deadpan meme short"),
    ),
)


def _select_theme(prompt: str) -> StickerTheme:
    lowered = prompt.lower()
    keyword_map = {
        "work": ("加班", "老闆", "上班", "工作", "社畜", "overtime", "boss", "work", "deadline"),
        "tired": ("累", "躺", "沒力", "疲倦", "tired", "exhausted", "lie down"),
        "coffee": ("咖啡", "coffee", "caffeine", "latte", "續命"),
        "angry": ("氣", "生氣", "禮貌", "怒", "煩", "angry", "mad", "annoying", "rude"),
        "money": ("錢", "窮", "吃土", "薪水", "money", "broke", "wallet", "salary"),
        "food": ("餓", "吃", "雞排", "food", "hungry", "eat", "dinner"),
        "sleep": ("睡", "起床", "賴床", "sleep", "wake", "alarm"),
        "love": ("心動", "喜歡", "愛", "暈船", "love", "crush", "like"),
        "gaming": ("遊戲", "打機", "game", "gaming", "play"),
        "thanks": ("謝", "感謝", "thanks", "thank"),
    }
    scores: dict[str, int] = {}
    for key, words in keyword_map.items():
        score = sum(3 if word.lower() in lowered else 0 for word in words)
        if score:
            scores[key] = score
    if scores:
        key = max(scores, key=scores.get)
        return next(theme for theme in THEMES if theme.key == key)
    return THEMES[0] if re.search(r"[\u3400-\u9fff]", prompt) else THEMES[8]


def _fallback_plan(prompt: str, language: str) -> PlanResponse:
    lang = detect_language(prompt, language)
    theme = _select_theme(prompt)
    caption = theme.caption_zh if lang == "zh-TW" else theme.caption_en
    speech = prompt if lang == "zh-TW" else prompt
    # Keep the spoken line short enough to fit a five second sticker.
    if len(speech) > 48:
        speech = speech[:46].rstrip("，,。 ") + ("。" if lang == "zh-TW" else ".")
    visual = theme.visual
    if lang == "zh-TW":
        visual += f", inspired by this situation: {prompt}"
    else:
        visual += f", inspired by this situation: {prompt}"
    search_hints = ("影片", "片段", "迷因", "meme", "clip", "電影", "台詞", "新聞", "video")
    recommended = "web_search" if any(hint in prompt.lower() for hint in search_hints) else "ai_generate"
    return PlanResponse(
        recommended_mode=recommended,
        visual_prompt=visual[:900],
        caption_text=caption[:10],
        speech_script=speech,
        sfx_keyword=theme.sfx,
        search_queries=list(theme.queries_zh if lang == "zh-TW" else theme.queries_en),
    )


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("Provider did not return JSON")
    return json.loads(text[start : end + 1])


def _trim_to(value: Any, limit: int, fallback: str) -> str:
    if not isinstance(value, str) or not value.strip():
        return fallback
    return " ".join(value.split())[:limit]


def _normalize_plan(payload: dict[str, Any], fallback: PlanResponse) -> PlanResponse:
    mode = payload.get("recommended_mode")
    if mode not in {"ai_generate", "web_search"}:
        mode = fallback.recommended_mode
    queries = payload.get("search_queries")
    if not isinstance(queries, list):
        queries = fallback.search_queries
    clean_queries = []
    for item in queries:
        if isinstance(item, str) and item.strip() and item.strip() not in clean_queries:
            clean_queries.append(item.strip()[:100])
    if not clean_queries:
        clean_queries = fallback.search_queries
    return PlanResponse(
        recommended_mode=mode,
        visual_prompt=_trim_to(payload.get("visual_prompt"), 900, fallback.visual_prompt),
        caption_text=_trim_to(payload.get("caption_text"), 10, fallback.caption_text),
        speech_script=_trim_to(payload.get("speech_script"), 100, fallback.speech_script),
        sfx_keyword=_trim_to(payload.get("sfx_keyword"), 40, fallback.sfx_keyword),
        search_queries=clean_queries[:3],
    )


class LLMProvider:
    def __init__(self) -> None:
        self.mock = settings.mock_ai or settings.llm_provider == "mock"
        self.vendor = settings.llm_provider
        if self.vendor == "auto":
            self.vendor = "gemini" if settings.gemini_api_key else "openai" if settings.openai_api_key else "mock"
        if self.vendor not in {"gemini", "openai"}:
            self.mock = True

    async def plan(self, prompt: str, language: str = "auto") -> PlanResponse:
        fallback = _fallback_plan(prompt, language)
        if self.mock:
            return fallback
        try:
            return await self._remote_plan(prompt, language, fallback)
        except Exception as exc:
            logger.warning("LLM planning failed, using local planner: %s", exc)
            return fallback

    async def expand_queries(self, prompt: str, language: str = "auto", limit: int = 3) -> list[str]:
        plan = await self.plan(prompt, language)
        queries = plan.search_queries[:limit]
        return queries or [prompt[:80]]

    async def _remote_plan(self, prompt: str, language: str, fallback: PlanResponse) -> PlanResponse:
        lang = detect_language(prompt, language)
        instruction = (
            "You are a senior meme creative director for WhatsApp audio stickers. "
            "Return ONLY a JSON object with exactly these keys: recommended_mode "
            "('ai_generate' or 'web_search'), visual_prompt (English, vivid sticker illustration prompt, "
            "no text in image), caption_text (max 10 characters, punchy, in the user's language), "
            "speech_script (one spoken sentence, max 60 Chinese chars or 20 English words), "
            "sfx_keyword (short English sound effect search term), search_queries (array of exactly 3 "
            "YouTube/meme search query strings). The caption and speech must be in "
            f"{'Traditional Chinese' if lang == 'zh-TW' else 'English'}. "
            f"User's one-sentence idea: {prompt}"
        )
        if self.vendor == "gemini":
            text = await self._gemini_text(instruction)
        else:
            text = await self._openai_text(instruction)
        return _normalize_plan(_extract_json(text), fallback)

    async def _gemini_text(self, instruction: str) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_llm_model}:generateContent"
        )
        payload = {
            "contents": [{"role": "user", "parts": [{"text": instruction}]}],
            "generationConfig": {
                "temperature": 0.9,
                "maxOutputTokens": 800,
                "responseMimeType": "application/json",
            },
        }
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(url, params={"key": settings.gemini_api_key}, json=payload)
            response.raise_for_status()
            data = response.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    async def _openai_text(self, instruction: str) -> str:
        payload = {
            "model": settings.openai_llm_model,
            "messages": [
                {"role": "system", "content": "You reply with valid JSON only."},
                {"role": "user", "content": instruction},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.9,
        }
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
        return data["choices"][0]["message"]["content"]


llm_provider = LLMProvider()
