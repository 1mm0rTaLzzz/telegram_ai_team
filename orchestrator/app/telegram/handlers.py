from __future__ import annotations

from typing import Any

from sqlalchemy import select

from app.config import get_settings
from app.db import AsyncSessionLocal
from app.models import ChatMessage, IntentLog, Task
from app.tasks.workflows import (
    create_pending_action,
    create_task_workflow,
    delete_pending_action,
    get_pm_agent,
    resolve_pending_confirmation,
    status_workflow,
    stop_task_workflow,
)

settings = get_settings()


def _is_agent_message(user: Any) -> bool:
    if not user:
        return False
    name = " ".join(
        [
            getattr(user, "username", "") or "",
            getattr(user, "full_name", "") or "",
            getattr(user, "first_name", "") or "",
        ]
    ).lower()
    return any(
        token in name
        for token in ("pm agent", "coder agent", "reviewer agent", "pm_agent")
    )


async def save_intent_log(
    *,
    chat_id: int | str,
    user_id: int | str | None,
    message_text: str,
    classification,
) -> None:
    async with AsyncSessionLocal() as session:
        session.add(
            IntentLog(
                chat_id=str(chat_id),
                user_id=str(user_id) if user_id is not None else None,
                message_text=message_text,
                intent=classification.intent,
                confidence=classification.confidence,
                reason=classification.reason,
                extracted=classification.extracted,
            )
        )
        await session.commit()


async def save_chat_message(
    *,
    chat_id: int | str,
    user_id: int | str | None,
    username: str | None,
    message_text: str,
    message_type: str,
    pm_response: str | None = None,
) -> None:
    async with AsyncSessionLocal() as session:
        session.add(
            ChatMessage(
                chat_id=str(chat_id),
                user_id=str(user_id) if user_id is not None else None,
                username=username,
                message_text=message_text,
                message_type=message_type,
                pm_response=pm_response,
            )
        )
        await session.commit()


async def ask_task_confirmation(update, classification) -> None:
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return
    await create_pending_action(
        chat_id=message.chat_id,
        user_id=user.id,
        message_id=message.message_id,
        payload={
            "message_text": message.text.strip(),
            "classification": classification.model_dump(),
        },
    )
    await message.reply_text(
        "Похоже, это задача для команды разработки. Создать issue и запустить агентов? "
        "Ответь reply-сообщением: да / нет"
    )


async def handle_pending_confirmation_reply(update) -> bool:
    message = update.effective_message
    user = update.effective_user
    if not message or not user or not message.reply_to_message or not message.text:
        return False

    normalized = message.text.strip().lower()
    if normalized not in {"да", "нет"}:
        return False

    pending = await resolve_pending_confirmation(
        chat_id=message.chat_id,
        user_id=user.id,
        reply_to_message_id=message.reply_to_message.message_id,
    )
    if not pending:
        return False

    await delete_pending_action(pending.id)
    if normalized == "нет":
        await message.reply_text("Ок, задачу не создаю.")
        return True

    original_text = pending.payload.get("message_text", "")
    await create_task_workflow(
        original_text,
        source_chat_id=message.chat_id,
        source_message_id=message.reply_to_message.message_id,
        created_by=str(user.id),
    )
    await message.reply_text("Принял, запускаю задачу.")
    return True


async def handle_group_message(update, context) -> None:
    message = update.effective_message
    user = update.effective_user

    if not message or not message.text:
        return

    if user and user.is_bot and settings.ignore_bot_messages:
        return

    if settings.ignore_agent_messages and _is_agent_message(user):
        return

    if await handle_pending_confirmation_reply(update):
        return

    text = message.text.strip()
    if text.startswith("/"):
        await handle_command(update, context)
        return

    pm_agent = get_pm_agent()
    classification = await pm_agent.classify_intent(text)

    await save_intent_log(
        chat_id=message.chat_id,
        user_id=user.id if user else None,
        message_text=text,
        classification=classification,
    )

    if classification.intent == "create_task":
        if classification.confidence >= settings.auto_task_confidence_threshold:
            clean_description = classification.extracted.get("clean_task_description") or text
            await create_task_workflow(
                clean_description,
                source_chat_id=message.chat_id,
                source_message_id=message.message_id,
                created_by=str(user.id) if user else None,
            )
            return

        await ask_task_confirmation(update, classification)
        return

    if classification.intent == "ask_status":
        await status_workflow(
            task_id=classification.extracted.get("task_id"),
            chat_id=message.chat_id,
        )
        return

    if classification.intent == "review_pr":
        await review_workflow(
            task_id=classification.extracted.get("task_id"),
            pr_number=classification.extracted.get("pr_number"),
            chat_id=message.chat_id,
        )
        return

    if classification.intent == "stop_task":
        await stop_task_workflow(
            task_id=classification.extracted.get("task_id"),
            chat_id=message.chat_id,
        )
        return

    if classification.intent == "unclear":
        await pm_agent.reply_unclear(update, classification)
        return

    if classification.intent == "small_talk":
        await pm_agent.reply_small_talk(update, text)
        return

    await pm_agent.answer_general_chat(update, text)


async def handle_task_command(update, _context) -> None:
    message = update.effective_message
    user = update.effective_user
    if not message or not message.text:
        return
    description = message.text.partition(" ")[2].strip()
    if not description:
        await message.reply_text("Использование: /task <description>")
        return
    await create_task_workflow(
        description,
        source_chat_id=message.chat_id,
        source_message_id=message.message_id,
        created_by=str(user.id) if user else None,
    )


async def handle_status_command(update, _context) -> None:
    message = update.effective_message
    if not message:
        return
    task_id = message.text.partition(" ")[2].strip() or None
    status = await status_workflow(task_id=task_id, chat_id=message.chat_id)
    await message.reply_text(status)


async def handle_review_command(update, _context) -> None:
    message = update.effective_message
    if not message:
        return
    argument = message.text.partition(" ")[2].strip()
    task_id = argument if argument.upper().startswith("TASK-") else None
    pr_number = int(argument.lstrip("#")) if argument and argument.lstrip("#").isdigit() else None
    status = await review_workflow(
        task_id=task_id,
        pr_number=pr_number,
        chat_id=message.chat_id,
    )
    await message.reply_text(status)


async def handle_stop_command(update, _context) -> None:
    message = update.effective_message
    if not message:
        return
    task_id = message.text.partition(" ")[2].strip() or None
    status = await stop_task_workflow(task_id=task_id, chat_id=message.chat_id)
    await message.reply_text(status)


async def handle_help_command(update, _context) -> None:
    message = update.effective_message
    if message:
        await message.reply_text(
            "/task <description>\n"
            "/status <task_id>\n"
            "/review <task_id или pr_number>\n"
            "/stop <task_id>\n"
            "/help"
        )


async def handle_command(update, context) -> None:
    message = update.effective_message
    if not message or not message.text:
        return
    command = message.text.split()[0].lower()
    handlers = {
        "/task": handle_task_command,
        "/status": handle_status_command,
        "/review": handle_review_command,
        "/stop": handle_stop_command,
        "/help": handle_help_command,
    }
    handler = handlers.get(command)
    if handler:
        await handler(update, context)


async def get_recent_tasks(limit: int = 20) -> list[Any]:
    async with AsyncSessionLocal() as session:
        result = await session.scalars(
            select(ChatMessage).order_by(ChatMessage.created_at.desc()).limit(limit)
        )
        return list(result.all())


async def review_workflow(
    *,
    task_id: str | None,
    pr_number: int | None,
    chat_id: int | str | None,
) -> str:
    from app.tasks.workflows import enqueue_reviewer_workflow

    if task_id:
        await enqueue_reviewer_workflow(task_id)
        message = f"Review запущен для {task_id}."
    elif pr_number is not None:
        async with AsyncSessionLocal() as session:
            task = await session.scalar(select(Task).where(Task.github_pr_number == pr_number))
            if not task:
                message = f"PR #{pr_number} не найден."
            else:
                await enqueue_reviewer_workflow(task.task_id)
                message = f"Review запущен для PR #{pr_number}."
    else:
        message = "Не удалось определить PR или task_id для review."

    await save_chat_message(
        chat_id=chat_id or "unknown",
        user_id=None,
        username="pm_agent",
        message_text=message,
        message_type="review_status",
        pm_response=message,
    )
    return message
