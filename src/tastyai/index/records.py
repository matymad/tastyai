"""Fetch one recipe and list catalog facet values from the index."""

from __future__ import annotations

from typing import Any

from tastyai.index.client import NAMESPACE

FETCH_IDS_LIMIT = 1000
FACET_FIELDS = ("cuisine", "meal_types", "diet_tags")


def fetch_recipe(index: Any, recipe_id: str) -> dict[str, Any]:
    """Return the stored presentation record, or a not-found result. Never raises for a missing id."""
    recipe_id = str(recipe_id).strip()
    if not recipe_id:
        return {"found": False, "recipe_id": recipe_id}
    response = index.documents.fetch(namespace=NAMESPACE, ids=[recipe_id])
    stored = _document_map(response).get(recipe_id)
    if stored is None:
        return {"found": False, "recipe_id": recipe_id}
    return _presentation(recipe_id, stored)


def list_facets(index: Any) -> dict[str, list[str]]:
    """Unique cuisines, meal types, and diet tags. Each key is present; missing values are `[]`."""
    found: dict[str, set[str]] = {
        "cuisines": set(),
        "meal_types": set(),
        "diet_tags": set(),
    }
    ids = [
        doc_id
        for item in index.documents.list(namespace=NAMESPACE)
        if (doc_id := _listed_id(item))
    ]
    for start in range(0, len(ids), FETCH_IDS_LIMIT):
        chunk = ids[start : start + FETCH_IDS_LIMIT]
        response = index.documents.fetch(
            namespace=NAMESPACE,
            ids=chunk,
            include_fields=list(FACET_FIELDS),
        )
        for fields in _document_map(response).values():
            _add(found["cuisines"], fields.get("cuisine"))
            _add(found["meal_types"], fields.get("meal_types"))
            _add(found["diet_tags"], fields.get("diet_tags"))
    return {key: sorted(values) for key, values in found.items()}


def _presentation(recipe_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    title = _text(fields.get("clean_title")) or _text(fields.get("title")) or recipe_id
    total = fields.get("total_time_minutes")
    if total is None:
        total = fields.get("total_minutes")
    return {
        "found": True,
        "recipe_id": recipe_id,
        "title": title,
        "ingredients": _str_list(fields.get("ingredients")),
        "directions": _str_list(fields.get("directions")),
        "description": _text(fields.get("description")) or None,
        "cuisine": _text(fields.get("cuisine")) or None,
        "meal_types": _str_list(fields.get("meal_types")),
        "diet_tags": _str_list(fields.get("diet_tags")),
        "prep_time_minutes": fields.get("prep_time_minutes"),
        "cook_time_minutes": fields.get("cook_time_minutes"),
        "total_time_minutes": total,
        "servings": fields.get("servings"),
        "difficulty": _text(fields.get("difficulty")) or None,
        "calories_kcal": fields.get("calories_kcal"),
        "protein_g": fields.get("protein_g"),
        "carbs_g": fields.get("carbs_g"),
        "fat_g": fields.get("fat_g"),
    }


def _document_map(response: object) -> dict[str, dict[str, Any]]:
    if isinstance(response, dict):
        documents = response.get("documents") or {}
    else:
        documents = getattr(response, "documents", None) or {}
    pairs: list[tuple[object, object]]
    if isinstance(documents, dict):
        pairs = list(documents.items())
    elif isinstance(documents, list):
        pairs = [(None, item) for item in documents]
    else:
        pairs = []
    result: dict[str, dict[str, Any]] = {}
    for key, value in pairs:
        fields = _as_mapping(value)
        doc_id = str(fields.get("_id") or fields.get("id") or key or "").strip()
        if doc_id:
            result[doc_id] = fields
    return result


def _as_mapping(value: object) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if hasattr(value, "to_dict"):
        data = value.to_dict()
        if isinstance(data, dict):
            return data
    return {}


def _listed_id(item: object) -> str:
    if isinstance(item, str):
        return item.strip()
    if isinstance(item, dict):
        return str(item.get("id") or item.get("_id") or "").strip()
    for attr in ("id", "_id"):
        value = getattr(item, attr, None)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _add(found: set[str], value: object) -> None:
    if isinstance(value, str):
        text = value.strip()
        if text:
            found.add(text)
        return
    if isinstance(value, list):
        for item in value:
            _add(found, item)


def _text(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    return ""


def _str_list(value: object) -> list[str]:
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    if isinstance(value, list):
        return [text for item in value if (text := _text(item))]
    return []
