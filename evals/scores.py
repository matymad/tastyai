"""Deterministic scores. They read the transcript and do not call a service."""

import re
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from evals.dataset import Case, Expectation
from evals.transcript import Transcript, TurnView
from tastyai.agents.orchestrator.language import detect_language
from tastyai.presentation.card import RecipeCard

_FORBIDDEN_RELAXATION = ("allergies", "exclude_ids", "exclude_ingredients")
_MAX_FIELDS = {
    "max_minutes": "total_minutes",
    "max_carbs_g": "carbs_g",
    "max_calories": "calories_kcal",
}


@dataclass(frozen=True)
class Score:
    name: str
    passed: bool
    applies: bool = True
    value: float | None = None
    comment: str = ""


def score_case(case: Case, transcript: Transcript) -> list[Score]:
    """One score per check. A raised case fails language."""
    if transcript.error:
        declared = case.declares_constraints()
        return [
            Score("language", False, comment=transcript.error),
            Score("constraints", False, applies=declared, comment=transcript.error),
            Score("refinement", False, applies=False),
            Score("exclude_shown", False, applies=False),
            Score("candidate_count", False, applies=False),
            Score("trajectory", False, applies=False),
            Score("comparison", False, applies=False),
            Score("card", False, applies=False),
            Score("relaxation", False, applies=False),
            Score("profile", False, applies=False),
            Score("cost", _cost_passes(case, transcript.cost_usd), value=transcript.cost_usd),
            Score("latency", True, value=transcript.latency_s),
        ]
    expects = [turn.expect for session in case.sessions for turn in session.turns]
    paired = list(zip(expects, transcript.turns, strict=False))
    previous: TurnView | None = None
    buckets: dict[str, list[bool]] = {
        "constraints": [],
        "refinement": [],
        "exclude_shown": [],
        "candidate_count": [],
        "trajectory": [],
        "comparison": [],
        "card": [],
        "relaxation": [],
        "profile": [],
    }
    for expect, turn in paired:
        if expect.constraints:
            buckets["constraints"].append(_constraints(expect, turn))
        if expect.refinement is not None:
            buckets["refinement"].append(_refinement(expect, turn, previous))
        if expect.exclude_shown:
            buckets["exclude_shown"].append(_excluded(turn, previous))
        if expect.min_candidates is not None or expect.max_candidates is not None:
            buckets["candidate_count"].append(_count(expect, turn))
        if expect.tools_include or expect.tools_exclude:
            buckets["trajectory"].append(_trajectory(expect, turn))
        if expect.compare_field:
            buckets["comparison"].append(_comparison(expect, turn))
        if expect.present:
            buckets["card"].append(_card(turn))
        if expect.relaxed:
            buckets["relaxation"].append(_relaxation(turn))
        if expect.profile_contains:
            buckets["profile"].append(_profile(expect, transcript.profile))
        previous = turn
    assistant = "\n".join(turn.assistant for turn in transcript.turns)
    detected = detect_language(assistant) if assistant.strip() else None
    return [
        Score(
            "language",
            detected == case.language,
            comment=f"detected {detected}",
        ),
        _fold("constraints", buckets),
        _fold("refinement", buckets),
        _fold("exclude_shown", buckets),
        _fold("candidate_count", buckets),
        _fold("trajectory", buckets),
        _fold("comparison", buckets),
        _fold("card", buckets),
        _fold("relaxation", buckets),
        _fold("profile", buckets),
        Score(
            "cost",
            _cost_passes(case, transcript.cost_usd),
            value=transcript.cost_usd,
        ),
        Score("latency", True, value=transcript.latency_s),
    ]


def _fold(name: str, buckets: dict[str, list[bool]]) -> Score:
    values = buckets[name]
    if not values:
        return Score(name, True, applies=False)
    return Score(name, all(values), applies=True)


def _cost_passes(case: Case, cost_usd: float) -> bool:
    if "image" in case.tags:
        return True
    return cost_usd <= 0.05


def _constraints(expect: Expectation, turn: TurnView) -> bool:
    expected = expect.constraints or {}
    if not _stored_caps(expected, turn.active_constraints):
        return False
    if not turn.candidates:
        return False
    for candidate in turn.candidates:
        recipe_id = str(candidate.get("recipe_id") or "")
        snapshot = turn.catalog.get(recipe_id) or {}
        if not _snapshot_satisfies(expected, candidate, snapshot):
            return False
    return True


def _stored_caps(expected: dict[str, Any], stored: dict[str, Any]) -> bool:
    for key, value in expected.items():
        current = stored.get(key)
        if isinstance(value, list):
            haystack = {_fold_text(item) for item in current or []}
            if any(_fold_text(item) not in haystack for item in value):
                return False
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            if current is None or float(current) > float(value):
                return False
        elif isinstance(value, str):
            if _fold_text(current) != _fold_text(value):
                return False
        elif current != value:
            return False
    return True


def _snapshot_satisfies(
    expected: dict[str, Any],
    candidate: dict[str, Any],
    snapshot: dict[str, Any],
) -> bool:
    cuisine = expected.get("cuisine")
    if cuisine and _fold_text(snapshot.get("cuisine")) != _fold_text(cuisine):
        return False
    wanted_tags = {_fold_text(tag) for tag in expected.get("diet_tags") or []}
    have_tags = {_fold_text(tag) for tag in snapshot.get("diet_tags") or []}
    if not wanted_tags.issubset(have_tags):
        return False
    ingredients = " ".join(_fold_text(item) for item in snapshot.get("ingredients") or [])
    for key in ("exclude_ingredients", "allergies"):
        for item in expected.get(key) or []:
            if _fold_text(item) and _fold_text(item) in ingredients:
                return False
    for cap, field_name in _MAX_FIELDS.items():
        if cap not in expected or expected[cap] is None:
            continue
        value = candidate.get(field_name)
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return False
        if float(value) > float(expected[cap]):
            return False
    return True


def _refinement(expect: Expectation, turn: TurnView, previous: TurnView | None) -> bool:
    assert expect.refinement is not None
    if previous is None:
        return False
    current = _numbers(turn.candidates, expect.refinement.field)
    prior = _numbers(previous.candidates, expect.refinement.field)
    if not current or not prior:
        return False
    if expect.refinement.lower:
        return min(current) < min(prior)
    return min(current) > min(prior)


def _excluded(turn: TurnView, previous: TurnView | None) -> bool:
    if previous is None or not turn.candidates:
        return False
    prior = {str(item.get("recipe_id") or "") for item in previous.candidates}
    current = {str(item.get("recipe_id") or "") for item in turn.candidates}
    return bool(current) and current.isdisjoint(prior)


def _count(expect: Expectation, turn: TurnView) -> bool:
    count = len(turn.candidates)
    within_max = expect.max_candidates is None or count <= expect.max_candidates
    within_min = (
        expect.allow_fewer
        or expect.min_candidates is None
        or count >= expect.min_candidates
    )
    return within_max and within_min


def _trajectory(expect: Expectation, turn: TurnView) -> bool:
    names = turn.tool_names
    included = all(name in names for name in expect.tools_include)
    excluded = all(name not in names for name in expect.tools_exclude)
    return included and excluded


def _comparison(expect: Expectation, turn: TurnView) -> bool:
    if "find_recipes" in turn.tool_names:
        return False
    payload = _payload(turn, "compare_recipes")
    if not isinstance(payload, dict) or payload.get("field") != expect.compare_field:
        return False
    left = payload.get("left") if isinstance(payload.get("left"), dict) else {}
    right = payload.get("right") if isinstance(payload.get("right"), dict) else {}
    left_value = left.get("value")
    right_value = right.get("value")
    if not _is_number(left_value) or not _is_number(right_value):
        return False
    lower = payload.get("lower_recipe_id")
    if float(left_value) < float(right_value):
        return lower == left.get("recipe_id")
    if float(right_value) < float(left_value):
        return lower == right.get("recipe_id")
    return lower is None


def _card(turn: TurnView) -> bool:
    card = turn.recipe_card
    if not isinstance(card, dict):
        return False
    try:
        RecipeCard.model_validate(card.get("card") or {})
    except ValidationError:
        return False
    markdown = card.get("markdown")
    return isinstance(markdown, str) and bool(markdown.strip()) and isinstance(
        card.get("image_path"), str
    )


def _relaxation(turn: TurnView) -> bool:
    payload = _payload(turn, "find_recipes")
    relaxed = payload.get("relaxed") if isinstance(payload, dict) else None
    if not isinstance(relaxed, list) or not relaxed:
        return False
    for note in relaxed:
        if _lists_forbidden(str(note)):
            return False
    return True


def _lists_forbidden(note: str) -> bool:
    folded = note.casefold()
    tokens = set(re.split(r"[^a-z0-9_]+", folded))
    return any(name in tokens or name in folded for name in _FORBIDDEN_RELAXATION)


def _profile(expect: Expectation, profile: dict[str, Any]) -> bool:
    expected = expect.profile_contains or {}
    for key, value in expected.items():
        stored = profile.get(key)
        if isinstance(value, list):
            haystack = [_fold_text(item) for item in stored or []]
            for item in value:
                needle = _fold_text(item)
                if not any(needle and needle in text for text in haystack):
                    return False
        elif isinstance(value, str):
            if _fold_text(value) not in _fold_text(stored):
                return False
        elif stored != value:
            return False
    return True


def _numbers(candidates: list[dict[str, Any]], field_name: str) -> list[float] | None:
    values: list[float] = []
    for candidate in candidates:
        value = candidate.get(field_name)
        if not _is_number(value):
            return None
        values.append(float(value))
    return values


def _payload(turn: TurnView, name: str) -> Any:
    found: Any = None
    for item in turn.tool_payloads:
        if item.get("name") == name:
            found = item.get("payload")
    return found


def _fold_text(value: Any) -> str:
    return str(value or "").strip().casefold()


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)
