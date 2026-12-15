"""Worker prompt: one recipe in, one JSON object out."""

import json
from collections.abc import Mapping

from tastyai.enrichment.schema import DIET_ALLOW_LIST, enrichment_field_names

SYSTEM_PROMPT = "Output one JSON object only. No markdown fences. No prose."

# The model fills these. Provenance is applied later by the validator.
_PROMPT_FIELDS = tuple(
    name for name in enrichment_field_names() if name != "nutrition_provenance"
)


def build_messages(recipe: Mapping[str, object]) -> list[dict[str, str]]:
    """Build the system and user messages for exactly one recipe."""
    payload = {
        "title": "" if recipe.get("title") is None else str(recipe.get("title")),
        "ingredients": _as_text_list(recipe.get("ingredients")),
        "directions": _as_text_list(recipe.get("directions")),
    }
    user = "\n".join(
        (
            "Return one JSON object with these keys:",
            ", ".join(_PROMPT_FIELDS),
            "diet_tags is an array drawn only from: " + ", ".join(DIET_ALLOW_LIST),
            "confidence is a number from 0 to 1.",
            "Use null when a number is unknown.",
            (
                "Set calories_kcal, protein_g, carbs_g, and fat_g to null "
                "when the ingredient list is too vague to estimate."
            ),
            "Recipe:",
            json.dumps(payload, ensure_ascii=False),
        )
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]


def _as_text_list(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value]
    if hasattr(value, "tolist"):
        converted = value.tolist()
        if isinstance(converted, list):
            return [str(item) for item in converted]
    return [str(value)]
