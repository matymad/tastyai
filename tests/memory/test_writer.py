import asyncio
import json

from langchain_core.messages import AIMessage, HumanMessage

from tastyai.memory.profile import UserProfile
from tastyai.memory.store import open_store, read_profile
from tastyai.memory.writer import remember_turn


def test_writer_stores_a_preference_and_skips_an_empty_proposal(tmp_path) -> None:
    asyncio.run(_remember(tmp_path))


async def _remember(tmp_path) -> None:
    writes: list[int] = []

    class _Store:
        def __init__(self, inner) -> None:
            self.inner = inner

        async def aget(self, *args, **kwargs):
            return await self.inner.aget(*args, **kwargs)

        async def aput(self, *args, **kwargs):
            writes.append(1)
            return await self.inner.aput(*args, **kwargs)

    async with open_store(tmp_path / "memory.sqlite") as store:
        counting = _Store(store)
        learned = await remember_turn(
            counting,
            user_id="user-1",
            messages=[HumanMessage(content="I am vegetarian and I dislike cilantro.")],
            profile=UserProfile(),
            model=_Model(
                {
                    "diet": ["vegetarian"],
                    "dislikes": ["cilantro"],
                }
            ),
        )
        assert learned.diet == ["vegetarian"]
        assert learned.dislikes == ["cilantro"]
        assert len(writes) == 1
        again = await remember_turn(
            counting,
            user_id="user-1",
            messages=[HumanMessage(content="Thanks.")],
            profile=learned,
            model=_Model({}),
        )
        assert again == learned
        assert len(writes) == 1
        stored = await read_profile(store, "user-1")
    assert stored.diet == ["vegetarian"]
    assert stored.dislikes == ["cilantro"]


class _Model:
    def __init__(self, payload: dict) -> None:
        self.payload = payload
        self.calls = 0

    def invoke(self, messages, **kwargs):
        self.calls += 1
        return AIMessage(content=json.dumps(self.payload))
