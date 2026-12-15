import json

from tastyai.index.client import NAMESPACE
from tastyai.mcp_server.tools import get_recipe, list_catalog_facets, search_recipes

SECRET = "pinecone-secret-value"


class Documents:
    def __init__(self, matches: list[dict], records: dict[str, dict] | None = None) -> None:
        self.matches = matches
        self.records = records or {}

    def search(self, **kwargs: object) -> dict:
        assert kwargs["namespace"] == NAMESPACE
        return {"matches": self.matches}

    def list(self, *, namespace: str):
        assert namespace == NAMESPACE
        return [type("Listed", (), {"id": recipe_id})() for recipe_id in self.records]

    def fetch(self, *, namespace: str, ids: list[str], include_fields=None):
        assert namespace == NAMESPACE
        return {
            "documents": {
                recipe_id: self.records[recipe_id]
                for recipe_id in ids
                if recipe_id in self.records
            }
        }


def _index(matches: list[dict], records: dict[str, dict] | None = None):
    return type("Index", (), {"documents": Documents(matches, records)})()


def _payloads(index) -> list[dict]:
    search = search_recipes(
        index,
        query="low carb italian dinner",
        max_carbs_g=20,
        exclude_ids=["first"],
    )
    recipe = get_recipe(index, "keep")
    missing = get_recipe(index, "missing")
    facets = list_catalog_facets(index)
    return [search, recipe, missing, facets]


def test_search_handler_respects_carbs_and_excluded_ids() -> None:
    index = _index(
        [
            {
                "_id": "first",
                "_score": 1.0,
                "recipe_id": "first",
                "carbs_g": 8,
                "clean_title": "Ranked first",
                "description": "Should be excluded",
                "directions": ["A long secret step that must not leak"],
            },
            {
                "_id": "keep",
                "_score": 0.5,
                "carbs_g": 12,
                "cuisine": "Italian",
                "meal_types": ["dinner"],
                "clean_title": "Zucchini noodles",
                "description": "A short skillet dinner with herbs and garlic.",
                "directions": ["Do not return these directions"],
            },
            {
                "_id": "high",
                "_score": 0.4,
                "carbs_g": 40,
                "clean_title": "Pasta",
                "description": "Too many carbs",
            },
        ]
    )
    payload = search_recipes(
        index,
        query="low carb italian dinner",
        max_carbs_g=20,
        exclude_ids=["first"],
    )
    recipes = payload["recipes"]
    assert [recipe["recipe_id"] for recipe in recipes] == ["keep"]
    summary = recipes[0]
    assert summary["title"] == "Zucchini noodles"
    assert summary["cuisine"] == "Italian"
    assert summary["carbs_g"] == 12
    assert "skillet" in summary["description"]
    assert "directions" not in summary
    assert "Do not return these directions" not in json.dumps(summary)
    assert all(
        recipe.get("carbs_g") is None or recipe["carbs_g"] <= 20 for recipe in recipes
    )


def test_get_recipe_known_and_unknown() -> None:
    index = _index(
        [],
        {
            "keep": {
                "clean_title": "Zucchini noodles",
                "ingredients": ["zucchini"],
                "directions": ["Saute."],
                "description": "Light dinner",
                "cuisine": "Italian",
                "meal_types": ["dinner"],
                "diet_tags": ["low-carb"],
                "total_minutes": 20,
                "servings": 2,
                "difficulty": "easy",
                "carbs_g": 9,
                "calories_kcal": 180,
                "protein_g": 6,
                "fat_g": 7,
            }
        },
    )
    known = get_recipe(index, "keep")
    assert known["found"] is True
    assert known["title"] == "Zucchini noodles"
    assert known["ingredients"] == ["zucchini"]
    assert known["directions"] == ["Saute."]
    assert known["description"] == "Light dinner"
    assert known["cuisine"] == "Italian"
    missing = get_recipe(index, "missing")
    assert missing == {"found": False, "recipe_id": "missing"}


def test_list_facets_includes_empty_lists() -> None:
    index = _index([], {"r-1": {"cuisine": "Italian", "meal_types": ["dinner"]}})
    facets = list_catalog_facets(index)
    assert facets["cuisines"] == ["Italian"]
    assert facets["meal_types"] == ["dinner"]
    assert facets["diet_tags"] == []


def test_tool_payloads_omit_pinecone_credentials(monkeypatch) -> None:
    monkeypatch.setenv("PINECONE_API_KEY", SECRET)
    index = _index(
        [
            {
                "_id": "keep",
                "_score": 0.9,
                "carbs_g": 10,
                "clean_title": "Garlic chicken",
                "description": "Skillet dinner",
                "cuisine": "Italian",
            }
        ],
        {
            "keep": {
                "clean_title": "Garlic chicken",
                "ingredients": ["chicken"],
                "directions": ["Cook."],
                "description": "Skillet dinner",
                "cuisine": "Italian",
                "meal_types": ["dinner"],
                "diet_tags": ["low-carb"],
            }
        },
    )
    for payload in _payloads(index):
        rendered = json.dumps(payload)
        assert SECRET not in rendered
        assert "PINECONE_API_KEY" not in rendered
        assert _api_key_fields(payload) == []


def _api_key_fields(value: object) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            lowered = key.lower()
            if "api_key" in lowered or "api-key" in lowered or lowered == "pinecone_api_key":
                found.append(key)
            found.extend(_api_key_fields(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_api_key_fields(item))
    return found
