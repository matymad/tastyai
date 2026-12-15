import pandas as pd

from tastyai.data.cleanup import DEFAULT_PREFILTER_CAP, cleanup_frame


def _frame(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows)


def test_cleanup_drops_junk_and_bad_titles() -> None:
    frame = _frame(
        [
            {
                "title": "x",
                "ingredients": '["salt"]',
                "directions": '["Stir."]',
                "link": "",
                "source": "Gathered",
                "NER": "[]",
            },
            {
                "title": "Summer Chicken",
                "ingredients": '["chicken"]',
                "directions": "Double recipe for more chicken.",
                "link": "",
                "source": "Gathered",
                "NER": "[]",
            },
            {
                "title": "Ab",
                "ingredients": '["salt"]',
                "directions": '["Stir the pot."]',
                "link": "",
                "source": "Gathered",
                "NER": "[]",
            },
            {
                "title": "A" * 101,
                "ingredients": '["salt"]',
                "directions": '["Stir the pot."]',
                "link": "",
                "source": "Gathered",
                "NER": "[]",
            },
            {
                "title": "   ",
                "ingredients": '["salt"]',
                "directions": '["Stir the pot."]',
                "link": "",
                "source": "Gathered",
                "NER": "[]",
            },
            {
                "title": "Broken Lists",
                "ingredients": "not-json",
                "directions": '["Stir the pot."]',
                "link": "",
                "source": "Gathered",
                "NER": "[]",
            },
            {
                "title": "caf\u00c3\u00a9 Cookies",
                "ingredients": '["1 c. flour", "1 egg"]',
                "directions": '["Bake until done."]',
                "link": "https://example.test/cookies",
                "source": "Recipes1M",
                "NER": '["flour"]',
            },
        ]
    )
    cleaned = cleanup_frame(frame, max_rows=None)
    assert list(cleaned["title"]) == ["caf\u00e9 Cookies"]
    assert cleaned.loc[0, "ingredients"] == ["1 c. flour", "1 egg"]
    assert cleaned.loc[0, "directions"] == ["Bake until done."]
    assert cleaned.loc[0, "ner"] == ["flour"]
    assert cleaned.loc[0, "source"] == "Recipes1M"
    assert str(cleaned.loc[0, "recipe_id"]).startswith("r-")


def test_cleanup_caps_prefilter_at_default() -> None:
    count = DEFAULT_PREFILTER_CAP + 1
    frame = pd.DataFrame(
        {
            "title": [f"Recipe number {index:05d}" for index in range(count)],
            "ingredients": [["flour", "salt", "water"]] * count,
            "directions": [["Stir everything together."]] * count,
            "link": [""] * count,
            "source": ["Gathered"] * count,
            "NER": [["flour"]] * count,
        }
    )
    cleaned = cleanup_frame(frame)
    assert len(cleaned) <= DEFAULT_PREFILTER_CAP
    assert len(cleaned) == DEFAULT_PREFILTER_CAP
    assert cleaned["title"].str.len().ge(3).all()
    assert cleaned["ingredients"].map(lambda value: isinstance(value, list) and len(value) > 0).all()
    assert cleaned["directions"].map(lambda value: isinstance(value, list) and len(value) > 0).all()
