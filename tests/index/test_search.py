from tastyai.index.search import search_recipes


class Documents:
    def __init__(self, matches: list[dict]) -> None:
        self.matches = matches
        self.kwargs: dict | None = None

    def search(self, **kwargs: object) -> dict:
        self.kwargs = kwargs
        return {"matches": self.matches}


def test_low_carb_italian_query_drops_hits_over_the_carbs_limit() -> None:
    documents = Documents(
        [
            {"_id": "low", "_score": 0.9, "carbs_g": 10, "cuisine": "Italian", "title": "A"},
            {"_id": "high", "_score": 0.8, "carbs_g": 40, "cuisine": "Italian", "title": "B"},
            {"_id": "unknown", "_score": 0.7, "title": "C"},
        ]
    )
    hits = search_recipes(
        type("Index", (), {"documents": documents})(),
        "low carb italian dinner",
        max_carbs=20,
        cuisine="Italian",
    )
    assert [hit["id"] for hit in hits] == ["low", "unknown"]
    assert hits[0]["fields"]["title"] == "A"
    assert hits[0]["score"] == 0.9
    assert documents.kwargs is not None
    assert documents.kwargs["score_by"] == [
        {"type": "embed", "fields": ["search_text"], "query": "low carb italian dinner"}
    ]
    assert documents.kwargs["filter"] == {
        "$and": [
            {"carbs_g": {"$lte": 20}},
            {"cuisine": {"$eq": "Italian"}},
        ]
    }
    assert all(
        hit["fields"].get("carbs_g") is None or hit["fields"]["carbs_g"] <= 20 for hit in hits
    )


def test_filters_drop_over_limit_hits_and_excluded_ids() -> None:
    documents = Documents(
        [
            {
                "_id": "first",
                "_score": 1.0,
                "recipe_id": "first",
                "carbs_g": 10,
                "title": "Ranked first",
                "ingredients": ["chicken", "garlic"],
            },
            {
                "_id": "keep",
                "_score": 0.8,
                "recipe_id": "keep",
                "carbs_g": 12,
                "total_minutes": 25,
                "calories_kcal": 400,
                "title": "Keep",
                "ingredients": ["tomato"],
            },
            {
                "_id": "too-many-carbs",
                "_score": 0.7,
                "carbs_g": 40,
                "title": "Skip",
                "ingredients": ["pasta"],
            },
            {
                "_id": "has-chicken",
                "_score": 0.6,
                "carbs_g": 5,
                "title": "Chicken skillet",
                "ingredients": ["chicken"],
            },
        ]
    )
    hits = search_recipes(
        type("Index", (), {"documents": documents})(),
        "low carb italian dinner",
        max_carbs=20,
        meal_type="dinner",
        diet_tags=["low-carb"],
        max_minutes=30,
        max_calories=500,
        exclude_ingredients=["chicken"],
        exclude_ids=["first"],
    )
    assert [hit["id"] for hit in hits] == ["keep"]
    assert documents.kwargs is not None
    assert documents.kwargs["filter"] == {
        "$and": [
            {"carbs_g": {"$lte": 20}},
            {"meal_types": {"$in": ["dinner"]}},
            {"diet_tags": {"$in": ["low-carb"]}},
            {"total_minutes": {"$lte": 30}},
            {"calories_kcal": {"$lte": 500}},
            {"ingredients": {"$nin": ["chicken"]}},
            {"recipe_id": {"$nin": ["first"]}},
        ]
    }
    assert all(
        hit["fields"].get("carbs_g") is None or hit["fields"]["carbs_g"] <= 20 for hit in hits
    )


def test_omitted_filters_add_no_constraint() -> None:
    documents = Documents([])
    search_recipes(type("Index", (), {"documents": documents})(), "pasta")
    assert documents.kwargs is not None
    assert "filter" not in documents.kwargs
