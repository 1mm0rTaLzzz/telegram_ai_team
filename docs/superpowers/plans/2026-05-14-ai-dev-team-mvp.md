# AI Dev Team MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Построить MVP оркестратора AI Dev Team с Telegram-first UX, GitHub workflows и OpenRouter-based агентами.

**Architecture:** Один FastAPI сервис хранит состояние в PostgreSQL, обрабатывает Telegram сообщения, запускает Celery workflows и общается с GitHub/OpenRouter через адаптеры. Критические решения по intent routing и безопасным file changes вынесены в маленькие testable helpers.

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy 2.x, Alembic, PostgreSQL, Redis, Celery, python-telegram-bot, httpx, Pytest, Ruff.

---

### Task 1: Scaffold repository

**Files:**
- Create: `orchestrator/pyproject.toml`
- Create: `orchestrator/Dockerfile`
- Create: `.env.example`
- Create: `infra/docker-compose.yml`
- Create: `Makefile`

- [ ] Write failing tests for imports and config bootstrap.
- [ ] Add packaging, dependencies, Docker and compose config.
- [ ] Verify app module layout can be imported.

### Task 2: Build domain layer

**Files:**
- Create: `orchestrator/app/config.py`
- Create: `orchestrator/app/db.py`
- Create: `orchestrator/app/models.py`
- Create: `orchestrator/app/schemas.py`
- Create: `orchestrator/app/logging_config.py`

- [ ] Write failing tests for task id generation and schema parsing.
- [ ] Implement SQLAlchemy models, settings and response schemas.
- [ ] Verify pure helpers pass tests.

### Task 3: Build agents and LLM layer

**Files:**
- Create: `orchestrator/app/agents/*.py`
- Create: `orchestrator/app/llm/*.py`
- Create: `agents/*/system_prompt.md`

- [ ] Write failing tests for intent parsing and JSON repair.
- [ ] Implement OpenRouter client, deterministic fallbacks and PM/Coder/Reviewer adapters.
- [ ] Verify repair flow and routing tests pass.

### Task 4: Build Telegram and workflow orchestration

**Files:**
- Create: `orchestrator/app/telegram/*.py`
- Create: `orchestrator/app/tasks/*.py`
- Create: `orchestrator/app/github/*.py`
- Create: `orchestrator/app/main.py`

- [ ] Write failing tests for Telegram routing and GitHub payload/security helpers.
- [ ] Implement handlers, workflows, Celery queue and GitHub client.
- [ ] Verify handler and security tests pass.

### Task 5: Finish ops and docs

**Files:**
- Create: `orchestrator/alembic/*`
- Create: `orchestrator/tests/*`
- Create: `README.md`

- [ ] Add initial Alembic migration and operational docs.
- [ ] Run available verification commands.
- [ ] Commit locally and prepare GitHub push once auth is available.

