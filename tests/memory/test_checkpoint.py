import asyncio

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage

from tastyai.agents.orchestrator.graph import build_graph, invoke_config
from tastyai.memory.store import open_checkpointer


def test_reopen_restores_one_thread_and_isolates_another(tmp_path) -> None:
    asyncio.run(_resume(tmp_path))


async def _resume(tmp_path) -> None:
    path = tmp_path / "checkpoints.sqlite"
    first = invoke_config("thread-a", "user-1")
    second = invoke_config("thread-b", "user-1")
    async with open_checkpointer(path) as saver:
        graph = build_graph(
            model=_ScriptedChatModel(messages=iter([AIMessage(content="Hola.")])),
            checkpointer=saver,
            detect=lambda _text: "Spanish",
        )
        await graph.ainvoke(
            {
                "messages": [HumanMessage(content="Quiero pasta")],
                "user_id": "user-1",
            },
            first,
        )
    async with open_checkpointer(path) as saver:
        graph = build_graph(
            model=_ScriptedChatModel(messages=iter([AIMessage(content="Otra.")])),
            checkpointer=saver,
        )
        restored = await graph.aget_state(first)
        other = await graph.aget_state(second)
    texts = [getattr(message, "content", "") for message in restored.values["messages"]]
    assert "Quiero pasta" in texts
    assert restored.values["language"] == "Spanish"
    assert restored.values["user_id"] == "user-1"
    other_messages = other.values.get("messages") or []
    assert "Quiero pasta" not in [getattr(message, "content", "") for message in other_messages]


class _ScriptedChatModel(GenericFakeChatModel):
    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self
