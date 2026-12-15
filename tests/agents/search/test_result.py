import pytest
from pydantic import ValidationError

from tastyai.agents.search.result import SearchResult


def test_two_candidates_with_a_relaxation_note() -> None:
    result = SearchResult.model_validate(
        {
            "candidates": [
                {
                    "recipe_id": "a",
                    "title": "Cauliflower Tacos",
                    "key_facts": "Mexican, vegan, 18 minutes",
                },
                {
                    "recipe_id": "b",
                    "title": "Zucchini Boats",
                    "key_facts": "Mexican, vegan, 20 minutes",
                },
            ],
            "relaxed": ["cuisine"],
        }
    )
    assert len(result.candidates) == 2
    assert result.relaxed == ["cuisine"]
    again = SearchResult.model_validate_json(result.model_dump_json())
    assert again == result


def test_shortfall_with_empty_relaxed_list() -> None:
    result = SearchResult.model_validate({"candidates": [], "relaxed": []})
    assert result.candidates == []
    assert result.relaxed == []


def test_more_than_three_candidates_is_rejected() -> None:
    candidates = [
        {"recipe_id": str(index), "title": f"Recipe {index}", "key_facts": "fast"}
        for index in range(4)
    ]
    with pytest.raises(ValidationError):
        SearchResult.model_validate({"candidates": candidates, "relaxed": []})
