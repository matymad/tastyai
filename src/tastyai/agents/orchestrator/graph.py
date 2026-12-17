"""LangGraph orchestrator: load context, tool loop, then write memory."""

import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from tastyai.agents.orchestrator.language import Detector, lock_language
from tastyai.agents.orchestrator.prompt import build_system_prompt
from tastyai.agents.orchestrator.state import ActiveConstraints, RecipeCandidate
from tastyai.agents.orchestrator.tools import (
    COMPARE_TOOL,
    FIND_TOOL,
    PRESENT_TOOL,
    RecipeReader,
    SearchRunner,
    apply_find,
    apply_find_async,
    compare_recipes,
    compare_recipes_tool,
    constraint_patch,
    default_present_async,
    default_read_recipe,
    default_read_recipe_async,
    default_search,
    default_search_async,
    find_recipes,
    present_recipe_tool,
)
from tastyai.config import Settings, load_settings
from tastyai.llm import get_chat_model
from tastyai.memory.profile import UserProfile
from tastyai.memory.store import (
    open_checkpointer,
    open_store,
    read_profile,
    state_paths,
)
from tastyai.memory.writer import remember_turn

ORCHESTRATOR_TAG = "orchestrator"
ORCHESTRATOR_RECURSION_LIMIT = 12
MODEL_TOOLS = [find_recipes, compare_recipes_tool, present_recipe_tool]


class OrchestratorState(TypedDict, total=False):
    """Graph channels. Messages append. The other fields are last-write-wins."""

    messages: Annotated[list[AnyMessage], add_messages]
    user_id: str
    language: str | None
    active_constraints: dict[str, Any]
    candidates: list[dict[str, Any]]
    selected_recipe_id: str | None
    recipe_card: dict[str, Any] | None
    profile: dict[str, Any]


def build_graph(
    *,
    model: Any,
    search: SearchRunner = default_search,
    read_recipe: RecipeReader = default_read_recipe,
    present: Callable[..., Any] | None = None,
    detect: Detector | None = None,
    checkpointer: Any | None = None,
    store: Any | None = None,
    memory_model: Any | None = None,
    durable: bool = False,
) -> Any:
    """Compile the session graph. Tests inject MemorySaver; sessions use SQLite."""

    def load_context(state: OrchestratorState) -> dict[str, Any]:
        return _load_context(state, detect=detect)

    async def load_context_from_store(state: OrchestratorState) -> dict[str, Any]:
        update = _load_context(state, detect=detect)
        user_id = str(state.get("user_id") or "")
        profile = await read_profile(store, user_id)
        update["profile"] = profile.model_dump()
        return update

    async def memory_writer(state: OrchestratorState) -> dict[str, Any]:
        user_id = str(state.get("user_id") or "")
        if store is None or not user_id:
            return {}
        model = memory_model if memory_model is not None else _judge_model(user_id)
        merged = await remember_turn(
            store,
            user_id=user_id,
            messages=list(state.get("messages") or []),
            profile=UserProfile.model_validate(state.get("profile") or {}),
            model=model,
        )
        return {"profile": merged.model_dump()}

    def memory_writer_without_store(state: OrchestratorState) -> dict[str, Any]:
        """Unit tests that do not open SQLite leave the profile untouched."""
        return {}

    def orchestrator(state: OrchestratorState) -> dict[str, Any]:
        prompt = build_system_prompt(state)
        reply = model.bind_tools(MODEL_TOOLS).invoke(
            [SystemMessage(content=prompt), *state.get("messages", [])]
        )
        return {"messages": [reply]}

    def tools(state: OrchestratorState) -> dict[str, Any]:
        return _run_tools(
            state,
            search=search,
            read_recipe=read_recipe,
            present=present or _default_present,
        )

    async def tools_on_loop(state: OrchestratorState) -> dict[str, Any]:
        return await _run_tools_async(
            state,
            search=default_search_async if search is default_search else search,
            read_recipe=(
                default_read_recipe_async
                if read_recipe is default_read_recipe
                else read_recipe
            ),
            present=default_present_async if present is None else present,
        )

    graph = StateGraph(OrchestratorState)
    graph.add_node(
        "load_context",
        load_context_from_store if store is not None else load_context,
    )
    graph.add_node("orchestrator", orchestrator)
    graph.add_node("tools", tools_on_loop if durable else tools)
    graph.add_node(
        "memory_writer",
        memory_writer if store is not None else memory_writer_without_store,
    )
    graph.set_entry_point("load_context")
    graph.add_edge("load_context", "orchestrator")
    graph.add_conditional_edges(
        "orchestrator",
        _route_after_model,
        {"tools": "tools", "memory_writer": "memory_writer"},
    )
    graph.add_edge("tools", "orchestrator")
    graph.add_edge("memory_writer", END)
    return graph.compile(checkpointer=checkpointer or MemorySaver())


def _load_context(
    state: OrchestratorState,
    *,
    detect: Detector | None,
) -> dict[str, Any]:
    update: dict[str, Any] = {}
    if "recipe_card" not in state:
        update["recipe_card"] = None
    if "selected_recipe_id" not in state:
        update["selected_recipe_id"] = None
    if "candidates" not in state:
        update["candidates"] = []
    if "active_constraints" not in state:
        update["active_constraints"] = {}
    if "profile" not in state:
        update["profile"] = UserProfile().model_dump()
    current = state.get("language")
    kwargs: dict[str, Any] = {}
    if detect is not None:
        kwargs["detect"] = detect
    locked = lock_language(current, state.get("messages") or [], **kwargs)
    if locked and locked != current:
        update["language"] = locked
    return update


def _judge_model(user_id: str) -> Any:
    return get_chat_model("judge", user_id=user_id, tags=["memory-writer"])


def run_orchestrator(
    message: str,
    *,
    session_id: str,
    user_id: str = "smoke",
    graph: Any | None = None,
    model: Any | None = None,
    search: SearchRunner = default_search,
    read_recipe: RecipeReader = default_read_recipe,
    detect: Detector | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Run one user message in a session and return the graph state."""
    if graph is not None:
        return graph.invoke(
            _turn_input(message, user_id),
            invoke_config(session_id, user_id),
        )
    return asyncio.run(
        run_orchestrator_turn(
            message,
            session_id=session_id,
            user_id=user_id,
            model=model,
            search=search,
            read_recipe=read_recipe,
            detect=detect,
            settings=settings,
        )
    )


async def run_orchestrator_turn(
    message: str,
    *,
    session_id: str,
    user_id: str = "demo",
    model: Any | None = None,
    search: SearchRunner = default_search,
    read_recipe: RecipeReader = default_read_recipe,
    present: Callable[..., Any] | None = None,
    detect: Detector | None = None,
    settings: Settings | None = None,
    state_dir: Path | None = None,
    memory_model: Any | None = None,
    trace_session_id: str | None = None,
    trace_tags: list[str] | None = None,
) -> dict[str, Any]:
    """One turn against SQLite. Reopening the files resumes the thread.

    `state_dir` selects the checkpoint and profile files. When it is omitted,
    both stay under `data/state`. `present` replaces recipe presentation.
    """
    owned_model = model is None
    if model is None:
        settings = settings or load_settings()
        model = get_chat_model(
            "orchestrator",
            user_id=user_id,
            tags=[ORCHESTRATOR_TAG],
            settings=settings,
        )
    checkpoint_path, memory_path = state_paths(
        Path(state_dir) if state_dir is not None else None
    )
    try:
        async with (
            open_checkpointer(checkpoint_path) as checkpointer,
            open_store(memory_path) as store,
        ):
            graph = build_graph(
                model=model,
                search=search,
                read_recipe=read_recipe,
                present=present,
                detect=detect,
                checkpointer=checkpointer,
                store=store,
                memory_model=memory_model,
                durable=True,
            )
            return await graph.ainvoke(
                _turn_input(message, user_id),
                invoke_config(
                    session_id,
                    user_id,
                    trace_session_id=trace_session_id,
                    trace_tags=trace_tags,
                ),
            )
    finally:
        if owned_model:
            _flush(model)


def _turn_input(message: str, user_id: str) -> dict[str, Any]:
    return {
        "messages": [HumanMessage(content=message)],
        "user_id": user_id,
    }


def invoke_config(
    session_id: str,
    user_id: str,
    *,
    trace_session_id: str | None = None,
    trace_tags: list[str] | None = None,
) -> dict[str, Any]:
    """Langfuse session id is the chat session id unless a trace session is set."""
    return {
        "configurable": {"thread_id": session_id},
        "recursion_limit": ORCHESTRATOR_RECURSION_LIMIT,
        "metadata": {
            "langfuse_session_id": trace_session_id or session_id,
            "langfuse_user_id": user_id,
            "langfuse_tags": (
                list(trace_tags) if trace_tags is not None else [ORCHESTRATOR_TAG]
            ),
        },
    }


def _route_after_model(state: OrchestratorState) -> str:
    last = state["messages"][-1]
    if isinstance(last, AIMessage) and last.tool_calls:
        return "tools"
    return "memory_writer"


def _run_tools(
    state: OrchestratorState,
    *,
    search: SearchRunner,
    read_recipe: RecipeReader,
    present: Callable[..., Any],
) -> dict[str, Any]:
    last = state["messages"][-1]
    constraints = ActiveConstraints.model_validate(state.get("active_constraints") or {})
    candidates = [
        RecipeCandidate.model_validate(item) for item in (state.get("candidates") or [])
    ]
    selected_recipe_id = state.get("selected_recipe_id")
    recipe_card = state.get("recipe_card")
    messages: list[ToolMessage] = []
    for call in getattr(last, "tool_calls", []) or []:
        name = call["name"]
        args = dict(call.get("args") or {})
        try:
            if name == FIND_TOOL:
                outcome = apply_find(
                    query=str(args.get("query") or constraints.query),
                    patch=constraint_patch(args),
                    constraints=constraints,
                    shown_ids=[item.recipe_id for item in candidates],
                    search=search,
                    read_recipe=read_recipe,
                )
                constraints = outcome.constraints
                candidates = outcome.candidates
                payload: Any = outcome.as_tool_payload()
            elif name == COMPARE_TOOL:
                payload = compare_recipes(
                    candidates,
                    field=str(args["field"]),
                    left=args["left"],
                    right=args["right"],
                )
            elif name == PRESENT_TOOL:
                recipe_id = str(args.get("recipe_id") or "")
                presentation = present(
                    recipe_id,
                    language=state.get("language") or "English",
                )
                selected_recipe_id = recipe_id
                recipe_card = presentation.as_state()
                payload = {
                    "recipe_id": recipe_id,
                    "title": presentation.card.title,
                    "image_path": presentation.image_path,
                    "markdown": presentation.markdown,
                }
            else:
                payload = {"error": f"Unknown tool {name}"}
        except Exception as exc:  # noqa: BLE001
            payload = {"error": f"{type(exc).__name__}: {exc}"}
        messages.append(
            ToolMessage(
                content=json.dumps(payload),
                tool_call_id=call["id"],
                name=name,
            )
        )
    return {
        "messages": messages,
        "active_constraints": constraints.model_dump(),
        "candidates": [item.model_dump() for item in candidates],
        "selected_recipe_id": selected_recipe_id,
        "recipe_card": recipe_card,
    }


async def _run_tools_async(
    state: OrchestratorState,
    *,
    search: Callable[..., Any],
    read_recipe: Callable[..., Any],
    present: Callable[..., Any],
) -> dict[str, Any]:
    """Catalog calls stay on the graph loop. A second loop breaks the MCP client."""
    last = state["messages"][-1]
    constraints = ActiveConstraints.model_validate(state.get("active_constraints") or {})
    candidates = [
        RecipeCandidate.model_validate(item) for item in (state.get("candidates") or [])
    ]
    selected_recipe_id = state.get("selected_recipe_id")
    recipe_card = state.get("recipe_card")
    messages: list[ToolMessage] = []
    for call in getattr(last, "tool_calls", []) or []:
        name = call["name"]
        args = dict(call.get("args") or {})
        try:
            if name == FIND_TOOL:
                outcome = await apply_find_async(
                    query=str(args.get("query") or constraints.query),
                    patch=constraint_patch(args),
                    constraints=constraints,
                    shown_ids=[item.recipe_id for item in candidates],
                    search=search,
                    read_recipe=read_recipe,
                )
                constraints = outcome.constraints
                candidates = outcome.candidates
                payload: Any = outcome.as_tool_payload()
            elif name == COMPARE_TOOL:
                payload = compare_recipes(
                    candidates,
                    field=str(args["field"]),
                    left=args["left"],
                    right=args["right"],
                )
            elif name == PRESENT_TOOL:
                recipe_id = str(args.get("recipe_id") or "")
                presentation = present(
                    recipe_id,
                    language=state.get("language") or "English",
                )
                if hasattr(presentation, "__await__"):
                    presentation = await presentation
                selected_recipe_id = recipe_id
                recipe_card = presentation.as_state()
                payload = {
                    "recipe_id": recipe_id,
                    "title": presentation.card.title,
                    "image_path": presentation.image_path,
                    "markdown": presentation.markdown,
                }
            else:
                payload = {"error": f"Unknown tool {name}"}
        except Exception as exc:  # noqa: BLE001
            payload = {"error": f"{type(exc).__name__}: {exc}"}
        messages.append(
            ToolMessage(
                content=json.dumps(payload),
                tool_call_id=call["id"],
                name=name,
            )
        )
    return {
        "messages": messages,
        "active_constraints": constraints.model_dump(),
        "candidates": [item.model_dump() for item in candidates],
        "selected_recipe_id": selected_recipe_id,
        "recipe_card": recipe_card,
    }


def _default_present(recipe_id: str, *, language: str) -> Any:
    from tastyai.presentation import present_recipe

    return present_recipe(recipe_id, language=language)


def _flush(model: Any) -> None:
    tracing = getattr(model, "tracing", None)
    flush = getattr(tracing, "flush", None)
    if flush is not None:
        flush()
