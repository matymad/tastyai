# Add recipe catalog MCP server

## Why
The search agent need a tool for recipe search and fetch without holding the Pinecone key or knowing index details. A MCP server in front of the index decouples agents from the database, keeps credentials isolated, and lets MCP Inspector / other clients reuse the same tools.

## What Changes
- Add a FastMCP server named `recipe-catalog` over Streamable HTTP (`127.0.0.1:8001`).
- Expose tools: `search_recipes`, `get_recipe`, `list_facets`.
- Implement tools against the Pinecone `tastyai-recipes` index (Change 4).
- Cover tools with in-process pytest (no LLM cost) and manual MCP Inspector checks.

## Capabilities
### New Capabilities
- `recipe-catalog`: MCP tool surface for semantic/filtered search, full recipe fetch, and facet listing.

## Impact
- New code: `src/tastyai/mcp_server/` (server + tool handlers), `tests/mcp_server/`.
- Dependencies: FastMCP; reuse Pinecone client from `recipe-index`; LangChain MCP adapter for in-process tests (`langchain[mcp]`).
- External: running Pinecone index; local HTTP on port 8001.
- Secrets: Pinecone key stays only in the server process / shared settings — not returned by tools.
