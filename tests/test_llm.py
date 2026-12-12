import pytest

from tastyai.llm import OPENROUTER_BASE_URL, ChatModelUnavailableError, get_chat_model


@pytest.mark.parametrize(
    ("role", "model_id", "temperature"),
    [
        ("orchestrator", "openai/gpt-4o-mini", 0.3),
        ("search", "google/gemini-2.5-flash-lite", 0.0),
        ("judge", "google/gemini-3.1-flash-lite", 0.0),
    ],
)
def test_factory_configures_openrouter_model(settings, role, model_id, temperature) -> None:
    model = get_chat_model(role, settings=settings)
    assert model.model_name == model_id
    assert model.temperature == temperature
    model_key = model.openai_api_key.get_secret_value()
    configured_key = settings.openrouter_api_key.get_secret_value()
    if model_key != configured_key:
        raise AssertionError("chat model is not using the configured OpenRouter key")
    assert str(model.openai_api_base).rstrip("/") == OPENROUTER_BASE_URL
    assert model.callbacks[0] is model.tracing.handler


def test_image_role_has_no_chat_model(settings) -> None:
    with pytest.raises(ChatModelUnavailableError, match="registry entry only"):
        get_chat_model("image", settings=settings)
