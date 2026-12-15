import logging
from pathlib import Path

import pytest

from tastyai.config import Settings
from tastyai.index.client import (
    EMBED_MODEL,
    SEARCH_TEXT_FIELD,
    ensure_index,
    open_index,
)
from tests.support import ENV_KEYS, TEST_VALUES

SECRET = "pinecone-live-secret"


class Missing(Exception):
    status_code = 404


class Indexes:
    def __init__(self, description: object | None) -> None:
        self.description = description
        self.created: dict | None = None
        self.deleted = False

    def describe(self, name: str) -> object:
        if self.deleted or self.description is None:
            raise Missing(name)
        return self.description

    def delete(self, name: str) -> None:
        self.deleted = True

    def create(self, *, name: str, schema: dict) -> None:
        self.created = {"name": name, "schema": schema}


class FakePinecone:
    def __init__(self, api_key: str, indexes: Indexes) -> None:
        self.api_key = api_key
        self.indexes = indexes
        self.opened: list[tuple[str, str]] = []

    def index(self, name: str = "", *, host: str = "", **_kwargs: object) -> object:
        self.opened.append((name, host))
        return {"name": name, "host": host}


def _settings(tmp_path, monkeypatch, **extra: str) -> Settings:
    for key in (*ENV_KEYS, "PINECONE_API_KEY", "PINECONE_INDEX", "PINECONE_HOST"):
        monkeypatch.delenv(key, raising=False)
    lines = [f"{key}={value}" for key, value in TEST_VALUES.items()]
    lines.append(f"PINECONE_API_KEY={SECRET}")
    for key, value in extra.items():
        lines.append(f"{key}={value}")
    env_file = tmp_path / ".env"
    env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return Settings(_env_file=env_file)


def _factory(indexes: Indexes):
    created: list[FakePinecone] = []

    def factory(api_key: str) -> FakePinecone:
        client = FakePinecone(api_key, indexes)
        created.append(client)
        return client

    return factory, created


def _compatible() -> dict:
    return {
        "schema": {
            "fields": {
                SEARCH_TEXT_FIELD: {
                    "type": "string",
                    "embed": {"model": EMBED_MODEL},
                }
            }
        }
    }


def test_missing_index_is_created_with_integrated_model(tmp_path, monkeypatch) -> None:
    indexes = Indexes(None)
    factory, created = _factory(indexes)
    settings = _settings(tmp_path, monkeypatch)
    open_index(settings, pinecone_factory=factory, sleep=lambda _delay: None)
    client = created[0]
    assert client.api_key == SECRET
    assert indexes.deleted is False
    assert indexes.created is not None
    assert indexes.created["name"] == "tastyai-recipes"
    field = indexes.created["schema"]["fields"][SEARCH_TEXT_FIELD]
    assert field["embed"]["model"] == EMBED_MODEL
    assert client.opened == [("tastyai-recipes", "")]


def test_compatible_index_is_reused(tmp_path, monkeypatch) -> None:
    indexes = Indexes(_compatible())
    factory, created = _factory(indexes)
    settings = _settings(tmp_path, monkeypatch)
    open_index(settings, pinecone_factory=factory, sleep=lambda _delay: None)
    assert indexes.created is None
    assert indexes.deleted is False
    assert created[0].opened == [("tastyai-recipes", "")]


def test_incompatible_index_is_recreated(tmp_path, monkeypatch) -> None:
    indexes = Indexes(
        {
            "schema": {
                "fields": {
                    "chunk_text": {"embed": {"model": "other-model"}},
                }
            }
        }
    )
    factory, _created = _factory(indexes)
    settings = _settings(tmp_path, monkeypatch, PINECONE_INDEX="custom-recipes")
    open_index(settings, pinecone_factory=factory, sleep=lambda _delay: None)
    assert indexes.deleted is True
    assert indexes.created is not None
    assert indexes.created["name"] == "custom-recipes"
    assert indexes.created["schema"]["fields"][SEARCH_TEXT_FIELD]["embed"]["model"] == EMBED_MODEL


def test_host_override_is_used_for_the_data_plane(tmp_path, monkeypatch) -> None:
    indexes = Indexes(_compatible())
    factory, created = _factory(indexes)
    settings = _settings(tmp_path, monkeypatch, PINECONE_HOST="https://recipes.example.test")
    open_index(settings, pinecone_factory=factory, sleep=lambda _delay: None)
    assert created[0].opened == [("", "https://recipes.example.test")]


def test_open_index_does_not_log_the_api_key(tmp_path, monkeypatch, caplog: pytest.LogCaptureFixture) -> None:
    indexes = Indexes(_compatible())
    factory, _created = _factory(indexes)
    settings = _settings(tmp_path, monkeypatch)
    with caplog.at_level(logging.DEBUG):
        open_index(settings, pinecone_factory=factory, sleep=lambda _delay: None)
    assert SECRET not in caplog.text


def test_index_package_does_not_reference_langfuse() -> None:
    root = Path("src/tastyai/index")
    for path in root.glob("*.py"):
        text = path.read_text(encoding="utf-8").lower()
        assert "langfuse" not in text


def test_ensure_index_waits_until_delete_finishes() -> None:
    indexes = Indexes({"schema": {"fields": {}}})
    sleeps: list[float] = []

    def describe(name: str) -> object:
        if indexes.deleted and not sleeps:
            return {"schema": {"fields": {}}}
        if indexes.deleted:
            raise Missing(name)
        return indexes.description

    indexes.describe = describe  # type: ignore[method-assign]
    ensure_index(type("PC", (), {"indexes": indexes})(), "tastyai-recipes", sleep=sleeps.append)
    assert sleeps == [0.5]
    assert indexes.created is not None
