import json

import pandas as pd
import pytest
from langchain_openai import ChatOpenAI
from langchain_openai.chat_models.base import OpenAIConnectionError

from tastyai.config import DEFAULT_MODEL_ENRICHMENT, Settings
from tastyai.enrichment.catalog import enrich_candidates
from tastyai.enrichment.client import (
    EnrichmentClient,
    EnrichmentParseError,
    EnrichmentRequestError,
    OpenRouterEnrichmentModel,
    chat_model_kwargs,
)
from tastyai.llm import OPENROUTER_BASE_URL
from tests.enrichment.support import fixture_json
from tests.support import ENV_KEYS, TEST_VALUES


def _settings(tmp_path, monkeypatch, **env: str) -> Settings:
    for key in (*ENV_KEYS, "MODEL_ENRICHMENT", "ENRICHMENT_TRACING"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(f"{key}={value}" for key, value in TEST_VALUES.items()) + "\n",
        encoding="utf-8",
    )
    return Settings(_env_file=env_file)


def test_valid_json_parses_without_a_retry() -> None:
    calls = {"n": 0}

    def complete(messages: list[dict[str, str]]) -> str:
        calls["n"] += 1
        assert messages[1]["content"].count("UNIQUE_TITLE_XYZ") == 1
        return fixture_json()

    parsed = EnrichmentClient(complete).enrich(
        {"title": "UNIQUE_TITLE_XYZ", "ingredients": ["a"], "directions": ["b"]}
    )
    assert calls["n"] == 1
    assert parsed.clean_title == "Tomato Soup"


def test_chatty_response_retries_once_then_parses() -> None:
    calls = {"n": 0}

    def complete(messages: list[dict[str, str]]) -> str:
        calls["n"] += 1
        if calls["n"] == 1:
            return "Sure, this looks like a nice weeknight soup."
        return fixture_json()

    parsed = EnrichmentClient(complete).enrich(
        {"title": "Soup", "ingredients": ["a"], "directions": ["b"]}
    )
    assert calls["n"] == 2
    assert parsed.is_valid_recipe is True


def test_second_chatty_response_is_a_parse_failure() -> None:
    def complete(messages: list[dict[str, str]]) -> str:
        return "I would cook the onions until they soften."

    with pytest.raises(EnrichmentParseError):
        EnrichmentClient(complete).enrich(
            {"title": "Soup", "ingredients": ["a"], "directions": ["b"]}
        )


def test_model_override_uses_openrouter_json_mode(tmp_path, monkeypatch) -> None:
    settings = _settings(
        tmp_path, monkeypatch, MODEL_ENRICHMENT="google/gemini-2.0-flash-001"
    )
    assert settings.enrichment_model == "google/gemini-2.0-flash-001"
    kwargs = chat_model_kwargs(settings)
    assert kwargs["model"] == "google/gemini-2.0-flash-001"
    assert kwargs["base_url"] == OPENROUTER_BASE_URL
    assert kwargs["model_kwargs"]["response_format"] == {"type": "json_object"}
    assert kwargs["extra_body"] == {"usage": {"include": True}}
    assert kwargs["api_key"] is settings.openrouter_api_key
    model = ChatOpenAI(**kwargs)
    assert model.model_name == "google/gemini-2.0-flash-001"
    assert str(model.openai_api_base).rstrip("/") == OPENROUTER_BASE_URL


def test_connection_refused_names_openrouter(tmp_path, monkeypatch) -> None:
    settings = _settings(tmp_path, monkeypatch)

    class FakeChat:
        def __init__(self, **kwargs: object) -> None:
            return None

        def invoke(self, messages: list[dict[str, str]]) -> str:
            raise OpenAIConnectionError(
                message="Connection error.",
                request=type("Request", (), {"headers": {}})(),
            )

    monkeypatch.setattr("tastyai.enrichment.client.ChatOpenAI", FakeChat)
    monkeypatch.setattr(
        "tastyai.enrichment.client.Tracing",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("tracing")),
    )
    model = OpenRouterEnrichmentModel(settings, tracing_enabled=False)
    with pytest.raises(EnrichmentRequestError, match="openrouter.ai"):
        model.complete([{"role": "user", "content": "hi"}])


def test_tracing_off_does_not_construct_langfuse(tmp_path, monkeypatch) -> None:
    settings = _settings(tmp_path, monkeypatch)

    def boom(*args: object, **kwargs: object) -> object:
        raise AssertionError("Langfuse tracing was constructed")

    captured: dict[str, object] = {}

    class FakeChat:
        def __init__(self, **kwargs: object) -> None:
            captured.update(kwargs)

    monkeypatch.setattr("tastyai.enrichment.client.Tracing", boom)
    monkeypatch.setattr("tastyai.enrichment.client.ChatOpenAI", FakeChat)
    model = OpenRouterEnrichmentModel(settings, tracing_enabled=False)
    assert model.tracing_enabled is False
    assert "callbacks" not in captured
    assert captured["model"] == DEFAULT_MODEL_ENRICHMENT
    assert captured["base_url"] == OPENROUTER_BASE_URL
    assert captured["extra_body"] == {"usage": {"include": True}}


def test_tracing_on_sets_enrichment_tag_and_session(tmp_path, monkeypatch) -> None:
    settings = _settings(tmp_path, monkeypatch)
    captured: dict[str, object] = {}

    class FakeTracing:
        def __init__(self, settings: Settings) -> None:
            self.handler = "handler"

    class FakeChat:
        def __init__(self, **kwargs: object) -> None:
            captured.update(kwargs)

    monkeypatch.setattr("tastyai.enrichment.client.Tracing", FakeTracing)
    monkeypatch.setattr("tastyai.enrichment.client.ChatOpenAI", FakeChat)
    model = OpenRouterEnrichmentModel(settings, tracing_enabled=True)
    assert model.tracing_enabled is True
    metadata = captured["metadata"]
    assert isinstance(metadata, dict)
    assert metadata["langfuse_tags"] == ["enrichment"]
    assert metadata["langfuse_session_id"] == "enrichment"
    assert captured["callbacks"] == ["handler"]
    assert captured["base_url"] == OPENROUTER_BASE_URL


def test_openrouter_cost_is_recorded_on_the_cache(tmp_path, monkeypatch) -> None:
    settings = _settings(tmp_path, monkeypatch)

    class FakeMessage:
        def __init__(self) -> None:
            self.content = fixture_json()
            self.response_metadata = {"usage": {"cost": 0.25}}

    class FakeChat:
        def __init__(self, **kwargs: object) -> None:
            return None

        def invoke(self, messages: list[dict[str, str]]) -> FakeMessage:
            return FakeMessage()

    monkeypatch.setattr(
        "tastyai.enrichment.client.Tracing",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("tracing")),
    )
    monkeypatch.setattr("tastyai.enrichment.client.ChatOpenAI", FakeChat)
    model = OpenRouterEnrichmentModel(settings, tracing_enabled=False)
    cache = tmp_path / "enrichment.jsonl"
    sent = enrich_candidates(
        pd.DataFrame(
            [
                {
                    "recipe_id": "a",
                    "title": "Alpha",
                    "ingredients": ["a"],
                    "directions": ["a"],
                }
            ]
        ),
        cache,
        EnrichmentClient(model.complete, cost_usd=lambda: model.last_cost_usd),
        model=settings.enrichment_model,
    )
    assert sent == ["a"]
    assert model.last_cost_usd == 0.25
    record = json.loads(cache.read_text(encoding="utf-8"))
    assert record["cost_usd"] == 0.25
    assert record["model"] == DEFAULT_MODEL_ENRICHMENT
    assert record["ok"] is True
