from tastyai.memory.merge import merge_profile
from tastyai.memory.profile import ProfileUpdate, UserProfile


def test_merge_keeps_diet_and_dislike_and_does_not_drop_omitted_allergies() -> None:
    current = UserProfile(diet=["vegetarian"], allergies=["peanut", "shellfish"])
    merged = merge_profile(
        current,
        ProfileUpdate(diet=["vegetarian"], dislikes=["cilantro"]),
    )
    assert merged.diet == ["vegetarian"]
    assert merged.dislikes == ["cilantro"]
    assert merged.allergies == ["peanut", "shellfish"]


def test_explicit_retraction_removes_only_that_allergy() -> None:
    current = UserProfile(allergies=["peanut", "shellfish"], diet=["vegetarian"])
    merged = merge_profile(current, ProfileUpdate(retract_allergies=["peanut"]))
    assert merged.allergies == ["shellfish"]
    assert merged.diet == ["vegetarian"]


def test_empty_proposal_leaves_the_profile_unchanged() -> None:
    current = UserProfile(allergies=["peanut"], diet=["vegetarian"])
    merged = merge_profile(current, ProfileUpdate())
    assert merged == current
