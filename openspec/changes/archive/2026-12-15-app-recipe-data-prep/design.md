## Context
Prepare RecipeNLG for enrichment and Pinecone: 2.23M dirty rows, lack off cook time, cuisine type and nutrition facts. Uses pandas and NumPy only. The source is already a table, so document parsing is not part of this change.

## Goals / Non-Goals
Goals:
- Download into `data/raw/`, profile and clean with pandas/NumPy.
- Write a diverse 30k `data/interim/candidates.parquet`.

## Decisions
### D1: Download
Store RecipeNLG under `data/raw/`.

### D2: pandas/NumPy profile and cleanup
Profile: row count, null rates, `source` counts, length percentiles, duplicate titles, 20 reject examples.
Cleanup: parse JSON lists, drop junk, title length 3–100, cap at 60k.

### D3: Two-stage filters
Prefilter = cheap volume control.
Post-filter = stricter catalog rules (3–20 ingredients, ≥2 steps, title 3–80, directions 100–3000 chars, cooking verbs, blocklist e.g. `soap`, dedupe on title+ingredients).

### D4: Mapping and output
Required columns: `recipe_id`, `title`, `ingredients`, `directions`, `ner`, `link`, `source`. Add optional `time_minutes_signal` and `high_carb_signal`. Sample exactly 30k across ≥8 keyword categories; force-include demo keywords (`cacciatore`, `lasagna`, `zucchini`, `parmesan`/`parmigiana`, `skillet`).

### D5: Layout
`src/tastyai/data/{download,profile,cleanup,postfilter,sample}.py`, `scripts/prepare_dataset.py`, `notebooks/01_profile_recipenlg.ipynb`, fixture tests with no live API.

## Profile results
From one run of `notebooks/01_profile_recipenlg.ipynb` on the five shards in `data/raw/`. These are the dataset facts to carry into the architecture notes.

- 2,231,142 rows. `Gathered` 1,643,098. `Recipes1M` 588,044.
- 159,435 titles appear more than once. One title is empty. `ingredients`, `directions`, `link`, `source`, and `NER` have no null or empty cells.
- Title length in characters: min 0, mean 23.9, median 21, p95 47, p99 62, max 310.
- Ingredients text length: min 5, mean 259, median 225, p95 535, p99 748, max 11,018.
- Directions text length: min 5, mean 505, median 371, p95 1,354, p99 2,184, max 14,979.
- The first rejected rows are mostly titles longer than 100 characters. `Summer Chicken` is rejected because its only direction is "Double recipe for more chicken."
