from pathlib import Path

import numpy as np
import pandas as pd

from tastyai.data.cleanup import iter_reject_examples

LENGTH_COLUMNS = ("title", "ingredients", "directions")
PERCENTILES = (0, 25, 50, 75, 90, 95, 99, 100)
REJECT_EXAMPLE_LIMIT = 20


def profile_frame(frame: pd.DataFrame) -> dict[str, object]:
    return _summarize([frame])


def profile_paths(paths: list[Path]) -> dict[str, object]:
    return _summarize(pd.read_parquet(path) for path in paths)


def _summarize(frames) -> dict[str, object]:
    row_count = 0
    columns: list[str] = []
    empty_counts: dict[str, int] = {}
    source_counts: dict[str, int] = {}
    length_parts: dict[str, list[np.ndarray]] = {name: [] for name in LENGTH_COLUMNS}
    seen_titles: set[str] = set()
    duplicate_titles: set[str] = set()
    rejects: list[dict[str, object]] = []

    for frame in frames:
        row_count += len(frame)
        for column in frame.columns:
            if column not in empty_counts:
                columns.append(str(column))
                empty_counts[str(column)] = 0
            empty_counts[str(column)] += int(_empty_mask(frame[column]).sum())
        if "source" in frame.columns:
            counts = frame["source"].fillna("(missing)").astype(str).value_counts()
            for source, count in counts.items():
                source_counts[str(source)] = source_counts.get(str(source), 0) + int(count)
        for name in LENGTH_COLUMNS:
            if name in frame.columns:
                length_parts[name].append(_lengths(frame[name]))
            else:
                length_parts[name].append(np.zeros(len(frame), dtype=np.int32))
        if "title" in frame.columns:
            for title in frame["title"].fillna("").astype(str).str.strip():
                if not title:
                    continue
                if title in seen_titles:
                    duplicate_titles.add(title)
                else:
                    seen_titles.add(title)
        if len(rejects) < REJECT_EXAMPLE_LIMIT:
            rejects.extend(
                iter_reject_examples(frame, limit=REJECT_EXAMPLE_LIMIT - len(rejects))
            )

    rates = {
        column: (empty_counts[column] / row_count if row_count else 0.0) for column in columns
    }
    return {
        "row_count": row_count,
        "null_empty_rates": rates,
        "source_counts": source_counts,
        "length_stats": {
            name: _length_stats(np.concatenate(parts) if parts else np.array([], dtype=np.int32))
            for name, parts in length_parts.items()
        },
        "duplicate_title_count": len(duplicate_titles),
        "reject_examples": rejects,
    }


def _lengths(series: pd.Series) -> np.ndarray:
    return series.fillna("").astype(str).str.len().to_numpy(dtype=np.int32)


def _length_stats(lengths: np.ndarray) -> dict[str, object]:
    if lengths.size == 0:
        percentiles = {str(percentile): 0.0 for percentile in PERCENTILES}
        return {"min": 0.0, "max": 0.0, "mean": 0.0, "percentiles": percentiles}
    percentile_values = np.percentile(lengths, PERCENTILES)
    return {
        "min": float(np.min(lengths)),
        "max": float(np.max(lengths)),
        "mean": float(np.mean(lengths)),
        "percentiles": {
            str(percentile): float(value)
            for percentile, value in zip(PERCENTILES, percentile_values, strict=True)
        },
    }


def _empty_mask(series: pd.Series) -> pd.Series:
    missing = series.isna()
    if series.dtype != object:
        return missing
    blanks = series.map(lambda value: isinstance(value, str) and value.strip() == "")
    return missing | blanks.fillna(False)
