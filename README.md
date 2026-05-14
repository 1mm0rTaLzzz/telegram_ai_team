# AI Dev Team

AI Dev Team — MVP системы, где команда AI-агентов работает через Telegram-группу, использует OpenRouter free models и ведёт рабочий цикл через GitHub Issues и Pull Requests.

## Как это работает

Поток сообщений такой:

`Telegram message -> PM Agent -> intent classification -> обычный ответ или GitHub Issue -> Coder Agent -> PR -> Reviewer Agent -> Telegram status`

Основной UX без команд:

- пользователь пишет обычное сообщение в Telegram-группу;
- PM Agent отвечает на все человеческие сообщения;
- рабочие поручения превращаются в задачи только если intent уверенный;
- обсуждение, вопросы и small talk не создают GitHub Issue;
- сомнительные рабочие запросы требуют подтверждения.

## Архитектура MVP

- `orchestrator/app/telegram` принимает сообщения Telegram и маршрутизирует их по intent.
- `orchestrator/app/agents` содержит PM, Coder и Reviewer adapters.
- `orchestrator/app/llm` работает с OpenRouter и JSON repair.
- `orchestrator/app/github` изолирует GitHub REST API и safety guards.
- `orchestrator/app/tasks` хранит workflow orchestration и Celery tasks.
- `PostgreSQL` хранит задачи, intent logs, pending confirmations и PR metadata.
- `Redis` используется как broker/backend Celery.

## Структура проекта

```text
ai-dev-team/
├── orchestrator/
├── infra/
├── agents/
├── .env.example
├── README.md
└── Makefile
```

## Как создать Telegram-ботов через BotFather

1. Откройте `@BotFather`.
2. Выполните `/newbot` три раза и создайте:
   - PM bot
   - Coder bot
   - Reviewer bot
3. Сохраните выданные токены.

## Как добавить ботов в Telegram-группу

1. Создайте группу для проекта.
2. Добавьте в неё все три бота.
3. Дайте PM bot право читать сообщения.
4. Убедитесь, что privacy mode выключен, если хотите принимать все сообщения группы.

## Bot-to-Bot Communication Mode

Для MVP важно не допускать agent loop:

- PM bot игнорирует сообщения от ботов;
- PM bot игнорирует сообщения агентов;
- поэтому включённый bot-to-bot режим не используется для штатного общения.

## Что заполнить в `.env`

Скопируйте шаблон:

```bash
cp .env.example .env
```

Заполните:

- `TELEGRAM_PM_BOT_TOKEN`
- `TELEGRAM_CODER_BOT_TOKEN`
- `TELEGRAM_REVIEWER_BOT_TOKEN`
- `TELEGRAM_GROUP_ID`
- `GITHUB_TOKEN`
- `GITHUB_REPO_OWNER`
- `GITHUB_REPO_NAME`
- `OPENROUTER_API_KEY`

## Как создать GitHub token

1. GitHub -> `Settings -> Developer settings -> Personal access tokens`.
2. Создайте token с доступом к repository contents, issues и pull requests.
3. Сохраните его в `GITHUB_TOKEN`.

## Как получить OpenRouter API key

1. Зарегистрируйтесь на OpenRouter.
2. Создайте API key.
3. Сохраните его в `OPENROUTER_API_KEY`.

## Запуск

```bash
cp .env.example .env
docker compose -f infra/docker-compose.yml up --build
```

Или через Makefile:

```bash
make up
```

## Как протестировать первый сценарий

Напишите в Telegram-группе:

`Сделай FastAPI endpoint /health`

Ожидаемое поведение:

1. PM Agent классифицирует сообщение как `create_task`.
2. Создаётся `TASK-001`.
3. Создаётся GitHub Issue.
4. Coder Agent создаёт ветку `feature/TASK-001-health-endpoint`.
5. Coder Agent открывает PR.
6. Reviewer Agent оставляет review comment.
7. PM Agent пишет финальный статус в Telegram.

## Как проверить `general_chat`

Напишите:

`Как лучше сделать архитектуру?`

Ожидаемо:

- PM Agent отвечает обычным текстом;
- GitHub Issue не создаётся.

## Как проверить `small_talk`

Напишите:

`ок`

Ожидаемо:

- PM Agent коротко отвечает;
- GitHub Issue не создаётся.

## Как проверить `unclear`

Напишите:

`может README поправить?`

Ожидаемо:

- PM Agent уточняет намерение;
- GitHub Issue не создаётся.

## Дополнительные команды

- `/task <description>`
- `/status <task_id>`
- `/review <task_id или pr_number>`
- `/stop <task_id>`
- `/help`

## Как работает auto task mode

- PM Agent отвечает на все человеческие сообщения.
- Обычные вопросы получают обычный ответ.
- Уверенные рабочие задачи запускаются автоматически.
- Сомнительные рабочие задачи требуют подтверждения.
- `small_talk` не создаёт issue.
- `unclear` требует уточнения.

## FastAPI endpoints

- `GET /health`
- `GET /tasks`
- `GET /tasks/{task_id}`
- `POST /internal/tasks/{task_id}/review`

## Проверка и разработка

```bash
make migrate
make test
make lint
make format
```

## Ограничения MVP

- нет auto-merge;
- нет production deploy;
- Coder Agent может менять только `demo_app/`;
- OpenRouter free-модели могут быть нестабильны;
- нет полноценного sandbox execution;
- нет dashboard.

## Что осталось для production

- webhook mode для Telegram вместо polling;
- реальный sandbox/runtime для Coder Agent;
- нормальная state machine и retries для Celery workflows;
- GitHub App вместо PAT;
- observability, metrics, tracing;
- dashboard и audit trail;
- role-based access control;
- rate limiting и anti-spam guards для Telegram.

