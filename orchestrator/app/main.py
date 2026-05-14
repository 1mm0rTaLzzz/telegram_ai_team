from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_async_session
from app.logging_config import configure_logging
from app.models import Task
from app.schemas import ReviewTriggerResponse, TaskListResponse, TaskRead
from app.tasks.workflows import enqueue_reviewer_workflow
from app.telegram.bot import TelegramBotRunner

settings = get_settings()
configure_logging(settings.log_level)
telegram_runner = TelegramBotRunner(settings)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await telegram_runner.start()
    yield
    await telegram_runner.stop()


app = FastAPI(title="AI Dev Team Orchestrator", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/tasks", response_model=TaskListResponse)
async def list_tasks(session: AsyncSession = Depends(get_async_session)) -> TaskListResponse:
    result = await session.scalars(select(Task).order_by(Task.created_at.desc()).limit(20))
    return TaskListResponse(items=[TaskRead.from_orm_task(task) for task in result.all()])


@app.get("/tasks/{task_id}", response_model=TaskRead)
async def get_task(task_id: str, session: AsyncSession = Depends(get_async_session)) -> TaskRead:
    task = await session.scalar(select(Task).where(Task.task_id == task_id))
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskRead.from_orm_task(task)


@app.post("/internal/tasks/{task_id}/review", response_model=ReviewTriggerResponse)
async def trigger_review(
    task_id: str,
    session: AsyncSession = Depends(get_async_session),
) -> ReviewTriggerResponse:
    task = await session.scalar(select(Task).where(Task.task_id == task_id))
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    await enqueue_reviewer_workflow(task_id)
    return ReviewTriggerResponse(task_id=task_id, status="queued")

