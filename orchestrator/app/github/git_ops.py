from __future__ import annotations

import re
from textwrap import dedent

from app.schemas import PMIssueDraft

ALLOWED_PREFIX = "demo_app/"
BLOCKED_PATHS = {".env", ".env.example"}
BLOCKED_BRANCHES = {"main", "master"}


def slugify_branch_suffix(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:48] or "task"


def build_branch_name(task_id: str, title: str) -> str:
    return f"feature/{task_id}-{slugify_branch_suffix(title)}"


def ensure_allowed_branch(branch_name: str) -> None:
    if branch_name in BLOCKED_BRANCHES:
        raise ValueError("Pushing directly to protected branch is forbidden")


def ensure_allowed_file_path(path: str) -> None:
    normalized = path.strip().lstrip("/")
    if normalized in BLOCKED_PATHS or normalized.endswith("/.env") or "/.env" in normalized:
        raise ValueError("Editing environment or secret files is forbidden")
    if not normalized.startswith(ALLOWED_PREFIX):
        raise ValueError("Coder Agent may only modify files inside demo_app/")


def ensure_allowed_paths(paths: list[str]) -> None:
    for path in paths:
        ensure_allowed_file_path(path)


def build_issue_body(task_id: str, draft: PMIssueDraft, source_text: str) -> str:
    criteria = "\n".join(f"- {item}" for item in draft.acceptance_criteria)
    return dedent(
        f"""
        Task ID: {task_id}

        ## Description
        {draft.description}

        ## Acceptance Criteria
        {criteria}

        ## Priority
        {draft.priority}

        ## Source Request
        {source_text}
        """
    ).strip()


def build_pr_body(task_id: str, summary: str, testing_notes: str) -> str:
    return dedent(
        f"""
        ## Task
        {task_id}

        ## Summary
        {summary}

        ## Testing Notes
        {testing_notes}
        """
    ).strip()


def extract_verdict(review_markdown: str) -> str:
    upper = review_markdown.upper()
    if "CHANGES_REQUESTED" in upper:
        return "changes_requested"
    if "APPROVED" in upper:
        return "approved"
    return "review_in_progress"

