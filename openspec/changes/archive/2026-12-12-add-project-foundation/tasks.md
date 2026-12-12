# Tasks

## 1. Dependencies

- [x] 1.1 Add `langchain`, `langchain-openai`, `pydantic-settings`, and `langfuse` to the project dependencies and verify `uv sync` completes and `uv run python -c "import langchain, langchain_openai, pydantic_settings, langfuse"` exits 0.
- [x] 1.2 Add dev dependencies `pytest` and `ruff` and verify `uv run pytest --version` and `uv run ruff --version` both exit 0.

## 2. Configuration and model registration

- [x] 2.1 Implement settings in `src/tastyai/config.py` with pydantic-settings so `OPENROUTER_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, and `LANGFUSE_BASE_URL` load from the environment and `.env`. Verify `uv run pytest tests/test_config.py` passes when all four variables are set.
- [x] 2.2 Stop at startup with an error when any of those four variables is missing. Verify `tests/test_config.py` shows settings construction failing for each missing variable.
- [x] 2.3 Store API keys as `SecretStr` so printing or logging the settings object masks them. Verify `tests/test_config.py` shows the masked form and the raw key is absent from the output.
- [x] 2.4 Register roles in a Python dict in `src/tastyai/config.py`: `orchestrator` → `openai/gpt-4o-mini` at temperature 0.3, `search` → `google/gemini-2.5-flash-lite` at temperature 0, `judge` → `google/gemini-3.1-flash-lite` at temperature 0, and `image` → `google/gemini-3.1-flash-lite-image` as a registry entry only (design assigns it no temperature). Verify `tests/test_config.py` asserts those model IDs and the three temperatures.

## 3. Chat model factory

- [x] 3.1 Add a factory in `src/tastyai/llm.py` that returns one chat model for `orchestrator`, `search`, or `judge`, calling OpenRouter with that role's model ID, temperature, and `OPENROUTER_API_KEY`. Verify `uv run pytest tests/test_llm.py` shows the orchestrator model uses `openai/gpt-4o-mini` and temperature 0.3, and that search and judge use their registered model IDs and temperatures, without calling the API.
- [x] 3.2 Keep `image` as a registry entry only: the factory raises a clear error for that role. Verify `tests/test_llm.py` asserts that error.

## 4. Langfuse tracing

- [x] 4.1 Add a tracing helper in `src/tastyai/tracing.py` that records each factory chat-model call as a Langfuse generation carrying the model ID and token usage, using `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, and `LANGFUSE_BASE_URL`. Verify `uv run pytest tests/test_tracing.py` shows the helper is configured from those settings and that raw secrets are absent from its string form.
- [x] 4.2 Wire the helper into the factory so every chat model it returns is traced. Verify `tests/test_llm.py` shows the returned model is instrumented with that helper.
- [x] 4.3 Accept a user ID and tags on a call and attach them to the resulting trace. Verify `tests/test_tracing.py` records user ID `mati` and the supplied tags on the trace metadata.

## 5. End-to-end smoke check

- [x] 5.1 Add `scripts/smoke_llm.py` that loads settings, makes one orchestrator chat-model call with user ID `mati` and tags, and exits 0. Verify `uv run python scripts/smoke_llm.py` succeeds and its output does not contain the raw API keys.
- [x] 5.2 After that smoke run, confirm in Langfuse (`https://us.cloud.langfuse.com`) one new trace for user `mati` whose generation shows model ID `openai/gpt-4o-mini`, token usage, and a cost in USD greater than zero and close to the OpenRouter activity charge.
