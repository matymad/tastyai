import pytest

from tastyai.agents.orchestrator.state import ActiveConstraints, RecipeCandidate
from tastyai.agents.orchestrator.tools import apply_find, compare_recipes
from tastyai.agents.search.result import SearchCandidate, SearchResult


def test_first_find_stores_options_from_the_search_result() -> None:
    briefs: list = []

    def search(brief):
        briefs.append(brief)
        return _result(("r-1", "Pasta"), ("r-2", "Soup"))

    outcome = apply_find(
        query="Italian low-carb dinner",
        patch={"cuisine": "Italian", "diet_tags": ["low-carb"], "max_carbs_g": 30},
        constraints=ActiveConstraints(),
        shown_ids=[],
        search=search,
        read_recipe=_reader,
    )
    assert briefs[0].k == 3
    assert briefs[0].exclude_ids == []
    assert briefs[0].query == "Italian low-carb dinner"
    assert [item.recipe_id for item in outcome.candidates] == ["r-1", "r-2"]
    assert outcome.candidates[0].total_minutes == 20
    assert outcome.candidates[0].carbs_g == 12
    assert outcome.candidates[0].calories_kcal == 300
    assert outcome.constraints.cuisine == "Italian"
    assert outcome.constraints.diet_tags == ["low-carb"]
    assert outcome.constraints.max_carbs_g == 30


def test_quicker_refinement_keeps_constraints_and_excludes_shown_ids() -> None:
    briefs: list = []

    def search(brief):
        briefs.append(brief)
        return _result(("r-3", "Fast pasta"), ("r-4", "Faster soup"))

    outcome = apply_find(
        query="quicker Italian low-carb dinner",
        patch={"max_minutes": 20},
        constraints=ActiveConstraints(
            query="Italian low-carb dinner",
            cuisine="Italian",
            diet_tags=["low-carb"],
            max_carbs_g=30,
            allergies=["peanut"],
        ),
        shown_ids=["r-1", "r-2"],
        search=search,
        read_recipe=_reader,
    )
    brief = briefs[0]
    assert brief.exclude_ids == ["r-1", "r-2"]
    assert brief.hard.cuisine == "Italian"
    assert brief.hard.diet_tags == ["low-carb"]
    assert brief.hard.max_carbs_g == 30
    assert brief.hard.max_minutes == 20
    assert brief.hard.allergies == ["peanut"]
    assert brief.k == 3
    assert [item.recipe_id for item in outcome.candidates] == ["r-3", "r-4"]
    assert outcome.constraints.max_minutes == 20
    assert outcome.constraints.cuisine == "Italian"


def test_compare_time_and_carbs_and_unknown_carb() -> None:
    candidates = [
        RecipeCandidate(
            recipe_id="r-1",
            title="Slow",
            key_facts="40 minutes",
            total_minutes=40,
            carbs_g=35,
            calories_kcal=500,
        ),
        RecipeCandidate(
            recipe_id="r-2",
            title="Fast",
            key_facts="15 minutes",
            total_minutes=15,
            carbs_g=12,
            calories_kcal=280,
        ),
        RecipeCandidate(
            recipe_id="r-3",
            title="Unknown carbs",
            key_facts="20 minutes",
            total_minutes=20,
            calories_kcal=300,
        ),
    ]
    timing = compare_recipes(
        candidates,
        field="total_minutes",
        left="first",
        right="second",
    )
    assert timing["unknown"] is False
    assert timing["lower_recipe_id"] == "r-2"
    assert timing["left"]["value"] == 40
    assert timing["right"]["value"] == 15

    carbs = compare_recipes(
        candidates,
        field="carbs_g",
        left="r-1",
        right="r-2",
    )
    assert carbs["lower_recipe_id"] == "r-2"
    assert carbs["left"]["value"] == 35

    missing = compare_recipes(
        candidates,
        field="carbs_g",
        left="first",
        right="third",
    )
    assert missing["unknown"] is True
    assert missing["lower_recipe_id"] is None
    assert missing["right"]["value"] == "unknown"


def test_compare_rejects_an_unknown_field() -> None:
    candidate = RecipeCandidate(recipe_id="r-1", title="A", key_facts="facts")
    with pytest.raises(ValueError):
        compare_recipes([candidate, candidate], field="title", left="first", right="second")


def _result(*pairs: tuple[str, str]) -> SearchResult:
    return SearchResult(
        candidates=[
            SearchCandidate(recipe_id=recipe_id, title=title, key_facts=title)
            for recipe_id, title in pairs
        ]
    )


def _reader(recipe_id: str) -> dict:
    numbers = {
        "r-1": 20,
        "r-2": 30,
        "r-3": 15,
        "r-4": 18,
    }
    return {
        "total_time_minutes": numbers[recipe_id],
        "carbs_g": 12,
        "calories_kcal": 300,
    }
