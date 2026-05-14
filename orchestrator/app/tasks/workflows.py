from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, desc, select

from app.agents import CoderAgent, PMAgent, ReviewerAgent
from app.config import get_settings
from app.db import AsyncSessionLocal
from app.github import GitHubClient
from app.github.git_ops import (
    build_branch_name,
    build_issue_body,
    build_pr_body,
    ensure_allowed_branch,
    ensure_allowed_paths,
    extract_verdict,
)
from app.llm.router import LLMRouter
from app.models import PendingAction, PullRequest, Task, TaskEvent

logger = logging.getLogger(__name__)
settings = get_settings()


def generate_next_task_id(last_task_id: str | None) -> str:
    if not last_task_id:
        return "TASK-001"
    prefix, raw_number = last_task_id.split("-")
    return f"{prefix}-{int(raw_number) + 1:03d}"


def get_llm_router() -> LLMRouter:
    return LLMRouter(settings)


def get_pm_agent() -> PMAgent:
    return PMAgent(settings, get_llm_router())


def get_coder_agent() -> CoderAgent:
    return CoderAgent(settings, get_llm_router())


def get_reviewer_agent() -> ReviewerAgent:
    return ReviewerAgent(settings, get_llm_router())


def get_github_client() -> GitHubClient:
    return GitHubClient(settings)


async def send_telegram_status(chat_id: str | None, text: str) -> None:
    if not chat_id:
        logger.info("telegram status skipped: %s", text)
        return
    logger.info("telegram message chat_id=%s text=%s", chat_id, text)


async def enqueue_coder_workflow(task_id: str) -> None:
    from app.tasks.queue import run_coder_workflow

    run_coder_workflow.delay(task_id)


async def enqueue_reviewer_workflow(task_id: str) -> None:
    from app.tasks.queue import run_reviewer_workflow

    run_reviewer_workflow.delay(task_id)


async def create_task_workflow(
    user_text: str,
    *,
    source_chat_id: str | int | None,
    source_message_id: str | int | None,
    created_by: str | None = None,
) -> str:
    github = get_github_client()
    pm_agent = get_pm_agent()
    source_chat_id_str = str(source_chat_id) if source_chat_id is not None else None
    source_message_id_str = str(source_message_id) if source_message_id is not None else None

    async with AsyncSessionLocal() as session:
        task: Task | None = None
        try:
            draft = await pm_agent.draft_issue(user_text)
            latest_task_id = await session.scalar(select(Task.task_id).order_by(desc(Task.task_id)).limit(1))
            task_id = generate_next_task_id(latest_task_id)

            task = Task(
                task_id=task_id,
                title=draft.title,
                description=draft.description,
                acceptance_criteria=draft.acceptance_criteria,
                priority=draft.priority,
                status="created",
                assigned_agent=settings.coder_agent_name,
                created_by=created_by,
                source_chat_id=source_chat_id_str,
                source_message_id=source_message_id_str,
            )
            session.add(task)
            session.add(
                TaskEvent(
                    task_id=task_id,
                    agent_name=settings.pm_agent_name,
                    event_type="task_created",
                    payload={"source_text": user_text},
                )
            )
            await session.commit()

            issue_url = "GitHub not configured"
            if github.enabled:
                body = build_issue_body(task_id, draft, user_text)
                issue_number, issue_url = await github.create_issue(draft.title, body)
                task.github_issue_number = issue_number
            task.status = "issue_created"
            session.add(
                TaskEvent(
                    task_id=task_id,
                    agent_name=settings.pm_agent_name,
                    event_type="issue_created",
                    payload={"issue_url": issue_url},
                )
            )
            await session.commit()

            await send_telegram_status(
                source_chat_id_str,
                f"[PM] {task_id} создана. GitHub Issue: {issue_url}",
            )
            await enqueue_coder_workflow(task_id)
            return task_id
        except Exception as exc:
            logger.exception("create_task_workflow failed task=%s", task.task_id if task else None)
            if task:
                task.status = "failed"
                session.add(
                    TaskEvent(
                        task_id=task.task_id,
                        agent_name=settings.pm_agent_name,
                        event_type="failed",
                        payload={"error": str(exc)},
                    )
                )
                await session.commit()
            raise


async def coder_workflow(task_id: str) -> None:
    github = get_github_client()
    coder_agent = get_coder_agent()

    async with AsyncSessionLocal() as session:
        task = await session.scalar(select(Task).where(Task.task_id == task_id))
        if not task:
            raise ValueError(f"Task {task_id} not found")
        if task.status == "stopped":
            return

        try:
            task.status = "coding"
            session.add(
                TaskEvent(
                    task_id=task_id,
                    agent_name=settings.coder_agent_name,
                    event_type="coding_started",
                    payload={},
                )
            )
            issue_context = (
                f"Task ID: {task.task_id}\n"
                f"Title: {task.title}\n"
                f"Description: {task.description}\n"
                f"Acceptance Criteria: {task.acceptance_criteria}\n"
            )
            plan = await coder_agent.build_plan(issue_context)
            ensure_allowed_paths([file.path for file in plan.files_to_change])

            branch_name = build_branch_name(task.task_id, task.title)
            ensure_allowed_branch(branch_name)
            if github.enabled:
                await github.create_branch(branch_name, settings.github_default_branch)

            for file_change in plan.files_to_change:
                if github.enabled:
                    await github.create_or_update_file(
                        file_change.path,
                        file_change.content,
                        plan.commit_message,
                        branch_name,
                    )

            pr_body = plan.pr_body
            if task.task_id not in pr_body:
                pr_body = build_pr_body(task.task_id, plan.pr_body, "See PR description.")

            pr_url = "GitHub not configured"
            pr_number = task.github_pr_number or 1
            if github.enabled:
                pr_number, pr_url = await github.create_pull_request(
                    plan.pr_title,
                    pr_body,
                    branch_name,
                    settings.github_default_branch,
                )
            pull_request = PullRequest(
                task_id=task.task_id,
                pr_number=pr_number,
                branch_name=branch_name,
                status="open",
                review_status="review_in_progress",
            )
            session.add(pull_request)
            task.github_pr_number = pr_number
            task.status = "pr_opened"
            session.add(
                TaskEvent(
                    task_id=task_id,
                    agent_name=settings.coder_agent_name,
                    event_type="pr_opened",
                    payload={"branch_name": branch_name, "pr_url": pr_url},
                )
            )
            await session.commit()
            await send_telegram_status(
                task.source_chat_id,
                f"[Coder] {task.task_id} PR открыт: {pr_url}",
            )
            await enqueue_reviewer_workflow(task.task_id)
        except Exception as exc:
            logger.exception("coder_workflow failed task=%s", task_id)
            task.status = "failed"
            session.add(
                TaskEvent(
                    task_id=task_id,
                    agent_name=settings.coder_agent_name,
                    event_type="failed",
                    payload={"error": str(exc)},
                )
            )
            await session.commit()
            raise


async def reviewer_workflow(*, task_id: str | None = None, pr_number: int | None = None) -> str:
    github = get_github_client()
    reviewer_agent = get_reviewer_agent()

    async with AsyncSessionLocal() as session:
        task: Task | None = None
        if task_id:
            task = await session.scalar(select(Task).where(Task.task_id == task_id))
        elif pr_number is not None:
            task = await session.scalar(select(Task).where(Task.github_pr_number == pr_number))
        if not task:
            raise ValueError("Task for review not found")
        if task.status == "stopped":
            return "stopped"

        try:
            task.status = "review_in_progress"
            diff_text = ""
            if github.enabled and task.github_pr_number:
                diff_text = await github.get_pull_request_diff(task.github_pr_number)
            review_context = (
                f"Task ID: {task.task_id}\n"
                f"Acceptance Criteria: {task.acceptance_criteria}\n"
                f"PR Diff:\n{diff_text}"
            )
            review = await reviewer_agent.review(review_context)
            verdict = extract_verdict(review)
            task.status = verdict
            session.add(
                TaskEvent(
                    task_id=task.task_id,
                    agent_name=settings.reviewer_agent_name,
                    event_type="review_completed",
                    payload={"verdict": verdict},
                )
            )
            if github.enabled and task.github_pr_number:
                await github.comment_on_pr(task.github_pr_number, review)
            await session.commit()
            await send_telegram_status(
                task.source_chat_id,
                f"[Reviewer] {task.task_id} verdict: {verdict.upper()}",
            )
            return verdict
        except Exception as exc:
            logger.exception("reviewer_workflow failed task=%s", task.task_id)
            task.status = "failed"
            session.add(
                TaskEvent(
                    task_id=task.task_id,
                    agent_name=settings.reviewer_agent_name,
                    event_type="failed",
                    payload={"error": str(exc)},
                )
            )
            await session.commit()
            raise


async def status_workflow(task_id: str | None, chat_id: str | int | None) -> str:
    chat_id_str = str(chat_id) if chat_id is not None else None
    async with AsyncSessionLocal() as session:
        if task_id:
            task = await session.scalar(select(Task).where(Task.task_id == task_id))
            if not task:
                message = f"{task_id} не найдена."
            else:
                pr_part = f" — PR #{task.github_pr_number}" if task.github_pr_number else ""
                message = f"{task.task_id} — {task.status}{pr_part}"
        else:
            tasks = list(
                (
                    await session.scalars(
                        select(Task)
                        .where(Task.status.not_in(["done", "failed", "stopped"]))
                        .order_by(desc(Task.created_at))
                        .limit(10)
                    )
                ).all()
            )
            if not tasks:
                message = "Активных задач нет."
            else:
                lines = []
                for task in tasks:
                    pr_part = f" — PR #{task.github_pr_number}" if task.github_pr_number else ""
                    lines.append(f"{task.task_id} — {task.status}{pr_part}")
                message = "\n".join(lines)

    await send_telegram_status(chat_id_str, message)
    return message


async def stop_task_workflow(task_id: str | None, chat_id: str | int | None) -> str:
    chat_id_str = str(chat_id) if chat_id is not None else None
    if not task_id:
        message = "Не удалось определить task_id для остановки."
        await send_telegram_status(chat_id_str, message)
        return message

    async with AsyncSessionLocal() as session:
        task = await session.scalar(select(Task).where(Task.task_id == task_id))
        if not task:
            message = f"{task_id} не найдена."
        else:
            task.status = "stopped"
            session.add(
                TaskEvent(
                    task_id=task.task_id,
                    agent_name=settings.pm_agent_name,
                    event_type="task_stopped",
                    payload={},
                )
            )
            await session.commit()
            message = f"{task.task_id} остановлена."

    await send_telegram_status(chat_id_str, message)
    return message


async def create_pending_action(
    *,
    chat_id: str | int,
    user_id: str | int,
    message_id: str | int,
    payload: dict[str, Any],
) -> PendingAction:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.pending_confirmation_ttl_minutes
    )
    pending = PendingAction(
        chat_id=str(chat_id),
        user_id=str(user_id),
        message_id=str(message_id),
        action_type="create_task_confirmation",
        payload=payload,
        expires_at=expires_at,
    )
    async with AsyncSessionLocal() as session:
        session.add(pending)
        await session.commit()
        await session.refresh(pending)
        return pending


async def resolve_pending_confirmation(
    *,
    chat_id: str | int,
    user_id: str | int,
    reply_to_message_id: str | int,
) -> PendingAction | None:
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as session:
        pending = await session.scalar(
            select(PendingAction).where(
                PendingAction.chat_id == str(chat_id),
                PendingAction.user_id == str(user_id),
                PendingAction.message_id == str(reply_to_message_id),
                PendingAction.expires_at > now,
            )
        )
        return pending


async def delete_pending_action(pending_id: int) -> None:
    async with AsyncSessionLocal() as session:
        pending = await session.get(PendingAction, pending_id)
        if pending:
            await session.delete(pending)
            await session.commit()


async def cleanup_expired_pending_actions() -> int:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            delete(PendingAction).where(PendingAction.expires_at < datetime.now(timezone.utc))
        )
        await session.commit()
        return int(result.rowcount or 0)

