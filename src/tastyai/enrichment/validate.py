"""Deterministic gates applied after a successful enrichment parse."""

import math
from dataclasses import dataclass

from tastyai.enrichment.schema import RecipeEnrichment, canonical_diet_tags

REASON_INVALID = "invalid_recipe"
REASON_TIME = "total_time"
REASON_MACROS = "macro_energy"
REASON_SIGNAL = "time_signal"

MIN_TOTAL_MINUTES = 5
MAX_TOTAL_MINUTES = 600
MACRO_TOLERANCE = 0.25
TIME_RATIO_LIMIT = 2
TIME_GAP_LIMIT = 90


@dataclass(frozen=True)
class ValidationDecision:
    enrichment: RecipeEnrichment | None
    reason: str | None


def optional_minutes(value: object) -> int | None:
    """Coerce a candidate time signal to int, treating blanks and NaN as missing."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text or text.lower() in {"nan", "none", "<na>"}:
            return None
        return int(float(text))
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if math.isnan(number):
        return None
    return int(number)


def validate_enrichment(
    enrichment: RecipeEnrichment,
    *,
    time_minutes_signal: int | None = None,
) -> ValidationDecision:
    """Drop rows that fail a gate. Strip unknown diet tags on the ones that pass."""
    if not enrichment.is_valid_recipe:
        return ValidationDecision(None, REASON_INVALID)
    if _time_out_of_range(enrichment.total_time_minutes):
        return ValidationDecision(None, REASON_TIME)
    if _macros_disagree(enrichment):
        return ValidationDecision(None, REASON_MACROS)
    if _time_signal_disagrees(enrichment.total_time_minutes, time_minutes_signal):
        return ValidationDecision(None, REASON_SIGNAL)
    cleaned = enrichment.model_copy(
        update={
            "diet_tags": canonical_diet_tags(enrichment.diet_tags),
            "nutrition_provenance": nutrition_provenance(enrichment),
        }
    )
    return ValidationDecision(cleaned, None)


def nutrition_provenance(enrichment: RecipeEnrichment) -> str | None:
    """Mark present macros as estimates. Leave the marker null when macros are null."""
    macros = (
        enrichment.calories_kcal,
        enrichment.protein_g,
        enrichment.carbs_g,
        enrichment.fat_g,
    )
    if all(value is None for value in macros):
        return None
    return "estimated"


def _time_out_of_range(total: int | None) -> bool:
    if total is None:
        return False
    return total < MIN_TOTAL_MINUTES or total > MAX_TOTAL_MINUTES


def _macros_disagree(enrichment: RecipeEnrichment) -> bool:
    calories = enrichment.calories_kcal
    carbs = enrichment.carbs_g
    protein = enrichment.protein_g
    fat = enrichment.fat_g
    if calories is None or carbs is None or protein is None or fat is None:
        return False
    expected = 4 * carbs + 4 * protein + 9 * fat
    if expected == 0:
        return calories != 0
    return abs(calories - expected) / abs(expected) > MACRO_TOLERANCE


def _time_signal_disagrees(total: int | None, signal: int | None) -> bool:
    if total is None or signal is None:
        return False
    gap = abs(total - signal)
    small = min(total, signal)
    large = max(total, signal)
    if small <= 0:
        return large > 0
    return (large / small) > TIME_RATIO_LIMIT or gap > TIME_GAP_LIMIT
