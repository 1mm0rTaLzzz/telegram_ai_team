from app.tasks.workflows import generate_next_task_id


def test_generate_first_task_id() -> None:
    assert generate_next_task_id(None) == "TASK-001"


def test_generate_next_task_id() -> None:
    assert generate_next_task_id("TASK-001") == "TASK-002"

