## Context
This Change adds the conversation owner: a LangGraph orchestrator that holds session state, locks language, finds/refines recipes via the search agent, and compares candidates with exact numbers.

## Goals / Non-Goals
Goals:
- `StateGraph` with orchestrator tool loop; language lock; `find_recipes` + `compare_recipes`.
- Refinements merge constraints and exclude shown ids; comparisons use state only.

## Decisions
### D1: StateGraph + tool-calling orchestrator
Nodes: `load_context` → `orchestrator` ⇄ tools → `memory_writer` (not implemented yet). Orchestrator model uses tool calling to choose find / compare / ask.

### D2: State is source of truth
Fields: `messages`, `user_id`, `language`, `active_constraints`, `candidates`, `selected_recipe_id`, `recipe_card`. Sub-agent gets only a `SearchBrief` built from state — not the full transcript.

### D3: Language lock via lingua
Detect language on the first user message and add a lock for the session. All user-facing orchestrator replies in that language. Re-detect only if product rules later say otherwise (out of scope).

### D4: `find_recipes` delegates to search agent
Build `SearchBrief` from active constraints + English query (translate/normalize if needed) + `exclude_ids` from shown candidates. Write `SearchResult` candidates back into state.

### D5: `compare_recipes` is pure Python
Compare fields already on candidates (time, carbs, calories, etc.). No LLM, no new search — exact numbers for the demo “which is faster / lower carb” turns.

### D6: Refinement and guardrails
Exclude recipes already shown in follow-up searchesm, 2–3 options on first find, politely redirect off-topic.

### D7: Layout
`src/tastyai/agents/orchestrator/{state,graph,prompt,tools}.py`, `scripts/smoke_orchestrator.py`, `tests/agents/orchestrator/`. Model role `orchestrator`. Langfuse session = chat session id.
