# Add recipe enrichment

## Why
RecipeNLG candidates lack cook time, cuisine, diet tags, and nutrition. The search agent and Pinecone filters need those fields. Enrichment uses OpenRouter `google/gemini-2.5-flash-lite`, the same model already registered for search.

## What Changes
- Add a `RecipeEnrichment` schema and a worker-style prompt (JSON only; one recipe per call).
- Call OpenRouter (`google/gemini-2.5-flash-lite`) via the OpenAI-compatible API; cache every response in `enrichment.jsonl` for resume.
- Deterministically, validate enrichments and write a ~20k catalog to `data/processed/recipes.parquet`.

## Capabilities
### New Capabilities
- `recipe-enrichment`: OpenRouter enrichment, caching, validation, and processed catalog schema.

## Impact
- New code: `src/tastyai/enrichment/` (schema, prompt, client, validate, catalog), `scripts/enrich_recipes.py`, `tests/enrichment/`.
- Dependencies: reuse `langchain-openai` / the OpenRouter chat client.
- External: OpenRouter chat completions, model `google/gemini-2.5-flash-lite`.
- Cost: OpenRouter usage for the enrichment batch, traced with the other gateway calls.