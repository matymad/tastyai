## Context
Change 4 put ~23k enriched recipes in Pinecone index `tastyai-recipes`. Agents must search and fetch through a stable tool API without embedding Pinecone details or the API key in the LLM loop. This change adds a FastMCP `recipe-catalog` server over HTTP.

## Goals / Non-Goals
Goals:
- MCP tools: `search_recipes`, `get_recipe`, `list_facets`.
- In-process pytest via MCP adapter; manual MCP Inspector verification.

Non-Goals:
- Search agent / orchestrator (later changes); image generation; mutating the index.

## Decisions
### D1: FastMCP over Streamable HTTP
Server name `recipe-catalog`; `mcp.run(transport="http", host="127.0.0.1", port=8001)`. URL in config as `MCP_SERVER_URL` (e.g. `http://127.0.0.1:8001/mcp`).

### D2: Three tools only
- `search_recipes`: semantic query + optional filters → compact summaries (id, title, key constraints, short blurb).
- `get_recipe`: full record by `recipe_id` for presentation.
- `list_facets`: allowed filter values so the agent does not invent cuisines/tags.

### D3: Thin wrapper over index layer
Reuse `tastyai.index` search/fetch helpers. MCP handlers validate/normalize args, call Pinecone, map to tool responses. No duplicate query logic in the agent.

### D4: Filter params on search
Support at least: `query`, `cuisine`, `meal_type`, `diet_tags`, `max_minutes`, `max_carbs_g`, `max_calories`, `exclude_ingredients`, `exclude_ids`, `top_k`. Missing filters mean “no constraint.”

### D6: Testing
Pytest: in-process `MCPAdapter(server)` (or equivalent) — no LLM, optional mocked Pinecone for pure unit tests; one integration path if key+index available. Manual: `npx @modelcontextprotocol/inspector` lists 3 tools and `search_recipes` returns hits.

### D7: Layout
`src/tastyai/mcp_server/{server,tools}.py` (or single `server.py`), `tests/mcp_server/`, `.env.example` includes `MCP_SERVER_URL`.
