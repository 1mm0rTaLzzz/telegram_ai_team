import pytest

from app.llm.openrouter import OpenRouterError, parse_json_with_repair


@pytest.mark.asyncio
async def test_invalid_json_triggers_repair() -> None:
    attempts: list[str] = []

    async def repair(error: str) -> str:
        attempts.append(error)
        return '{"intent": "small_talk"}'

    result = await parse_json_with_repair("not-json", repair_callback=repair)

    assert result == {"intent": "small_talk"}
    assert attempts


@pytest.mark.asyncio
async def test_json_repair_failure_raises() -> None:
    async def repair(_error: str) -> str:
        return "{still-bad-json"

    with pytest.raises(OpenRouterError):
        await parse_json_with_repair("not-json", repair_callback=repair)

