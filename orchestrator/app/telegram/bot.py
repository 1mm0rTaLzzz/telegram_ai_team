from __future__ import annotations

import logging

from telegram.ext import Application, ApplicationBuilder, CommandHandler, MessageHandler, filters

from app.config import Settings
from app.telegram.handlers import (
    handle_group_message,
    handle_help_command,
    handle_review_command,
    handle_status_command,
    handle_stop_command,
    handle_task_command,
)

logger = logging.getLogger(__name__)


class TelegramBotRunner:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.application: Application | None = None

    async def start(self) -> None:
        if not self.settings.telegram_pm_bot_token:
            logger.warning("telegram bot token is not configured")
            return

        self.application = ApplicationBuilder().token(self.settings.telegram_pm_bot_token).build()
        self.application.add_handler(CommandHandler("task", handle_task_command))
        self.application.add_handler(CommandHandler("status", handle_status_command))
        self.application.add_handler(CommandHandler("review", handle_review_command))
        self.application.add_handler(CommandHandler("stop", handle_stop_command))
        self.application.add_handler(CommandHandler("help", handle_help_command))
        self.application.add_handler(
            MessageHandler(filters.TEXT & (~filters.COMMAND), handle_group_message)
        )

        await self.application.initialize()
        await self.application.start()
        if self.application.updater:
            await self.application.updater.start_polling(drop_pending_updates=True)

    async def stop(self) -> None:
        if not self.application:
            return
        if self.application.updater:
            await self.application.updater.stop()
        await self.application.stop()
        await self.application.shutdown()

