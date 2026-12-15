# Tasks

## 1. Dependencies and config

- [x] 1.1 Add `fastmcp` and the LangChain MCP adapter extra `langchain[mcp]`. Verify `uv sync` completes and `uv run python -c "import fastmcp, langchain_mcp_adapters"` exits 0.
- [x] 1.2 Load `MCP_SERVER_URL` (default `http://127.0.0.1:8001/mcp`), `MCP_HOST` (default `127.0.0.1`), and `MCP_PORT` (default `8001`) from the environment and `.env`. Blank values keep those defaults. Update `.env.example` with the names only. Verify a unit test shows the defaults and that `MCP_SERVER_URL=http://127.0.0.1:9001/mcp` overrides the URL.

## 2. Layout

- [x] 2.1 Create `src/tastyai/mcp_server/` (`server`, `tools`), `tests/mcp_server/`, and `scripts/run_recipe_catalog.py`. Verify `uv run python -c "import tastyai.mcp_server"` exits 0 and `uv run python scripts/run_recipe_catalog.py --help` exits 0.

## 3. Index operations the tools call

- [x] 3.1 Extend `tastyai.index` search so one call accepts a semantic `query` plus optional `cuisine`, `meal_type` (matches `meal_types`), `diet_tags`, `max_minutes` (`total_minutes`), `max_carbs` (`carbs_g`), `max_calories` (`calories_kcal`), `exclude_ingredients`, `exclude_ids`, and `top_k`. An omitted filter adds no constraint. Verify a mocked search for "low carb italian dinner" with `max_carbs=20` returns only hits whose `carbs_g` is ≤ 20 when that field is present, and that an id in `exclude_ids` is absent even if the mock ranked it first.
- [x] 3.2 Add a fetch-by-id helper on `tastyai.index` for one `recipe_id`. A known id returns the stored record, including title, `ingredients`, `directions`, and enrichment fields (`description`, `cuisine`, `meal_types`, `diet_tags`, times, `servings`, `difficulty`, macros). An unknown id returns a not-found result and does not raise. Verify both cases with a mocked `documents.fetch`.
- [x] 3.3 Add a facet helper that returns the catalog values for `cuisines`, `meal_types`, and `diet_tags`. Each key is present. Use an empty list when that field has no values. Verify a mocked index.

## 4. MCP tools

- [x] 4.1 Implement `search_recipes` as a thin handler over the index search. Accept `query`, `cuisine`, `meal_type`, `diet_tags`, `max_minutes`, `max_carbs_g`, `max_calories`, `exclude_ingredients`, `exclude_ids`, and `top_k`. Return compact summaries only: `recipe_id`, title, the constraint fields that are present, and a short blurb from `description`. Do not return full directions. Verify the carbs scenario and the `exclude_ids` scenario through the handler with a fake index.
- [x] 4.2 Implement `get_recipe(recipe_id)` over the fetch helper. A known id returns the presentation record (title, ingredients, directions, enrichment fields). An unknown id returns a clear not-found result and does not raise out of the tool. Verify both with a fake index.
- [x] 4.3 Implement `list_facets` over the facet helper. Verify the response includes `cuisines`, `meal_types`, and `diet_tags`, and that a field with no values is `[]`.
- [x] 4.4 Keep Pinecone credentials out of tool results. Verify a successful `search_recipes`, `get_recipe`, and `list_facets` payload contains recipe data only: the raw `PINECONE_API_KEY` string is absent, and the payload has no API-key field.

## 5. Server and in-process client

- [x] 5.1 Build a FastMCP server named `recipe-catalog` that registers those three tools and runs Streamable HTTP with `transport="http"` on `MCP_HOST`:`MCP_PORT`. `scripts/run_recipe_catalog.py` starts it via `open_index` and exits with a message that names `PINECONE_API_KEY` when that variable is unset. Verify the server object name, host, and port in a unit test without binding a port. Do not add a search agent, image generation, or any index write.
- [x] 5.2 Exercise the server in-process with the LangChain MCP adapter (no LLM, no live Pinecone). Verify the client lists exactly `search_recipes`, `get_recipe`, and `list_facets`, and that a `search_recipes` call against the fake index returns a summary with `recipe_id` and title.

## 6. Automated checks

- [x] 6.1 Ensure `uv run pytest tests/mcp_server` passes with fakes only (no LLM, no live Pinecone).
- [x] 6.2 Ensure `uv run ruff check src/tastyai/mcp_server scripts/run_recipe_catalog.py tests/mcp_server` passes. Include any `src/tastyai/index` files this change edits in that ruff command.

## 7. Manual verification (done by me, not the agent)

- [x] 7.1 Start `uv run python scripts/run_recipe_catalog.py` with `PINECONE_API_KEY` set. Confirm it listens on `127.0.0.1:8001`.
- [x] 7.2 Open MCP Inspector (`npx @modelcontextprotocol/inspector`) against `MCP_SERVER_URL` (`http://127.0.0.1:8001/mcp`). Confirm it lists `search_recipes`, `get_recipe`, and `list_facets`.
- [x] 7.3 Call `search_recipes` with "low carb italian dinner" and `max_carbs_g=20`. Confirm summaries include `recipe_id` and title, and that hits with `carbs_g` set are at or under 20. Call it again with that id in `exclude_ids` and confirm the id is gone.
- [x] 7.4 Call `get_recipe` with a hit id and confirm ingredients, directions, and enrichment fields. Call it with an unknown id and confirm a not-found result while the server stays up.
- [x] 7.5 Call `list_facets` and confirm cuisines, meal types, and diet tags are lists. Confirm none of the tool payloads contain `PINECONE_API_KEY`.
