"""Pure session, sidebar, and card helpers. No Streamlit import."""

import uuid
from pathlib import Path
from typing import Any


def new_thread_id() -> str:
    return str(uuid.uuid4())


def next_conversation(user_id: str) -> dict[str, str]:
    """A new thread for the same user."""
    return {"user_id": user_id, "thread_id": new_thread_id()}


def sidebar_facts(state: dict[str, Any] | None) -> dict[str, Any]:
    """Language and the constraint fields that have a value."""
    state = state or {}
    language = state.get("language") or ""
    raw = state.get("active_constraints") or {}
    constraints = {
        key: value
        for key, value in raw.items()
        if key != "shown_ids" and value not in (None, "", [])
    }
    return {"language": language, "constraints": constraints}


def langfuse_session_url(base_url: str | None, session_id: str) -> str | None:
    """Link for the current thread. Missing pieces produce no URL."""
    if not session_id or not base_url or not str(base_url).strip():
        return None
    base = str(base_url).strip().rstrip("/")
    return f"{base}/sessions/{session_id}"


def card_view(state: dict[str, Any] | None) -> dict[str, str | None]:
    """Markdown plus an image path only when that PNG exists."""
    card = (state or {}).get("recipe_card") or {}
    markdown = card.get("markdown") or ""
    path = card.get("image_path") or ""
    image = path if path and Path(path).is_file() else None
    return {"markdown": markdown or None, "image_path": image}


def assistant_reply(messages: list[Any]) -> str:
    for message in reversed(messages):
        if getattr(message, "type", None) != "ai":
            continue
        if getattr(message, "tool_calls", None):
            continue
        return str(message.content)
    return ""
