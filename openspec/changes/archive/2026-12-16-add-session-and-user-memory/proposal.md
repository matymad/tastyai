# Add session and user memory

## Why
Without persistence, every new chat forgets constraints (cooking time), allergies, and past choices. Short-term checkpoints keep a single conversation coherent across turns.

## What Changes
- Short-term: `AsyncSqliteSaver` at `data/state/checkpoints.sqlite`, one `thread_id` per chat session.
- Long-term: `AsyncSqliteStore` at `data/state/memory.sqlite`, namespace `("users", user_id)`, one `UserProfile` per user.
- `load_context` injects a compact profile into the orchestrator.
- `memory_writer` proposes profile updates after each turn.
- Replace all memory stubs in code with real checkpointer/store wiring. Update specs to reflect new changes.

## Capabilities
### New Capabilities
- `session-memory`: SQLite checkpointer, user profile store, memory_writer propose+merge, load_context injection.

### Modified Capabilities
- `conversation-orchestrator`: use real checkpointer/`thread_id`, load profile in `load_context` and run real `memory_writer` after turns.

## Impact
- New code: `src/tastyai/memory/` (profile schema, store helpers, writer, merge), graph wiring updates, `scripts/smoke_memory.py`, `tests/memory/`.
- Dependency: `langgraph-checkpoint-sqlite` (or current LangGraph SQLite checkpointer/store packages).
- Disk: `data/state/*.sqlite` (gitignored).
