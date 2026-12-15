"""Map one catalog row to a Pinecone document."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import numpy as np
import pandas as pd

from tastyai.index.client import SEARCH_TEXT_FIELD

MAIN_INGREDIENT_LIMIT = 8


def recipe_to_document(row: Mapping[str, Any]) -> dict[str, Any]:
    """Build one upsert document. `_id` is the stable `recipe_id`."""
    data = dict(row)
    recipe_id = str(data.get("recipe_id") or "").strip()
    title = _text(data.get("clean_title")) or _text(data.get("title"))
    description = _text(data.get("description"))
    cuisine = _text(data.get("cuisine"))
    meal_types = _str_list(data.get("meal_types"))
    diet_tags = _str_list(data.get("diet_tags"))
    ingredients = _str_list(data.get("ingredients"))
    directions = _str_list(data.get("directions"))
    ner = _str_list(data.get("ner"))
    main_ingredients = ner if ner else ingredients[:MAIN_INGREDIENT_LIMIT]
    total_minutes = _number(data.get("total_time_minutes"))

    search_text = _search_text(
        title=title,
        description=description,
        cuisine=cuisine,
        meal_types=meal_types,
        diet_tags=diet_tags,
        main_ingredients=main_ingredients,
        total_minutes=total_minutes,
        fallback=recipe_id,
    )

    document: dict[str, Any] = {"_id": recipe_id, "recipe_id": recipe_id}
    for key, value in data.items():
        if key in {"recipe_id", SEARCH_TEXT_FIELD}:
            continue
        cleaned = _document_value(value)
        if cleaned is None:
            continue
        document[key] = cleaned

    document[SEARCH_TEXT_FIELD] = search_text
    document["ingredients"] = ingredients
    document["directions"] = directions
    if cuisine:
        document["cuisine"] = cuisine
    if meal_types:
        document["meal_types"] = meal_types
    if diet_tags:
        document["diet_tags"] = diet_tags
    if total_minutes is not None:
        document["total_minutes"] = total_minutes
    carbs = _number(data.get("carbs_g"))
    if carbs is not None:
        document["carbs_g"] = carbs
    calories = _number(data.get("calories_kcal"))
    if calories is not None:
        document["calories_kcal"] = calories
    return document


def _search_text(
    *,
    title: str,
    description: str,
    cuisine: str,
    meal_types: list[str],
    diet_tags: list[str],
    main_ingredients: list[str],
    total_minutes: float | None,
    fallback: str,
) -> str:
    parts: list[str] = []
    if title:
        parts.append(title)
    if description:
        parts.append(description)
    if cuisine:
        parts.append(f"Cuisine: {cuisine}")
    if meal_types:
        parts.append("Meals: " + ", ".join(meal_types))
    if diet_tags:
        parts.append("Diet: " + ", ".join(diet_tags))
    if main_ingredients:
        parts.append("Ingredients: " + ", ".join(main_ingredients))
    if total_minutes is not None:
        parts.append(f"Total time: {_format_minutes(total_minutes)} minutes")
    text = "\n".join(parts).strip()
    return text or fallback


def _format_minutes(value: float) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _document_value(value: object) -> object:
    if isinstance(value, np.ndarray):
        return _document_value(value.tolist())
    if isinstance(value, (list, tuple)):
        items = [cleaned for item in value if (cleaned := _document_value(item)) is not None]
        return items or None
    if isinstance(value, dict):
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip()
        return text or None
    if _missing(value):
        return None
    number = _number(value)
    if number is not None:
        return number
    if hasattr(value, "item"):
        try:
            return _document_value(value.item())
        except (TypeError, ValueError):
            return None
    return None


def _text(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    if _missing(value):
        return ""
    return str(value).strip()


def _str_list(value: object) -> list[str]:
    if isinstance(value, np.ndarray):
        value = value.tolist()
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    if isinstance(value, (list, tuple)):
        items: list[str] = []
        for item in value:
            text = _text(item)
            if text:
                items.append(text)
        return items
    return []


def _number(value: object) -> int | float | None:
    if isinstance(value, (bool, str)):
        return None
    if isinstance(value, np.ndarray):
        return None
    if hasattr(value, "item") and not isinstance(value, (int, float)):
        try:
            return _number(value.item())
        except (TypeError, ValueError):
            return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and math.isnan(value):
            return None
        if isinstance(value, float) and value.is_integer():
            return int(value)
        return value
    if _missing(value):
        return None
    return None


def _missing(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, (str, bytes, list, tuple, dict, np.ndarray)):
        return False
    try:
        missing = pd.isna(value)
    except (TypeError, ValueError):
        return False
    return bool(missing) if isinstance(missing, (bool, np.bool_)) else False
