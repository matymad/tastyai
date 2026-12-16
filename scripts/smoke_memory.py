"""Show that a new chat for the same user recalls stored preferences."""

import argparse
import asyncio
import sys
import uuid

FIRST_THREAD = (
    "I am vegetarian and allergic to peanuts. Please remember that.",
)
SECOND_MESSAGE = "What should I cook for dinner?"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run two chats for one user. The first stores vegetarian and a "
            "peanut allergy. The second thread should recall that profile."
        )
    )
    parser.parse_args(argv)

    from tastyai.config import load_settings

    settings = load_settings()
    secrets = (
        settings.openrouter_api_key.get_secret_value(),
        settings.langfuse_public_key.get_secret_value(),
        settings.langfuse_secret_key.get_secret_value(),
    )
    user_id = "smoke-memory"
    first_thread = f"smoke-memory-{uuid.uuid4()}"
    second_thread = f"smoke-memory-{uuid.uuid4()}"
    print(f"user_id={user_id}")
    print(f"thread_id={first_thread}")
    for index, message in enumerate(FIRST_THREAD, start=1):
        if not _turn(index, message, first_thread, user_id, settings, secrets):
            return 1
    profile = asyncio.run(_read(user_id))
    print(profile.model_dump_json(indent=2))
    print(f"thread_id={second_thread}")
    if not _turn(2, SECOND_MESSAGE, second_thread, user_id, settings, secrets):
        return 1
    return 0


def _turn(index, message, thread_id, user_id, settings, secrets) -> bool:
    from tastyai.agents.orchestrator.graph import run_orchestrator

    try:
        state = run_orchestrator(
            message,
            session_id=thread_id,
            user_id=user_id,
            settings=settings,
        )
    except Exception as exc:  # noqa: BLE001
        text = f"{type(exc).__name__}: {exc}"
        for secret in secrets:
            if secret:
                text = text.replace(secret, "**********")
        print(f"Turn {index} failed: {text}", file=sys.stderr)
        return False
    print(f"Turn {index}: {_last_assistant(state.get('messages') or [])}")
    return True


async def _read(user_id: str):
    from tastyai.memory.store import open_store, read_profile

    async with open_store() as store:
        return await read_profile(store, user_id)


def _last_assistant(messages: list) -> str:
    for message in reversed(messages):
        if getattr(message, "type", None) != "ai":
            continue
        if getattr(message, "tool_calls", None):
            continue
        return str(message.content)
    return ""


if __name__ == "__main__":
    raise SystemExit(main())
