"""One utility translation of the card text. Numbers stay on the original card."""

import json
from typing import Any

from langchain_core.messages import HumanMessage

from tastyai.presentation.card import RecipeCard

_TEXT_FIELDS = ("title", "description", "ingredients", "steps", "source")


def translate_card(card: RecipeCard, language: str, *, model: Any) -> RecipeCard:
    """Translate user-facing text once. The caller keeps the English card for the image."""
    message = model.invoke([HumanMessage(content=_prompt(card, language))])
    payload = _parse(str(getattr(message, "content", message)))
    updates: dict[str, Any] = {}
    title = payload.get("title")
    if isinstance(title, str) and title.strip():
        updates["title"] = title.strip()
    description = payload.get("description")
    if isinstance(description, str):
        updates["description"] = description.strip() or None
    ingredients = payload.get("ingredients")
    if isinstance(ingredients, list):
        updates["ingredients"] = [str(item).strip() for item in ingredients if str(item).strip()]
    steps = payload.get("steps")
    if isinstance(steps, list):
        updates["steps"] = [str(item).strip() for item in steps if str(item).strip()]
    source = payload.get("source")
    if isinstance(source, str):
        updates["source"] = source.strip() or None
    return card.model_copy(update=updates)


def default_translate(card: RecipeCard, language: str) -> RecipeCard:
    """Live judge-role translation. Tests inject their own translator."""
    from tastyai.llm import get_chat_model

    model = get_chat_model("judge", tags=["present-recipe"])
    try:
        return translate_card(card, language, model=model)
    finally:
        flush = getattr(getattr(model, "tracing", None), "flush", None)
        if flush is not None:
            flush()


def _prompt(card: RecipeCard, language: str) -> str:
    body = json.dumps(
        {field: getattr(card, field) for field in _TEXT_FIELDS},
        ensure_ascii=False,
    )
    return "\n".join(
        (
            f"Translate the user-facing recipe text into {language}.",
            "Return one JSON object with keys title, description, ingredients, steps, source.",
            "Keep ingredients and steps as arrays of strings.",
            "Do not add nutrition numbers.",
            body,
        )
    )


def _parse(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        lines = [line for line in text.splitlines() if not line.strip().startswith("```")]
        text = "\n".join(lines).strip()
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise TypeError("translation was not a JSON object")
    return payload
