from __future__ import annotations

from app.agents.base import BaseAgent
from app.schemas import CoderPlan


class CoderAgent(BaseAgent):
    async def build_plan(self, issue_context: str) -> CoderPlan:
        return await self.llm_router.create_coder_plan(issue_context)

