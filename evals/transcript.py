"""Play one case and keep the transcript evaluators read."""

import time
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from evals.dataset import Case

RunTurn = Callable[..., Awaitable[dict[str, Any]]]
ReadRecipe = Callable[[str], Any]


@dataclass
class TurnView:
    user: str
    assistant: str
    tool_names: list[str]
    tool_payloads: list[dict[str, Any]]
    active_constraints: dict[str, Any]
    candidates: list[dict[str, Any]]
    recipe_card: dict[str, Any] | None
    catalog: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass
class Transcript:
    case_id: str
    language: str
    tags: list[str]
    turns: list[TurnView]
    profile: dict[str, Any]
    cost_usd: float
    latency_s: float
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> Transcript:
        turns = [TurnView(**turn) for turn in payload.get("turns") or []]
        return cls(
            case_id=str(payload.get("case_id") or ""),
            language=str(payload.get("language") or ""),
            tags=list(payload.get("tags") or []),
            turns=turns,
            profile=dict(payload.get("profile") or {}),
            cost_usd=float(payload.get("cost_usd") or 0),
            latency_s=float(payload.get("latency_s") or 0),
            error=payload.get("error"),
        )


def presentation_for(case: Case) -> Callable[..., Awaitable[Any]]:
    """Present with images only when the case is tagged `image`."""
    images_enabled = "image" in case.tags

    async def present(recipe_id: str, *, language: str) -> Any:
        from tastyai.config import load_settings
        from tastyai.presentation import _fetch_catalog_recipe, present_recipe

        record = await _fetch_catalog_recipe(load_settings().mcp_server_url, recipe_id)
        return present_recipe(
            recipe_id,
            language=language,
            fetch=lambda _recipe_id: record,
            image=images_enabled,
        )

    present.images_enabled = images_enabled  # type: ignore[attr-defined]
    return present


def thread_for(session_id: str, index: int) -> str:
    """One thread per session. The first thread id is the Langfuse session id."""
    if index == 0:
        return session_id
    return f"{session_id}-thread-{index + 1}"


async def play_case(
    case: Case,
    *,
    state_dir: Path,
    user_id: str,
    session_id: str,
    present: Callable[..., Any] | None = None,
    read_recipe: ReadRecipe | None = None,
    run_turn: RunTurn | None = None,
) -> Transcript:
    """Play every user turn. A second session uses another thread and the same user."""
    started = time.perf_counter()
    turns: list[TurnView] = []
    profile: dict[str, Any] = {}
    error: str | None = None
    presenter = present if present is not None else presentation_for(case)
    reader = read_recipe if read_recipe is not None else _default_read_recipe
    runner = run_turn if run_turn is not None else _default_run_turn
    try:
        for index, session in enumerate(case.sessions):
            for turn in session.turns:
                state = await runner(
                    turn.user,
                    session_id=thread_for(session_id, index),
                    user_id=user_id,
                    state_dir=state_dir,
                    present=presenter,
                    trace_session_id=session_id,
                    trace_tags=["eval"],
                )
                view = turn_from_state(turn.user, state)
                view.catalog = await catalog_snapshot(_recipe_ids(state, view), reader)
                turns.append(view)
                if isinstance(state.get("profile"), dict):
                    profile = dict(state["profile"])
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
    return Transcript(
        case_id=case.id,
        language=case.language,
        tags=list(case.tags),
        turns=turns,
        profile=profile,
        cost_usd=0.0,
        latency_s=time.perf_counter() - started,
        error=error,
    )


def turn_from_state(user: str, state: dict[str, Any]) -> TurnView:
    messages = list(state.get("messages") or [])
    start = 0
    for index, message in enumerate(messages):
        if _role(message) in {"human", "user"}:
            start = index + 1
    assistant: list[str] = []
    tool_names: list[str] = []
    tool_payloads: list[dict[str, Any]] = []
    for message in messages[start:]:
        role = _role(message)
        if role in {"ai", "assistant"}:
            text = _text(message)
            if text:
                assistant.append(text)
        elif role == "tool":
            name = str(_attr(message, "name") or "tool")
            tool_names.append(name)
            tool_payloads.append({"name": name, "payload": _tool_payload(message)})
    return TurnView(
        user=user,
        assistant="\n".join(assistant),
        tool_names=tool_names,
        tool_payloads=tool_payloads,
        active_constraints=dict(state.get("active_constraints") or {}),
        candidates=list(state.get("candidates") or []),
        recipe_card=state.get("recipe_card"),
    )


async def catalog_snapshot(
    recipe_ids: list[str],
    read_recipe: ReadRecipe,
) -> dict[str, dict[str, Any]]:
    """Cuisine, diet tags, and ingredients from `get_recipe` for each id."""
    snapshot: dict[str, dict[str, Any]] = {}
    for recipe_id in recipe_ids:
        record = await _awaitable(read_recipe(recipe_id))
        record = record if isinstance(record, dict) else {}
        snapshot[recipe_id] = {
            "cuisine": record.get("cuisine"),
            "diet_tags": _texts(record.get("diet_tags")),
            "ingredients": _texts(record.get("ingredients")),
        }
    return snapshot


def _recipe_ids(state: dict[str, Any], view: TurnView) -> list[str]:
    found: list[str] = []
    for candidate in view.candidates:
        recipe_id = str(candidate.get("recipe_id") or "")
        if recipe_id and recipe_id not in found:
            found.append(recipe_id)
    selected = state.get("selected_recipe_id")
    if selected and str(selected) not in found:
        found.append(str(selected))
    card = view.recipe_card or {}
    inner = card.get("card") if isinstance(card, dict) else None
    if isinstance(inner, dict) and inner.get("recipe_id"):
        recipe_id = str(inner["recipe_id"])
        if recipe_id not in found:
            found.append(recipe_id)
    return found


async def _default_run_turn(message: str, **kwargs: Any) -> dict[str, Any]:
    from tastyai.agents.orchestrator.graph import run_orchestrator_turn

    return await run_orchestrator_turn(message, **kwargs)


async def _default_read_recipe(recipe_id: str) -> dict[str, Any]:
    from tastyai.agents.orchestrator.tools import default_read_recipe_async

    return await default_read_recipe_async(recipe_id)


async def _awaitable(value: Any) -> Any:
    if hasattr(value, "__await__"):
        return await value
    return value


def _texts(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    if isinstance(value, list):
        return [text for item in value if (text := str(item).strip())]
    return []


def _role(message: Any) -> str:
    role = _attr(message, "type") or _attr(message, "role")
    if role is None and isinstance(message, dict):
        role = message.get("type") or message.get("role")
    return str(role or "")


def _text(message: Any) -> str:
    content = message.get("content") if isinstance(message, dict) else _attr(message, "content")
    if isinstance(content, str):
        return content.strip()
    return ""


def _tool_payload(message: Any) -> Any:
    import json

    content = _text(message)
    if not content:
        return {}
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return {"raw": content}


def _attr(message: Any, name: str) -> Any:
    if isinstance(message, dict):
        return message.get(name)
    return getattr(message, name, None)
