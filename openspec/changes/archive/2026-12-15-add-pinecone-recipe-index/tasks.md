# Tasks

## 1. Dependencies and config

- [x] 1.1 Add `pinecone` (SDK ≥ 10.1) and verify `uv sync` completes and `uv run python -c "import pinecone"` exits 0.
- [x] 1.2 Load `PINECONE_API_KEY` as `SecretStr` from the environment and `.env`, plus optional index-name and host overrides (defaults: index `tastyai-recipes`, no host override). Update `.env.example` with the names only. Setup and ingest fail fast with a message that names `PINECONE_API_KEY` when it is unset. Verify a unit test shows the masked form, the raw key is absent from the output, and the missing-key path names the variable. Do not log the key or send it to Langfuse.

## 2. Layout

- [x] 2.1 Create `src/tastyai/index/` (`client`, `mapping`, `ingest`, `search`), `tests/index/`, `scripts/ingest_pinecone.py`, and `scripts/smoke_pinecone_search.py`. Verify `uv run python -c "import tastyai.index"` exits 0.

## 3. Index client

- [x] 3.1 Implement a Documents API client that creates or reuses index `tastyai-recipes` with integrated embedding model `llama-text-embed-v2`. Reuse the index when it already exists; recreate it only when the mapping is incompatible. Verify with a mocked SDK (no live Pinecone) that a missing index is created with that model and an existing compatible index is reused.

## 4. Document mapping

- [x] 4.1 Map one catalog row to one document whose `_id` is the stable `recipe_id`. Build `search_text` from title (`clean_title` when present, else `title`), description, cuisine, meal types, diet tags, main ingredients (`ner` when present, else a short ingredient list), and total time (`total_time_minutes`). Omit full directions and step text from `search_text`. Verify `tests/index/test_mapping.py` on a fixture with long directions: `search_text` includes those summary fields and does not include the step text.
- [x] 4.2 Attach filter fields `total_minutes` (from `total_time_minutes`), `carbs_g`, `calories_kcal`, `cuisine`, `meal_types`, and `diet_tags`, and store display fields including `ingredients`, `directions`, and the other catalog columns later MCP `get_recipe` needs. Verify the fixture document carries those filter and display fields and that a second map of the same `recipe_id` keeps the same `_id`.

## 5. Batched ingest

- [x] 5.1 Read `data/processed/recipes.parquet` and upsert documents in batches of at most 96, with exponential backoff on HTTP 429. Upsert by `recipe_id` so a repeat ingest replaces the same document. Support `--limit`. Verify a mocked run with `--limit 200` upserts at most 200 documents, splits them into batches of ≤96, and retries a 429 before succeeding. No live Pinecone in pytest.
- [x] 5.2 Wire `scripts/ingest_pinecone.py` to that ingest (default catalog path, `--limit` for partial runs). Verify `uv run python scripts/ingest_pinecone.py --help` exits 0.

## 6. Filtered semantic search

- [x] 6.1 Implement search by semantic text plus metadata filters (at least max `carbs_g` and `cuisine`) and return ranked hits with ids and the stored fields needed to check a result. Verify a mocked query for "low carb italian dinner" with `carbs_g <= 20` returns only hits that satisfy the carbs filter when `carbs_g` is present.
- [x] 6.2 Add `scripts/smoke_pinecone_search.py` that runs a semantic-plus-filter query (default: "low carb italian dinner" with `carbs_g <= 20`) and a Spanish query against the English catalog. Verify `uv run python scripts/smoke_pinecone_search.py --help` exits 0. Do not wrap this in FastMCP.

## 7. Automated checks

- [x] 7.1 Ensure `uv run pytest tests/index` passes with fixtures and mocks only (no live Pinecone).
- [x] 7.2 Ensure `uv run ruff check src/tastyai/index scripts/ingest_pinecone.py scripts/smoke_pinecone_search.py tests/index` passes.

## 8. Manual verification (done by me, not the agent)

- [x] 8.1 Confirm `PINECONE_API_KEY` is set and a setup/ingest run creates or reuses index `tastyai-recipes` with `llama-text-embed-v2`.
- [x] 8.2 Run `uv run python scripts/ingest_pinecone.py --limit 200` and confirm it finishes after any 429 retries.
- [x] 8.3 Run the smoke search: "low carb italian dinner" with `carbs_g <= 20` returns plausible recipes that satisfy the carbs filter, and a Spanish food query still returns relevant English-catalog ids.
- [x] 8.4 Run a full ingest of `data/processed/recipes.parquet` and confirm each catalog `recipe_id` is upserted once (a second run does not duplicate ids).
- [x] 8.5 Confirm logs and Langfuse do not contain the raw `PINECONE_API_KEY`.
