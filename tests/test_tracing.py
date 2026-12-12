from tastyai.llm import get_chat_model
from tastyai.tracing import Tracing


def test_tracing_is_configured_from_settings_and_masks_secrets(settings) -> None:
    tracing = Tracing(settings)
    assert tracing.public_key == settings.langfuse_public_key
    assert tracing.secret_key == settings.langfuse_secret_key
    assert tracing.base_url == settings.langfuse_base_url
    assert tracing.client._base_url == settings.langfuse_base_url.rstrip("/")
    assert tracing.handler._langfuse_client._base_url == tracing.client._base_url
    rendered = f"{tracing}\n{tracing!r}"
    assert "**********" in rendered
    secrets = (
        settings.openrouter_api_key.get_secret_value(),
        settings.langfuse_public_key.get_secret_value(),
        settings.langfuse_secret_key.get_secret_value(),
    )
    if any(secret and secret in rendered for secret in secrets):
        raise AssertionError("API key was visible in the tracing output")


def test_call_metadata_records_user_and_tags(settings) -> None:
    tags = ["smoke", "foundation"]
    tracing = Tracing(settings)
    metadata = tracing.metadata_for_call(user_id="mati", tags=tags)
    assert metadata == {
        "langfuse_user_id": "mati",
        "langfuse_tags": tags,
    }
    model = get_chat_model(
        "orchestrator",
        user_id="mati",
        tags=tags,
        settings=settings,
    )
    assert model.metadata["langfuse_user_id"] == "mati"
    assert model.metadata["langfuse_tags"] == tags
