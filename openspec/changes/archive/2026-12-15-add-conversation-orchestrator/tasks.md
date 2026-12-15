# Tasks

## 1. Dependencies and layout

- [x] 1.1 Add `lingua-language-detector`. LangGraph is already provided by LangChain; add a direct `langgraph` dependency only if `import langgraph` fails. Verify `uv sync` completes and `uv run python -c "import langgraph, lingua"` exits 0.
- [x] 1.2 Create `src/tastyai/agents/orchestrator/` (`state`, `graph`, `prompt`, `tools`), `tests/agents/orchestrator/`, and `scripts/smoke_orchestrator.py`. Verify `uv run python -c "import tastyai.agents.orchestrator"` exits 0. The orchestrator model is the existing registry role `orchestrator` (`get_chat_model("orchestrator")`). Do not add a new model env var.

## 2. Session state

- [x] 2.1 Define graph state with `messages`, `user_id`, `language`, `active_constraints`, `candidates`, `selected_recipe_id`, and `recipe_card`. `recipe_card` stays unset in this change. Each candidate stores `recipe_id`, `title`, `key_facts`, and optional `total_minutes`, `carbs_g`, and `calories_kcal`. Verify a state value round-trips in `tests/agents/orchestrator/test_state.py`, including a candidate with those three numbers and one with them unset.

## 3. Language lock

- [x] 3.1 Detect language with lingua on the first user message only, when `language` is unset, and store it on state. Later messages MUST NOT change `language`. Verify a Spanish first message sets a Spanish lock, and a following English message leaves that lock in place. Verify one real lingua call on a Spanish sentence and one on an English sentence; other tests may inject the detector.

## 4. Tools

- [x] 4.1 Implement `find_recipes`. Build a `SearchBrief` from `active_constraints` plus an English semantic query (the search agent does not take the transcript). Set `exclude_ids` to recipe ids already in `candidates` when this is a refinement. Call the search agent (`k` 2 or 3; first find uses 3). Write the returned candidates into state and merge the new constraint into `active_constraints` without dropping earlier hard constraints. Fill `total_minutes`, `carbs_g`, and `calories_kcal` from catalog recipe records (`total_time_minutes`, `carbs_g`, `calories_kcal`). Inject the search runner and the catalog reader in tests. Do not parse `key_facts` for numbers. Do not import `pinecone` or `tastyai.index`. Verify a first find with no candidates stores 2 or 3 options from a fake `SearchResult`. Verify a "quicker" refinement keeps the prior hard constraints, adds the tighter time constraint, and excludes the ids already shown.
- [x] 4.2 Implement `compare_recipes` as pure Python over current candidates. Compare `total_minutes`, `carbs_g`, or `calories_kcal` for the candidates the user points at (by position, such as first and second, or by `recipe_id`). Return the values and which one is lower. A missing number is reported as unknown and is not guessed. The tool MUST NOT call the search agent, a chat model, or the catalog. Verify a prep-time comparison and a carbs comparison from fixture candidates, and that a missing carb value is unknown.

## 5. Prompt and graph

- [x] 5.1 Build the orchestrator system prompt from state. It tells the model to reply only in the locked language; to call `find_recipes` for a new search or a refinement and `compare_recipes` for numeric comparisons; to avoid a new search when state already holds the comparison; to keep 2–3 options; to redirect off-topic messages without inventing catalog results; and to treat `recipe_card` as unused. Verify `tests/agents/orchestrator/test_prompt.py` shows those rules for a Spanish lock, and that the prompt does not mention Pinecone.
- [x] 5.2 Build a `StateGraph`: `load_context` → orchestrator (tool loop for `find_recipes` and `compare_recipes`) → `memory_writer`. `load_context` applies the language lock. `memory_writer` is a stub that returns state unchanged and writes nothing. Use an in-memory checkpointer so turns share one session. Trace the run in Langfuse with tag `orchestrator` and session id equal to the chat session id. Accept an injected model and tools so tests need no network. Verify a stubbed turn ends with an assistant message in `messages`, the graph contains those nodes, and `memory_writer` does not add a side effect. Verify a stubbed off-topic turn redirects and does not call `find_recipes`. Verify importing `tastyai.agents.orchestrator` does not import `pinecone` or `tastyai.index`.

## 6. Smoke script

- [x] 6.1 Add `scripts/smoke_orchestrator.py` that runs one session through the Spanish demo: find an Italian low-carb dinner, ask for something quicker, compare the first and second options on time, then compare carbs. Print each assistant reply. Verify `uv run python scripts/smoke_orchestrator.py --help` exits 0 without calling a model, lingua, the search agent, or the catalog.

## 7. Automated checks

- [x] 7.1 Ensure `uv run pytest tests/agents/orchestrator` passes with fakes only (no live OpenRouter, MCP server, Pinecone, or Langfuse).
- [x] 7.2 Ensure `uv run ruff check src/tastyai/agents/orchestrator scripts/smoke_orchestrator.py tests/agents/orchestrator` passes.

## 8. Manual verification (done by me, not the agent)

- [x] 8.1 With `OPENROUTER_API_KEY`, Langfuse, and the recipe catalog running, run `uv run python scripts/smoke_orchestrator.py`. Confirm the four replies are Spanish, the find turn leaves 2 or 3 candidates in state (or fewer plus a search relaxation), the quicker turn excludes the earlier ids and keeps the Italian low-carb constraints, and both comparisons use candidate numbers without another search.
- [x] 8.2 In Langfuse, confirm that session has a trace tagged `orchestrator` whose session id is the smoke chat session.
