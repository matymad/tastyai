import asyncio

from app.async_bridge import AsyncBridge
from tastyai.concurrency import run_coro


def test_two_turns_share_one_loop() -> None:
    bridge = AsyncBridge()
    try:
        first = bridge.submit(_loop_id())
        second = bridge.submit(_loop_id())
    finally:
        bridge.close()
    assert first == second


def test_inner_coroutine_does_not_reuse_the_chat_loop() -> None:
    bridge = AsyncBridge()

    async def outer() -> tuple[int, int]:
        chat_loop = id(asyncio.get_running_loop())
        tool_loop = run_coro(_loop_id)
        return chat_loop, tool_loop

    try:
        chat_loop, tool_loop = bridge.submit(outer())
    finally:
        bridge.close()
    assert chat_loop != tool_loop


async def _loop_id() -> int:
    return id(asyncio.get_running_loop())
