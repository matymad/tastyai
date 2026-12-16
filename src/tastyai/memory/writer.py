"""Propose a profile delta with the judge model, then merge it in code."""

import json
from typing import Any

from langchain_core.messages import HumanMessage

from tastyai.memory.merge import merge_profile
from tastyai.memory.profile import ProfileUpdate, UserProfile
from tastyai.memory.store import read_profile, save_profile


async def remember_turn(
    store: Any,
    *,
    user_id: str,
    messages: list[Any],
    profile: UserProfile | None = None,
    model: Any,
) -> UserProfile:
    """Merge one proposal. Skip the store write when nothing changed."""
    current = profile if profile is not None else await read_profile(store, user_id)
    proposal = propose_profile(messages, current, model=model)
    merged = merge_profile(current, proposal)
    if user_id and merged != current:
        await save_profile(store, user_id, merged)
    return merged


def propose_profile(
    messages: list[Any],
    profile: UserProfile,
    *,
    model: Any,
) -> ProfileUpdate:
    """One judge-role call. Tests inject the model."""
    message = model.invoke([HumanMessage(content=_prompt(messages, profile))])
    return ProfileUpdate.model_validate(_parse(str(getattr(message, "content", message))))


def _prompt(messages: list[Any], profile: UserProfile) -> str:
    return "\n".join(
        (
            "Extract lasting recipe preferences from the latest exchange.",
            "Return one JSON object with keys language, diet, allergies, dislikes,",
            "favorite_cuisines, usual_time_budget, chosen_recipe_ids,",
            "last_session_summary, retract_allergies, retract_diet.",
            "Use empty lists and nulls when nothing new was said.",
            "Put an allergy or diet value in a retract list only when the user",
            "clearly takes it back. Do not clear a restriction by omitting it.",
            f"Current profile: {profile.model_dump_json()}",
            "Exchange:",
            _exchange(messages),
        )
    )


def _exchange(messages: list[Any]) -> str:
    lines: list[str] = []
    for message in messages[-6:]:
        content = getattr(message, "content", "")
        if isinstance(content, str) and content.strip():
            role = getattr(message, "type", None) or "message"
            lines.append(f"{role}: {content.strip()}")
    return "\n".join(lines)


def _parse(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        lines = [line for line in text.splitlines() if not line.strip().startswith("```")]
        text = "\n".join(lines).strip()
    if not text:
        return {}
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise TypeError("profile proposal was not a JSON object")
    return payload
