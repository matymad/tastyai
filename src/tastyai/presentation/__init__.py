"""Fixed pipeline that presents one selected recipe."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tastyai.presentation.card import RecipeCard, build_image_prompt, card_from_catalog
from tastyai.presentation.image import (
    DEFAULT_CACHE_DIR,
    CostRecorder,
    Poster,
    generate_image,
    record_image_cost,
)
from tastyai.presentation.render import render_markdown
from tastyai.presentation.translate import default_translate

Fetcher = Callable[[str], dict[str, Any]]
Translator = Callable[[RecipeCard, str], RecipeCard]


@dataclass(frozen=True)
class Presentation:
    """Structured card, markdown, and cached image for one recipe."""

    card: RecipeCard
    markdown: str
    image_path: str

    def as_state(self) -> dict[str, Any]:
        return {
            "card": self.card.model_dump(),
            "markdown": self.markdown,
            "image_path": self.image_path,
        }


def present_recipe(
    recipe_id: str,
    *,
    language: str,
    fetch: Fetcher | None = None,
    translate: Translator | None = None,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    poster: Poster | None = None,
    record_cost: CostRecorder | None = None,
    image: bool = True,
) -> Presentation:
    """Fetch, translate once, and render. Image generation stays on unless disabled.

    The image prompt stays English. `image=False` still returns the translated
    card and markdown and does not call the Images API.
    """
    record = (fetch or default_fetch)(recipe_id)
    english = card_from_catalog(record)
    translated = (translate or default_translate)(english, language)
    markdown = render_markdown(translated)
    if not image:
        return Presentation(card=translated, markdown=markdown, image_path="")
    path = generate_image(
        english.recipe_id,
        build_image_prompt(english),
        cache_dir=cache_dir,
        poster=poster,
        record_cost=record_cost if record_cost is not None else _record(english.recipe_id),
    )
    return Presentation(card=translated, markdown=markdown, image_path=str(path))


def default_fetch(recipe_id: str) -> dict[str, Any]:
    """Load one recipe through the catalog MCP tool."""
    from tastyai.concurrency import run_coro
    from tastyai.config import load_settings

    url = load_settings().mcp_server_url
    return run_coro(lambda: _fetch_catalog_recipe(url, recipe_id))


def _record(recipe_id: str) -> CostRecorder:
    def record(cost: float) -> None:
        record_image_cost(cost, recipe_id=recipe_id)

    return record


async def _fetch_catalog_recipe(url: str, recipe_id: str) -> dict[str, Any]:
    import warnings

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="`langchain.mcp` is in beta")
        from langchain.mcp import MCPAdapter

    tools = await MCPAdapter(url).list_tools()
    reader = next(item for item in tools if item.name == "get_recipe")
    payload = await reader.ainvoke({"recipe_id": recipe_id})
    return _as_record(payload)


def _as_record(payload: Any) -> dict[str, Any]:
    if isinstance(payload, dict):
        if "recipe_id" in payload or "title" in payload or "found" in payload:
            return payload
        text = payload.get("text") or payload.get("content")
        if isinstance(text, str):
            return _as_record(text)
        return payload
    if isinstance(payload, str):
        stripped = payload.strip()
        if not stripped:
            return {}
        try:
            return _as_record(json.loads(stripped))
        except json.JSONDecodeError:
            return {}
    if isinstance(payload, list):
        for item in payload:
            record = _as_record(item)
            if record:
                return record
    return {}
