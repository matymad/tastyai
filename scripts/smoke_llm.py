import sys

from tastyai.config import load_settings
from tastyai.llm import get_chat_model


def main() -> None:
    settings = load_settings()
    secrets = (
        settings.openrouter_api_key.get_secret_value(),
        settings.langfuse_public_key.get_secret_value(),
        settings.langfuse_secret_key.get_secret_value(),
    )
    try:
        model = get_chat_model(
            "orchestrator",
            user_id="mati",
            tags=["smoke", "foundation"],
            settings=settings,
        )
        message = model.invoke("Reply with the single word pong.")
        content = message.content
        if not isinstance(content, str):
            content = str(content)
        print(content)
        model.tracing.flush()
    except Exception as exc:  # noqa: BLE001
        text = str(exc)
        for secret in secrets:
            if secret:
                text = text.replace(secret, "**********")
        print(text, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
