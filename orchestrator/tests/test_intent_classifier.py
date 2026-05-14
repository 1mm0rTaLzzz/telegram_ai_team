import pytest

from app.llm.router import heuristic_classify_intent


@pytest.mark.parametrize(
    ("text", "expected_intent"),
    [
        ("Сделай endpoint /health", "create_task"),
        ("Что по TASK-001?", "ask_status"),
        ("Проверь PR #5", "review_pr"),
        ("Останови TASK-002", "stop_task"),
        ("ок", "small_talk"),
        ("спасибо", "small_talk"),
        ("Как лучше сделать архитектуру?", "general_chat"),
        ("может README поправить?", "unclear"),
    ],
)
def test_heuristic_intent_classifier(text: str, expected_intent: str) -> None:
    assert heuristic_classify_intent(text).intent == expected_intent

