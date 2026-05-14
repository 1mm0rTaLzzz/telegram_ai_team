from __future__ import annotations

from app.agents.base import BaseAgent


class ReviewerAgent(BaseAgent):
    async def review(self, review_context: str) -> str:
        return await self.llm_router.review_pr(review_context)

