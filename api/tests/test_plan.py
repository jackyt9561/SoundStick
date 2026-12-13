from __future__ import annotations

import pytest

from app.providers.llm_provider import detect_language, llm_provider


@pytest.mark.asyncio
async def test_mock_plan_respects_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(llm_provider, "mock", True)
    plan = await llm_provider.plan("老闆又叫我加班了", "auto")
    assert plan.recommended_mode in {"ai_generate", "web_search"}
    assert len(plan.caption_text) <= 10
    assert plan.visual_prompt
    assert plan.speech_script
    assert plan.sfx_keyword
    assert len(plan.search_queries) == 3


@pytest.mark.asyncio
async def test_english_plan_uses_english_copy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(llm_provider, "mock", True)
    plan = await llm_provider.plan("My boss asked me to work overtime again", "en")
    assert plan.caption_text.isascii()
    assert len(plan.caption_text) <= 10
    assert any("overtime" in query or "boss" in query or "office" in query for query in plan.search_queries)


def test_language_detection() -> None:
    assert detect_language("我真的謝了") == "zh-TW"
    assert detect_language("I am so done") == "en"
    assert detect_language("我真的謝了", "en") == "en"
