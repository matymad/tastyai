"""Long-term profile for one user. Transcripts stay in the checkpointer."""

from pydantic import BaseModel, ConfigDict, Field, field_validator


class UserProfile(BaseModel):
    """Preferences that should survive a new chat thread."""

    model_config = ConfigDict(extra="forbid")

    language: str | None = None
    diet: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    dislikes: list[str] = Field(default_factory=list)
    favorite_cuisines: list[str] = Field(default_factory=list)
    usual_time_budget: str | None = None
    chosen_recipe_ids: list[str] = Field(default_factory=list)
    last_session_summary: str | None = None

    @field_validator("usual_time_budget", mode="before")
    @classmethod
    def _time_budget_text(cls, value: object) -> object:
        return _budget_text(value)


class ProfileUpdate(BaseModel):
    """Delta from the utility model. Omitted lists do not clear stored values."""

    model_config = ConfigDict(extra="ignore")

    language: str | None = None
    diet: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    dislikes: list[str] = Field(default_factory=list)
    favorite_cuisines: list[str] = Field(default_factory=list)
    usual_time_budget: str | None = None
    chosen_recipe_ids: list[str] = Field(default_factory=list)
    last_session_summary: str | None = None
    retract_allergies: list[str] = Field(default_factory=list)
    retract_diet: list[str] = Field(default_factory=list)

    @field_validator("usual_time_budget", mode="before")
    @classmethod
    def _time_budget_text(cls, value: object) -> object:
        return _budget_text(value)


def _budget_text(value: object) -> object:
    """The judge often sends a minute count. The profile stores text."""
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    return value


def compact_profile(profile: UserProfile) -> str:
    """Short block for the system prompt. Profile fields only, no transcript."""
    lines = ["User profile:"]
    if profile.language:
        lines.append(f"language: {profile.language}")
    if profile.diet:
        lines.append("diet: " + ", ".join(profile.diet))
    if profile.allergies:
        lines.append("allergies: " + ", ".join(profile.allergies))
    if profile.dislikes:
        lines.append("dislikes: " + ", ".join(profile.dislikes))
    if profile.favorite_cuisines:
        lines.append("favorite cuisines: " + ", ".join(profile.favorite_cuisines))
    if profile.usual_time_budget:
        lines.append(f"usual time budget: {profile.usual_time_budget}")
    if profile.chosen_recipe_ids:
        lines.append("chosen recipes: " + ", ".join(profile.chosen_recipe_ids))
    if profile.last_session_summary:
        lines.append(f"last session: {profile.last_session_summary}")
    if len(lines) == 1:
        lines.append("none")
    return "\n".join(lines)
