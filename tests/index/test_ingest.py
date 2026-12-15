import pandas as pd

from tastyai.index.client import BATCH_SIZE, NAMESPACE
from tastyai.index.ingest import ingest_frame


class RateLimited(Exception):
    status_code = 429


class Documents:
    def __init__(self, fail_first: bool = False) -> None:
        self.fail_first = fail_first
        self.attempts = 0
        self.batches: list[list[str]] = []

    def upsert(self, *, namespace: str, documents: list[dict]) -> None:
        assert namespace == NAMESPACE
        assert len(documents) <= BATCH_SIZE
        self.attempts += 1
        if self.fail_first and self.attempts == 1:
            raise RateLimited("slow down")
        self.batches.append([document["_id"] for document in documents])


def _frame(count: int) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "recipe_id": [f"r-{index:04d}" for index in range(count)],
            "clean_title": [f"Recipe {index}" for index in range(count)],
            "description": ["A simple dinner"] * count,
            "ingredients": [["chicken", "garlic"]] * count,
            "directions": [["Cook until done."]] * count,
            "total_time_minutes": [30] * count,
            "carbs_g": [8] * count,
            "calories_kcal": [250] * count,
            "cuisine": ["Italian"] * count,
            "meal_types": [["dinner"]] * count,
            "diet_tags": [["low-carb"]] * count,
        }
    )


def test_limit_batches_and_retries_429() -> None:
    documents = Documents(fail_first=True)
    sleeps: list[float] = []
    count = ingest_frame(
        type("Index", (), {"documents": documents})(),
        _frame(250),
        limit=200,
        sleep=sleeps.append,
    )
    upserted = [recipe_id for batch in documents.batches for recipe_id in batch]
    assert count == 200
    assert len(upserted) == 200
    assert documents.attempts == 4
    assert sleeps == [1.0]
    assert all(len(batch) <= BATCH_SIZE for batch in documents.batches)
    assert documents.batches[0] == [f"r-{index:04d}" for index in range(BATCH_SIZE)]
    assert upserted == [f"r-{index:04d}" for index in range(200)]


def test_repeat_ingest_uses_the_same_document_ids() -> None:
    first = Documents()
    second = Documents()
    frame = _frame(3)
    ingest_frame(type("Index", (), {"documents": first})(), frame, sleep=lambda _delay: None)
    ingest_frame(type("Index", (), {"documents": second})(), frame, sleep=lambda _delay: None)
    assert first.batches == second.batches == [["r-0000", "r-0001", "r-0002"]]
