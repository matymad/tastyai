import json

from langchain_core.messages import AIMessage

from tastyai.presentation.card import RecipeCard, build_image_prompt
from tastyai.presentation.translate import translate_card


def test_spanish_translation_calls_the_model_once_and_keeps_english_image_fields() -> None:
    card = RecipeCard(
        recipe_id="r-1",
        title="Tomato pasta",
        description="A tomato pasta",
        ingredients=["tomato", "pasta"],
        steps=["Boil the pasta"],
        calories_kcal=300,
    )
    model = _Translator()
    translated = translate_card(card, "Spanish", model=model)
    assert model.calls == 1
    assert translated.title == "Pasta de tomate"
    assert translated.steps == ["Hierve la pasta"]
    assert translated.calories_kcal == 300
    prompt = build_image_prompt(card)
    assert "tomato" in prompt
    assert "tomate" not in prompt


class _Translator:
    def __init__(self) -> None:
        self.calls = 0

    def invoke(self, messages, **kwargs):
        self.calls += 1
        return AIMessage(
            content=json.dumps(
                {
                    "title": "Pasta de tomate",
                    "description": "Una pasta de tomate",
                    "ingredients": ["tomate", "pasta"],
                    "steps": ["Hierve la pasta"],
                    "source": None,
                }
            )
        )
