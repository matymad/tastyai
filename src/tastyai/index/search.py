"""Semantic search with metadata filters over the recipe index."""

from __future__ import annotations

from typing import Any

from tastyai.index.client import NAMESPACE, SEARCH_TEXT_FIELD


def search_recipes(
    index: Any,
    query: str,
    *,
    max_carbs: float | None = None,
    cuisine: str | None = None,
    top_k: int = 10,
) -> list[dict[str, Any]]:
    """Rank recipes by meaning. Drop hits that violate `max_carbs` when `carbs_g` is set."""
    kwargs: dict[str, Any] = {
        "namespace": NAMESPACE,
        "top_k": top_k,
        "score_by": [
            {"type": "embed", "fields": [SEARCH_TEXT_FIELD], "query": query},
        ],
        "include_fields": ["*"],
    }
    metadata_filter = _filter(max_carbs=max_carbs, cuisine=cuisine)
    if metadata_filter is not None:
        kwargs["filter"] = metadata_filter
    response = index.documents.search(**kwargs)
    hits = [_hit(match) for match in _matches(response)]
    if max_carbs is None:
        return hits
    return [hit for hit in hits if _carbs_allowed(hit, max_carbs)]


def _filter(*, max_carbs: float | None, cuisine: str | None) -> dict[str, Any] | None:
    clauses: list[dict[str, Any]] = []
    if max_carbs is not None:
        clauses.append({"carbs_g": {"$lte": max_carbs}})
    if cuisine:
        clauses.append({"cuisine": {"$eq": cuisine}})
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


def _carbs_allowed(hit: dict[str, Any], max_carbs: float) -> bool:
    carbs = hit["fields"].get("carbs_g")
    if carbs is None:
        return True
    try:
        return float(carbs) <= max_carbs
    except (TypeError, ValueError):
        return False
