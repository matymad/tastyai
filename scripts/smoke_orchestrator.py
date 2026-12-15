"""Run the Spanish multi-turn orchestrator demo."""

import argparse
import sys
import uuid

TURNS = (
    "Quiero una cena italiana baja en carbohidratos.",
    "¿Tienes algo más rápido?",
    "¿Cuánto tarda la primera opción comparada con la segunda?",
    "¿Cuál tiene menos carbohidratos?",
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run one orchestrator session: Italian low-carb dinner, "
            "something quicker, compare time, then compare carbs. "
            "Replies are printed. The run is traced in Langfuse "
            "with the tag orchestrator."
        )
    )
    parser.parse_args(argv)

    from tastyai.agents.orchestrator.graph import run_orchestrator
    from tastyai.config import load_settings

    settings = load_settings()
    secrets = (
        settings.openrouter_api_key.get_secret_value(),
        settings.langfuse_public_key.get_secret_value(),
        settings.langfuse_secret_key.get_secret_value(),
    )
    session_id = f"smoke-orchestrator-{uuid.uuid4()}"
    print(f"session_id={session_id}")
    for index, message in enumerate(TURNS, start=1):
        try:
            state = run_orchestrator(
                message,
                session_id=session_id,
                user_id="smoke",
                settings=settings,
            )
        except Exception as exc:  # noqa: BLE001
            text = f"{type(exc).__name__}: {exc}"
            for secret in secrets:
                if secret:
                    text = text.replace(secret, "**********")
            print(f"Turn {index} failed: {text}", file=sys.stderr)
            return 1
        print(f"Turn {index}: {_last_assistant(state.get('messages') or [])}")
    return 0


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
