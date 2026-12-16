## Context
`memory_writer` from `graph.py` was stubbed and used in-memory graph state. Change 9 adds durable short-term session checkpoints and a long-term user profile so preferences survive new threads—visible in Langfuse when a returning user is loaded.

## Goals / Non-Goals
Goals:
- `AsyncSqliteSaver` per `thread_id`. `AsyncSqliteStore` `UserProfile` per `user_id`.
- Compact profile injection in `load_context`; propose → deterministic merge in `memory_writer`.
- Smoke: new session for same user recalls preferences.

## Decisions
### D1: Short-term = checkpointer
`AsyncSqliteSaver` at `data/state/checkpoints.sqlite`. Each chat session = one `thread_id`. Resume mid-conversation with full graph state (messages, constraints, candidates, etc.).

### D2: Long-term = store profile, not transcripts
`AsyncSqliteStore` at `data/state/memory.sqlite`, namespace `("users", user_id)`. One `UserProfile`: language, diet, allergies, dislikes, favorite cuisines, usual time budget, chosen recipe ids, one-line last-session summary.

### D3: `load_context` injects profile
At turn start, read profile for `user_id` (empty defaults for new users) and add a compact block to the orchestrator system/context. Do not dump checkpoint history into the long-term store.

### D4: `memory_writer` propose + deterministic merge
After the orchestrator turn: cheap utility model proposes structured profile deltas from the latest exchange. Merge rules in code (set/append/clear allow-lists); if the merged profile equals the previous, skip the store write.

### D5: Allergies and restrictions exclusions 
Never merge allergies/diet restrictions unless the user clearly retracts them (writer + merge rules).

### D6: Tracing
Langfuse metadata includes `user_id` and session/`thread_id`. Smoke shows profile-influenced behavior on a second thread for the same user.

### D7: Layout
`src/tastyai/memory/{profile,store,writer,merge}.py`, wire checkpointer/store into orchestrator graph factory, `scripts/smoke_memory.py`, fixture tests for merge without LLM; writer tests with stubbed model.
