import ast
import base64
import sys
from pathlib import Path

from tastyai.presentation import present_recipe
from tastyai.presentation.card import RecipeCard


def test_spanish_presentation_stores_card_markdown_and_image(tmp_path) -> None:
    posts: list[dict] = []
    costs: list[float] = []

    def poster(payload: dict) -> dict:
        posts.append(payload)
        encoded = base64.b64encode(b"png-bytes").decode()
        return {"data": [{"b64_json": encoded}], "usage": {"cost": 0.02}}

    def translate(card: RecipeCard, language: str) -> RecipeCard:
        assert language == "Spanish"
        return card.model_copy(
            update={"title": "Pasta de tomate", "steps": ["Hierve la pasta"]}
        )

    kwargs = {
        "language": "Spanish",
        "fetch": lambda _recipe_id: _RECORD,
        "translate": translate,
        "cache_dir": tmp_path,
        "poster": poster,
        "record_cost": costs.append,
    }
    first = present_recipe("r-1", **kwargs)
    second = present_recipe("r-1", **kwargs)
    assert first.card.title == "Pasta de tomate"
    assert "Hierve la pasta" in first.markdown
    assert "estimated" in first.markdown.casefold()
    assert first.image_path == second.image_path
    assert Path(first.image_path).read_bytes() == b"png-bytes"
    assert len(posts) == 1
    assert "tomato" in posts[0]["prompt"]
    assert "tomate" not in posts[0]["prompt"]
    assert costs == [0.02]


def test_image_disabled_skips_the_poster_and_returns_markdown(tmp_path) -> None:
    def poster(_payload: dict) -> dict:
        raise AssertionError("poster should not be called")

    def record_cost(_cost: float) -> None:
        raise AssertionError("image cost should not be recorded")

    shown = present_recipe(
        "r-1",
        language="Spanish",
        fetch=lambda _recipe_id: _RECORD,
        translate=lambda card, _language: card,
        cache_dir=tmp_path,
        poster=poster,
        record_cost=record_cost,
        image=False,
    )
    assert shown.card.title == "Tomato pasta"
    assert "Boil the pasta" in shown.markdown
    assert shown.image_path == ""
    assert list(tmp_path.glob("*.png")) == []


def _catalog_modules() -> set[str]:
    return {
        name
        for name in sys.modules
        if name == "pinecone"
        or name.startswith("pinecone.")
        or name.startswith("tastyai.index")
    }


def test_presentation_package_does_not_import_pinecone_or_the_index() -> None:
    before = _catalog_modules()
    from tastyai import presentation

    assert _catalog_modules() <= before
    root = Path(presentation.__file__).resolve().parent
    for path in root.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            modules: list[str] = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules = [node.module]
            for name in modules:
                assert name != "pinecone"
                assert not name.startswith("pinecone.")
                assert name != "tastyai.index"
                assert not name.startswith("tastyai.index.")


_RECORD = {
    "recipe_id": "r-1",
    "title": "Tomato pasta",
    "description": "A tomato pasta",
    "ingredients": ["tomato", "pasta"],
    "directions": ["Boil the pasta"],
    "total_time_minutes": 25,
    "calories_kcal": 300,
}
