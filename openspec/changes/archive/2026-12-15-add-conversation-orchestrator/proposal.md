# Add conversation orchestrator

## Why
The recipe-seeker will interact in a multi-turn chat (find, refine, compare, choose). Search is already a sub-agent. Something else must own session language, constraints, candidates, and which tool to call next. A LangGraph orchestrator agent is the main one: it decides from conversation state, keeps a language lock, and calls `find_recipes` / `compare_recipes` without re-searching when state already has the answer.

## What Changes
- Add a `StateGraph`: `load_context` → orchestrator (+ tools loop) → `memory_writer` stub (will be implemented in Change 9).
- Session state: messages, user_id, language, active_constraints, candidates, selected_recipe_id, recipe_card (card filled in Change 8).
- Tools: `find_recipes` (delegates to search agent), `compare_recipes` (pure Python over candidates).
- Language detection once (lingua), then add a lock for the session.

## Capabilities
### New Capabilities
- `conversation-orchestrator`: graph state, language lock, find/compare tools, refinement and comparison behavior.

## Impact
- New code: `src/tastyai/agents/orchestrator/` (state, graph, prompts, tools), `scripts/smoke_orchestrator.py`, `tests/agents/orchestrator/`.
- Dependencies: LangGraph and `lingua-language-detector`.
