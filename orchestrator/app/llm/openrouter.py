from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable
from json import JSONDecodeError
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class OpenRouterError(RuntimeError):
    pass


def _iter_models(model: str, fallbacks: list[str] | None = None) -> list[str]:
    extra = fallbacks or []
    return [candidate for candidate in [model, *extra] if candidate]


def _extract_content(payload: dict[str, Any]) -> str:
    choices = payload.get("choices") or []
    if not choices:
        raise OpenRouterError("OpenRouter response does not contain choices")

    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [item.get("text", "") for item in content if isinstance(item, dict)]
        return "".join(parts)
    raise OpenRouterError("OpenRouter response content is empty")


async def chat_completion(
    model: str,
    messages: list[dict[str, Any]],
    fallbacks: list[str] | None = None,
    temperature: float = 0.2,
    max_tokens: int = 4000,
) -> str:
    if not settings.openrouter_api_key:
        raise OpenRouterError("OPENROUTER_API_KEY is not configured")

    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
        "X-Title": "AI Dev Team",
    }

    errors: list[str] = []
    async with httpx.AsyncClient(timeout=60.0) as client:
        for candidate in _iter_models(model, fallbacks):
            try:
                response = await client.post(
                    f"{settings.openrouter_base_url}/chat/completions",
                    headers=headers,
                    json={
                        "model": candidate,
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                    },
                )
                response.raise_for_status()
                return _extract_content(response.json())
            except httpx.HTTPError as exc:
                logger.warning("openrouter request failed for model=%s error=%s", candidate, exc)
                errors.append(f"{candidate}: http error")
            except OpenRouterError as exc:
                logger.warning("openrouter payload error for model=%s error=%s", candidate, exc)
                errors.append(f"{candidate}: invalid payload")

    raise OpenRouterError(
        "All OpenRouter models failed: " + ", ".join(errors or ["unknown error"])
    )


async def parse_json_with_repair(
    raw_text: str,
    *,
    repair_callback: Callable[[str], Awaitable[str]],
) -> dict[str, Any]:
    try:
        parsed = json.loads(raw_text)
        if not isinstance(parsed, dict):
            raise OpenRouterError("Expected JSON object from LLM")
        return parsed
    except (JSONDecodeError, TypeError) as exc:
        repaired_text = await repair_callback(str(exc))
        try:
            repaired = json.loads(repaired_text)
            if not isinstance(repaired, dict):
                raise OpenRouterError("Expected JSON object from repair flow")
            return repaired
        except (JSONDecodeError, TypeError) as repair_exc:
            raise OpenRouterError(f"JSON repair failed: {repair_exc}") from repair_exc

