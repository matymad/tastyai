"""Markdown for a recipe card. Nutrition is labeled as estimated."""

from tastyai.presentation.card import RecipeCard

_NUTRITION = (
    ("calories_kcal", "Calories", "kcal"),
    ("protein_g", "Protein", "g"),
    ("carbs_g", "Carbs", "g"),
    ("fat_g", "Fat", "g"),
)


def render_markdown(card: RecipeCard) -> str:
    """Render the card. Unset nutrition values are omitted."""
    lines = [f"# {card.title}", ""]
    if card.description:
        lines.extend((card.description, ""))
    for label, value, unit in (
        ("Servings", card.servings, ""),
        ("Prep", card.prep_time_minutes, " minutes"),
        ("Cook", card.cook_time_minutes, " minutes"),
        ("Total", card.total_time_minutes, " minutes"),
    ):
        if value is not None:
            shown = _trim(value)
            lines.append(f"**{label}:** {shown}{unit}")
    if any(getattr(card, name) is not None for name, _label, _unit in _NUTRITION):
        lines.extend(("", "## Estimated nutrition"))
        for name, label, unit in _NUTRITION:
            value = getattr(card, name)
            if value is None:
                continue
            lines.append(f"- {label}: {_trim(value)} {unit} (estimated)")
    if card.ingredients:
        lines.extend(("", "## Ingredients"))
        lines.extend(f"- {item}" for item in card.ingredients)
    if card.steps:
        lines.extend(("", "## Steps"))
        lines.extend(f"{index}. {step}" for index, step in enumerate(card.steps, start=1))
    if card.source:
        lines.extend(("", f"Source: {card.source}"))
    return "\n".join(lines).rstrip() + "\n"


def _trim(value: float) -> str:
    if value.is_integer():
        return str(int(value))
    return str(value)
