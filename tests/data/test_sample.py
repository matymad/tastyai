import pandas as pd

from tastyai.data.keywords import (
    DEMO_KEYWORD_GROUPS,
    KEYWORD_CATEGORIES,
    matches_keywords,
)
from tastyai.data.sample import sample_candidates

_RECIPES = [
    "Chicken Cacciatore",
    "Classic Lasagna",
    "Eggplant Parmigiana",
    "Roasted Zucchini",
    "Weeknight Skillet",
    "Beef Tacos",
    "Teriyaki Chicken",
    "Chicken Tikka",
    "Banana Pancakes",
    "Chocolate Cookies",
    "Tomato Soup",
    "Garlic Shrimp",
    "Mushroom Risotto",
    "Beef Stew",
    "Garden Salad",
    "Plain Roast",
]


def test_sample_covers_categories_and_demo_keywords(tmp_path) -> None:
    frame = pd.DataFrame(
        {
            "recipe_id": [f"r-{index}" for index in range(len(_RECIPES))],
            "title": _RECIPES,
            "ingredients": [["salt", "pepper", "oil"]] * len(_RECIPES),
            "directions": [["Cook it well.", "Serve it hot."]] * len(_RECIPES),
            "ner": [["salt"]] * len(_RECIPES),
            "link": ["https://example.test/recipe"] * len(_RECIPES),
            "source": ["Gathered"] * len(_RECIPES),
            "time_minutes_signal": [None] * len(_RECIPES),
            "high_carb_signal": [False] * len(_RECIPES),
        }
    )
    sampled = sample_candidates(frame, n=12)
    assert len(sampled) == 12
    covered = sum(
        1
        for keywords in KEYWORD_CATEGORIES.values()
        if bool(matches_keywords(sampled, keywords).any())
    )
    assert covered >= 8
    for group in DEMO_KEYWORD_GROUPS:
        assert bool(matches_keywords(sampled, group).any())

    output = tmp_path / "candidates.parquet"
    sampled.to_parquet(output, index=False)
    loaded = pd.read_parquet(output)
    for column in (
        "recipe_id",
        "title",
        "ingredients",
        "directions",
        "ner",
        "link",
        "source",
    ):
        assert column in loaded.columns
        assert loaded[column].notna().all()
