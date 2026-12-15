import pandas as pd

from tastyai.data.keywords import (
    DEMO_KEYWORD_GROUPS,
    KEYWORD_CATEGORIES,
    matches_keywords,
)

DEFAULT_SAMPLE_SIZE = 30_000
OUTPUT_COLUMNS = (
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


def sample_candidates(frame: pd.DataFrame, n: int = DEFAULT_SAMPLE_SIZE) -> pd.DataFrame:
    """Pick `n` recipes across keyword categories, keeping demo matches when present."""
    if frame.empty or n <= 0:
        return _select_columns(frame.iloc[0:0].copy())
    if len(frame) <= n:
        return _select_columns(frame.copy())

    selected: list[object] = []
    chosen: set[object] = set()
    for group in DEMO_KEYWORD_GROUPS:
        if len(selected) >= n:
            break
        hits = frame.index[matches_keywords(frame, group)]
        for label in hits:
            if label not in chosen:
                selected.append(label)
                chosen.add(label)
            break

    queues: dict[str, list[object]] = {}
    for name, keywords in KEYWORD_CATEGORIES.items():
        hits = frame.index[matches_keywords(frame, keywords)]
        queues[name] = [label for label in hits if label not in chosen]

    while len(selected) < n and any(queues.values()):
        for name in KEYWORD_CATEGORIES:
            pending = queues[name]
            if not pending or len(selected) >= n:
                continue
            label = pending.pop(0)
            if label in chosen:
                continue
            selected.append(label)
            chosen.add(label)

    if len(selected) < n:
        for label in frame.index:
            if label in chosen:
                continue
            selected.append(label)
            chosen.add(label)
            if len(selected) >= n:
                break

    return _select_columns(frame.loc[selected[:n]].reset_index(drop=True))


def _select_columns(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.reset_index(drop=True)
    for column in OUTPUT_COLUMNS:
        if column not in frame.columns:
            if column == "high_carb_signal":
                frame[column] = False
            elif column == "time_minutes_signal":
                frame[column] = pd.Series([pd.NA] * len(frame), dtype="Int64")
            elif column in {"ingredients", "directions", "ner"}:
                frame[column] = [[] for _ in range(len(frame))]
            else:
                frame[column] = ""
    return frame.loc[:, list(OUTPUT_COLUMNS)].reset_index(drop=True)
