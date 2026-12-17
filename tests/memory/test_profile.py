from tastyai.memory.profile import ProfileUpdate, UserProfile, compact_profile


def test_profile_round_trip_allows_an_unset_field() -> None:
    profile = UserProfile(
        language="Spanish",
        diet=["vegetarian"],
        allergies=["peanut"],
        dislikes=["cilantro"],
        favorite_cuisines=["Italian"],
        chosen_recipe_ids=["r-1"],
        last_session_summary="Cooked a fast pasta.",
    )
    again = UserProfile.model_validate_json(profile.model_dump_json())
    assert again == profile
    assert again.usual_time_budget is None
    assert again.allergies == ["peanut"]


def test_numeric_time_budget_is_stored_as_text() -> None:
    update = ProfileUpdate.model_validate({"usual_time_budget": 20})
    profile = UserProfile.model_validate({"usual_time_budget": 65})
    assert update.usual_time_budget == "20"
    assert profile.usual_time_budget == "65"


def test_compact_profile_lists_fields_without_a_transcript() -> None:
    profile = UserProfile(
        language="Spanish",
        diet=["vegetarian"],
        allergies=["peanut"],
        dislikes=["cilantro"],
        favorite_cuisines=["Italian"],
        usual_time_budget="30 minutes",
        chosen_recipe_ids=["r-1"],
        last_session_summary="Cooked pasta.",
    )
    text = compact_profile(profile)
    assert "peanut" in text
    assert "checkpoint" not in text.casefold()
    assert len(text.split()) < 150
