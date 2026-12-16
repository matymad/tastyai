"""Run a coroutine from sync code without nesting loops on the chat thread."""

import asyncio
import threading
from collections.abc import Callable, Coroutine
from typing import Any


def run_coro[T](factory: Callable[[], Coroutine[Any, Any, T]]) -> T:
    """Run `factory()` to completion.

    A thread with no running loop uses that loop. A thread that already has one
    runs the coroutine on a side thread so the caller does not nest `asyncio.run`.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(factory())
    box: dict[str, Any] = {}

    def _worker() -> None:
        try:
            box["value"] = asyncio.run(factory())
        except BaseException as exc:  # noqa: BLE001
            box["error"] = exc

    thread = threading.Thread(target=_worker)
    thread.start()
    thread.join()
    if "error" in box:
        raise box["error"]
    return box["value"]
