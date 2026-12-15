import logging
from io import StringIO

import pytest
from pydantic import ValidationError

from tastyai.config import (
    DEFAULT_MODEL_ENRICHMENT,
    DEFAULT_MODEL_SEARCH,
    MODEL_REGISTRY,
    Settings,
)
from tests.support import ENV_KEYS, TEST_VALUES


def _assert_test_settings(settings: Settings) -> None:
    expected = {
        "openrouter_api_key": TEST_VALUES["OPENROUTER_API_KEY"],
        "langfuse_public_key": TEST_VALUES["LANGFUSE_PUBLIC_KEY"],
        "langfuse_secret_key": TEST_VALUES["LANGFUSE_SECRET_KEY"],
    }
    for field, expected_value in expected.items():
        actual = getattr(settings, field).get_secret_value()
        if actual != expected_value:
            raise AssertionError(f"{field} was not loaded from the test configuration")
    if settings.langfuse_base_url != TEST_VALUES["LANGFUSE_BASE_URL"]:
        raise AssertionError(
            "langfuse_base_url was not loaded from the test configuration"
        )


def test_settings_load_from_dotenv(settings: Settings) -> None:
    _assert_test_settings(settings)


def test_settings_load_from_environment(tmp_path, monkeypatch) -> None:
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    for key, value in TEST_VALUES.items():
        monkeypatch.setenv(key, value)
    empty_env = tmp_path / "empty.env"
    empty_env.write_text("", encoding="utf-8")
    _assert_test_settings(Settings(_env_file=empty_env))


@pytest.mark.parametrize("missing", ENV_KEYS)
def test_settings_fail_when_a_variable_is_missing(tmp_path, monkeypatch, missing: str) -> None:
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    env_file = tmp_path / ".env"
    lines = [f"{key}={value}" for key, value in TEST_VALUES.items() if key != missing]
    env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=env_file)
    assert missing.lower() in str(exc_info.value).lower()


def test_settings_mask_api_keys(settings: Settings) -> None:
    rendered = f"{settings}\n{settings!r}"
    buffer = StringIO()
    handler = logging.StreamHandler(buffer)
    logger = logging.getLogger("tastyai.test.config")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        logger.info("%s", settings)
        logger.info("%r", settings)
        rendered = f"{rendered}\n{buffer.getvalue()}"
    finally:
        logger.removeHandler(handler)
    assert "**********" in rendered
    for key in (
        "OPENROUTER_API_KEY",
        "LANGFUSE_PUBLIC_KEY",
        "LANGFUSE_SECRET_KEY",
    ):
        if TEST_VALUES[key] in rendered:
            raise AssertionError(f"{key} was visible in the settings output")


def test_enrichment_settings_default_and_model_override(tmp_path, monkeypatch) -> None:
    for key in (*ENV_KEYS, "MODEL_ENRICHMENT", "ENRICHMENT_TRACING"):
        monkeypatch.delenv(key, raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(f"{key}={value}" for key, value in TEST_VALUES.items()) + "\n",
        encoding="utf-8",
    )
    defaults = Settings(_env_file=env_file)
    assert defaults.enrichment_model == "google/gemini-2.5-flash-lite"
    assert defaults.enrichment_model == DEFAULT_MODEL_ENRICHMENT
    assert defaults.enrichment_tracing is False

    blank = tmp_path / "blank.env"
    blank.write_text(
        env_file.read_text(encoding="utf-8") + "MODEL_ENRICHMENT=\n",
        encoding="utf-8",
    )
    assert Settings(_env_file=blank).enrichment_model == DEFAULT_MODEL_ENRICHMENT

    monkeypatch.setenv("MODEL_ENRICHMENT", "google/gemini-2.0-flash-001")
    overridden = Settings(_env_file=env_file)
    assert overridden.enrichment_model == "google/gemini-2.0-flash-001"


def test_search_model_defaults_and_override(tmp_path, monkeypatch) -> None:
    for key in (*ENV_KEYS, "MODEL_SEARCH"):
        monkeypatch.delenv(key, raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(f"{key}={value}" for key, value in TEST_VALUES.items()) + "\n",
        encoding="utf-8",
    )
    assert Settings(_env_file=env_file).search_model == DEFAULT_MODEL_SEARCH

    blank = tmp_path / "blank.env"
    blank.write_text(
        env_file.read_text(encoding="utf-8") + "MODEL_SEARCH=\n",
        encoding="utf-8",
    )
    assert Settings(_env_file=blank).search_model == DEFAULT_MODEL_SEARCH

    monkeypatch.setenv("MODEL_SEARCH", "google/gemini-2.5-flash")
    assert Settings(_env_file=env_file).search_model == "google/gemini-2.5-flash"


def test_model_registry_roles() -> None:
    assert MODEL_REGISTRY["orchestrator"] == {
        "model_id": "openai/gpt-4o-mini",
        "temperature": 0.3,
    }
    assert MODEL_REGISTRY["search"] == {
        "model_id": "google/gemini-2.5-flash-lite",
        "temperature": 0.0,
    }
    assert MODEL_REGISTRY["judge"] == {
        "model_id": "google/gemini-3.1-flash-lite",
        "temperature": 0.0,
    }
    assert MODEL_REGISTRY["image"] == {
        "model_id": "google/gemini-3.1-flash-lite-image",
    }
    assert "temperature" not in MODEL_REGISTRY["image"]
