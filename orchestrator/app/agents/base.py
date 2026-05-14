from app.config import Settings
from app.llm.router import LLMRouter


class BaseAgent:
    def __init__(self, settings: Settings, llm_router: LLMRouter) -> None:
        self.settings = settings
        self.llm_router = llm_router

