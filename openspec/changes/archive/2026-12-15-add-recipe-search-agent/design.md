## Context
Change 5 exposes `search_recipes` / `get_recipe` / `list_facets` over MCP. Change 6 adds the ReAct sub-agent that uses those tools to satisfy a compact `SearchBrief` from the (future) orchestrator. The agent is stateless: all conversation memory stays in the orchestrator.

## Goals / Non-Goals
Goals:
- ReAct search over MCP with structured `SearchResult` (2–3 candidates + notes).
- Query rewrite, ordered constraint relaxation, hard exclusions/allergies never broken.

## Decisions
### D1: LangChain `create_agent` + MCP tools
Build with LangChain 1.x `create_agent`, tools from the recipe-catalog MCP client, `response_format=SearchResult`.

### D2: Compact `SearchBrief` in, `SearchResult` out
Input: English semantic query, hard constraints, soft preferences, `exclude_ids`, `k` (2–3). Output: 2–3 candidates with key facts + which constraints were relaxed. Keeps the sub-agent prompt small and testable.

### D3: Tool-call cap
Stop when 2–3 good options exist and stop searching.

### D4: Rewrite then relax
On weak/empty results: first reformulate query / filters (use `list_facets` when unsure of values). Then relax least important soft preference, then least important hard constraint (except allergies and `exclude_ids` / ingredient exclusions). Always report relaxations in the result.

### D5: Model role `search`
Default registry search model (e.g. `google/gemini-2.5-flash-lite`); override via `MODEL_SEARCH`. Temperature 0 for deterministic tool use.

### D6: Tracing
Every smoke/run uses Langfuse session tags (e.g. `search-agent`) so multi-step tool calls show in the trace graph.

### D7: Layout
`src/tastyai/agents/search/{brief,result,prompt,agent}.py`, `scripts/smoke_search_agent.py`, `tests/agents/search/` (schema + prompt unit tests; agent tests may mock MCP).
