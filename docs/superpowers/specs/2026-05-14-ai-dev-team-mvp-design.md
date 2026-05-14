# AI Dev Team MVP Design

## Goal

Собрать минимально рабочую систему, где обычные сообщения в Telegram-группе проходят через PM Agent, классифицируются на intents, дальше либо получают текстовый ответ, либо запускают GitHub-based workflow `Issue -> Coder PR -> Reviewer comment`.

## Scope

- Один сервис `orchestrator` на FastAPI.
- PostgreSQL хранит задачи, классификации, pending confirmations и события.
- Redis используется как брокер Celery.
- PM bot слушает обычные сообщения и fallback-команды.
- GitHub интеграция создаёт Issue/PR/comments, но не делает merge.
- Coder Agent ограничен каталогом `demo_app/`.
- Reviewer Agent оставляет markdown review и обновляет статус задачи.

## Architecture

- `telegram.handlers` принимает входящие сообщения и делегирует их в PM Agent и workflows.
- `agents.pm_agent` классифицирует intent, отвечает на `general_chat`, `small_talk`, `unclear`, а для `create_task` строит draft issue.
- `tasks.workflows` управляет жизненным циклом Task, TaskEvent, PullRequest и очередями.
- `github.client` инкапсулирует REST-вызовы GitHub; `github.git_ops` содержит безопасные pure helpers.
- `llm.openrouter` отвечает за chat completion, fallback models и JSON repair.

## Safety

- Игнорируются bot/system сообщения и сообщения агентов.
- Автосоздание задач работает только выше threshold confidence.
- Низкая уверенность создаёт `PendingAction`, а не issue.
- `Coder Agent` валидирует branch name и file paths до GitHub write-операций.
- Нет shell execution, auto-merge и production deploy.

## Testing

- Unit tests покрывают task id generation, intent parsing, handler routing, JSON repair и security guards.
- Внешние сервисы изолированы интерфейсами и monkeypatch-friendly функциями.

