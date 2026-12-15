"""Batched, idempotent upsert of the recipe catalog."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from typing import Any

import pandas as pd

from tastyai.index.client import BATCH_SIZE, NAMESPACE
from tastyai.index.mapping import recipe_to_document


def ingest_frame(
    index: Any,
    frame: pd.DataFrame,
    *,
    limit: int | None = None,
    sleep: Callable[[float], None] = time.sleep,
    max_attempts: int = 6,
) -> int:
    """Upsert catalog rows in batches of at most 96. Repeat ids replace the same document."""
    rows = frame.iloc[:limit] if limit is not None else frame
    documents = [recipe_to_document(row) for row in rows.to_dict(orient="records")]
    upserted = 0
    for batch in _batches(documents, BATCH_SIZE):
        _upsert_batch(index, batch, sleep=sleep, max_attempts=max_attempts)
        upserted += len(batch)
    return upserted


def _batches(documents: list[dict[str, Any]], size: int) -> Iterator[list[dict[str, Any]]]:
    batch: list[dict[str, Any]] = []
    for document in documents:
        batch.append(document)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch


def _upsert_batch(
    index: Any,
    documents: list[dict[str, Any]],
    *,
    sleep: Callable[[float], None],
    max_attempts: int,
) -> None:
    delay = 1.0
    for attempt in range(max_attempts):
        try:
            index.documents.upsert(namespace=NAMESPACE, documents=documents)
            return
        except Exception as exc:
            if not _rate_limited(exc) or attempt == max_attempts - 1:
                raise
            sleep(delay)
            delay *= 2


def _rate_limited(exc: BaseException) -> bool:
    if getattr(exc, "status_code", None) == 429:
        return True
    return exc.__class__.__name__ in {"RateLimitError", "RateLimitException"}
