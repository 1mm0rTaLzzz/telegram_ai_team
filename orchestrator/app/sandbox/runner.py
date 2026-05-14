class SandboxRunner:
    """MVP placeholder for future isolated execution."""

    async def run(self, task_id: str, command: str) -> dict[str, str]:
        return {
            "task_id": task_id,
            "command": command,
            "status": "skipped",
            "output": "Sandbox execution is not implemented in MVP.",
        }

