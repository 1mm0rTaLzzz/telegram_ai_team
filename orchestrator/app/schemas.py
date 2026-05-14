from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class IntentClassification(BaseModel):
    intent: Literal[
        "create_task",
        "ask_status",
        "review_pr",
        "stop_task",
        "general_chat",
        "small_talk",
        "unclear",
    ]
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str
    extracted: dict[str, Any] = Field(default_factory=dict)


class PMIssueDraft(BaseModel):
    title: str
    description: str
    acceptance_criteria: list[str]
    priority: Literal["P1", "P2", "P3"]


class FileChange(BaseModel):
    path: str
    content: str


class CoderPlan(BaseModel):
    plan: list[str]
    files_to_change: list[FileChange]
    commit_message: str
    pr_title: str
    pr_body: str


class TaskRead(BaseModel):
    task_id: str
    title: str
    description: str
    acceptance_criteria: list[str]
    priority: str
    status: str
    github_issue_number: int | None = None
    github_pr_number: int | None = None
    assigned_agent: str | None = None
    created_by: str | None = None
    source_chat_id: str | None = None
    source_message_id: str | None = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_orm_task(cls, task: Any) -> "TaskRead":
        return cls(
            task_id=task.task_id,
            title=task.title,
            description=task.description,
            acceptance_criteria=task.acceptance_criteria,
            priority=task.priority,
            status=task.status,
            github_issue_number=task.github_issue_number,
            github_pr_number=task.github_pr_number,
            assigned_agent=task.assigned_agent,
            created_by=task.created_by,
            source_chat_id=task.source_chat_id,
            source_message_id=task.source_message_id,
            created_at=task.created_at,
            updated_at=task.updated_at,
        )


class TaskListResponse(BaseModel):
    items: list[TaskRead]


class ReviewTriggerResponse(BaseModel):
    task_id: str
    status: str

