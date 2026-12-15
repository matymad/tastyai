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
