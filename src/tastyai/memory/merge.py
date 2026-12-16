"""Deterministic profile merge. Omissions do not delete allergies or diet."""

from tastyai.memory.profile import ProfileUpdate, UserProfile

_LIST_FIELDS = (
    "diet",
    "allergies",
    "dislikes",
    "favorite_cuisines",
    "chosen_recipe_ids",
)


def merge_profile(current: UserProfile, update: ProfileUpdate) -> UserProfile:
    """Apply set, append, and explicit retraction rules."""
    data = current.model_dump()
    for field in ("language", "usual_time_budget", "last_session_summary"):
        value = getattr(update, field)
        if isinstance(value, str) and value.strip():
            data[field] = _one_line(value)
    for field in _LIST_FIELDS:
        data[field] = _append(data[field], getattr(update, field))
    data["allergies"] = _without(data["allergies"], update.retract_allergies)
    data["diet"] = _without(data["diet"], update.retract_diet)
    return UserProfile.model_validate(data)


def _append(current: list[str], extra: list[str]) -> list[str]:
    merged = list(current)
    for item in extra:
        text = item.strip()
        if text and text not in merged:
            merged.append(text)
    return merged


def _without(current: list[str], retracted: list[str]) -> list[str]:
    blocked = {item.strip() for item in retracted if item.strip()}
    if not blocked:
        return list(current)
    return [item for item in current if item not in blocked]


def _one_line(value: str) -> str:
    return " ".join(value.split())
