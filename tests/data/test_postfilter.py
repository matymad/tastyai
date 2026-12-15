import pandas as pd

from tastyai.data.postfilter import apply_postfilter

_STEP_ONE = "Preheat the oven to 375 degrees and bake the chicken until it is cooked through."
_STEP_TWO = "Stir the vegetables in the pan and simmer until tender, then serve the skillet hot."


def _row(**overrides: object) -> dict:
    row = {
        "recipe_id": "r-1",
        "title": "Chicken Skillet",
        "ingredients": ["1 lb chicken", "1 zucchini", "2 tbsp oil"],
        "directions": [_STEP_ONE, _STEP_TWO],
        "ner": ["chicken"],
        "link": "https://example.test/skillet",
        "source": "Gathered",
    }
    row.update(overrides)
    return row


def test_postfilter_drops_blocklist_short_lists_and_duplicates() -> None:
    frame = pd.DataFrame(
        [
            _row(),
            _row(
                recipe_id="r-soap",
                title="Laundry Bar",
                ingredients=["1 bar soap", "1 c. water", "1 tbsp oil"],
            ),
            _row(
                recipe_id="r-short",
                title="Too Few",
                ingredients=["salt", "pepper"],
            ),
            _row(
                recipe_id="r-steps",
                directions=[_STEP_ONE],
            ),
            _row(recipe_id="r-title", title="No"),
            _row(recipe_id="r-long-title", title="T" * 81),
            _row(
                recipe_id="r-verbs",
                directions=[
                    "The covered pan sits on the counter until the clock shows a much later time tonight.",
                    "Everyone waits nearby until the dish is ready to carry out to the table for supper.",
                ],
            ),
            _row(recipe_id="r-dup", title="chicken   skillet"),
            _row(
                recipe_id="r-dup-ingredients",
                title="Chicken Skillet",
                ingredients=["2 tbsp oil", "1 zucchini", "1 lb chicken"],
            ),
        ]
    )
    kept = apply_postfilter(frame)
    assert list(kept["recipe_id"]) == ["r-1"]


def test_postfilter_keeps_boundary_recipe() -> None:
    title = "Soup"
    ingredients = [f"item {index}" for index in range(20)]
    step = "x" * 50
    frame = pd.DataFrame([_row(title=title, ingredients=ingredients, directions=[step, "bake " + step])])
    assert len(apply_postfilter(frame)) == 1
