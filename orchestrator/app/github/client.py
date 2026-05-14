from __future__ import annotations

import base64
from typing import Any

import httpx

from app.config import Settings


class GitHubClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.base_url = "https://api.github.com"

    @property
    def enabled(self) -> bool:
        return bool(self.settings.github_token and self.settings.github_repo_full_name)

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not self.enabled:
            raise RuntimeError("GitHub integration is not configured")

        headers = {
            "Authorization": f"Bearer {self.settings.github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.request(
                method,
                f"{self.base_url}{path}",
                headers=headers,
                json=json,
            )
            response.raise_for_status()
            if response.content:
                return response.json()
            return {}

    async def create_issue(self, title: str, body: str) -> tuple[int, str]:
        payload = await self._request(
            "POST",
            f"/repos/{self.settings.github_repo_full_name}/issues",
            json={"title": title, "body": body},
        )
        return payload["number"], payload["html_url"]

    async def create_branch(self, branch_name: str, base_branch: str) -> None:
        base = await self._request(
            "GET",
            f"/repos/{self.settings.github_repo_full_name}/git/ref/heads/{base_branch}",
        )
        sha = base["object"]["sha"]
        await self._request(
            "POST",
            f"/repos/{self.settings.github_repo_full_name}/git/refs",
            json={"ref": f"refs/heads/{branch_name}", "sha": sha},
        )

    async def get_repo_tree(self, branch: str | None = None) -> dict[str, Any]:
        ref = branch or self.settings.github_default_branch
        branch_info = await self._request(
            "GET",
            f"/repos/{self.settings.github_repo_full_name}/branches/{ref}",
        )
        sha = branch_info["commit"]["commit"]["tree"]["sha"]
        return await self._request(
            "GET",
            f"/repos/{self.settings.github_repo_full_name}/git/trees/{sha}?recursive=1",
        )

    async def get_file_content(self, path: str, branch: str) -> str:
        payload = await self._request(
            "GET",
            f"/repos/{self.settings.github_repo_full_name}/contents/{path}?ref={branch}",
        )
        content = payload.get("content", "")
        return base64.b64decode(content).decode("utf-8") if content else ""

    async def create_or_update_file(
        self,
        path: str,
        content: str,
        message: str,
        branch: str,
    ) -> None:
        sha = None
        try:
            current = await self._request(
                "GET",
                f"/repos/{self.settings.github_repo_full_name}/contents/{path}?ref={branch}",
            )
            sha = current.get("sha")
        except httpx.HTTPStatusError:
            sha = None

        encoded = base64.b64encode(content.encode("utf-8")).decode("utf-8")
        payload: dict[str, Any] = {
            "message": message,
            "content": encoded,
            "branch": branch,
        }
        if sha:
            payload["sha"] = sha
        await self._request(
            "PUT",
            f"/repos/{self.settings.github_repo_full_name}/contents/{path}",
            json=payload,
        )

    async def create_pull_request(
        self,
        title: str,
        body: str,
        branch: str,
        base_branch: str,
    ) -> tuple[int, str]:
        payload = await self._request(
            "POST",
            f"/repos/{self.settings.github_repo_full_name}/pulls",
            json={"title": title, "body": body, "head": branch, "base": base_branch},
        )
        return payload["number"], payload["html_url"]

    async def get_pull_request_diff(self, pr_number: int) -> str:
        headers = {
            "Authorization": f"Bearer {self.settings.github_token}",
            "Accept": "application/vnd.github.v3.diff",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(
                f"{self.base_url}/repos/{self.settings.github_repo_full_name}/pulls/{pr_number}",
                headers=headers,
            )
            response.raise_for_status()
            return response.text

    async def comment_on_issue(self, issue_number: int, body: str) -> None:
        await self._request(
            "POST",
            f"/repos/{self.settings.github_repo_full_name}/issues/{issue_number}/comments",
            json={"body": body},
        )

    async def comment_on_pr(self, pr_number: int, body: str) -> None:
        await self.comment_on_issue(pr_number, body)

