from tastyai.index.mapping import recipe_to_document

STEP_MARKER = "UNIQUE_STEP_TEXT_SHOULD_NOT_BE_EMBEDDED"


def _row() -> dict:
    return {
        "recipe_id": "r-cacciatore",
        "title": "raw title not used",
        "clean_title": "Chicken Cacciatore",
        "description": "A skillet dinner with tomatoes.",
        "cuisine": "Italian",
        "meal_types": ["dinner"],
        "diet_tags": ["low-carb"],
        "ner": ["chicken", "tomato"],
        "ingredients": ["1 cup of something else", "2 chicken thighs"],
        "directions": [
            "Heat the pan.",
            f"{STEP_MARKER} for forty minutes.",
        ],
        "total_time_minutes": 45,
        "carbs_g": 12.5,
        "calories_kcal": 410,
        "protein_g": 35,
        "link": "https://example.test/cacciatore",
        "source": "Recipes1M",
        "high_carb_signal": False,
    }


def test_search_text_uses_summary_fields_and_omits_steps() -> None:
    document = recipe_to_document(_row())
    text = document["search_text"]
    assert document["_id"] == "r-cacciatore"
    for snippet in (
        "Chicken Cacciatore",
        "A skillet dinner with tomatoes.",
        "Italian",
        "dinner",
        "low-carb",
        "chicken",
        "tomato",
        "45",
    ):
        assert snippet in text
    assert "raw title not used" not in text
    assert "1 cup of something else" not in text
    assert STEP_MARKER not in text
    assert "Heat the pan." not in text


def test_document_keeps_filters_display_fields_and_stable_id() -> None:
    row = _row()
    document = recipe_to_document(row)
    assert document["total_minutes"] == 45
    assert document["carbs_g"] == 12.5
    assert document["calories_kcal"] == 410
    assert document["cuisine"] == "Italian"
    assert document["meal_types"] == ["dinner"]
    assert document["diet_tags"] == ["low-carb"]
    assert document["ingredients"] == row["ingredients"]
    assert document["directions"] == row["directions"]
    assert document["protein_g"] == 35
    assert document["link"] == row["link"]
    assert document["source"] == "Recipes1M"
    assert document["high_carb_signal"] is False
    again = recipe_to_document(row)
    assert again["_id"] == document["_id"]
