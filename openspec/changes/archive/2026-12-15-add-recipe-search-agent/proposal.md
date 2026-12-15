# Add recipe search agent

## Why
Adding a sub-agent over the recipe catalog MCP tools gives the tastyai project the ability to search recipes in a conversational way. In adition to that, you can search recipes under fixed constraints as well like cook time, diet or cousine.

## What Changes
- Add a stateless search sub-agent (LangChain `create_agent`) that uses MCP tools `search_recipes`, `get_recipe`, and `list_facets`.
- Define `SearchBrief` input and `SearchResult` structured output (2–3 options + relaxation notes).
- Trace runs in Langfuse; smoke a hard multi-constraint query.

## Capabilities
### New Capabilities
- `recipe-search`: ReAct search sub-agent over the recipe catalog MCP tools, with brief/result schemas and relaxation rules.

## Impact
- New code: `src/tastyai/agents/search/` (brief/result models, agent factory, prompt), `scripts/smoke_search_agent.py`, `tests/agents/search/`.
- Dependencies: LangGraph/LangChain agent APIs already in stack; MCP client to `MCP_SERVER_URL`; search role model from registry.
- External: running MCP catalog server + Pinecone index; OpenRouter for the search model; Langfuse traces.
