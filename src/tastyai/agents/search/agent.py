"""Stateless ReAct search over the recipe-catalog MCP tools."""

import warnings
from collections.abc import Callable, Sequence
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ModelRequest

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="`langchain.mcp` is in beta")
    from langchain.mcp import MCPAdapter
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import SystemMessage
from langchain_core.tools import BaseTool

from tastyai.agents.search.brief import SearchBrief
from tastyai.agents.search.prompt import CATALOG_TOOL_NAMES, build_system_prompt
from tastyai.agents.search.result import SearchResult
from tastyai.concurrency import run_coro
from tastyai.config import Settings, load_settings
from tastyai.llm import get_chat_model

SEARCH_AGENT_TAG = "search-agent"
# First search, one rewrite, and one relaxation.
SEARCH_RECIPE_CALL_LIMIT = 3
LIST_FACETS_CALL_LIMIT = 1
# Backstop. The catalog budget ends the run before this by leaving only
# the SearchResult tool, which structured output requires a call to.
SEARCH_RECURSION_LIMIT = 32


class SearchAgent:
    """One compiled agent bound to a single brief."""

    def __init__(
        self,
        graph: Any,
        model: BaseChatModel,
        tools: Sequence[BaseTool],
        recursion_limit: int,
    ) -> None:
        self.graph = graph
        self.model = model
        self.tools = list(tools)
        self.recursion_limit = recursion_limit


class CatalogBudgetMiddleware(AgentMiddleware):
    """Drop a catalog tool once the brief has spent that tool's calls.

    Structured output forces a tool call on every model turn. Leaving the
    catalog tools bound lets the model search until the recursion limit.
    """

    def __init__(self, limits: dict[str, int]) -> None:
        super().__init__()
        self.limits = limits

    def wrap_model_call(self, request: ModelRequest, handler: Callable) -> Any:
        return handler(_without_spent_catalog_tools(request, self.limits))

    async def awrap_model_call(self, request: ModelRequest, handler: Callable) -> Any:
        return await handler(_without_spent_catalog_tools(request, self.limits))


def catalog_call_limits(brief: SearchBrief) -> dict[str, int]:
    """How many times each catalog tool may run for this brief."""
    return {
        "search_recipes": SEARCH_RECIPE_CALL_LIMIT,
        "list_facets": LIST_FACETS_CALL_LIMIT,
        "get_recipe": brief.k,
    }


def select_catalog_tools(tools: Sequence[BaseTool]) -> list[BaseTool]:
    """Keep the three catalog tools, in a stable order."""
    by_name = {tool.name: tool for tool in tools}
    missing = [name for name in CATALOG_TOOL_NAMES if name not in by_name]
    if missing:
        joined = ", ".join(missing)
        raise ValueError(f"Catalog tools missing: {joined}")
    return [by_name[name] for name in CATALOG_TOOL_NAMES]


async def load_catalog_tools(url: str) -> list[BaseTool]:
    """Load `search_recipes`, `get_recipe`, and `list_facets` from the MCP server."""
    try:
        discovered = await MCPAdapter(url).list_tools()
    except Exception as exc:
        raise RuntimeError(f"Could not load catalog tools from {url}") from exc
    try:
        return select_catalog_tools(discovered)
    except ValueError as exc:
        raise RuntimeError(f"Catalog tools at {url} are incomplete: {exc}") from exc


def build_search_agent(
    brief: SearchBrief,
    *,
    tools: Sequence[BaseTool] | None = None,
    model: BaseChatModel | None = None,
    settings: Settings | None = None,
) -> SearchAgent:
    """Build a stateless agent. Inject `tools` and `model` in tests to stay offline."""
    settings = settings or load_settings()
    if tools is None:
        selected = run_coro(lambda: load_catalog_tools(settings.mcp_server_url))
    else:
        selected = select_catalog_tools(tools)
    if model is None:
        model = get_chat_model(
            "search",
            tags=[SEARCH_AGENT_TAG],
            settings=settings,
        )
    graph = create_agent(
        model,
        selected,
        system_prompt=build_system_prompt(brief),
        middleware=[CatalogBudgetMiddleware(catalog_call_limits(brief))],
        response_format=SearchResult,
        checkpointer=None,
        name=SEARCH_AGENT_TAG,
    )
    return SearchAgent(
        graph=graph,
        model=model,
        tools=selected,
        recursion_limit=SEARCH_RECURSION_LIMIT,
    )


def run_search(
    brief: SearchBrief,
    *,
    tools: Sequence[BaseTool] | None = None,
    model: BaseChatModel | None = None,
    settings: Settings | None = None,
    agent: SearchAgent | None = None,
) -> SearchResult:
    """Run the agent once and return its parsed result."""
    if agent is None and tools is None:
        # Load the MCP client and call it on one loop. Splitting those steps
        # across loops leaves the client's lock bound to the wrong loop.
        return run_coro(
            lambda: _run_live_search(brief, model=model, settings=settings)
        )
    search_agent = agent or build_search_agent(
        brief,
        tools=tools,
        model=model,
        settings=settings,
    )
    return _execute_search(search_agent)


async def _run_live_search(
    brief: SearchBrief,
    *,
    model: BaseChatModel | None,
    settings: Settings | None,
) -> SearchResult:
    settings = settings or load_settings()
    selected = await load_catalog_tools(settings.mcp_server_url)
    if model is None:
        model = get_chat_model(
            "search",
            tags=[SEARCH_AGENT_TAG],
            settings=settings,
        )
    search_agent = build_search_agent(
        brief,
        tools=selected,
        model=model,
        settings=settings,
    )
    return await _execute_search_async(search_agent)


def _execute_search(search_agent: SearchAgent) -> SearchResult:
    payload = {"messages": [{"role": "user", "content": "Satisfy this search brief."}]}
    config = {"recursion_limit": search_agent.recursion_limit}
    try:
        if _uses_async_tools(search_agent.graph):
            state = run_coro(lambda: search_agent.graph.ainvoke(payload, config))
        else:
            state = search_agent.graph.invoke(payload, config)
    finally:
        _flush(search_agent.model)
    return _search_result(state)


async def _execute_search_async(search_agent: SearchAgent) -> SearchResult:
    payload = {"messages": [{"role": "user", "content": "Satisfy this search brief."}]}
    config = {"recursion_limit": search_agent.recursion_limit}
    try:
        if _uses_async_tools(search_agent.graph):
            state = await search_agent.graph.ainvoke(payload, config)
        else:
            state = search_agent.graph.invoke(payload, config)
    finally:
        _flush(search_agent.model)
    return _search_result(state)


def _search_result(state: Any) -> SearchResult:
    response = state.get("structured_response") if isinstance(state, dict) else None
    if isinstance(response, SearchResult):
        return response
    if response is not None:
        return SearchResult.model_validate(response)
    raise RuntimeError("search agent finished without a SearchResult")


def _without_spent_catalog_tools(
    request: ModelRequest,
    limits: dict[str, int],
) -> ModelRequest:
    blocked = _blocked_catalog_tools(request.messages, limits)
    if not blocked:
        return request
    kept = [tool for tool in request.tools if _tool_name(tool) not in blocked]
    return request.override(
        tools=kept,
        system_message=_budget_note(request, blocked),
    )


def _blocked_catalog_tools(messages: Sequence[Any], limits: dict[str, int]) -> set[str]:
    counts = dict.fromkeys(CATALOG_TOOL_NAMES, 0)
    for message in messages:
        for call in getattr(message, "tool_calls", None) or ():
            name = call.get("name") if isinstance(call, dict) else None
            if name in counts:
                counts[name] += 1
    return {name for name, limit in limits.items() if counts.get(name, 0) >= limit}


def _budget_note(request: ModelRequest, blocked: set[str]) -> SystemMessage:
    names = ", ".join(sorted(blocked))
    note = (
        f"Do not call these tools again: {names}. "
        "Use a remaining catalog tool only if you still need it, "
        "then return the SearchResult."
    )
    base = request.system_prompt or ""
    text = f"{base}\n\n{note}" if base else note
    return SystemMessage(content=text)


def _tool_name(tool: Any) -> str:
    if isinstance(tool, dict):
        return str(tool.get("name", ""))
    return str(getattr(tool, "name", ""))


def _uses_async_tools(graph: Any) -> bool:
    tool_node = _tool_node(graph)
    if tool_node is None:
        return False
    for tool in tool_node.tools_by_name.values():
        if getattr(tool, "func", None) is None and getattr(tool, "coroutine", None):
            return True
    return False


def _tool_node(graph: Any) -> Any:
    node = graph.nodes.get("tools")
    if node is None:
        return None
    bound = getattr(node, "bound", None)
    if getattr(bound, "tools_by_name", None) is not None:
        return bound
    for step in getattr(bound, "steps", ()):
        if getattr(step, "tools_by_name", None) is not None:
            return step
    return None


def _flush(model: BaseChatModel) -> None:
    tracing = getattr(model, "tracing", None)
    flush = getattr(tracing, "flush", None)
    if flush is not None:
        flush()
