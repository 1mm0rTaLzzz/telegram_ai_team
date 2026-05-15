from __future__ import annotations

import re
from typing import Any

from app.agents.prompts import (
    CODER_PLAN_PROMPT,
    INTENT_CLASSIFIER_PROMPT,
    PM_GENERAL_CHAT_PROMPT,
    PM_ISSUE_DRAFT_PROMPT,
    PM_SMALL_TALK_PROMPT,
    PM_UNCLEAR_PROMPT,
    REVIEWER_PROMPT,
)
from app.config import Settings
from app.llm.openrouter import chat_completion, parse_json_with_repair
from app.schemas import CoderPlan, IntentClassification, PMIssueDraft

SMALL_TALK_WORDS = {"ок", "спасибо", "понял", "+", "да", "нет", "супер", "норм", "ага", "хорошо"}
CREATE_TASK_MARKERS = (
    "сделай",
    "добавь",
    "исправь",
    "обнови",
    "напиши",
    "почини",
    "реализуй",
    "переделай",
)
UNCLEAR_MARKERS = ("может", "надо бы", "что-то", "бы сюда", "странные")
GENERAL_CHAT_MARKERS = ("как", "почему", "можно ли", "что такое", "думаешь")


class LLMRouter:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def classify_intent(self, text: str) -> IntentClassification:
        if not self.settings.openrouter_api_key:
            return heuristic_classify_intent(text)

        messages = [
            {"role": "system", "content": INTENT_CLASSIFIER_PROMPT},
            {"role": "user", "content": text},
        ]
        raw = await chat_completion(
            self.settings.pm_model,
            messages,
            fallbacks=self.settings.pm_fallbacks,
            temperature=0.1,
            max_tokens=800,
        )
        parsed = await parse_json_with_repair(
            raw,
            repair_callback=lambda error: self._repair_json(
                self.settings.pm_model,
                messages,
                error,
            ),
        )
        return IntentClassification.model_validate(parsed)

    async def draft_issue(self, description: str) -> PMIssueDraft:
        if not self.settings.openrouter_api_key:
            return heuristic_issue_draft(description)

        messages = [
            {"role": "system", "content": PM_ISSUE_DRAFT_PROMPT},
            {"role": "user", "content": description},
        ]
        raw = await chat_completion(
            self.settings.pm_model,
            messages,
            fallbacks=self.settings.pm_fallbacks,
            temperature=0.2,
            max_tokens=1200,
        )
        parsed = await parse_json_with_repair(
            raw,
            repair_callback=lambda error: self._repair_json(
                self.settings.pm_model,
                messages,
                error,
            ),
        )
        return PMIssueDraft.model_validate(parsed)

    async def answer_general_chat(self, text: str) -> str:
        if not self.settings.openrouter_api_key:
            return heuristic_general_chat(text)
        messages = [
            {"role": "system", "content": PM_GENERAL_CHAT_PROMPT},
            {"role": "user", "content": text},
        ]
        return await chat_completion(
            self.settings.pm_model,
            messages,
            fallbacks=self.settings.pm_fallbacks,
            temperature=0.4,
            max_tokens=800,
        )

    async def answer_small_talk(self, text: str) -> str:
        if not self.settings.openrouter_api_key:
            return heuristic_small_talk(text)
        messages = [
            {"role": "system", "content": PM_SMALL_TALK_PROMPT},
            {"role": "user", "content": text},
        ]
        return await chat_completion(
            self.settings.pm_model,
            messages,
            fallbacks=self.settings.pm_fallbacks,
            temperature=0.2,
            max_tokens=100,
        )

    async def answer_unclear(self, text: str) -> str:
        if not self.settings.openrouter_api_key:
            return "Это оформить как задачу для разработки или пока просто обсуждаем?"
        messages = [
            {"role": "system", "content": PM_UNCLEAR_PROMPT},
            {"role": "user", "content": text},
        ]
        return await chat_completion(
            self.settings.pm_model,
            messages,
            fallbacks=self.settings.pm_fallbacks,
            temperature=0.1,
            max_tokens=120,
        )

    async def create_coder_plan(self, issue_context: str) -> CoderPlan:
        if not self.settings.openrouter_api_key:
            return heuristic_coder_plan(issue_context)
        messages = [
            {"role": "system", "content": CODER_PLAN_PROMPT},
            {"role": "user", "content": issue_context},
        ]
        raw = await chat_completion(
            self.settings.coder_model,
            messages,
            fallbacks=self.settings.coder_fallbacks,
            temperature=0.1,
            max_tokens=4000,
        )
        parsed = await parse_json_with_repair(
            raw,
            repair_callback=lambda error: self._repair_json(
                self.settings.coder_model, messages, error, self.settings.coder_fallbacks
            ),
        )
        return CoderPlan.model_validate(parsed)

    async def review_pr(self, review_context: str) -> str:
        if not self.settings.openrouter_api_key:
            return heuristic_reviewer_output(review_context)
        messages = [
            {"role": "system", "content": REVIEWER_PROMPT},
            {"role": "user", "content": review_context},
        ]
        return await chat_completion(
            self.settings.reviewer_model,
            messages,
            fallbacks=self.settings.reviewer_fallbacks,
            temperature=0.1,
            max_tokens=2000,
        )

    async def _repair_json(
        self,
        model: str,
        original_messages: list[dict[str, Any]],
        error: str,
        fallbacks: list[str] | None = None,
    ) -> str:
        repair_messages = [
            *original_messages,
            {
                "role": "user",
                "content": f"JSON parse error: {error}. Верни только валидный JSON без markdown.",
            },
        ]
        return await chat_completion(
            model,
            repair_messages,
            fallbacks=fallbacks,
            temperature=0.0,
            max_tokens=4000,
        )


def heuristic_classify_intent(text: str) -> IntentClassification:
    normalized = text.strip().lower()
    extracted: dict[str, Any] = {"task_id": None, "pr_number": None, "clean_task_description": None}

    task_match = re.search(r"(TASK-\d{3})", text, re.IGNORECASE)
    if task_match:
        extracted["task_id"] = task_match.group(1).upper()

    pr_match = re.search(r"(?:pr|pull request)\s*#?\s*(\d+)", normalized)
    if pr_match:
        extracted["pr_number"] = int(pr_match.group(1))

    if normalized in SMALL_TALK_WORDS:
        return IntentClassification(
            intent="small_talk",
            confidence=0.98,
            reason="Короткая реакция без рабочего запроса.",
            extracted=extracted,
        )

    if any(marker in normalized for marker in ("проверь pr", "ревью", "pull request")):
        return IntentClassification(
            intent="review_pr",
            confidence=0.9,
            reason="Похоже на запрос ревью pull request.",
            extracted=extracted,
        )

    if any(marker in normalized for marker in ("останови", "отмени", "не делай", "стоп")):
        return IntentClassification(
            intent="stop_task",
            confidence=0.9,
            reason="Похоже на отмену или остановку задачи.",
            extracted=extracted,
        )

    if "?" in normalized or any(marker in normalized for marker in GENERAL_CHAT_MARKERS):
        if any(marker in normalized for marker in ("статус", "что по", "на каком этапе", "готово")):
            return IntentClassification(
                intent="ask_status",
                confidence=0.87,
                reason="Запрос статуса или прогресса.",
                extracted=extracted,
            )
        if any(marker in normalized for marker in UNCLEAR_MARKERS):
            return IntentClassification(
                intent="unclear",
                confidence=0.62,
                reason="Есть неопределенность между обсуждением и задачей.",
                extracted=extracted,
            )
        return IntentClassification(
            intent="general_chat",
            confidence=0.84,
            reason="Обычный вопрос или обсуждение без прямого поручения.",
            extracted=extracted,
        )

    if any(marker in normalized for marker in CREATE_TASK_MARKERS):
        extracted["clean_task_description"] = text.strip()
        return IntentClassification(
            intent="create_task",
            confidence=0.9,
            reason="Явное поручение изменить проект.",
            extracted=extracted,
        )

    if any(
        marker in normalized
        for marker in ("статус", "что по", "активные задачи", "что сейчас")
    ):
        return IntentClassification(
            intent="ask_status",
            confidence=0.83,
            reason="Запрос статуса задач.",
            extracted=extracted,
        )

    if any(marker in normalized for marker in UNCLEAR_MARKERS) or normalized.endswith("?"):
        return IntentClassification(
            intent="unclear",
            confidence=0.63,
            reason="Похоже на идею без явного поручения.",
            extracted=extracted,
        )

    return IntentClassification(
        intent="general_chat",
        confidence=0.61,
        reason="Безопасный fallback для обычного обсуждения.",
        extracted=extracted,
    )


def heuristic_issue_draft(description: str) -> PMIssueDraft:
    normalized = description.lower()
    if "/health" in normalized:
        return PMIssueDraft(
            title="Add FastAPI /health endpoint",
            description=(
                "Добавить минимальный FastAPI endpoint /health, "
                "который возвращает статус сервиса."
            ),
            acceptance_criteria=[
                "GET /health возвращает HTTP 200.",
                'Ответ endpoint равен {"status": "ok"}.',
                "Для endpoint добавлен автоматический тест.",
            ],
            priority="P2",
        )
    title = description.strip().rstrip(".")
    return PMIssueDraft(
        title=title[:80],
        description=f"Реализовать задачу: {description.strip()}",
        acceptance_criteria=[
            "Изменение реализовано минимально для MVP.",
            "Поведение покрыто тестом, где это возможно.",
        ],
        priority="P2",
    )


def heuristic_general_chat(text: str) -> str:
    return (
        "Для MVP я бы держал архитектуру простой: FastAPI как оркестратор, "
        "PostgreSQL для состояния, Redis + Celery для фоновых workflow и "
        "отдельные адаптеры для Telegram, GitHub и OpenRouter. "
        "Если хочешь, могу оформить это как задачу для команды разработки."
    )


def heuristic_small_talk(text: str) -> str:
    normalized = text.strip().lower()
    if normalized == "спасибо":
        return "Пожалуйста."
    if normalized == "понял":
        return "Ок, зафиксировал."
    return "Принял."


def heuristic_coder_plan(issue_context: str) -> CoderPlan:
    health_main = """from fastapi import FastAPI

app = FastAPI()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
"""
    health_test = """from fastapi.testclient import TestClient
from demo_app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
"""
    requirements = "fastapi>=0.111.0\nuvicorn>=0.29.0\npytest>=8.2.0\nhttpx>=0.27.0\n"
    readme = "# demo_app\n\nМинимальное demo FastAPI приложение для AI Dev Team MVP.\n"
    return CoderPlan(
        plan=[
            "Создать минимальное FastAPI приложение с endpoint /health.",
            "Добавить pytest тест для /health.",
            "Подготовить PR с описанием и проверками.",
        ],
        files_to_change=[
            {"path": "demo_app/main.py", "content": health_main},
            {"path": "demo_app/tests/test_health.py", "content": health_test},
            {"path": "demo_app/requirements.txt", "content": requirements},
            {"path": "demo_app/README.md", "content": readme},
        ],
        commit_message="feat: add health endpoint demo",
        pr_title="[TASK] Add FastAPI /health endpoint",
        pr_body=(
            "## Summary\n"
            "- add FastAPI /health endpoint\n"
            "- add demo_app health test\n\n"
            "## Testing Notes\n"
            "- pytest demo_app/tests/test_health.py"
        ),
    )


def heuristic_reviewer_output(review_context: str) -> str:
    has_health = "/health" in review_context and '"status": "ok"' in review_context
    verdict = "APPROVED" if has_health else "CHANGES_REQUESTED"
    checkbox = (
        "- [x] /health endpoint implemented\n- [x] test added"
        if has_health
        else "- [ ] acceptance criteria incomplete"
    )
    findings = (
        "No blocking findings."
        if has_health
        else "Endpoint implementation or tests are missing."
    )
    return (
        "## Review Summary\n"
        "Изменения соответствуют минимальному MVP.\n\n"
        "## Acceptance Criteria Check\n"
        f"{checkbox}\n\n"
        "## Findings\n"
        f"{findings}\n\n"
        "## Security Notes\n"
        "Критичных security-рисков не обнаружено.\n\n"
        "## Testing Notes\n"
        "Проверить pytest для demo_app/tests/test_health.py.\n\n"
        "## Verdict\n"
        f"{verdict}"
    )
