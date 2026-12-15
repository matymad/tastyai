"""Semantic search with metadata filters over the recipe index."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from tastyai.index.client import NAMESPACE, SEARCH_TEXT_FIELD


def search_recipes(
    index: Any,
    query: str,
    *,
    cuisine: str | None = None,
    meal_type: str | None = None,
    diet_tags: Sequence[str] | str | None = None,
    max_minutes: float | None = None,
    max_carbs: float | None = None,
    max_calories: float | None = None,
    exclude_ingredients: Sequence[str] | None = None,
    exclude_ids: Sequence[str] | None = None,
    top_k: int = 10,
) -> list[dict[str, Any]]:
    """Rank recipes by meaning. An omitted filter adds no constraint.

    Hits whose `carbs_g`, `total_minutes`, or `calories_kcal` is present and
    above the matching limit are dropped. Ids in `exclude_ids` are dropped
    even when the index ranked them. Ingredient exclusions are exact,
    case-insensitive matches against stored ingredient strings.
    """
    kwargs: dict[str, Any] = {
        "namespace": NAMESPACE,
        "top_k": top_k,
        "score_by": [
            {"type": "embed", "fields": [SEARCH_TEXT_FIELD], "query": query},
        ],
        "include_fields": ["*"],
    }
    metadata_filter = _filter(
        cuisine=cuisine,
        meal_type=meal_type,
        diet_tags=diet_tags,
        max_minutes=max_minutes,
        max_carbs=max_carbs,
        max_calories=max_calories,
        exclude_ingredients=exclude_ingredients,
        exclude_ids=exclude_ids,
    )
    if metadata_filter is not None:
        kwargs["filter"] = metadata_filter
    response = index.documents.search(**kwargs)
    hits = [_hit(match) for match in _matches(response)]
    return [
        hit
        for hit in hits
        if _allowed(
            hit,
            max_minutes=max_minutes,
            max_carbs=max_carbs,
            max_calories=max_calories,
            exclude_ingredients=exclude_ingredients,
            exclude_ids=exclude_ids,
        )
    ]


def _filter(
    *,
    cuisine: str | None,
    meal_type: str | None,
    diet_tags: Sequence[str] | str | None,
    max_minutes: float | None,
    max_carbs: float | None,
    max_calories: float | None,
    exclude_ingredients: Sequence[str] | None,
    exclude_ids: Sequence[str] | None,
) -> dict[str, Any] | None:
    clauses: list[dict[str, Any]] = []
    if max_carbs is not None:
        clauses.append({"carbs_g": {"$lte": max_carbs}})
    if cuisine:
        clauses.append({"cuisine": {"$eq": cuisine}})
    if meal_type and meal_type.strip():
        clauses.append({"meal_types": {"$in": [meal_type.strip()]}})
    for tag in _strings(diet_tags):
        clauses.append({"diet_tags": {"$in": [tag]}})
    if max_minutes is not None:
        clauses.append({"total_minutes": {"$lte": max_minutes}})
    if max_calories is not None:
        clauses.append({"calories_kcal": {"$lte": max_calories}})
    ingredients = _strings(exclude_ingredients)
    if ingredients:
        clauses.append({"ingredients": {"$nin": ingredients}})
    ids = _strings(exclude_ids)
    if ids:
        clauses.append({"recipe_id": {"$nin": ids}})
    if not clauses:
        return None
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def _matches(response: object) -> list[object]:
    if isinstance(response, dict):
        matches = response.get("matches")
        if matches is None:
            matches = response.get("hits")
        return list(matches or [])
    matches = getattr(response, "matches", None)
    if matches is None:
        return []
    return list(matches)


def _hit(match: object) -> dict[str, Any]:
    if hasattr(match, "to_dict"):
        data = match.to_dict()
    elif isinstance(match, dict):
        data = match
    else:
        data = {}
    fields = {
        key: value
        for key, value in data.items()
        if key not in {"_id", "_score", "id", "score"}
    }
    return {
        "id": data.get("_id", data.get("id")),
        "score": data.get("_score", data.get("score")),
        "fields": fields,
    }


def _allowed(
    hit: dict[str, Any],
    *,
    max_minutes: float | None,
    max_carbs: float | None,
    max_calories: float | None,
    exclude_ingredients: Sequence[str] | None,
    exclude_ids: Sequence[str] | None,
) -> bool:
    fields = hit["fields"]
    if not _within(fields.get("carbs_g"), max_carbs):
        return False
    if not _within(fields.get("total_minutes"), max_minutes):
        return False
    if not _within(fields.get("calories_kcal"), max_calories):
        return False
    banned = {item.casefold() for item in _strings(exclude_ids)}
    if banned:
        ident = str(hit.get("id") or "").casefold()
        recipe_id = str(fields.get("recipe_id") or "").casefold()
        if ident in banned or recipe_id in banned:
            return False
    blocked = {item.casefold() for item in _strings(exclude_ingredients)}
    if blocked:
        ingredients = fields.get("ingredients")
        if isinstance(ingredients, list):
            names = {str(item).strip().casefold() for item in ingredients}
            if names & blocked:
                return False
    return True


def _within(value: object, limit: float | None) -> bool:
    if limit is None or value is None:
        return True
    try:
        return float(value) <= float(limit)
    except (TypeError, ValueError):
        return False


def _strings(value: Sequence[str] | str | None) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    items: list[str] = []
    for item in value:
        text = str(item).strip()
        if text:
            items.append(text)
    return items
