from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace


@dataclass
class FakeUser:
    id: int = 1
    is_bot: bool = False
    username: str = "human"
    first_name: str = "Human"
    full_name: str = "Human User"


@dataclass
class FakeMessage:
    text: str
    chat_id: int = 100
    message_id: int = 200
    reply_to_message: object | None = None
    replies: list[str] = field(default_factory=list)

    async def reply_text(self, text: str) -> None:
        self.replies.append(text)


def make_update(
    text: str,
    *,
    user: FakeUser | None = None,
    reply_to_message: FakeMessage | None = None,
) -> SimpleNamespace:
    message = FakeMessage(text=text, reply_to_message=reply_to_message)
    return SimpleNamespace(
        effective_message=message,
        effective_user=user or FakeUser(),
    )


def make_context() -> SimpleNamespace:
    return SimpleNamespace()

