"""SQLite checkpointer and one profile per user."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.store.sqlite.aio import AsyncSqliteStore

from tastyai.config import PROJECT_ROOT
from tastyai.memory.profile import UserProfile

CHECKPOINT_PATH = PROJECT_ROOT / "data" / "state" / "checkpoints.sqlite"
MEMORY_PATH = PROJECT_ROOT / "data" / "state" / "memory.sqlite"
PROFILE_KEY = "profile"


def state_paths(state_dir: Path | None = None) -> tuple[Path, Path]:
    """Checkpoint file and profile file. The default directory is `data/state`.

    This does not create the directory or the files.
    """
    root = CHECKPOINT_PATH.parent if state_dir is None else Path(state_dir)
    return root / "checkpoints.sqlite", root / "memory.sqlite"


def user_namespace(user_id: str) -> tuple[str, str]:
    return ("users", user_id)


@asynccontextmanager
async def open_checkpointer(
    path: Path = CHECKPOINT_PATH,
) -> AsyncIterator[AsyncSqliteSaver]:
    path.parent.mkdir(parents=True, exist_ok=True)
    async with AsyncSqliteSaver.from_conn_string(str(path)) as saver:
        await saver.setup()
        yield saver


@asynccontextmanager
async def open_store(path: Path = MEMORY_PATH) -> AsyncIterator[AsyncSqliteStore]:
    path.parent.mkdir(parents=True, exist_ok=True)
    async with AsyncSqliteStore.from_conn_string(str(path)) as store:
        await store.setup()
        yield store


async def read_profile(store: Any, user_id: str) -> UserProfile:
    """Return the stored profile, or an empty one when the user is new."""
    if not user_id:
        return UserProfile()
    item = await store.aget(user_namespace(user_id), PROFILE_KEY)
    if item is None:
        return UserProfile()
    value = item.value if hasattr(item, "value") else item
    return UserProfile.model_validate(value)


async def save_profile(store: Any, user_id: str, profile: UserProfile) -> None:
    await store.aput(user_namespace(user_id), PROFILE_KEY, profile.model_dump())
