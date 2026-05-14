COMPOSE = docker compose -f infra/docker-compose.yml

.PHONY: up down logs migrate test lint format

up:
	$(COMPOSE) up --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f

migrate:
	$(COMPOSE) exec orchestrator alembic upgrade head

test:
	$(COMPOSE) exec orchestrator pytest

lint:
	$(COMPOSE) exec orchestrator ruff check .

format:
	$(COMPOSE) exec orchestrator ruff format .

