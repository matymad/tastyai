"""Recipe card built from a catalog record. Numbers stay as the catalog sent them."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RecipeCard(BaseModel):
    """One recipe shown to the user. Nutrition values are estimates."""

    model_config = ConfigDict(extra="forbid")

    recipe_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str | None = None
    servings: float | None = None
    prep_time_minutes: float | None = None
    cook_time_minutes: float | None = None
    total_time_minutes: float | None = None
    calories_kcal: float | None = None
    protein_g: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None
    ingredients: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    source: str | None = None


def card_from_catalog(record: dict[str, Any]) -> RecipeCard:
    """Map a `get_recipe` payload. Missing numbers and a missing source stay unset."""
    recipe_id = str(record.get("recipe_id") or "").strip()
    title = str(record.get("title") or "").strip() or recipe_id
    return RecipeCard(
        recipe_id=recipe_id,
        title=title,
        description=_text(record.get("description")),
        servings=_number(record.get("servings")),
        prep_time_minutes=_number(record.get("prep_time_minutes")),
        cook_time_minutes=_number(record.get("cook_time_minutes")),
        total_time_minutes=_number(record.get("total_time_minutes")),
        calories_kcal=_number(record.get("calories_kcal")),
        protein_g=_number(record.get("protein_g")),
        carbs_g=_number(record.get("carbs_g")),
        fat_g=_number(record.get("fat_g")),
        ingredients=_texts(record.get("ingredients")),
        steps=_texts(record.get("directions") or record.get("steps")),
        source=_text(record.get("source")),
    )


def build_image_prompt(card: RecipeCard) -> str:
    """English prompt from the catalog card, before translation."""
    ingredients = ", ".join(card.ingredients[:8])
    description = card.description or ""
    prompt = f"A realistic food photo of {card.title}. {description} Main ingredients: {ingredients}."
    return " ".join(prompt.split())


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _texts(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        lines = [line.strip() for line in value.splitlines()]
        return [line for line in lines if line]
    if isinstance(value, list):
        return [text for item in value if (text := _text(item))]
    return []


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and value.strip():
        try:
            return float(value)
        except ValueError:
            return None
    return None
