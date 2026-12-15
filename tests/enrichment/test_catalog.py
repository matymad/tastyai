import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

from tastyai.config import PROJECT_ROOT
from tastyai.enrichment.catalog import (
    CATALOG_BAND_MAX,
    CATALOG_BAND_MIN,
    build_catalog,
    catalog_progress,
    format_catalog_report,
)
from tastyai.enrichment.schema import enrichment_field_names
from tests.enrichment.support import load_fixture

CANDIDATE_COLUMNS = (
    "recipe_id",
    "title",
    "ingredients",
    "directions",
    "ner",
    "link",
    "source",
    "time_minutes_signal",
    "high_carb_signal",
)


def test_catalog_progress_reports_the_20k_band() -> None:
    inside = catalog_progress(20_000)
    outside = catalog_progress(12)
    assert inside["band_met"] is True
    assert inside["row_count"] == 20_000
    assert inside["target"] == 20_000
    assert CATALOG_BAND_MIN <= 20_000 <= CATALOG_BAND_MAX
    assert outside["band_met"] is False
    assert "outside the ~20k band" in outside["note"]
    rendered = format_catalog_report(outside)
    assert "Catalog rows: 12" in rendered
    assert "band met: False" in rendered


def test_catalog_joins_validated_enrichments(tmp_path) -> None:
    candidates, cache = _midsize_fixture(tmp_path)
    frame, report = build_catalog(candidates, cache)
    output = tmp_path / "recipes.parquet"
    frame.to_parquet(output, index=False)
    loaded = pd.read_parquet(output)

    assert list(loaded.columns) == list(frame.columns)
    for column in (*CANDIDATE_COLUMNS, *enrichment_field_names()):
        assert column in loaded.columns
    assert len(loaded) == 17
    assert report["row_count"] == 17
    assert report["band_met"] is False

    kept = set(loaded["recipe_id"])
    assert "valid-00" in kept
    assert "invalid-00" not in kept
    assert "time-00" not in kept
    assert "macro-00" not in kept
    assert "signal-00" not in kept
    assert "missing-00" not in kept
    assert "failed-00" not in kept

    sample = loaded.loc[loaded["recipe_id"] == "valid-00"].iloc[0]
    assert sample["title"] == "Valid 0"
    assert sample["clean_title"] == "Valid 0 title"
    assert sample["cuisine"] == "italian"
    assert list(sample["diet_tags"]) == ["vegan"]
    assert sample["nutrition_provenance"] == "estimated"

    plain = loaded.loc[loaded["recipe_id"] == "plain-00"].iloc[0]
    assert pd.isna(plain["nutrition_provenance"])
    assert pd.isna(plain["calories_kcal"])


def test_enrich_help_exits_zero() -> None:
    script = PROJECT_ROOT / "scripts" / "enrich_recipes.py"
    completed = subprocess.run(
        [sys.executable, str(script), "--help"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0
    assert "--limit" in completed.stdout


def _load_script(path: Path):
    spec = importlib.util.spec_from_file_location("enrich_recipes_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_catalog_only_cli_prints_row_count(tmp_path, capsys) -> None:
    candidates, cache = _midsize_fixture(tmp_path)
    interim = tmp_path / "data" / "interim"
    interim.mkdir(parents=True)
    candidates.to_parquet(interim / "candidates.parquet", index=False)
    cache_text = cache.read_text(encoding="utf-8")
    (interim / "enrichment.jsonl").write_text(cache_text, encoding="utf-8")

    module = _load_script(PROJECT_ROOT / "scripts" / "enrich_recipes.py")
    report = module.main(["--catalog-only"], root=tmp_path)
    printed = capsys.readouterr().out
    assert report["row_count"] == 17
    assert "Catalog rows: 17" in printed
    assert "~20k band met: False" in printed
    assert (tmp_path / "data" / "processed" / "recipes.parquet").is_file()


def _midsize_fixture(tmp_path) -> tuple[pd.DataFrame, Path]:
    rows: list[dict[str, object]] = []
    records: list[dict[str, object]] = []

    def add(
        recipe_id: str,
        title: str,
        enrichment: dict | None,
        *,
        signal: int | None,
        ok: bool = True,
    ) -> None:
        rows.append(
            {
                "recipe_id": recipe_id,
                "title": title,
                "ingredients": ["1 onion", "2 tomatoes"],
                "directions": ["Cook until soft."],
                "ner": ["onion", "tomato"],
                "link": f"https://example.test/{recipe_id}",
                "source": "fixture",
                "time_minutes_signal": signal,
                "high_carb_signal": False,
            }
        )
        if enrichment is None and not ok:
            records.append(
                {
                    "recipe_id": recipe_id,
                    "ok": False,
                    "model": "qwen2.5:14b",
                    "cost_usd": 0,
                    "enrichment": None,
                    "error": "parse failure",
                }
            )
        elif enrichment is not None:
            records.append(
                {
                    "recipe_id": recipe_id,
                    "ok": True,
                    "model": "qwen2.5:14b",
                    "cost_usd": 0,
                    "enrichment": enrichment,
                    "error": None,
                }
            )

    base = load_fixture()
    for index in range(16):
        payload = dict(base)
        payload["clean_title"] = f"Valid {index} title"
        payload["diet_tags"] = ["vegan", "not-a-diet"]
        payload["cuisine"] = "italian"
        payload["total_time_minutes"] = 40
        add(f"valid-{index:02d}", f"Valid {index}", payload, signal=30)

    plain = dict(base)
    plain.update(
        {
            "clean_title": "Plain soup",
            "calories_kcal": None,
            "protein_g": None,
            "carbs_g": None,
            "fat_g": None,
            "total_time_minutes": 30,
        }
    )
    add("plain-00", "Plain", plain, signal=None)

    for index in range(5):
        payload = dict(base)
        payload["is_valid_recipe"] = False
        add(f"invalid-{index:02d}", f"Invalid {index}", payload, signal=30)
    for index in range(5):
        payload = dict(base)
        payload["total_time_minutes"] = 900
        add(f"time-{index:02d}", f"Time {index}", payload, signal=None)
    for index in range(5):
        payload = dict(base)
        payload["calories_kcal"] = 5000
        add(f"macro-{index:02d}", f"Macro {index}", payload, signal=30)
    for index in range(5):
        payload = dict(base)
        payload["total_time_minutes"] = 200
        add(f"signal-{index:02d}", f"Signal {index}", payload, signal=30)
    for index in range(4):
        add(f"failed-{index:02d}", f"Failed {index}", None, signal=30, ok=False)
    add("missing-00", "Missing", None, signal=30, ok=True)

    cache = tmp_path / "enrichment.jsonl"
    cache.write_text(
        "\n".join(json.dumps(record) for record in records) + "\n",
        encoding="utf-8",
    )
    return pd.DataFrame(rows), cache
