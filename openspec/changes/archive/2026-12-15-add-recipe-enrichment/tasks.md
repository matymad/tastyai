# Tasks

## 1. Config and layout

- [x] 1.1 Add `MODEL_ENRICHMENT` (default `google/gemini-2.5-flash-lite`) on the existing OpenRouter client. Update `.env.example` with the name only. Verify settings load and a different `MODEL_ENRICHMENT` value overrides that model id in a unit test.
- [x] 1.2 Create `src/tastyai/enrichment/` (`schema`, `prompt`, `client`, `validate`, `catalog`), `tests/enrichment/`, and `data/processed/` (gitignored). Verify `uv run python -c "import tastyai.enrichment"` exits 0.

## 2. Schema, prompt, client

- [x] 2.1 Implement Pydantic `RecipeEnrichment` with fields from design D3 (`is_valid_recipe`, `clean_title`, `description`, `cuisine`, `meal_types`, `diet_tags`, times, `servings`, `difficulty`, macros, `confidence`; nutrition nullable). Verify fixture JSON round-trips in `tests/enrichment/test_schema.py`.
- [x] 2.2 Implement worker prompt builder: system = JSON only / no prose; user = schema reminder + one recipe (`title`, `ingredients`, `directions`); fixed diet allow-list. Verify the built messages never contain advisory phrasing and always include exactly one recipe.
- [x] 2.3 Implement the OpenRouter client (JSON mode) for `google/gemini-2.5-flash-lite`: one recipe per call, parse into `RecipeEnrichment`, one retry on parse failure, then record failure and continue. Stub/fake responses in tests (valid JSON + chatty failure). Verify no live OpenRouter is required for pytest.

## 3. Cache and CLI

- [x] 3.1 Implement append-only `data/interim/enrichment.jsonl` keyed by `recipe_id`; resume skips successful IDs. Verify interrupt/resume fixture: N successes are not re-sent; new rows append to the same file.
- [x] 3.2 Add `scripts/enrich_recipes.py` reading `data/interim/candidates.parquet`, writing the JSONL cache, with `--limit` for small runs. Verify `uv run python scripts/enrich_recipes.py --help` exits 0.
- [x] 3.3 Wire optional Langfuse tag/session `enrichment` when tracing is enabled, and record OpenRouter cost on that path. Verify the tracing-off path works in unit tests.

## 4. Validation and catalog

- [x] 4.1 Implement validators (D6): drop `is_valid_recipe=false`; total time 5–600 when present; calories ≈ 4C+4P+9F ±25% when all macros set; reject vs `time_minutes_signal` if >2× or >90 min gap; strip unknown diet tags; store estimated/provenance marker or nulls for weak nutrition. Verify each rule in `tests/enrichment/test_validate.py` with fixtures only.
- [x] 4.2 Build `data/processed/recipes.parquet` from candidates + successful validated enrichments (candidate fields + enrichment fields for filters/display). Verify schema and join logic on a mid-size fixture.
- [x] 4.3 Report progress toward the ~20k target (or document shortfall). Verify the catalog builder/CLI surfaces row count and whether the ~20k band was met.

## 5. Automated checks

- [x] 5.1 Ensure `uv run pytest tests/enrichment` passes with fixtures/stubs only (no live OpenRouter).
- [x] 5.2 Ensure `uv run ruff check src/tastyai/enrichment scripts/enrich_recipes.py tests/enrichment` passes.

## 6. Manual verification (done by me, not the agent)

- [x] 6.1 Confirm `OPENROUTER_API_KEY` is set and a short enrich call uses `google/gemini-2.5-flash-lite` on OpenRouter.
- [x] 6.2 Run `uv run python scripts/enrich_recipes.py --limit 50`; hand-review ~20 enrichments; tighten prompt/validators if needed.
- [x] 6.3 Long run with resume toward ~20k validated rows; confirm cached successes are not re-sent; produce `data/processed/recipes.parquet` in the ~20k band (or document why fewer).
- [x] 6.4 Spot-check cuisine/time/diet; confirm nutrition is estimated or null; confirm OpenRouter activity shows `google/gemini-2.5-flash-lite`.
