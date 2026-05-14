from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = Field(default="development", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    postgres_user: str = Field(default="aidev", alias="POSTGRES_USER")
    postgres_password: str = Field(default="aidev_password", alias="POSTGRES_PASSWORD")
    postgres_db: str = Field(default="aidev", alias="POSTGRES_DB")
    database_url: str = Field(
        default="postgresql+asyncpg://aidev:aidev_password@postgres:5432/aidev",
        alias="DATABASE_URL",
    )

    redis_url: str = Field(default="redis://redis:6379/0", alias="REDIS_URL")

    telegram_pm_bot_token: str = Field(default="", alias="TELEGRAM_PM_BOT_TOKEN")
    telegram_coder_bot_token: str = Field(default="", alias="TELEGRAM_CODER_BOT_TOKEN")
    telegram_reviewer_bot_token: str = Field(default="", alias="TELEGRAM_REVIEWER_BOT_TOKEN")
    telegram_group_id: str = Field(default="", alias="TELEGRAM_GROUP_ID")

    auto_task_mode: bool = Field(default=True, alias="AUTO_TASK_MODE")
    auto_task_confidence_threshold: float = Field(
        default=0.78, alias="AUTO_TASK_CONFIDENCE_THRESHOLD"
    )
    low_confidence_threshold: float = Field(default=0.60, alias="LOW_CONFIDENCE_THRESHOLD")
    respond_to_all_human_messages: bool = Field(
        default=True, alias="RESPOND_TO_ALL_HUMAN_MESSAGES"
    )
    ask_confirmation_for_unclear: bool = Field(
        default=True, alias="ASK_CONFIRMATION_FOR_UNCLEAR"
    )
    ignore_bot_messages: bool = Field(default=True, alias="IGNORE_BOT_MESSAGES")
    ignore_agent_messages: bool = Field(default=True, alias="IGNORE_AGENT_MESSAGES")
    min_task_message_length: int = Field(default=1, alias="MIN_TASK_MESSAGE_LENGTH")
    pending_confirmation_ttl_minutes: int = Field(
        default=10, alias="PENDING_CONFIRMATION_TTL_MINUTES"
    )

    github_token: str = Field(default="", alias="GITHUB_TOKEN")
    github_repo_owner: str = Field(default="", alias="GITHUB_REPO_OWNER")
    github_repo_name: str = Field(default="", alias="GITHUB_REPO_NAME")
    github_default_branch: str = Field(default="main", alias="GITHUB_DEFAULT_BRANCH")

    openrouter_api_key: str = Field(default="", alias="OPENROUTER_API_KEY")
    openrouter_base_url: str = Field(
        default="https://openrouter.ai/api/v1", alias="OPENROUTER_BASE_URL"
    )

    pm_model: str = Field(default="z-ai/glm-4.5-air:free", alias="PM_MODEL")
    pm_fallback_1: str = Field(default="google/gemma-4-31b:free", alias="PM_FALLBACK_1")
    pm_fallback_2: str = Field(default="openrouter/free", alias="PM_FALLBACK_2")

    coder_model: str = Field(default="qwen/qwen3-coder:free", alias="CODER_MODEL")
    coder_fallback_1: str = Field(
        default="poolside/laguna-m.1:free", alias="CODER_FALLBACK_1"
    )
    coder_fallback_2: str = Field(default="baidu/co-buddy:free", alias="CODER_FALLBACK_2")

    reviewer_model: str = Field(default="qwen/qwen3-coder:free", alias="REVIEWER_MODEL")
    reviewer_fallback_1: str = Field(
        default="poolside/laguna-m.1:free", alias="REVIEWER_FALLBACK_1"
    )
    reviewer_fallback_2: str = Field(
        default="openai/gpt-oss-120b:free", alias="REVIEWER_FALLBACK_2"
    )

    max_agent_iterations: int = Field(default=5, alias="MAX_AGENT_ITERATIONS")
    max_tasks_per_run: int = Field(default=1, alias="MAX_TASKS_PER_RUN")
    allow_auto_merge: bool = Field(default=False, alias="ALLOW_AUTO_MERGE")
    allow_production_deploy: bool = Field(default=False, alias="ALLOW_PRODUCTION_DEPLOY")

    pm_agent_name: str = "PM Agent"
    coder_agent_name: str = "Coder Agent"
    reviewer_agent_name: str = "Reviewer Agent"

    @property
    def pm_fallbacks(self) -> list[str]:
        return [self.pm_fallback_1, self.pm_fallback_2]

    @property
    def coder_fallbacks(self) -> list[str]:
        return [self.coder_fallback_1, self.coder_fallback_2]

    @property
    def reviewer_fallbacks(self) -> list[str]:
        return [self.reviewer_fallback_1, self.reviewer_fallback_2]

    @property
    def github_repo_full_name(self) -> str:
        if not self.github_repo_owner or not self.github_repo_name:
            return ""
        return f"{self.github_repo_owner}/{self.github_repo_name}"


@lru_cache
def get_settings() -> Settings:
    return Settings()

