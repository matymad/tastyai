## Context
Enrich ~30k `candidates.parquet` for rows that lack cuisine, diet, reliable time, and nutrition facts. Call OpenRouter `google/gemini-2.5-flash-lite`. Output a validated ~23k catalog for Pinecone.

## Goals / Non-Goals
Goals:
- One-recipe JSON enrichment via OpenRouter; resumable JSONL cache; deterministic validation → `data/processed/recipes.parquet`.

## Decisions
### D1: OpenRouter model
Default `google/gemini-2.5-flash-lite` on the existing OpenRouter base URL (`MODEL_ENRICHMENT` overrides the model ID).

### D2: One recipe per call
One recipe per call keeps the JSON object reliable. Throughput via cache + sequential calls.

### D3: JSON + Pydantic
OpenRouter JSON mode → `RecipeEnrichment` (`is_valid_recipe`, `clean_title`, `description`, `cuisine`, `meal_types`, `diet_tags`, times, `servings`, `difficulty`, macros, `confidence`). Nutrition may be null. Parse fail → one retry, then record failure and continue.

### D4: Worker prompt
System: JSON only, no prose. User: schema + one recipe. Fixed diet allow-list. Never ask the model to “guide” a 30k pipeline.

### D5: Cache before validate
Append to `data/interim/enrichment.jsonl` by `recipe_id`; skip successes on resume. Validators build `recipes.parquet`.

### D6: Validation gates
Drop invalids; total time 5–600 when present; calories ≈ 4C+4P+9F ±25% when all set; reject vs `time_minutes_signal` if >2× or >90 min gap; strip unknown diet tags; target ~23k rows (enrich enough of the 30k candidates to hit the band; loosen slightly if yield is low and document why).

### D7: Layout
`src/tastyai/enrichment/{schema,prompt,client,validate,catalog}.py`, `scripts/enrich_recipes.py`, fixture-only `tests/enrichment/`. Optional Langfuse tag `enrichment`; tests stub the client. Enrichment calls go through OpenRouter, same as the other chat roles.
