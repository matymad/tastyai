import pandas as pd

DEMO_KEYWORD_GROUPS: tuple[tuple[str, ...], ...] = (
    ("cacciatore",),
    ("lasagna",),
    ("zucchini",),
    ("parmesan", "parmigiana"),
    ("skillet",),
)

KEYWORD_CATEGORIES: dict[str, tuple[str, ...]] = {
    "italian": (
        "lasagna",
        "cacciatore",
        "parmesan",
        "parmigiana",
        "risotto",
        "spaghetti",
    ),
    "mexican": ("taco", "burrito", "enchilada", "quesadilla"),
    "asian": ("teriyaki", "ramen", "stir-fry", "stir fry"),
    "indian": ("tikka", "masala", "naan"),
    "breakfast": ("pancake", "waffle", "omelette", "omelet"),
    "dessert": ("cookie", "brownie", "cupcake"),
    "soup": ("soup", "stew", "chili"),
    "skillet": ("skillet",),
    "vegetable": ("zucchini", "broccoli", "spinach"),
    "seafood": ("salmon", "shrimp", "tuna"),
}


def text_blob(frame: pd.DataFrame) -> pd.Series:
    titles = frame["title"].fillna("").astype(str) if "title" in frame.columns else ""
    if "ingredients" in frame.columns:
        ingredients = frame["ingredients"].map(_ingredient_text)
    else:
        ingredients = ""
    return (titles + " " + ingredients).str.lower()


def matches_keywords(frame: pd.DataFrame, keywords: tuple[str, ...] | list[str]) -> pd.Series:
    blob = text_blob(frame)
    mask = pd.Series(False, index=frame.index)
    for keyword in keywords:
        mask = mask | blob.str.contains(keyword.lower(), regex=False)
    return mask


def _ingredient_text(value: object) -> str:
    if isinstance(value, list):
        return " ".join(str(item) for item in value)
    if value is None:
        return ""
    return str(value)
