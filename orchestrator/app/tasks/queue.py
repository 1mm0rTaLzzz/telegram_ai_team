from __future__ import annotations

import asyncio

from celery import Celery

from app.config import get_settings
from app.tasks.workflows import cleanup_expired_pending_actions, coder_workflow, reviewer_workflow

settings = get_settings()
celery_app = Celery("ai_dev_team", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.task_default_queue = "pm"
celery_app.conf.task_routes = {
    "app.tasks.queue.run_coder_workflow": {"queue": "coder"},
    "app.tasks.queue.run_reviewer_workflow": {"queue": "reviewer"},
    "app.tasks.queue.cleanup_expired_pending_actions_task": {"queue": "pm"},
}


@celery_app.task(name="app.tasks.queue.run_coder_workflow")
def run_coder_workflow(task_id: str) -> None:
    asyncio.run(coder_workflow(task_id))


@celery_app.task(name="app.tasks.queue.run_reviewer_workflow")
def run_reviewer_workflow(task_id: str) -> None:
    asyncio.run(reviewer_workflow(task_id=task_id))


@celery_app.task(name="app.tasks.queue.cleanup_expired_pending_actions_task")
def cleanup_expired_pending_actions_task() -> int:
    return asyncio.run(cleanup_expired_pending_actions())

