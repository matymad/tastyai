"""Thin MCP handlers over the recipe index. Responses carry recipe data only."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from tastyai.index.records import fetch_recipe, list_facets
from tastyai.index.search import search_recipes as search_index

BLURB_LIMIT = 240
CONSTRAINT_FIELDS = (
    "cuisine",
    "meal_types",
    "diet_tags",
    "total_minutes",
    "carbs_g",
    "calories_kcal",
)


def search_recipes(
    index: Any,
    *,
    query: str,
    cuisine: str | None = None,
    meal_type: str | None = None,
    diet_tags: Sequence[str] | None = None,
    max_minutes: float | None = None,
    max_carbs_g: float | None = None,
    max_calories: float | None = None,
    exclude_ingredients: Sequence[str] | None = None,
    exclude_ids: Sequence[str] | None = None,
    top_k: int = 10,
) -> dict[str, Any]:
    """Compact summaries: id, title, constraint fields that are present, and a short blurb."""
    hits = search_index(
        index,
        query,
        cuisine=cuisine,
        meal_type=meal_type,
        diet_tags=diet_tags,
        max_minutes=max_minutes,
        max_carbs=max_carbs_g,
        max_calories=max_calories,
        exclude_ingredients=exclude_ingredients,
        exclude_ids=exclude_ids,
        top_k=top_k,
    )
    return {"recipes": [_summary(hit) for hit in hits]}


def get_recipe(index: Any, recipe_id: str) -> dict[str, Any]:
    """Presentation record for a known id, or a not-found result."""
    return fetch_recipe(index, recipe_id)


def list_catalog_facets(index: Any) -> dict[str, list[str]]:
    return list_facets(index)


def _summary(hit: dict[str, Any]) -> dict[str, Any]:
    fields = hit["fields"]
    title = fields.get("clean_title") or fields.get("title") or str(hit.get("id") or "")
    summary: dict[str, Any] = {
        "recipe_id": str(hit.get("id") or fields.get("recipe_id") or ""),
        "title": title,
    }
    for key in CONSTRAINT_FIELDS:
        value = fields.get(key)
        if value is None or value == "" or value == []:
            continue
        summary[key] = value
    description = fields.get("description")
    if isinstance(description, str) and description.strip():
        summary["description"] = _blurb(description.strip())
    return summary


def _blurb(text: str) -> str:
    if len(text) <= BLURB_LIMIT:
        return text
    return text[: BLURB_LIMIT - 1].rstrip() + "…"
