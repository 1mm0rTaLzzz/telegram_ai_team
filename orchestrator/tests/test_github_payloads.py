from app.github.git_ops import build_issue_body, build_pr_body
from app.schemas import PMIssueDraft


def test_issue_body_contains_acceptance_criteria() -> None:
    draft = PMIssueDraft(
        title="Add FastAPI /health endpoint",
        description="Добавить endpoint.",
        acceptance_criteria=["GET /health returns 200", 'Body is {"status": "ok"}'],
        priority="P2",
    )

    body = build_issue_body("TASK-001", draft, "Сделай FastAPI endpoint /health")

    assert "Acceptance Criteria" in body
    assert "- GET /health returns 200" in body
    assert "- Body is {\"status\": \"ok\"}" in body


def test_pr_body_contains_task_id() -> None:
    body = build_pr_body("TASK-001", "Added endpoint", "pytest")
    assert "TASK-001" in body

