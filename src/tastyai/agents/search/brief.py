"""Input the search agent accepts from the orchestrator."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class HardConstraints(BaseModel):
    """Filters the catalog can apply. Allergies and ingredient exclusions stay fixed."""

    model_config = ConfigDict(extra="forbid")

    cuisine: str | None = None
    meal_type: str | None = None
    diet_tags: list[str] = Field(default_factory=list)
    max_minutes: float | None = None
    max_carbs_g: float | None = None
    max_calories: float | None = None
    exclude_ingredients: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)


class SoftPreference(BaseModel):
    """One preference the agent may drop. Lists of these are least important first."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    value: str = Field(min_length=1)


class SearchBrief(BaseModel):
    """English semantic query plus the constraints for one search."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1)
    hard: HardConstraints = Field(default_factory=HardConstraints)
    soft: list[SoftPreference] = Field(default_factory=list)
    exclude_ids: list[str] = Field(default_factory=list)
    k: Literal[2, 3] = 3

    @field_validator("query")
    @classmethod
    def _query_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("query is empty")
        return stripped
