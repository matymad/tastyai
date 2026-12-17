import ast
import sys
from pathlib import Path

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage

from tastyai.agents.orchestrator.graph import (
    ORCHESTRATOR_TAG,
    build_graph,
    invoke_config,
    run_orchestrator,
)
from tastyai.agents.orchestrator.state import RecipeCandidate
from tastyai.agents.search.result import SearchCandidate, SearchResult
from tastyai.llm import get_chat_model
from tastyai.presentation import Presentation
from tastyai.presentation.card import RecipeCard


class _ScriptedChatModel(GenericFakeChatModel):
    """Fake model whose bind_tools still returns the scripted messages."""

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


def test_invoke_config_uses_the_chat_session_as_the_langfuse_session() -> None:
    config = invoke_config("chat-1", "user-1")
    assert config["configurable"]["thread_id"] == "chat-1"
    assert config["metadata"]["langfuse_session_id"] == "chat-1"
    assert config["metadata"]["langfuse_user_id"] == "user-1"
    assert config["metadata"]["langfuse_tags"] == [ORCHESTRATOR_TAG]


def test_orchestrator_model_uses_the_registry_role(settings) -> None:
    model = get_chat_model(
        "orchestrator",
        user_id="user-1",
        tags=[ORCHESTRATOR_TAG],
        settings=settings,
    )
    assert model.model_name == "openai/gpt-4o-mini"
    assert model.temperature == 0.3
    assert model._tags == [ORCHESTRATOR_TAG]


def test_graph_nodes_include_memory_writer_without_opening_sqlite() -> None:
    graph = build_graph(model=_scripted("Hola."))
    assert {
        "load_context",
        "orchestrator",
        "tools",
        "memory_writer",
    } <= set(graph.nodes)


def test_turn_ends_with_an_assistant_reply() -> None:
    state = _run("Quiero pasta", _scripted("Tengo ideas."))
    assert _assistant_text(state["messages"]) == "Tengo ideas."
    assert state["recipe_card"] is None


def test_off_topic_turn_does_not_call_find_recipes() -> None:
    calls: list[str] = []
    state = _run(
        "What is the capital of France?",
        _scripted("Puedo ayudarte a buscar recetas."),
        search=_reject_search(calls),
    )
    assert calls == []
    assert "recetas" in _assistant_text(state["messages"])


def test_language_stays_spanish_on_a_later_english_message() -> None:
    seen: list[str] = []

    def detect(text: str) -> str:
        seen.append(text)
        return "Spanish" if "cena" in text.casefold() else "English"

    graph = build_graph(
        model=_scripted("Claro.", "Sigo en español."),
        detect=detect,
        search=_reject_search([]),
        read_recipe=lambda _recipe_id: {},
    )
    first = run_orchestrator(
        "Quiero una cena italiana",
        session_id="session-1",
        graph=graph,
    )
    assert first["language"] == "Spanish"
    second = run_orchestrator(
        "Now answer in English",
        session_id="session-1",
        graph=graph,
    )
    assert second["language"] == "Spanish"
    assert seen == ["Quiero una cena italiana"]


def test_find_tool_writes_candidates() -> None:
    model = _ScriptedChatModel(
        messages=iter(
            [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "find_recipes",
                            "args": {
                                "query": "Italian low-carb dinner",
                                "cuisine": "Italian",
                                "diet_tags": ["low-carb"],
                            },
                            "id": "call-find",
                            "type": "tool_call",
                        }
                    ],
                ),
                AIMessage(content="Tengo dos cenas."),
            ]
        )
    )
    state = _run(
        "Quiero una cena italiana baja en carbohidratos",
        model,
        search=lambda _brief: SearchResult(
            candidates=[
                SearchCandidate(recipe_id="r-1", title="Pasta", key_facts="Italian"),
                SearchCandidate(recipe_id="r-2", title="Soup", key_facts="Light"),
            ]
        ),
        read_recipe=lambda recipe_id: {
            "total_time_minutes": 20,
            "carbs_g": 12,
            "calories_kcal": 300,
        },
    )
    assert _assistant_text(state["messages"]) == "Tengo dos cenas."
    assert [item["recipe_id"] for item in state["candidates"]] == ["r-1", "r-2"]
    assert state["candidates"][0]["carbs_g"] == 12
    assert state["active_constraints"]["cuisine"] == "Italian"


def test_selection_writes_the_card_and_does_not_search() -> None:
    calls: list[str] = []
    model = _ScriptedChatModel(
        messages=iter(
            [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "present_recipe",
                            "args": {"recipe_id": "r-1"},
                            "id": "call-present",
                            "type": "tool_call",
                        }
                    ],
                ),
                AIMessage(content="Aquí está la pasta."),
            ]
        )
    )
    graph = build_graph(
        model=model,
        search=_reject_search(calls),
        read_recipe=lambda _recipe_id: {},
        present=_present,
        detect=lambda _text: "Spanish",
    )
    state = graph.invoke(
        {
            "messages": [HumanMessage(content="Quiero la primera")],
            "user_id": "user-1",
            "language": "Spanish",
            "candidates": [
                RecipeCandidate(
                    recipe_id="r-1",
                    title="Pasta",
                    key_facts="Italian",
                ).model_dump()
            ],
        },
        invoke_config("session-select", "user-1"),
    )
    assert calls == []
    assert state["selected_recipe_id"] == "r-1"
    assert state["recipe_card"]["image_path"] == "data/images/r-1.png"
    assert state["recipe_card"]["card"]["title"] == "Pasta española"
    assert "Pasta española" in state["recipe_card"]["markdown"]


def _catalog_modules() -> set[str]:
    return {
        name
        for name in sys.modules
        if name == "pinecone"
        or name.startswith("pinecone.")
        or name.startswith("tastyai.index")
    }


def test_orchestrator_package_does_not_import_pinecone_or_the_index() -> None:
    before = _catalog_modules()
    from tastyai.agents import orchestrator

    assert _catalog_modules() <= before
    root = Path(orchestrator.__file__).resolve().parent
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


def _scripted(*replies: str) -> _ScriptedChatModel:
    return _ScriptedChatModel(
        messages=iter(AIMessage(content=reply) for reply in replies)
    )


def _run(message: str, model, search=None, read_recipe=None):
    graph = build_graph(
        model=model,
        search=search or _reject_search([]),
        read_recipe=read_recipe or (lambda _recipe_id: {}),
        detect=lambda _text: "Spanish",
    )
    return run_orchestrator(
        message,
        session_id="session-1",
        user_id="user-1",
        graph=graph,
    )


def _present(recipe_id: str, *, language: str) -> Presentation:
    assert language == "Spanish"
    card = RecipeCard(
        recipe_id=recipe_id,
        title="Pasta española",
        ingredients=["tomate"],
        steps=["Cocina"],
    )
    return Presentation(
        card=card,
        markdown="# Pasta española\n",
        image_path=f"data/images/{recipe_id}.png",
    )


def _reject_search(calls: list[str]):
    def search(_brief):
        calls.append("find_recipes")
        raise AssertionError("find_recipes should not run")

    return search


def _assistant_text(messages: list) -> str:
    for message in reversed(messages):
        if getattr(message, "type", None) != "ai":
            continue
        if getattr(message, "tool_calls", None):
            continue
        return str(message.content)
    raise AssertionError("no assistant reply")
