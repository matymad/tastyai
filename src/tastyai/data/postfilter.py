import re

import pandas as pd

MIN_INGREDIENTS = 3
MAX_INGREDIENTS = 20
MIN_STEPS = 2
MIN_TITLE_LENGTH = 3
MAX_TITLE_LENGTH = 80
MIN_DIRECTIONS_CHARS = 100
MAX_DIRECTIONS_CHARS = 3_000

_COOKING_VERBS = (
    "bake",
    "baked",
    "baking",
    "boil",
    "boiled",
    "boiling",
    "fry",
    "fried",
    "frying",
    "saute",
    "sauteed",
    "sauté",
    "sautéed",
    "simmer",
    "simmered",
    "simmering",
    "roast",
    "roasted",
    "roasting",
    "grill",
    "grilled",
    "grilling",
    "stir",
    "stirred",
    "stirring",
    "cook",
    "cooked",
    "cooking",
    "chop",
    "chopped",
    "whisk",
    "whisked",
    "preheat",
    "preheated",
    "heat",
    "heated",
    "mix",
    "mixed",
    "broil",
    "broiled",
    "steam",
    "steamed",
    "sear",
    "seared",
    "combine",
    "combined",
)
_VERB_RE = re.compile(r"\b(" + "|".join(_COOKING_VERBS) + r")\b", re.IGNORECASE)
_BLOCKLIST = ("soap", "detergent", "bleach", "shampoo", "candle")
_BLOCK_RE = re.compile(r"\b(" + "|".join(_BLOCKLIST) + r")\b", re.IGNORECASE)
_HOUR_RE = re.compile(r"(\d+)\s*(?:hours?|hrs?)\b", re.IGNORECASE)
_MINUTE_RE = re.compile(r"(\d+)\s*(?:minutes?|mins?)\b", re.IGNORECASE)
_CARB_TERMS = (
    "pasta",
    "rice",
    "bread",
    "potato",
    "potatoes",
    "sugar",
    "flour",
    "noodle",
    "noodles",
    "lasagna",
    "spaghetti",
    "tortilla",
    "oat",
    "oats",
    "corn",
    "bean",
    "beans",
    "quinoa",
    "bagel",
)
_CARB_RE = re.compile(r"\b(" + "|".join(_CARB_TERMS) + r")\b", re.IGNORECASE)
_SPACE_RE = re.compile(r"\s+")


def apply_postfilter(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return frame.copy()
    mask = frame.apply(_keep_row, axis=1)
    kept = frame.loc[mask].copy()
    if kept.empty:
        return kept
    kept["_dedupe_key"] = kept.apply(_dedupe_key, axis=1)
    kept = kept.drop_duplicates(subset=["_dedupe_key"], keep="first")
    return kept.drop(columns=["_dedupe_key"]).reset_index(drop=True)


def add_signals(frame: pd.DataFrame) -> pd.DataFrame:
    signaled = frame.copy()
    if signaled.empty:
        signaled["time_minutes_signal"] = pd.Series(dtype="Int64")
        signaled["high_carb_signal"] = pd.Series(dtype=bool)
        return signaled
    signaled["time_minutes_signal"] = [
        time_minutes_signal(directions) for directions in signaled["directions"]
    ]
    signaled["time_minutes_signal"] = signaled["time_minutes_signal"].astype("Int64")
    ner_values = (
        signaled["ner"] if "ner" in signaled.columns else [[] for _ in range(len(signaled))]
    )
    signaled["high_carb_signal"] = [
        high_carb_signal(ingredients, ner)
        for ingredients, ner in zip(signaled["ingredients"], ner_values, strict=True)
    ]
    return signaled


def time_minutes_signal(directions: object) -> int | None:
    text = " ".join(directions) if isinstance(directions, list) else str(directions or "")
    hours = sum(int(match) for match in _HOUR_RE.findall(text))
    minutes = sum(int(match) for match in _MINUTE_RE.findall(text))
    total = hours * 60 + minutes
    if total == 0:
        return None
    return total


def high_carb_signal(ingredients: object, ner: object) -> bool:
    parts: list[str] = []
    for value in (ingredients, ner):
        if isinstance(value, list):
            parts.extend(str(item) for item in value)
        elif value:
            parts.append(str(value))
    return _CARB_RE.search(" ".join(parts)) is not None


def _keep_row(row: pd.Series) -> bool:
    title = "" if row.get("title") is None else str(row.get("title")).strip()
    ingredients = row.get("ingredients")
    directions = row.get("directions")
    if not isinstance(ingredients, list) or not MIN_INGREDIENTS <= len(ingredients) <= MAX_INGREDIENTS:
        return False
    if not isinstance(directions, list) or len(directions) < MIN_STEPS:
        return False
    if not MIN_TITLE_LENGTH <= len(title) <= MAX_TITLE_LENGTH:
        return False
    directions_text = " ".join(str(step) for step in directions)
    if not MIN_DIRECTIONS_CHARS <= len(directions_text) <= MAX_DIRECTIONS_CHARS:
        return False
    if _VERB_RE.search(directions_text) is None:
        return False
    blob = " ".join([title, *ingredients, directions_text])
    return _BLOCK_RE.search(blob) is None


def _dedupe_key(row: pd.Series) -> str:
    title = _normalize(str(row.get("title") or ""))
    ingredients = row.get("ingredients") if isinstance(row.get("ingredients"), list) else []
    normalized = sorted(_normalize(str(item)) for item in ingredients)
    return title + "\n" + "\n".join(normalized)


def _normalize(text: str) -> str:
    return _SPACE_RE.sub(" ", text.strip().lower())
