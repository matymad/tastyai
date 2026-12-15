import pytest
from pydantic import ValidationError

from tastyai.agents.search.brief import HardConstraints, SearchBrief, SoftPreference


def test_brief_round_trip() -> None:
    brief = SearchBrief(
        query="vegan low-carb Mexican under 20 minutes",
        hard=HardConstraints(
            cuisine="Mexican",
            meal_type="dinner",
            diet_tags=["vegan", "low-carb"],
            max_minutes=20,
            max_carbs_g=20,
            max_calories=400,
            exclude_ingredients=["cilantro"],
            allergies=["peanut"],
        ),
        soft=[
            SoftPreference(name="difficulty", value="easy"),
            SoftPreference(name="servings", value="4"),
        ],
        exclude_ids=["r-9"],
        k=2,
    )
    again = SearchBrief.model_validate_json(brief.model_dump_json())
    assert again == brief
    assert again.soft[0].name == "difficulty"
    assert again.k == 2


def test_k_defaults_to_three_and_rejects_other_counts() -> None:
    assert SearchBrief(query="tacos").k == 3
    with pytest.raises(ValidationError):
        SearchBrief(query="tacos", k=1)
    with pytest.raises(ValidationError):
        SearchBrief(query="tacos", k=4)
