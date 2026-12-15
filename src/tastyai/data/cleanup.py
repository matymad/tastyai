import hashlib
import json
from pathlib import Path

import ftfy
import numpy as np
import pandas as pd

from tastyai.data.keywords import DEMO_KEYWORD_GROUPS, matches_keywords

DEFAULT_PREFILTER_CAP = 60_000
JUNK_TITLE = "x"
JUNK_DIRECTIONS = "Double recipe for more chicken."
MIN_TITLE_LENGTH = 3
MAX_TITLE_LENGTH = 100

CATALOG_COLUMNS = (
    "recipe_id",
    "title",
    "ingredients",
    "directions",
    "ner",
    "link",
    "source",
)


def cleanup_frame(
    frame: pd.DataFrame,
    max_rows: int | None = DEFAULT_PREFILTER_CAP,
) -> pd.DataFrame:
    """Parse list fields, drop junk, and cap how many recipes stay in the prefilter."""
    if frame.empty:
        return _empty_frame()

    titles_raw = _column(frame, "title").tolist()
    ingredients_raw = _column(frame, "ingredients").tolist()
    directions_raw = _column(frame, "directions").tolist()
    titles = [_clean_title(value) for value in titles_raw]
    length_ok = _title_length_mask(titles)
    kept_positions = [
        index
        for index, title in enumerate(titles)
        if title is not None and title != JUNK_TITLE and bool(length_ok[index])
    ]
    if not kept_positions:
        return _empty_frame()

    parsed_ingredients: list[list[str]] = []
    parsed_directions: list[list[str]] = []
    selected: list[int] = []
    for index in kept_positions:
        ingredients = _parse_string_list(ingredients_raw[index])
        directions = _parse_directions(directions_raw[index])
        if ingredients is None or directions is None:
            continue
        selected.append(index)
        parsed_ingredients.append(ingredients)
        parsed_directions.append(directions)
    if not selected:
        return _empty_frame()

    kept = frame.iloc[selected].copy()
    kept["title"] = [ftfy.fix_text(titles[index]) for index in selected]
    kept["ingredients"] = [
        [ftfy.fix_text(item) for item in ingredients] for ingredients in parsed_ingredients
    ]
    kept["directions"] = [
        [ftfy.fix_text(item) for item in directions] for directions in parsed_directions
    ]
    ner_values = _column(kept, "ner", "NER")
    kept["ner"] = [_parse_ner(value) for value in ner_values]
    kept["link"] = _column(kept, "link").fillna("").astype(str).to_numpy()
    kept["source"] = _column(kept, "source").fillna("").astype(str).to_numpy()
    kept = kept.reset_index(drop=True)
    if max_rows is not None:
        kept = cap_frame(kept, max_rows)
    kept["recipe_id"] = [
        _recipe_id(title, link, ingredients)
        for title, link, ingredients in zip(
            kept["title"],
            kept["link"],
            kept["ingredients"],
            strict=True,
        )
    ]
    return kept.loc[:, list(CATALOG_COLUMNS)].reset_index(drop=True)


def cap_frame(frame: pd.DataFrame, max_rows: int) -> pd.DataFrame:
    if len(frame) <= max_rows:
        return frame.reset_index(drop=True)
    forced: list[object] = []
    for group in DEMO_KEYWORD_GROUPS:
        hits = frame.index[matches_keywords(frame, group)]
        for label in hits:
            if label not in forced:
                forced.append(label)
            break
    forced = forced[:max_rows]
    if len(forced) >= max_rows:
        return frame.loc[forced].reset_index(drop=True)
    remaining = frame.drop(index=forced)
    filler = remaining.head(max_rows - len(forced))
    return pd.concat([frame.loc[forced], filler], ignore_index=True)


def prefilter_paths(paths: list[Path], max_rows: int = DEFAULT_PREFILTER_CAP) -> pd.DataFrame:
    if not paths:
        return _empty_frame()
    per_shard = max(1, -(-max_rows // len(paths)))
    forced_parts: list[pd.DataFrame] = []
    filler_parts: list[pd.DataFrame] = []
    for path in paths:
        cleaned = cleanup_frame(pd.read_parquet(path), max_rows=None)
        if cleaned.empty:
            continue
        mask = pd.Series(False, index=cleaned.index)
        for group in DEMO_KEYWORD_GROUPS:
            mask = mask | matches_keywords(cleaned, group)
        forced_parts.append(cleaned.loc[mask])
        filler = cleaned.loc[~mask]
        if len(filler) > per_shard:
            filler = filler.head(per_shard)
        filler_parts.append(filler)
    parts = [part for part in [*forced_parts, *filler_parts] if not part.empty]
    if not parts:
        return _empty_frame()
    combined = pd.concat(parts, ignore_index=True)
    combined = combined.drop_duplicates(subset=["recipe_id"], keep="first")
    return cap_frame(combined, max_rows).loc[:, list(CATALOG_COLUMNS)]


def rejection_reason(title: object, ingredients: object, directions: object) -> str | None:
    cleaned = _clean_title(title)
    if cleaned is None:
        return "empty title"
    if cleaned == JUNK_TITLE:
        return "junk title"
    if not _length_allowed(cleaned):
        return "title length"
    if _parse_string_list(ingredients) is None:
        return "unparseable ingredients"
    if _parse_directions(directions) is None:
        return "junk directions" if _is_junk_directions(directions) else "unparseable directions"
    return None


def iter_reject_examples(frame: pd.DataFrame, limit: int = 20) -> list[dict[str, object]]:
    examples: list[dict[str, object]] = []
    titles = _column(frame, "title").tolist()
    ingredients = _column(frame, "ingredients").tolist()
    directions = _column(frame, "directions").tolist()
    sources = _column(frame, "source").tolist()
    for title, ingredient, direction, source_value in zip(
        titles, ingredients, directions, sources, strict=True
    ):
        reason = rejection_reason(title, ingredient, direction)
        if reason is None:
            continue
        examples.append(
            {
                "title": None if _missing(title) else str(title),
                "ingredients": None if _missing(ingredient) else ingredient,
                "directions": None if _missing(direction) else direction,
                "source": "" if _missing(source_value) else str(source_value),
                "reason": reason,
            }
        )
        if len(examples) >= limit:
            break
    return examples


def _title_length_mask(titles: list[str | None]) -> np.ndarray:
    lengths = np.fromiter(
        (len(title) if isinstance(title, str) else 0 for title in titles),
        dtype=np.int32,
        count=len(titles),
    )
    return (lengths >= MIN_TITLE_LENGTH) & (lengths <= MAX_TITLE_LENGTH)


def _length_allowed(title: str) -> bool:
    return bool(MIN_TITLE_LENGTH <= len(title) <= MAX_TITLE_LENGTH)


def _parse_directions(value: object) -> list[str] | None:
    if _is_junk_directions(value):
        return None
    parsed = _parse_string_list(value)
    if parsed is None:
        return None
    if parsed == [JUNK_DIRECTIONS]:
        return None
    return parsed


def _is_junk_directions(value: object) -> bool:
    return isinstance(value, str) and value.strip() == JUNK_DIRECTIONS


def _clean_title(value: object) -> str | None:
    if _missing(value):
        return None
    text = str(value).strip()
    if not text:
        return None
    return text


def _parse_string_list(value: object) -> list[str] | None:
    if isinstance(value, list):
        return [str(item).strip() for item in value]
    if _missing(value):
        return None
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, list):
        return None
    return [str(item).strip() for item in parsed]


def _parse_ner(value: object) -> list[str]:
    parsed = _parse_string_list(value)
    if parsed is None:
        return []
    return [ftfy.fix_text(item) for item in parsed]


def _recipe_id(title: str, link: str, ingredients: list[str]) -> str:
    payload = "\n".join([title, link, *ingredients])
    digest = hashlib.sha1(payload.encode("utf-8")).hexdigest()[:12]
    return f"r-{digest}"


def _column(frame: pd.DataFrame, *names: str) -> pd.Series:
    for name in names:
        if name in frame.columns:
            return frame[name]
    return pd.Series([pd.NA] * len(frame), index=frame.index, dtype=object)


def _empty_frame() -> pd.DataFrame:
    return pd.DataFrame(columns=list(CATALOG_COLUMNS))


def _missing(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, (str, list, dict)):
        return False
    try:
        missing = pd.isna(value)
    except (TypeError, ValueError):
        return False
    if isinstance(missing, np.ndarray):
        return False
    return bool(missing)
