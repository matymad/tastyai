"""Session state for one recipe conversation."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ChatTurn(BaseModel):
    """One user or assistant turn stored on the session snapshot."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)


class ActiveConstraints(BaseModel):
    """Hard filters accumulated across finds. `shown_ids` are already suggested."""

    model_config = ConfigDict(extra="forbid")

    query: str = ""
    cuisine: str | None = None
    meal_type: str | None = None
    diet_tags: list[str] = Field(default_factory=list)
    max_minutes: float | None = None
    max_carbs_g: float | None = None
    max_calories: float | None = None
    exclude_ingredients: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    shown_ids: list[str] = Field(default_factory=list)


class RecipeCandidate(BaseModel):
    """One option kept in the session, with numbers when the catalog has them."""

    model_config = ConfigDict(extra="forbid")

    recipe_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    key_facts: str = Field(min_length=1)
    total_minutes: float | None = None
    carbs_g: float | None = None
    calories_kcal: float | None = None


class SessionState(BaseModel):
    """Fields the orchestrator graph keeps for a session.

    `recipe_card` stays unset until a later change fills it.
    """

    model_config = ConfigDict(extra="forbid")

    messages: list[ChatTurn] = Field(default_factory=list)
    user_id: str = ""
    language: str | None = None
    active_constraints: ActiveConstraints = Field(default_factory=ActiveConstraints)
    candidates: list[RecipeCandidate] = Field(default_factory=list)
    selected_recipe_id: str | None = None
    recipe_card: dict[str, Any] | None = None
