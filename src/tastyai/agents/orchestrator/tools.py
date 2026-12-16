"""find_recipes delegates to search. compare_recipes uses state numbers only."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from langchain_core.tools import tool

from tastyai.agents.orchestrator.state import ActiveConstraints, RecipeCandidate
from tastyai.agents.search.brief import HardConstraints, SearchBrief
from tastyai.agents.search.result import SearchResult

FIND_TOOL = "find_recipes"
COMPARE_TOOL = "compare_recipes"
PRESENT_TOOL = "present_recipe"
COMPARE_FIELDS = ("total_minutes", "carbs_g", "calories_kcal")
CompareField = Literal["total_minutes", "carbs_g", "calories_kcal"]
RecipeReader = Callable[[str], dict[str, Any]]
SearchRunner = Callable[[SearchBrief], SearchResult]

_LIST_FIELDS = ("diet_tags", "exclude_ingredients", "allergies")
_SCALAR_FIELDS = (
    "cuisine",
    "meal_type",
    "max_minutes",
    "max_carbs_g",
    "max_calories",
)
_POSITIONS = {"first": 0, "second": 1, "third": 2, "1": 0, "2": 1, "3": 2}


@dataclass(frozen=True)
class FindOutcome:
    """Candidates and constraints after one find."""

    candidates: list[RecipeCandidate]
    constraints: ActiveConstraints
    relaxed: list[str]

    def as_tool_payload(self) -> dict[str, Any]:
        return {
            "candidates": [item.model_dump() for item in self.candidates],
            "relaxed": list(self.relaxed),
        }


@tool
def find_recipes(
    query: str,
    cuisine: str | None = None,
    meal_type: str | None = None,
    diet_tags: list[str] | None = None,
    max_minutes: float | None = None,
    max_carbs_g: float | None = None,
    max_calories: float | None = None,
    exclude_ingredients: list[str] | None = None,
    allergies: list[str] | None = None,
) -> str:
    """Find or refine recipes. `query` is English. Pass only constraints you are adding or changing."""
    raise RuntimeError("find_recipes runs inside the orchestrator graph")


@tool(COMPARE_TOOL)
def compare_recipes_tool(
    field: CompareField,
    left: str,
    right: str,
) -> str:
    """Compare two current candidates on total_minutes, carbs_g, or calories_kcal. left and right are first, second, third, or a recipe id. Does not search."""
    raise RuntimeError("compare_recipes runs inside the orchestrator graph")


@tool(PRESENT_TOOL)
def present_recipe_tool(recipe_id: str) -> str:
    """Present one current candidate by recipe_id. Does not search."""
    raise RuntimeError("present_recipe runs inside the orchestrator graph")


def apply_find(
    *,
    query: str,
    patch: dict[str, Any],
    constraints: ActiveConstraints | dict[str, Any],
    shown_ids: list[str],
    search: SearchRunner,
    read_recipe: RecipeReader,
) -> FindOutcome:
    """Search with merged constraints. Refinements exclude recipes already shown."""
    current = ActiveConstraints.model_validate(constraints or {})
    merged = _merge(current, patch, query)
    exclude = _unique([*current.shown_ids, *shown_ids])
    brief = SearchBrief(
        query=merged.query,
        hard=HardConstraints(
            cuisine=merged.cuisine,
            meal_type=merged.meal_type,
            diet_tags=list(merged.diet_tags),
            max_minutes=merged.max_minutes,
            max_carbs_g=merged.max_carbs_g,
            max_calories=merged.max_calories,
            exclude_ingredients=list(merged.exclude_ingredients),
            allergies=list(merged.allergies),
        ),
        exclude_ids=exclude,
        k=3,
    )
    result = search(brief)
    candidates = [
        _candidate_from(item.recipe_id, item.title, item.key_facts, read_recipe)
        for item in result.candidates
    ]
    merged.shown_ids = _unique([*exclude, *(item.recipe_id for item in candidates)])
    return FindOutcome(
        candidates=candidates,
        constraints=merged,
        relaxed=list(result.relaxed),
    )


def compare_recipes(
    candidates: list[RecipeCandidate],
    *,
    field: str,
    left: str | int,
    right: str | int,
) -> dict[str, Any]:
    """Compare one numeric field. A missing value stays unknown."""
    if field not in COMPARE_FIELDS:
        raise ValueError(f"Cannot compare {field!r}")
    left_candidate = _resolve(candidates, left)
    right_candidate = _resolve(candidates, right)
    left_value = getattr(left_candidate, field)
    right_value = getattr(right_candidate, field)
    unknown = left_value is None or right_value is None
    lower_recipe_id: str | None = None
    if not unknown and left_value != right_value:
        lower_recipe_id = (
            left_candidate.recipe_id
            if left_value < right_value
            else right_candidate.recipe_id
        )
    return {
        "field": field,
        "left": _side(left_candidate, left_value),
        "right": _side(right_candidate, right_value),
        "lower_recipe_id": lower_recipe_id,
        "tie": not unknown and left_value == right_value,
        "unknown": unknown,
    }


async def apply_find_async(
    *,
    query: str,
    patch: dict[str, Any],
    constraints: ActiveConstraints | dict[str, Any],
    shown_ids: list[str],
    search: Callable[..., Any],
    read_recipe: Callable[..., Any],
) -> FindOutcome:
    """Same merge as `apply_find`, awaiting the catalog on the caller's loop."""
    current = ActiveConstraints.model_validate(constraints or {})
    merged = _merge(current, patch, query)
    exclude = _unique([*current.shown_ids, *shown_ids])
    brief = SearchBrief(
        query=merged.query,
        hard=HardConstraints(
            cuisine=merged.cuisine,
            meal_type=merged.meal_type,
            diet_tags=list(merged.diet_tags),
            max_minutes=merged.max_minutes,
            max_carbs_g=merged.max_carbs_g,
            max_calories=merged.max_calories,
            exclude_ingredients=list(merged.exclude_ingredients),
            allergies=list(merged.allergies),
        ),
        exclude_ids=exclude,
        k=3,
    )
    result = await _awaitable(search(brief))
    candidates = []
    for item in result.candidates:
        record = await _awaitable(read_recipe(item.recipe_id))
        candidates.append(
            _candidate_from_record(item.recipe_id, item.title, item.key_facts, record)
        )
    merged.shown_ids = _unique([*exclude, *(item.recipe_id for item in candidates)])
    return FindOutcome(
        candidates=candidates,
        constraints=merged,
        relaxed=list(result.relaxed),
    )


def default_search(brief: SearchBrief) -> SearchResult:
    """Live search agent. Tests inject their own runner."""
    from tastyai.agents.search.agent import run_search

    return run_search(brief)


async def default_search_async(brief: SearchBrief) -> SearchResult:
    """Search on the orchestrator's event loop. Do not hop to another loop."""
    from tastyai.agents.search.agent import _run_live_search

    return await _run_live_search(brief, model=None, settings=None)


def default_read_recipe(recipe_id: str) -> dict[str, Any]:
    """Load comparison numbers through the catalog MCP tool, not the index."""
    from tastyai.concurrency import run_coro
    from tastyai.config import load_settings

    url = load_settings().mcp_server_url
    return run_coro(lambda: _read_catalog_recipe(url, recipe_id))


async def default_read_recipe_async(recipe_id: str) -> dict[str, Any]:
    """Read one recipe on the orchestrator's event loop."""
    from tastyai.config import load_settings

    return await _read_catalog_recipe(load_settings().mcp_server_url, recipe_id)


async def default_present_async(recipe_id: str, *, language: str) -> Any:
    """Present a recipe without opening the catalog client on another loop."""
    from tastyai.config import load_settings
    from tastyai.presentation import _fetch_catalog_recipe, present_recipe

    record = await _fetch_catalog_recipe(load_settings().mcp_server_url, recipe_id)
    return present_recipe(
        recipe_id,
        language=language,
        fetch=lambda _recipe_id: record,
    )


def constraint_patch(args: dict[str, Any]) -> dict[str, Any]:
    """Tool args that update constraints. The English query is separate."""
    patch: dict[str, Any] = {}
    for key in (*_SCALAR_FIELDS, *_LIST_FIELDS):
        if key in args and args[key] is not None:
            patch[key] = args[key]
    return patch


def _merge(current: ActiveConstraints, patch: dict[str, Any], query: str) -> ActiveConstraints:
    data = current.model_dump()
    text = query.strip()
    if text:
        data["query"] = text
    for key in _SCALAR_FIELDS:
        value = patch.get(key)
        if value is not None and value != "":
            data[key] = value
    for key in _LIST_FIELDS:
        extra = patch.get(key) or []
        if not extra:
            continue
        merged = list(data[key])
        for item in extra:
            if item not in merged:
                merged.append(item)
        data[key] = merged
    return ActiveConstraints.model_validate(data)


def _candidate_from(
    recipe_id: str,
    title: str,
    key_facts: str,
    read_recipe: RecipeReader,
) -> RecipeCandidate:
    return _candidate_from_record(
        recipe_id,
        title,
        key_facts,
        read_recipe(recipe_id),
    )


def _candidate_from_record(
    recipe_id: str,
    title: str,
    key_facts: str,
    record: Any,
) -> RecipeCandidate:
    record = _as_record(record)
    total = record.get("total_time_minutes")
    if total is None:
        total = record.get("total_minutes")
    return RecipeCandidate(
        recipe_id=recipe_id,
        title=title,
        key_facts=key_facts,
        total_minutes=_number(total),
        carbs_g=_number(record.get("carbs_g")),
        calories_kcal=_number(record.get("calories_kcal")),
    )


async def _awaitable(value: Any) -> Any:
    if hasattr(value, "__await__"):
        return await value
    return value


def _as_record(payload: Any) -> dict[str, Any]:
    if isinstance(payload, dict):
        if "recipe_id" in payload or "found" in payload or "carbs_g" in payload:
            return payload
        text = payload.get("text") or payload.get("content")
        if isinstance(text, str):
            return _as_record(text)
        return payload
    if isinstance(payload, str):
        stripped = payload.strip()
        if not stripped:
            return {}
        try:
            return _as_record(json.loads(stripped))
        except json.JSONDecodeError:
            return {}
    if isinstance(payload, list):
        for item in payload:
            record = _as_record(item)
            if record:
                return record
    return {}


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and value.strip():
        try:
            return float(value)
        except ValueError:
            return None
    return None


def _resolve(candidates: list[RecipeCandidate], ref: str | int) -> RecipeCandidate:
    if isinstance(ref, str):
        for candidate in candidates:
            if candidate.recipe_id == ref:
                return candidate
        key = ref.strip().casefold()
        if key in _POSITIONS:
            return candidates[_POSITIONS[key]]
        if key.isdigit():
            return _by_position(candidates, int(key))
        raise ValueError(f"No candidate matches {ref!r}")
    return _by_position(candidates, ref)


def _by_position(candidates: list[RecipeCandidate], number: int) -> RecipeCandidate:
    index = number - 1 if number >= 1 else number
    if index < 0 or index >= len(candidates):
        raise ValueError(f"No candidate at position {number}")
    return candidates[index]


def _side(candidate: RecipeCandidate, value: float | None) -> dict[str, Any]:
    return {
        "recipe_id": candidate.recipe_id,
        "title": candidate.title,
        "value": value if value is not None else "unknown",
    }


def _unique(ids: list[str]) -> list[str]:
    return list(dict.fromkeys(item for item in ids if item))


async def _read_catalog_recipe(url: str, recipe_id: str) -> dict[str, Any]:
    import warnings

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="`langchain.mcp` is in beta")
        from langchain.mcp import MCPAdapter

    tools = await MCPAdapter(url).list_tools()
    reader = next(item for item in tools if item.name == "get_recipe")
    payload = await reader.ainvoke({"recipe_id": recipe_id})
    return _as_record(payload)
