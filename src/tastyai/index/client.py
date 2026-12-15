"""Pinecone Documents API client for the recipe index."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

from pinecone import NotFoundException, Pinecone, SchemaBuilder

from tastyai.config import DEFAULT_PINECONE_INDEX, Settings

logger = logging.getLogger(__name__)

EMBED_MODEL = "llama-text-embed-v2"
SEARCH_TEXT_FIELD = "search_text"
NAMESPACE = "recipes"
BATCH_SIZE = 96


class PineconeConfigError(RuntimeError):
    """Raised when Pinecone settings are missing or the index cannot be prepared."""


def require_pinecone_api_key(settings: Settings) -> str:
    """Return the Pinecone key, or fail with a message that names the variable."""
    key = settings.pinecone_api_key
    if key is None or not key.get_secret_value().strip():
        raise PineconeConfigError("PINECONE_API_KEY is not set")
    return key.get_secret_value()


def index_name(settings: Settings) -> str:
    name = (settings.pinecone_index or "").strip()
    return name or DEFAULT_PINECONE_INDEX


def recipe_schema() -> dict[str, Any]:
    return (
        SchemaBuilder()
        .add_string_field(SEARCH_TEXT_FIELD, embed={"model": EMBED_MODEL})
        .build()
    )


def ensure_index(
    pc: Pinecone,
    name: str,
    *,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Create or reuse `name`. Recreate only when the embed mapping does not match."""
    current = _describe(pc, name)
    if current is not None and mapping_compatible(current):
        logger.info("Reusing Pinecone index %s", name)
        return
    if current is not None:
        logger.info("Recreating Pinecone index %s because the embed mapping differs", name)
        pc.indexes.delete(name)
        _wait_until_gone(pc, name, sleep)
    else:
        logger.info("Creating Pinecone index %s", name)
    pc.indexes.create(name=name, schema=recipe_schema())


def open_index(
    settings: Settings,
    *,
    pinecone_factory: Callable[..., Pinecone] = Pinecone,
    sleep: Callable[[float], None] = time.sleep,
) -> Any:
    """Open the data-plane index, creating it when needed. Never logs the API key."""
    api_key = require_pinecone_api_key(settings)
    pc = pinecone_factory(api_key=api_key)
    name = index_name(settings)
    ensure_index(pc, name, sleep=sleep)
    host = (settings.pinecone_host or "").strip()
    if host:
        return pc.index(host=host)
    return pc.index(name=name)


def mapping_compatible(description: object) -> bool:
    """True when `search_text` is embedded with `llama-text-embed-v2`."""
    field = _schema_fields(description).get(SEARCH_TEXT_FIELD)
    embed = _lookup(field, "embed")
    return _lookup(embed, "model") == EMBED_MODEL


def _describe(pc: Pinecone, name: str) -> object | None:
    try:
        return pc.indexes.describe(name)
    except Exception as exc:
        if _missing_index(exc):
            return None
        raise


def _wait_until_gone(
    pc: Pinecone,
    name: str,
    sleep: Callable[[float], None],
    attempts: int = 20,
) -> None:
    for _ in range(attempts):
        if _describe(pc, name) is None:
            return
        sleep(0.5)
    raise PineconeConfigError(f"Index {name} still exists after delete")


def _missing_index(exc: BaseException) -> bool:
    if isinstance(exc, NotFoundException):
        return True
    return getattr(exc, "status_code", None) == 404


def _schema_fields(description: object) -> dict[str, Any]:
    schema = _lookup(description, "schema")
    fields = _lookup(schema, "fields")
    if isinstance(fields, dict):
        return fields
    return {}


def _lookup(value: object, key: str) -> object:
    if value is None:
        return None
    if isinstance(value, dict):
        return value.get(key)
    return getattr(value, key, None)
