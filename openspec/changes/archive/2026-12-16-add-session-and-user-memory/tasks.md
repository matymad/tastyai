# Tasks

## 1. Dependency and layout

- [x] 1.1 Add `langgraph-checkpoint-sqlite` if `AsyncSqliteSaver` and `AsyncSqliteStore` are not already importable. Verify `uv sync` completes and `uv run python -c "from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver; from langgraph.store.sqlite.aio import AsyncSqliteStore"` exits 0. Adjust the import paths only if this package version names the modules differently, and record the paths that work.
- [x] 1.2 Create `src/tastyai/memory/` (`profile`, `store`, `writer`, `merge`), `tests/memory/`, and `scripts/smoke_memory.py`. SQLite files live at `data/state/checkpoints.sqlite` and `data/state/memory.sqlite`. The existing `data/**` and `*.sqlite` gitignore rules cover them. Do not commit database files. Verify `uv run python -c "import tastyai.memory"` exits 0.

## 2. User profile

- [x] 2.1 Define `UserProfile` with language, diet, allergies, dislikes, favorite cuisines, usual time budget, chosen recipe ids, and a one-line last-session summary. List fields default to empty. Verify a profile round-trips in `tests/memory/test_profile.py`, including a profile with one allergy and one field left unset.
- [x] 2.2 Store one profile per `user_id` in `AsyncSqliteStore` at `data/state/memory.sqlite` under namespace `("users", user_id)`. A missing user returns an empty default profile and does not raise. Tests use a temporary database file. Verify a written profile is what a later read returns for that `user_id`, and a different `user_id` still gets the empty default.

## 3. Deterministic merge

- [x] 3.1 Merge a structured proposal into the current profile in code. Allow set for language, usual time budget, and the one-line summary. Allow append of unique values for diet, allergies, dislikes, favorite cuisines, and chosen recipe ids. Clear an allergy or diet value only when the proposal explicitly retracts that value. Do not drop an allergy or diet restriction that the proposal simply omits. Verify in `tests/memory/test_merge.py` that "vegetarian" and a disliked ingredient are kept, that an omitted peanut allergy stays, that an explicit peanut retraction removes only that allergy, and that a proposal with no new facts leaves the profile equal to the previous one.

## 4. memory_writer

- [x] 4.1 After a turn, propose a profile delta with one `get_chat_model("judge")` call (temperature stays 0). This is the utility model. Inject the model in tests. Apply the merge. Write the store only when the merged profile differs from the previous value. Verify a stubbed model that reports a vegetarian preference and a disliked ingredient produces a stored profile with both, and a stubbed model that reports nothing does not write.

## 5. Checkpointer and orchestrator wiring

- [x] 5.1 Persist orchestrator graph state with `AsyncSqliteSaver` at `data/state/checkpoints.sqlite`, keyed by `thread_id`. Replace the in-memory default checkpointer on the path `run_orchestrator` uses. Keep an injectable checkpointer so existing orchestrator unit tests stay on `MemorySaver` and do not open SQLite. Verify, with a temporary checkpoints file, that closing and reopening the saver for the same `thread_id` restores prior messages and structured state, and that a second `thread_id` for the same `user_id` does not contain the first thread's messages.
- [x] 5.2 Replace the `memory_writer` stub. `load_context` reads that user's profile (empty default when none exists) and the system prompt includes a compact profile block of about 150 tokens: the profile fields only, not checkpoint history. `memory_writer` runs the propose/merge path and then the turn ends. Update `tests/agents/orchestrator/test_graph.py`, which currently expects the stub to return an empty update. Verify a profile that lists a peanut allergy is present in the orchestrator prompt for that turn, and that a stubbed writer with no new facts does not rewrite the store. Langfuse metadata on `run_orchestrator` still sends `user_id` and the chat `thread_id` as the session id.

## 6. Smoke script

- [x] 6.1 Add `scripts/smoke_memory.py` that uses one `user_id` for two sessions. The first `thread_id` establishes a lasting preference (vegetarian and a peanut allergy). A new `thread_id` for the same user asks for dinner without restating those facts. Print the recalled profile and each assistant reply. Verify `uv run python scripts/smoke_memory.py --help` exits 0 without calling a model or creating a SQLite file.

## 7. Automated checks

- [x] 7.1 Ensure `uv run pytest tests/memory tests/agents/orchestrator` passes with fakes only (no live OpenRouter, MCP server, Pinecone, or Langfuse). SQLite tests use temporary files.
- [x] 7.2 Ensure `uv run ruff check src/tastyai/memory src/tastyai/agents/orchestrator scripts/smoke_memory.py tests/memory tests/agents/orchestrator` passes.

## 8. Manual verification (done by me, not the agent)

- [x] 8.1 With `OPENROUTER_API_KEY` and Langfuse set, run `uv run python scripts/smoke_memory.py`. Confirm the first thread stores vegetarian and the peanut allergy, and the new thread's reply still respects both without the user repeating them.
- [x] 8.2 In Langfuse, confirm the new thread's trace carries that `user_id` and a session id equal to the new `thread_id`.
