import logging
from io import StringIO

import pytest

from tastyai.config import DEFAULT_PINECONE_INDEX, Settings
from tastyai.index.client import PineconeConfigError, require_pinecone_api_key
from tests.support import ENV_KEYS, TEST_VALUES

PINECONE_KEY = "pinecone-secret-value"


def _settings(tmp_path, monkeypatch, extra: dict[str, str] | None = None) -> Settings:
    for key in (*ENV_KEYS, "PINECONE_API_KEY", "PINECONE_INDEX", "PINECONE_HOST"):
        monkeypatch.delenv(key, raising=False)
    lines = [f"{key}={value}" for key, value in TEST_VALUES.items()]
    for key, value in (extra or {}).items():
        lines.append(f"{key}={value}")
    env_file = tmp_path / ".env"
    env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return Settings(_env_file=env_file)


def test_pinecone_key_is_masked_and_defaults_apply(tmp_path, monkeypatch) -> None:
    settings = _settings(tmp_path, monkeypatch, {"PINECONE_API_KEY": PINECONE_KEY})
    assert settings.pinecone_api_key is not None
    assert settings.pinecone_api_key.get_secret_value() == PINECONE_KEY
    assert settings.pinecone_index == DEFAULT_PINECONE_INDEX
    assert settings.pinecone_host is None

    buffer = StringIO()
    handler = logging.StreamHandler(buffer)
    logger = logging.getLogger("tastyai.test.index.config")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        rendered = f"{settings}\n{settings!r}"
        logger.info("%s", settings)
        logger.info("%r", settings)
        rendered = f"{rendered}\n{buffer.getvalue()}"
    finally:
        logger.removeHandler(handler)
    assert "**********" in rendered
    assert PINECONE_KEY not in rendered


def test_pinecone_index_and_host_overrides(tmp_path, monkeypatch) -> None:
    settings = _settings(
        tmp_path,
        monkeypatch,
        {
            "PINECONE_API_KEY": PINECONE_KEY,
            "PINECONE_INDEX": "custom-recipes",
            "PINECONE_HOST": "https://index.example.test",
        },
    )
    assert settings.pinecone_index == "custom-recipes"
    assert settings.pinecone_host == "https://index.example.test"


def test_blank_pinecone_overrides_use_defaults(tmp_path, monkeypatch) -> None:
    settings = _settings(
        tmp_path,
        monkeypatch,
        {"PINECONE_API_KEY": "  ", "PINECONE_INDEX": "  ", "PINECONE_HOST": "  "},
    )
    assert settings.pinecone_api_key is None
    assert settings.pinecone_index == DEFAULT_PINECONE_INDEX
    assert settings.pinecone_host is None


def test_missing_pinecone_key_names_the_variable(tmp_path, monkeypatch) -> None:
    settings = _settings(tmp_path, monkeypatch)
    with pytest.raises(PineconeConfigError, match="PINECONE_API_KEY"):
        require_pinecone_api_key(settings)
