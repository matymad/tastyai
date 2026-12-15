"""FastMCP recipe-catalog server. Tools read the index; nothing here writes it."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastmcp import FastMCP

from tastyai.mcp_server import tools

SERVER_NAME = "recipe-catalog"


def build_server(index: Any) -> FastMCP:
    """Register `search_recipes`, `get_recipe`, and `list_facets` on a named server."""
    server = FastMCP(SERVER_NAME)

    @server.tool(name="search_recipes")
    def search_recipes(
        query: str,
        cuisine: str | None = None,
        meal_type: str | None = None,
        diet_tags: list[str] | None = None,
        max_minutes: float | None = None,
        max_carbs_g: float | None = None,
        max_calories: float | None = None,
        exclude_ingredients: list[str] | None = None,
        exclude_ids: list[str] | None = None,
        top_k: int = 10,
    ) -> dict[str, Any]:
        """Search recipes by meaning and optional filters. Returns short summaries, not directions."""
        return tools.search_recipes(
            index,
            query=query,
            cuisine=cuisine,
            meal_type=meal_type,
            diet_tags=diet_tags,
            max_minutes=max_minutes,
            max_carbs_g=max_carbs_g,
            max_calories=max_calories,
            exclude_ingredients=exclude_ingredients,
            exclude_ids=exclude_ids,
            top_k=top_k,
        )

    @server.tool(name="get_recipe")
    def get_recipe(recipe_id: str) -> dict[str, Any]:
        """Fetch one recipe by id, including ingredients, directions, and enrichment fields."""
        return tools.get_recipe(index, recipe_id)

    @server.tool(name="list_facets")
    def list_facets() -> dict[str, list[str]]:
        """List cuisines, meal types, and diet tags present in the catalog."""
        return tools.list_catalog_facets(index)

    return server


def run_server(
    server: FastMCP,
    *,
    host: str,
    port: int,
    runner: Callable[..., None] | None = None,
) -> None:
    """Serve Streamable HTTP. `runner` replaces `server.run` in tests so nothing binds a port."""
    run = runner or server.run
    run(transport="http", host=host, port=port)
