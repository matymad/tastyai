# Tasks

## 1. Config and layout

- [x] 1.1 Load `MODEL_SEARCH` (default `google/gemini-2.5-flash-lite`, the registry `search` role) from the environment and `.env`. A blank value keeps that default. `get_chat_model("search")` uses the override for the model id and keeps temperature `0`. Update `.env.example` with the name only. Verify a unit test shows the default and that `MODEL_SEARCH=google/gemini-2.5-flash` overrides the id while temperature stays `0`. The existing search-role test still passes when the variable is blank.
- [x] 1.2 Create `src/tastyai/agents/search/` (`brief`, `result`, `prompt`, `agent`), `tests/agents/search/`, and `scripts/smoke_search_agent.py`. Verify `uv run python -c "import tastyai.agents.search"` exits 0. LangChain `create_agent` is already on the stack; add a dependency only if that import fails, then re-verify.

## 2. Brief and result schemas

- [x] 2.1 Implement Pydantic `SearchBrief`: an English semantic `query`; hard constraints the catalog can filter (`cuisine`, `meal_type`, `diet_tags`, `max_minutes`, `max_carbs_g`, `max_calories`, `exclude_ingredients`, `allergies`); soft preferences as an ordered list (least important first); `exclude_ids`; and `k` limited to 2 or 3 (default 3). Reject `k` outside 2–3. Verify a fixture brief round-trips in `tests/agents/search/test_brief.py`, including a rejected `k`.
- [x] 2.2 Implement Pydantic `SearchResult`: up to `k` candidates, each with `recipe_id`, `title`, and `key_facts`, plus `relaxed` notes (empty when nothing was loosened). Allow fewer than 2 candidates for a brief the catalog cannot satisfy after allowed relaxations. Verify a two-candidate result with a relaxation note parses, and a shortfall result with an empty `relaxed` list parses, in `tests/agents/search/test_result.py`.

## 3. Prompt

- [x] 3.1 Build the search system prompt from a `SearchBrief`. It tells the agent to call only the MCP tools `search_recipes`, `get_recipe`, and `list_facets`; to rewrite the query and/or filters (calling `list_facets` when a filter value is uncertain) when the first search is empty or irrelevant; then to relax the least important soft preference before any hard constraint; to never relax `allergies`, `exclude_ids`, or `exclude_ingredients`; to stop once `k` good options exist; to record every relaxation in `relaxed`; and to treat the brief as the whole task (no prior conversation). Verify `tests/agents/search/test_prompt.py` shows those rules for a brief, and that the prompt does not mention Pinecone.

## 4. Search agent

- [x] 4.1 Implement a stateless agent factory with LangChain `create_agent`: model from `get_chat_model("search")`, tools loaded from `MCP_SERVER_URL` and limited to `search_recipes`, `get_recipe`, and `list_facets`, `response_format=SearchResult`, no checkpointer. Accept injected tools and a model so tests need no network. Cap the run with a recursion limit large enough for one rewrite and one relaxation pass. Verify a unit test binds exactly those three tool names, uses temperature `0`, and passes Langfuse tag `search-agent`. Verify importing `tastyai.agents.search` does not import `pinecone` or `tastyai.index`.
- [x] 4.2 Add `run_search(brief) -> SearchResult` that invokes the agent once and returns the parsed result. Verify a stub model plus fake MCP tools: a successful brief yields a `SearchResult`, and a tool call uses the injected catalog tools. No live OpenRouter, MCP server, or Pinecone.

## 5. Smoke script

- [x] 5.1 Add `scripts/smoke_search_agent.py` that runs the agent on a hard multi-constraint brief (default: vegan, low-carb, Mexican, under 20 minutes), prints the `SearchResult`, and flushes a Langfuse trace tagged `search-agent`. Verify `uv run python scripts/smoke_search_agent.py --help` exits 0 without calling a model or the MCP server.

## 6. Automated checks

- [x] 6.1 Ensure `uv run pytest tests/agents/search` passes with fakes only (no live OpenRouter, MCP server, or Pinecone). Include any `src/tastyai/config.py` or `src/tastyai/llm.py` tests this change affects.
- [x] 6.2 Ensure `uv run ruff check src/tastyai/agents scripts/smoke_search_agent.py tests/agents/search` passes. Include `src/tastyai/config.py` and `src/tastyai/llm.py` if this change edits them.

## 7. Manual verification (done by me, not the agent)

- [x] 7.1 With `OPENROUTER_API_KEY` and Langfuse set, start `uv run python scripts/run_recipe_catalog.py` so it listens on `MCP_SERVER_URL`.
- [x] 7.2 Run `uv run python scripts/smoke_search_agent.py` for "vegan low-carb Mexican under 20 minutes". Confirm the printed result is a `SearchResult` with 2 or 3 candidates, or fewer plus a `relaxed` note when the catalog cannot satisfy the brief.
- [x] 7.3 In Langfuse, confirm that run has a trace tagged `search-agent`. When the first search is insufficient, the trace shows more than one catalog tool call. If constraints were loosened, `relaxed` names them, and the tool calls still honor `allergies`, `exclude_ids`, and ingredient exclusions.
