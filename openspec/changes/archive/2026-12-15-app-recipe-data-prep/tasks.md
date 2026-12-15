# Tasks

## 1. Dependencies and layout

- [x] 1.1 Add `pandas`, `numpy`, `pyarrow`, and `ftfy` to project dependencies and verify `uv sync` completes and `uv run python -c "import pandas, numpy, pyarrow, ftfy"` exits 0.
- [x] 1.2 Create `src/tastyai/data/`, `tests/data/`, `data/raw/`, and `data/interim/` (gitignored heavy data paths). Verify the package imports with `uv run python -c "import tastyai.data"`.

## 2. Download and profile

- [x] 2.1 Implement `src/tastyai/data/download.py` to download RecipeNLG into `data/raw/` and skip files already present. Verify a dry run against an empty temp dir creates the expected shard files (or document the exact URLs/names in a unit test with a mocked downloader).
- [x] 2.2 Implement `src/tastyai/data/profile.py` with pandas/NumPy: row count, null/empty rates, `source` counts, length min/max/mean/percentiles for `title`/`ingredients`/`directions`, duplicate-title count, and ≥20 reject examples. Verify `uv run pytest tests/data/test_profile.py` on a tiny fixture DataFrame.
- [x] 2.3 Add `notebooks/01_profile_recipenlg.ipynb` that runs the profiler on downloaded data and shows ~2.23M rows plus both `Gathered` and `Recipes1M`. Verify the notebook runs end-to-end once data is present.

## 3. Cleanup and prefilter

- [x] 3.1 Implement `src/tastyai/data/cleanup.py` to parse JSON ingredient/direction lists, drop unparseable or empty titles, drop junk (e.g. title `"x"`, directions `"Double recipe for more chicken."`), and drop titles outside 3–100 characters. Verify `tests/data/test_cleanup.py` covers those cases with fixtures only.
- [x] 3.2 Cap prefilter output at 60,000 recipes by default and ensure each kept row has non-empty title and parseable lists. Verify a fixture of >60k valid-looking rows yields ≤60k after cleanup with defaults.

## 4. Post-filter, signals, sample

- [x] 4.1 Implement `src/tastyai/data/postfilter.py`: keep 3–20 ingredients, ≥2 steps, title length 3–80, directions text 100–3,000 chars, cooking verbs present, drop non-food blocklist hits (e.g. `soap`), dedupe on normalized title + ingredient set. Verify `tests/data/test_postfilter.py`.
- [x] 4.2 Extract optional `time_minutes_signal` (regex; "Bake at 350 for 1 hour" → 60) and boolean `high_carb_signal` from NER/ingredients. Verify those cases in unit tests.
- [x] 4.3 Sample exactly 30,000 candidates across ≥8 keyword categories; force-include demo keywords `cacciatore`, `lasagna`, `zucchini`, `parmesan`/`parmigiana`, `skillet` when present after filtering. Write `data/interim/candidates.parquet` with required columns `recipe_id`, `title`, `ingredients`, `directions`, `ner`, `link`, `source`. Verify schema and sample logic on a mid-size fixture (scale counts down in tests if needed, but keep the production default at 30k).

## 5. CLI and automated checks

- [x] 5.1 Add `scripts/prepare_dataset.py` wiring download → profile/cleanup → postfilter/signals → 30k sample, with `--limit` for small runs. Verify `uv run python scripts/prepare_dataset.py --help` exits 0.
- [x] 5.2 Ensure `uv run pytest tests/data` passes with fixtures only (Langfuse/OpenRouter not required).
- [x] 5.3 Ensure `uv run ruff check src/tastyai/data scripts/prepare_dataset.py tests/data` passes.

## 6. Manual verification (done by me, not the agent)

- [x] 6.1 Run `uv run python scripts/prepare_dataset.py --limit 200` and confirm `data/interim/candidates.parquet` exists.
- [x] 6.2 Open `data/interim/candidates.parquet` and confirm required columns; spot-check ~20 rows for sanity.
- [x] 6.3 Run a full (or near-full) prepare and confirm ~30k rows, ≥8 keyword categories, and demo keywords present when available in the filtered set.
- [x] 6.4 Run the profile notebook once and keep key stats for the architecture notes.
