import asyncio
import json

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import PrivateAttr

from tastyai.agents.orchestrator.graph import build_graph, invoke_config
from tastyai.memory.profile import UserProfile
from tastyai.memory.store import open_store, save_profile


def test_loaded_allergy_is_in_the_prompt_and_an_empty_turn_does_not_rewrite(tmp_path) -> None:
    asyncio.run(_turn(tmp_path))


async def _turn(tmp_path) -> None:
    class _Counting:
        def __init__(self, inner) -> None:
            self.inner = inner
            self.writes = 0

        async def aget(self, *args, **kwargs):
            return await self.inner.aget(*args, **kwargs)

        async def aput(self, *args, **kwargs):
            self.writes += 1
            return await self.inner.aput(*args, **kwargs)

    model = _Capture(messages=iter([AIMessage(content="Evitare los cacahuates.")]))
    async with open_store(tmp_path / "memory.sqlite") as store:
        await save_profile(store, "user-1", UserProfile(allergies=["peanut"]))
        counting = _Counting(store)
        graph = build_graph(
            model=model,
            store=counting,
            memory_model=_EmptyProposal(),
            detect=lambda _text: "Spanish",
        )
        await graph.ainvoke(
            {
                "messages": [HumanMessage(content="Que ceno?")],
                "user_id": "user-1",
            },
            invoke_config("thread-1", "user-1"),
        )
        assert counting.writes == 0
    assert model.seen
    system = model.seen[0][0].content
    assert "peanut" in system
    assert "checkpoint" not in system.casefold()


class _Capture(GenericFakeChatModel):
    _seen: list = PrivateAttr(default_factory=list)

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self

    def invoke(self, input, config=None, **kwargs):
        self._seen.append(input)
        return super().invoke(input, config, **kwargs)

    @property
    def seen(self) -> list:
        return self._seen


class _EmptyProposal:
    def invoke(self, messages, **kwargs):
        return AIMessage(content=json.dumps({}))
