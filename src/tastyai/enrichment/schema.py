"""Structured output of one OpenRouter enrichment call."""

import json
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

DIET_ALLOW_LIST = (
    "vegetarian",
    "vegan",
    "gluten-free",
    "dairy-free",
    "keto",
    "low-carb",
    "paleo",
    "pescatarian",
    "nut-free",
    "halal",
    "kosher",
)

_DIET_LOOKUP = {tag: tag for tag in DIET_ALLOW_LIST}


class RecipeEnrichment(BaseModel):
    """One recipe's enrichment. Nutrition numbers are estimates or null."""

    model_config = ConfigDict(extra="ignore")

    is_valid_recipe: bool
    clean_title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    cuisine: str | None
    meal_types: list[str]
    diet_tags: list[str]
    prep_time_minutes: int | None
    cook_time_minutes: int | None
    total_time_minutes: int | None
    servings: int | None
    difficulty: str | None
    calories_kcal: float | None
    protein_g: float | None
    carbs_g: float | None
    fat_g: float | None
    confidence: float = Field(ge=0, le=1)
    nutrition_provenance: str | None = None

    @field_validator("clean_title", "description", mode="before")
    @classmethod
    def _strip_required_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("cuisine", "difficulty", mode="before")
    @classmethod
    def _blank_optional_text(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            text = value.strip()
            return text or None
        return value

    @field_validator("meal_types", "diet_tags", mode="before")
    @classmethod
    def _string_or_list(cls, value: object) -> object:
        if value is None:
            return []
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        return value


def parse_enrichment(raw: str) -> RecipeEnrichment:
    """Parse a JSON object. Markdown fences and prose fail so the caller can retry."""
    parsed = json.loads(raw.strip())
    if not isinstance(parsed, dict):
        raise TypeError("enrichment response must be a JSON object")
    return RecipeEnrichment.model_validate(parsed)


def canonical_diet_tags(tags: list[str]) -> list[str]:
    """Keep allow-listed diet tags, in order, and drop anything else."""
    cleaned: list[str] = []
    for tag in tags:
        key = re.sub(r"[\s_]+", "-", tag.strip().lower())
        canonical = _DIET_LOOKUP.get(key)
        if canonical is not None and canonical not in cleaned:
            cleaned.append(canonical)
    return cleaned


def enrichment_field_names() -> list[str]:
    return list(RecipeEnrichment.model_fields)


def message_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                parts.append(str(block.get("text") or ""))
        return "".join(parts)
    return str(content)
