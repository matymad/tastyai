from tastyai.presentation.card import RecipeCard
from tastyai.presentation.render import render_markdown


def test_render_labels_calories_as_estimated() -> None:
    card = RecipeCard(
        recipe_id="r-1",
        title="Pasta",
        calories_kcal=300,
        carbs_g=20,
        ingredients=["tomato"],
        steps=["Boil"],
    )
    markdown = render_markdown(card)
    assert "estimated" in markdown.casefold()
    assert "300 kcal (estimated)" in markdown
    assert "20 g (estimated)" in markdown


def test_render_omits_nutrition_when_no_values_are_set() -> None:
    card = RecipeCard(
        recipe_id="r-1",
        title="Pasta",
        ingredients=["tomato"],
        steps=["Boil"],
    )
    markdown = render_markdown(card)
    folded = markdown.casefold()
    assert "nutrition" not in folded
    assert "estimated" not in folded
    assert "tomato" in markdown
