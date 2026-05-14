from __future__ import annotations

import pytest

from app.schemas import IntentClassification
from app.telegram import handlers
from tests.conftest import FakeUser, make_context, make_update


@pytest.mark.asyncio
async def test_bot_user_message_is_ignored(monkeypatch) -> None:
    called = {"classify": False}

    class PMStub:
        async def classify_intent(self, _text: str):
            called["classify"] = True
            raise AssertionError("Should not classify bot messages")

    monkeypatch.setattr(handlers, "get_pm_agent", lambda: PMStub())
    update = make_update("Сделай endpoint", user=FakeUser(is_bot=True, username="bot"))

    await handlers.handle_group_message(update, make_context())

    assert called["classify"] is False


@pytest.mark.asyncio
async def test_pm_agent_message_is_ignored(monkeypatch) -> None:
    called = {"classify": False}

    class PMStub:
        async def classify_intent(self, _text: str):
            called["classify"] = True
            return None

    monkeypatch.setattr(handlers, "get_pm_agent", lambda: PMStub())
    update = make_update("ok", user=FakeUser(username="pm_agent", first_name="PM Agent"))

    await handlers.handle_group_message(update, make_context())

    assert called["classify"] is False


@pytest.mark.asyncio
async def test_general_chat_routes_to_pm_answer(monkeypatch) -> None:
    called = {"general": False}

    class PMStub:
        async def classify_intent(self, _text: str):
            return IntentClassification(
                intent="general_chat",
                confidence=0.9,
                reason="question",
                extracted={},
            )

        async def answer_general_chat(self, update, text: str):
            called["general"] = text == "Как лучше сделать архитектуру?"

    monkeypatch.setattr(handlers, "get_pm_agent", lambda: PMStub())
    monkeypatch.setattr(handlers, "save_intent_log", async_noop)
    update = make_update("Как лучше сделать архитектуру?")

    await handlers.handle_group_message(update, make_context())

    assert called["general"] is True


@pytest.mark.asyncio
async def test_small_talk_routes_to_small_talk_reply(monkeypatch) -> None:
    called = {"small_talk": False}

    class PMStub:
        async def classify_intent(self, _text: str):
            return IntentClassification(
                intent="small_talk",
                confidence=0.99,
                reason="short reply",
                extracted={},
            )

        async def reply_small_talk(self, update, text: str):
            called["small_talk"] = text == "ок"

    monkeypatch.setattr(handlers, "get_pm_agent", lambda: PMStub())
    monkeypatch.setattr(handlers, "save_intent_log", async_noop)
    update = make_update("ок")

    await handlers.handle_group_message(update, make_context())

    assert called["small_talk"] is True


@pytest.mark.asyncio
async def test_unclear_routes_to_unclear_reply(monkeypatch) -> None:
    called = {"unclear": False}

    class PMStub:
        async def classify_intent(self, _text: str):
            return IntentClassification(
                intent="unclear",
                confidence=0.65,
                reason="ambiguous",
                extracted={},
            )

        async def reply_unclear(self, update, classification):
            called["unclear"] = classification.intent == "unclear"

    monkeypatch.setattr(handlers, "get_pm_agent", lambda: PMStub())
    monkeypatch.setattr(handlers, "save_intent_log", async_noop)
    update = make_update("может README поправить?")

    await handlers.handle_group_message(update, make_context())

    assert called["unclear"] is True


@pytest.mark.asyncio
async def test_low_confidence_create_task_creates_pending_confirmation(monkeypatch) -> None:
    called = {"pending": False}

    class PMStub:
        async def classify_intent(self, _text: str):
            return IntentClassification(
                intent="create_task",
                confidence=0.5,
                reason="uncertain task",
                extracted={"clean_task_description": None},
            )

    async def fake_ask_task_confirmation(update, classification):
        called["pending"] = classification.intent == "create_task"

    monkeypatch.setattr(handlers, "get_pm_agent", lambda: PMStub())
    monkeypatch.setattr(handlers, "save_intent_log", async_noop)
    monkeypatch.setattr(handlers, "ask_task_confirmation", fake_ask_task_confirmation)
    update = make_update("Надо бы README поправить")

    await handlers.handle_group_message(update, make_context())

    assert called["pending"] is True


@pytest.mark.asyncio
async def test_high_confidence_create_task_runs_workflow(monkeypatch) -> None:
    called = {"workflow": False}

    class PMStub:
        async def classify_intent(self, _text: str):
            return IntentClassification(
                intent="create_task",
                confidence=0.95,
                reason="clear task",
                extracted={"clean_task_description": "Сделай endpoint /health"},
            )

    async def fake_create_task_workflow(description: str, **kwargs):
        called["workflow"] = description == "Сделай endpoint /health"

    monkeypatch.setattr(handlers, "get_pm_agent", lambda: PMStub())
    monkeypatch.setattr(handlers, "save_intent_log", async_noop)
    monkeypatch.setattr(handlers, "create_task_workflow", fake_create_task_workflow)
    update = make_update("Сделай endpoint /health")

    await handlers.handle_group_message(update, make_context())

    assert called["workflow"] is True


async def async_noop(*_args, **_kwargs) -> None:
    return None
