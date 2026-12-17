import asyncio
from pathlib import Path

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from tastyai.agents.orchestrator.graph import run_orchestrator_turn
from tastyai.config import PROJECT_ROOT
from tastyai.memory.store import state_paths

_STATE_NAMES = ("checkpoints.sqlite", "memory.sqlite")


def test_state_dir_keeps_demo_files_and_default_paths(tmp_path: Path) -> None:
    default_dir = PROJECT_ROOT / "data" / "state"
    before = _snapshot(default_dir)
    checkpoints, memory = state_paths()
    assert checkpoints == default_dir / "checkpoints.sqlite"
    assert memory == default_dir / "memory.sqlite"
    assert _snapshot(default_dir) == before

    asyncio.run(_one_turn(tmp_path))

    assert (tmp_path / "checkpoints.sqlite").is_file()
    assert (tmp_path / "memory.sqlite").is_file()
    assert _snapshot(default_dir) == before


def _snapshot(directory: Path) -> dict[str, int | None]:
    found: dict[str, int | None] = {}
    for name in _STATE_NAMES:
        path = directory / name
        found[name] = path.stat().st_mtime_ns if path.exists() else None
    return found


async def _one_turn(state_dir: Path) -> None:
    await run_orchestrator_turn(
        "Hola",
        session_id="eval-thread",
        user_id="eval-user",
        model=_ScriptedChatModel(messages=iter([AIMessage(content="Hola.")])),
        memory_model=_ScriptedChatModel(messages=iter([AIMessage(content="{}")])),
        search=lambda _brief: None,
        read_recipe=lambda _recipe_id: {},
        detect=lambda _text: "Spanish",
        state_dir=state_dir,
    )


class _ScriptedChatModel(GenericFakeChatModel):
    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self
