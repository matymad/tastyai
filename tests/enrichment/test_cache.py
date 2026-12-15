import json

import pandas as pd

from tastyai.enrichment.catalog import enrich_candidates, iter_cache_records
from tastyai.enrichment.client import EnrichmentClient
from tests.enrichment.support import fixture_json


def _candidates() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"recipe_id": "a", "title": "Alpha", "ingredients": ["a"], "directions": ["a"]},
            {"recipe_id": "b", "title": "Beta", "ingredients": ["b"], "directions": ["b"]},
            {"recipe_id": "c", "title": "Gamma", "ingredients": ["c"], "directions": ["c"]},
            {"recipe_id": "d", "title": "Delta", "ingredients": ["d"], "directions": ["d"]},
        ]
    )


def test_resume_skips_successes_and_appends(tmp_path) -> None:
    cache = tmp_path / "enrichment.jsonl"
    cache.write_text(
        "\n".join(
            json.dumps(
                {
                    "recipe_id": recipe_id,
                    "ok": True,
                    "model": "google/gemini-2.5-flash-lite",
                    "cost_usd": 0,
                    "enrichment": json.loads(fixture_json(clean_title=recipe_id)),
                    "error": None,
                }
            )
            for recipe_id in ("a", "b")
        )
        + "\n",
        encoding="utf-8",
    )
    before = cache.read_bytes()
    seen: list[str] = []

    def complete(messages: list[dict[str, str]]) -> str:
        user = messages[1]["content"]
        for title in ("Alpha", "Beta", "Gamma", "Delta"):
            if title in user:
                seen.append(title)
        return fixture_json()

    sent = enrich_candidates(
        _candidates(),
        cache,
        EnrichmentClient(complete),
        model="google/gemini-2.5-flash-lite",
    )
    assert sent == ["c", "d"]
    assert seen == ["Gamma", "Delta"]
    updated = cache.read_bytes()
    assert updated.startswith(before)
    records = list(iter_cache_records(cache))
    assert [record["recipe_id"] for record in records] == ["a", "b", "c", "d"]
    assert records[0]["cost_usd"] == 0
    assert records[2]["cost_usd"] is None
    assert records[2]["ok"] is True


def test_parse_failure_is_recorded_and_batch_continues(tmp_path) -> None:
    cache = tmp_path / "enrichment.jsonl"
    calls = {"n": 0}

    def complete(messages: list[dict[str, str]]) -> str:
        calls["n"] += 1
        if "Alpha" in messages[1]["content"]:
            return "Not JSON, just a chatty note about soup."
        return fixture_json(clean_title="Beta soup")

    sent = enrich_candidates(
        _candidates().head(2),
        cache,
        EnrichmentClient(complete),
        model="google/gemini-2.5-flash-lite",
    )
    assert sent == ["a", "b"]
    assert calls["n"] == 3
    records = list(iter_cache_records(cache))
    assert [record["ok"] for record in records] == [False, True]
    assert records[0]["cost_usd"] is None
    assert records[1]["enrichment"]["clean_title"] == "Beta soup"

    def complete_again(messages: list[dict[str, str]]) -> str:
        assert "Alpha" in messages[1]["content"]
        assert "Beta" not in messages[1]["content"]
        return fixture_json(clean_title="Alpha soup")

    resent = enrich_candidates(
        _candidates().head(2),
        cache,
        EnrichmentClient(complete_again),
        model="google/gemini-2.5-flash-lite",
    )
    assert resent == ["a"]
    records = list(iter_cache_records(cache))
    assert len(records) == 3
    assert records[2]["ok"] is True
