"""Append-only enrichment cache and the validated recipe catalog."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pandas as pd
from pydantic import ValidationError

from tastyai.enrichment.client import EnrichmentClient, EnrichmentParseError
from tastyai.enrichment.schema import RecipeEnrichment, enrichment_field_names
from tastyai.enrichment.validate import optional_minutes, validate_enrichment

TARGET_CATALOG_ROWS = 20_000
CATALOG_BAND_MIN = 18_000
CATALOG_BAND_MAX = 22_000


def catalog_progress(row_count: int) -> dict[str, Any]:
    """Say whether a catalog is inside the ~20k band, and why if it is not."""
    band_met = CATALOG_BAND_MIN <= row_count <= CATALOG_BAND_MAX
    band = f"{CATALOG_BAND_MIN}-{CATALOG_BAND_MAX}"
    if band_met:
        note = f"{row_count} validated rows are inside the ~20k band ({band})."
    else:
        note = (
            f"{row_count} validated rows are outside the ~20k band ({band}). "
            "Enrich more of the candidate pool, or review validator yield "
            "and document the shortfall."
        )
    return {
        "row_count": row_count,
        "target": TARGET_CATALOG_ROWS,
        "band_min": CATALOG_BAND_MIN,
        "band_max": CATALOG_BAND_MAX,
        "band_met": band_met,
        "note": note,
    }


def format_catalog_report(report: dict[str, Any]) -> str:
    return (
        f"Catalog rows: {report['row_count']}. "
        f"~20k band met: {report['band_met']}. "
        f"{report['note']}"
    )


def iter_cache_records(path: Path) -> Iterator[dict[str, Any]]:
    if not path.is_file():
        return
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            text = line.strip()
            if not text:
                continue
            try:
                record = json.loads(text)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict):
                yield record


def successful_enrichments(path: Path) -> dict[str, dict[str, Any]]:
    """Last successful record for each recipe_id. Failures do not erase a success."""
    found: dict[str, dict[str, Any]] = {}
    for record in iter_cache_records(path):
        recipe_id = record.get("recipe_id")
        if record.get("ok") is True and recipe_id:
            found[str(recipe_id)] = record
    return found


def successful_recipe_ids(path: Path) -> set[str]:
    return set(successful_enrichments(path))


def append_enrichment(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(record)
    payload.setdefault("cost_usd", None)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
        handle.flush()


def pending_candidates(
    candidates: pd.DataFrame,
    cache_path: Path,
    *,
    limit: int | None = None,
) -> pd.DataFrame:
    if candidates.empty or "recipe_id" not in candidates.columns:
        return candidates.iloc[0:0]
    done = successful_recipe_ids(cache_path)
    pending = candidates.loc[~candidates["recipe_id"].astype(str).isin(done)]
    if limit is not None:
        return pending.head(limit)
    return pending


def enrich_candidates(
    candidates: pd.DataFrame,
    cache_path: Path,
    client: EnrichmentClient,
    *,
    limit: int | None = None,
    model: str,
) -> list[str]:
    """Enrich recipes that do not already have a successful cache row."""
    pending = pending_candidates(candidates, cache_path, limit=limit)
    sent: list[str] = []
    for row in pending.to_dict(orient="records"):
        recipe_id = str(row["recipe_id"])
        sent.append(recipe_id)
        payload = {
            "title": "" if row.get("title") is None else str(row.get("title")),
            "ingredients": _list_field(row.get("ingredients")),
            "directions": _list_field(row.get("directions")),
        }
        try:
            enrichment = client.enrich(payload)
        except EnrichmentParseError as exc:
            append_enrichment(
                cache_path,
                {
                    "recipe_id": recipe_id,
                    "ok": False,
                    "model": model,
                    "cost_usd": client.last_cost_usd,
                    "enrichment": None,
                    "error": str(exc),
                },
            )
            continue
        append_enrichment(
            cache_path,
            {
                "recipe_id": recipe_id,
                "ok": True,
                "model": model,
                "cost_usd": client.last_cost_usd,
                "enrichment": enrichment.model_dump(),
                "error": None,
            },
        )
    return sent


def build_catalog(
    candidates: pd.DataFrame, cache_path: Path
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Join candidates to validated enrichments. Rejected parses stay out."""
    cached = successful_enrichments(cache_path)
    columns = list(candidates.columns)
    rows: list[dict[str, Any]] = []
    for candidate in candidates.to_dict(orient="records"):
        record = cached.get(str(candidate.get("recipe_id")))
        enrichment = _cached_enrichment(record)
        if enrichment is None:
            continue
        decision = validate_enrichment(
            enrichment,
            time_minutes_signal=optional_minutes(candidate.get("time_minutes_signal")),
        )
        if decision.enrichment is None:
            continue
        rows.append({**candidate, **decision.enrichment.model_dump()})
    frame = _catalog_frame(rows, columns)
    return frame, catalog_progress(len(frame))


def write_processed_catalog(
    candidates: pd.DataFrame,
    cache_path: Path,
    output_path: Path,
) -> dict[str, Any]:
    frame, report = build_catalog(candidates, cache_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(output_path, index=False)
    written = dict(report)
    written["output"] = str(output_path)
    return written


def _cached_enrichment(record: dict[str, Any] | None) -> RecipeEnrichment | None:
    if not record:
        return None
    payload = record.get("enrichment")
    if not isinstance(payload, dict):
        return None
    try:
        return RecipeEnrichment.model_validate(payload)
    except ValidationError:
        return None


def _list_field(value: object) -> list[object]:
    if isinstance(value, list):
        return value
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    if hasattr(value, "tolist"):
        converted = value.tolist()
        if isinstance(converted, list):
            return converted
    return []


def _catalog_frame(rows: list[dict[str, Any]], candidate_columns: list[str]) -> pd.DataFrame:
    columns = list(dict.fromkeys([*candidate_columns, *enrichment_field_names()]))
    if not rows:
        return pd.DataFrame(columns=columns)
    frame = pd.DataFrame(rows)
    for column in columns:
        if column not in frame.columns:
            frame[column] = pd.NA
    return frame.loc[:, columns].reset_index(drop=True)
