"""System prompt for one orchestrator turn."""

from typing import Any

from tastyai.agents.orchestrator.state import ActiveConstraints, RecipeCandidate
from tastyai.memory.profile import UserProfile, compact_profile


def build_system_prompt(state: dict[str, Any]) -> str:
    """Policy for this session. The locked language is mandatory."""
    language = state.get("language") or "the language of the user's first message"
    constraints = ActiveConstraints.model_validate(state.get("active_constraints") or {})
    candidates = [
        RecipeCandidate.model_validate(item) for item in (state.get("candidates") or [])
    ]
    return "\n".join(
        (
            "You are the recipe conversation orchestrator.",
            f"Reply only in {language}.",
            "The user is finding, refining, comparing, or choosing recipes.",
            (
                "Call find_recipes for a new search or a refinement. "
                "Pass an English semantic query. "
                "Pass only the constraints you are adding or changing."
            ),
            (
                "When the user compares options already in state, "
                "call compare_recipes and do not call find_recipes."
            ),
            (
                "When the user selects one of the current candidates, "
                "call present_recipe with that recipe_id. "
                "Do not call find_recipes for that selection."
            ),
            "Keep 2 or 3 options on a find.",
            (
                "If the message is off-topic, redirect them to recipe help. "
                "Do not call find_recipes for that message. "
                "Do not invent catalog results."
            ),
            "",
            compact_profile(UserProfile.model_validate(state.get("profile") or {})),
            f"Active constraints: {constraints.model_dump_json()}",
            _candidate_lines(candidates),
        )
    )


def _candidate_lines(candidates: list[RecipeCandidate]) -> str:
    if not candidates:
        return "Candidates: none."
    lines = ["Candidates, in order:"]
    labels = ("first", "second", "third")
    for index, candidate in enumerate(candidates):
        label = labels[index] if index < len(labels) else str(index + 1)
        lines.append(
            f"{label}. {candidate.title} ({candidate.recipe_id}); "
            f"facts={candidate.key_facts}; "
            f"total_minutes={_shown(candidate.total_minutes)}; "
            f"carbs_g={_shown(candidate.carbs_g)}; "
            f"calories_kcal={_shown(candidate.calories_kcal)}"
        )
    return "\n".join(lines)


def _shown(value: float | None) -> str:
    if value is None:
        return "unknown"
    return str(value)
