from tastyai.presentation.card import RecipeCard, card_from_catalog


def test_card_round_trip_allows_an_unset_macro() -> None:
    card = RecipeCard(
        recipe_id="r-1",
        title="Pasta",
        description="A tomato pasta",
        servings=2,
        prep_time_minutes=10,
        cook_time_minutes=15,
        total_time_minutes=25,
        calories_kcal=300,
        protein_g=12,
        carbs_g=20,
        ingredients=["tomato", "pasta"],
        steps=["Boil the pasta", "Add tomato"],
        source="https://example.test/pasta",
    )
    again = RecipeCard.model_validate_json(card.model_dump_json())
    assert again == card
    assert again.fat_g is None


def test_catalog_record_maps_fields_and_leaves_a_missing_calorie_unset() -> None:
    card = card_from_catalog(
        {
            "recipe_id": "r-1",
            "title": "Pasta",
            "description": "A tomato pasta",
            "ingredients": ["tomato", "pasta"],
            "directions": ["Boil the pasta", "Add tomato"],
            "prep_time_minutes": 10,
            "cook_time_minutes": 15,
            "total_time_minutes": 25,
            "servings": 2,
            "protein_g": 12,
            "carbs_g": 20,
            "fat_g": 8,
            "source": "https://example.test/pasta",
        }
    )
    assert card.title == "Pasta"
    assert card.steps == ["Boil the pasta", "Add tomato"]
    assert card.prep_time_minutes == 10
    assert card.protein_g == 12
    assert card.source == "https://example.test/pasta"
    assert card.calories_kcal is None
