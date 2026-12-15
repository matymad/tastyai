from tastyai.enrichment.validate import (
    REASON_INVALID,
    REASON_MACROS,
    REASON_SIGNAL,
    REASON_TIME,
    validate_enrichment,
)
from tests.enrichment.support import sample_enrichment

EXPECTED_KCAL = 4 * 20 + 4 * 10 + 9 * 8


def test_invalid_recipe_is_dropped() -> None:
    decision = validate_enrichment(sample_enrichment(is_valid_recipe=False))
    assert decision.enrichment is None
    assert decision.reason == REASON_INVALID


def test_total_time_must_be_inside_5_to_600_when_present() -> None:
    assert validate_enrichment(sample_enrichment(total_time_minutes=5)).enrichment
    assert validate_enrichment(sample_enrichment(total_time_minutes=600)).enrichment
    assert validate_enrichment(sample_enrichment(total_time_minutes=None)).enrichment
    low = validate_enrichment(sample_enrichment(total_time_minutes=4))
    high = validate_enrichment(sample_enrichment(total_time_minutes=601))
    assert low.reason == REASON_TIME
    assert high.reason == REASON_TIME
    assert low.enrichment is None


def test_macro_energy_within_25_percent_is_kept() -> None:
    decision = validate_enrichment(
        sample_enrichment(calories_kcal=EXPECTED_KCAL * 1.25)
    )
    assert decision.enrichment is not None
    assert decision.reason is None


def test_macro_energy_over_25_percent_is_rejected() -> None:
    decision = validate_enrichment(
        sample_enrichment(calories_kcal=EXPECTED_KCAL * 1.25 + 1)
    )
    assert decision.enrichment is None
    assert decision.reason == REASON_MACROS


def test_partial_nutrition_skips_the_energy_check() -> None:
    decision = validate_enrichment(sample_enrichment(fat_g=None, calories_kcal=10_000))
    assert decision.enrichment is not None
    assert decision.enrichment.fat_g is None
    assert decision.enrichment.nutrition_provenance == "estimated"


def test_time_signal_accepts_exact_2x_and_90_minute_gap() -> None:
    doubled = validate_enrichment(
        sample_enrichment(total_time_minutes=80),
        time_minutes_signal=40,
    )
    gap = validate_enrichment(
        sample_enrichment(total_time_minutes=190),
        time_minutes_signal=100,
    )
    assert doubled.enrichment is not None
    assert gap.enrichment is not None


def test_time_signal_rejects_over_2x_or_over_90_minute_gap() -> None:
    ratio = validate_enrichment(
        sample_enrichment(total_time_minutes=81),
        time_minutes_signal=40,
    )
    gap = validate_enrichment(
        sample_enrichment(total_time_minutes=191),
        time_minutes_signal=100,
    )
    assert ratio.reason == REASON_SIGNAL
    assert gap.reason == REASON_SIGNAL


def test_missing_time_signal_is_not_compared() -> None:
    decision = validate_enrichment(
        sample_enrichment(total_time_minutes=30),
        time_minutes_signal=None,
    )
    assert decision.enrichment is not None


def test_unknown_diet_tags_are_stripped() -> None:
    decision = validate_enrichment(
        sample_enrichment(diet_tags=["Vegan", "superfood", "gluten free", "vegan"])
    )
    assert decision.enrichment is not None
    assert decision.enrichment.diet_tags == ["vegan", "gluten-free"]


def test_nutrition_is_estimated_or_null() -> None:
    estimated = validate_enrichment(
        sample_enrichment(nutrition_provenance="lab")
    )
    assert estimated.enrichment is not None
    assert estimated.enrichment.nutrition_provenance == "estimated"

    weak = validate_enrichment(
        sample_enrichment(
            calories_kcal=None,
            protein_g=None,
            carbs_g=None,
            fat_g=None,
            nutrition_provenance="lab",
        )
    )
    assert weak.enrichment is not None
    assert weak.enrichment.calories_kcal is None
    assert weak.enrichment.nutrition_provenance is None
