from __future__ import annotations

from app.agents.base import BaseAgent
from app.schemas import IntentClassification, PMIssueDraft


class PMAgent(BaseAgent):
    async def classify_intent(self, text: str) -> IntentClassification:
        return await self.llm_router.classify_intent(text)

    async def draft_issue(self, text: str) -> PMIssueDraft:
        return await self.llm_router.draft_issue(text)

    async def answer_general_chat(self, update, text: str) -> None:
        response = await self.llm_router.answer_general_chat(text)
        await update.effective_message.reply_text(response)

    async def reply_small_talk(self, update, text: str) -> None:
        response = await self.llm_router.answer_small_talk(text)
        await update.effective_message.reply_text(response)

    async def reply_unclear(self, update, classification: IntentClassification) -> None:
        response = await self.llm_router.answer_unclear(classification.reason)
        await update.effective_message.reply_text(response)

