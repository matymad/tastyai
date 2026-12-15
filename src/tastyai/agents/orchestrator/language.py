"""Detect the session language once, then keep it."""

from collections.abc import Callable, Sequence
from typing import Any

Detector = Callable[[str], str | None]

_detector: Any = None


def detect_language(text: str) -> str | None:
    """Return an English language name from lingua, such as `Spanish`."""
    global _detector
    if _detector is None:
        from lingua import LanguageDetectorBuilder

        _detector = (
            LanguageDetectorBuilder.from_all_languages().with_low_accuracy_mode().build()
        )
    found = _detector.detect_language_of(text)
    if found is None:
        return None
    return str(found.name).title()


def lock_language(
    language: str | None,
    messages: Sequence[Any],
    *,
    detect: Detector = detect_language,
) -> str | None:
    """Keep a language that is already set. Detect only from the first user text."""
    if language:
        return language
    text = first_user_text(messages)
    if not text:
        return language
    return detect(text) or language


def first_user_text(messages: Sequence[Any]) -> str:
    """Text of the earliest user message. Later messages do not change the lock."""
    for message in messages:
        if not _is_user(message):
            continue
        content = _content(message)
        if content:
            return content
    return ""


def _is_user(message: Any) -> bool:
    role = getattr(message, "type", None) or getattr(message, "role", None)
    if role is None and isinstance(message, dict):
        role = message.get("role") or message.get("type")
    return role in {"human", "user"}


def _content(message: Any) -> str:
    if isinstance(message, dict):
        content = message.get("content")
    else:
        content = getattr(message, "content", "")
    if isinstance(content, str):
        return content.strip()
    return ""
