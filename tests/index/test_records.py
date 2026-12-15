from tastyai.index.client import NAMESPACE
from tastyai.index.records import fetch_recipe, list_facets


class Documents:
    def __init__(self, records: dict[str, dict]) -> None:
        self.records = records
        self.fetch_calls: list[dict] = []

    def list(self, *, namespace: str):
        assert namespace == NAMESPACE
        return [type("Listed", (), {"id": recipe_id})() for recipe_id in self.records]

    def fetch(self, *, namespace: str, ids: list[str], include_fields: list[str] | None = None):
        assert namespace == NAMESPACE
        self.fetch_calls.append({"ids": list(ids), "include_fields": include_fields})
        return {
            "documents": {
                recipe_id: self.records[recipe_id]
                for recipe_id in ids
                if recipe_id in self.records
            }
        }


def _index(records: dict[str, dict]):
    return type("Index", (), {"documents": Documents(records)})()


def test_fetch_known_id_returns_presentation_fields() -> None:
    index = _index(
        {
            "r-1": {
                "clean_title": "Garlic Chicken",
                "description": "A skillet dinner",
                "cuisine": "Italian",
                "meal_types": ["dinner"],
                "diet_tags": ["low-carb"],
                "prep_time_minutes": 10,
                "cook_time_minutes": 20,
                "total_minutes": 30,
                "servings": 4,
                "difficulty": "easy",
                "ingredients": ["chicken", "garlic"],
                "directions": ["Brown the chicken."],
                "calories_kcal": 420,
                "protein_g": 35,
                "carbs_g": 8,
                "fat_g": 18,
            }
        }
    )
    record = fetch_recipe(index, "r-1")
    assert record["found"] is True
    assert record["recipe_id"] == "r-1"
    assert record["title"] == "Garlic Chicken"
    assert record["ingredients"] == ["chicken", "garlic"]
    assert record["directions"] == ["Brown the chicken."]
    assert record["description"] == "A skillet dinner"
    assert record["cuisine"] == "Italian"
    assert record["meal_types"] == ["dinner"]
    assert record["diet_tags"] == ["low-carb"]
    assert record["prep_time_minutes"] == 10
    assert record["cook_time_minutes"] == 20
    assert record["total_time_minutes"] == 30
    assert record["servings"] == 4
    assert record["difficulty"] == "easy"
    assert record["calories_kcal"] == 420
    assert record["protein_g"] == 35
    assert record["carbs_g"] == 8
    assert record["fat_g"] == 18
    assert index.documents.fetch_calls[0]["ids"] == ["r-1"]


def test_fetch_unknown_id_is_not_found_and_does_not_raise() -> None:
    index = _index({})
    record = fetch_recipe(index, "missing")
    assert record == {"found": False, "recipe_id": "missing"}


def test_facets_collect_values_and_keep_empty_lists() -> None:
    index = _index(
        {
            "r-1": {"cuisine": "Italian", "meal_types": ["dinner"], "diet_tags": ["low-carb"]},
            "r-2": {"cuisine": "Italian", "meal_types": ["lunch", "dinner"]},
        }
    )
    facets = list_facets(index)
    assert facets["cuisines"] == ["Italian"]
    assert facets["meal_types"] == ["dinner", "lunch"]
    assert facets["diet_tags"] == ["low-carb"]
    assert index.documents.fetch_calls


def test_facets_are_empty_lists_when_the_index_has_no_values() -> None:
    facets = list_facets(_index({}))
    assert facets == {"cuisines": [], "meal_types": [], "diet_tags": []}
