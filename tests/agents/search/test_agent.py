import ast
import sys
from pathlib import Path

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool
from pydantic import PrivateAttr

from tastyai.agents.search.agent import (
    LIST_FACETS_CALL_LIMIT,
    SEARCH_AGENT_TAG,
    SEARCH_RECIPE_CALL_LIMIT,
    SEARCH_RECURSION_LIMIT,
    build_search_agent,
    run_search,
)
from tastyai.agents.search.brief import SearchBrief
from tastyai.agents.search.prompt import CATALOG_TOOL_NAMES
from tastyai.agents.search.result import SearchResult


class _ScriptedChatModel(GenericFakeChatModel):
    """Fake model whose bind_tools still returns the scripted messages."""

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


class _LoopsOnCatalogTools(GenericFakeChatModel):
    """Keeps calling whichever catalog tool is still bound."""

    _bound_names: list[str] = PrivateAttr(default_factory=list)
    _calls: int = PrivateAttr(default=0)

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        self._bound_names = [
            tool_.name if hasattr(tool_, "name") else str(tool_.get("name", ""))
            for tool_ in tools
        ]
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self._calls += 1
        name = next(
            (candidate for candidate in CATALOG_TOOL_NAMES if candidate in self._bound_names),
            None,
        )
        if name is None:
            tool_call = {
                "name": "SearchResult",
                "args": {
                    "candidates": [
                        {
                            "recipe_id": "r-1",
                            "title": "Tacos",
                            "key_facts": "Mexican",
                        }
                    ],
                    "relaxed": ["meal_type"],
                },
                "id": "call-result",
                "type": "tool_call",
            }
        else:
            args: dict[str, str] = {}
            if name == "search_recipes":
                args = {"query": "tacos"}
            elif name == "get_recipe":
                args = {"recipe_id": "r-1"}
            tool_call = {
                "name": name,
                "args": args,
                "id": f"call-{self._calls}",
                "type": "tool_call",
            }
        message = AIMessage(content="", tool_calls=[tool_call])
        return ChatResult(generations=[ChatGeneration(message=message)])


def test_factory_binds_catalog_tools_and_search_model(settings) -> None:
    tools = _catalog_tools([])
    agent = build_search_agent(SearchBrief(query="tacos"), tools=tools, settings=settings)
    assert [tool_.name for tool_ in agent.tools] == list(CATALOG_TOOL_NAMES)
    assert _bound_tool_names(agent.graph) == set(CATALOG_TOOL_NAMES)
    assert agent.model.temperature == 0
    assert agent.model._tags == [SEARCH_AGENT_TAG]
    assert agent.recursion_limit == SEARCH_RECURSION_LIMIT
    assert agent.graph.checkpointer is None


def test_run_search_uses_injected_tools_and_returns_result() -> None:
    calls: list[str] = []
    result, seen = _run_with_tools(_catalog_tools(calls))
    assert isinstance(result, SearchResult)
    assert len(result.candidates) == 2
    assert calls == ["search_recipes"]
    assert seen["config"]["recursion_limit"] == SEARCH_RECURSION_LIMIT


def test_run_search_stops_when_catalog_budget_is_spent() -> None:
    calls: list[str] = []
    model = _LoopsOnCatalogTools(messages=iter(()))
    result = run_search(
        SearchBrief(query="tacos", k=2),
        tools=_async_catalog_tools(calls),
        model=model,
    )
    assert isinstance(result, SearchResult)
    assert calls.count("search_recipes") == SEARCH_RECIPE_CALL_LIMIT
    assert calls.count("list_facets") == LIST_FACETS_CALL_LIMIT
    assert calls.count("get_recipe") == 2
    assert result.candidates[0].recipe_id == "r-1"


def test_run_search_uses_async_catalog_tools() -> None:
    calls: list[str] = []
    result, _seen = _run_with_tools(_async_catalog_tools(calls))
    assert len(result.candidates) == 2
    assert calls == ["search_recipes"]


def _catalog_modules() -> set[str]:
    return {
        name
        for name in sys.modules
        if name == "pinecone"
        or name.startswith("pinecone.")
        or name.startswith("tastyai.index")
    }


def test_search_package_does_not_import_pinecone_or_the_index() -> None:
    before = _catalog_modules()
    from tastyai.agents import search

    assert _catalog_modules() <= before
    root = Path(search.__file__).resolve().parent
    for path in root.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            modules: list[str] = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules = [node.module]
            for name in modules:
                assert name != "pinecone"
                assert not name.startswith("pinecone.")
                assert name != "tastyai.index"
                assert not name.startswith("tastyai.index.")


def _run_with_tools(tools: list) -> tuple[SearchResult, dict[str, object]]:
    model = _ScriptedChatModel(messages=iter(_scripted_messages()))
    seen: dict[str, object] = {}
    agent = build_search_agent(SearchBrief(query="tacos"), tools=tools, model=model)
    original_invoke = agent.graph.invoke

    def invoke(payload, config=None, **kwargs):
        seen["config"] = config
        return original_invoke(payload, config, **kwargs)

    agent.graph.invoke = invoke
    result = run_search(SearchBrief(query="tacos"), agent=agent)
    return result, seen


def _scripted_messages() -> list[AIMessage]:
    return [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "search_recipes",
                    "args": {"query": "vegan mexican"},
                    "id": "call-search",
                    "type": "tool_call",
                }
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "SearchResult",
                    "args": {
                        "candidates": [
                            {
                                "recipe_id": "r-1",
                                "title": "Cauliflower Tacos",
                                "key_facts": "Mexican, vegan, 18 minutes",
                            },
                            {
                                "recipe_id": "r-2",
                                "title": "Zucchini Boats",
                                "key_facts": "Mexican, vegan, 20 minutes",
                            },
                        ],
                        "relaxed": [],
                    },
                    "id": "call-result",
                    "type": "tool_call",
                }
            ],
        ),
    ]


def _catalog_tools(calls: list[str]) -> list:
    @tool
    def search_recipes(query: str) -> str:
        """Search recipes by meaning and optional filters."""
        calls.append("search_recipes")
        return "[]"

    @tool
    def get_recipe(recipe_id: str) -> str:
        """Fetch one recipe by id."""
        calls.append("get_recipe")
        return recipe_id

    @tool
    def list_facets() -> str:
        """List cuisines, meal types, and diet tags."""
        calls.append("list_facets")
        return "{}"

    return [search_recipes, get_recipe, list_facets]


def _async_catalog_tools(calls: list[str]) -> list:
    @tool
    async def search_recipes(query: str) -> str:
        """Search recipes by meaning and optional filters."""
        calls.append("search_recipes")
        return "[]"

    @tool
    async def get_recipe(recipe_id: str) -> str:
        """Fetch one recipe by id."""
        calls.append("get_recipe")
        return recipe_id

    @tool
    async def list_facets() -> str:
        """List cuisines, meal types, and diet tags."""
        calls.append("list_facets")
        return "{}"

    return [search_recipes, get_recipe, list_facets]


def _bound_tool_names(graph) -> set[str]:
    node = graph.nodes["tools"]
    bound = node.bound
    tools_by_name = getattr(bound, "tools_by_name", None)
    if tools_by_name is None:
        for step in getattr(bound, "steps", ()):
            tools_by_name = getattr(step, "tools_by_name", None)
            if tools_by_name is not None:
                break
    if tools_by_name is None:
        raise AssertionError(f"tools node bound type has no tools: {type(bound)!r}")
    return set(tools_by_name)
