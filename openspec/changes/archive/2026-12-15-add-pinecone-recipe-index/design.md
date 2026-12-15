## Context
Ingest the enriched catalog (`data/processed/recipes.parquet`, ~23k) into Pinecone so the search agent can do semantic + filtered retrieval. Use integrated embedding (`llama-text-embed-v2`).

## Goals / Non-Goals
Goals:
- Create/reuse Documents API index `tastyai-recipes`.
- Map recipes → documents (`search_text`, filters, display fields).
- Idempotent batched upsert with `--limit`. Smoke semantic and filter search.

## Decisions
### D1: Documents API + integrated embedding
Pinecone embeds `search_text` with `llama-text-embed-v2`.

### D2: Index `tastyai-recipes`
One project index; reuse if present. Recreate only on incompatible mapping changes.

### D3: Compact `search_text`
Build from title, description, cuisine, meal types, diet tags, main ingredients, total time — not full directions. Steps stay as stored fields for display / later `get_recipe`.

### D4: Filter + display fields
Filters: at least `total_minutes`, `carbs_g`, `calories`/`calories_kcal`, `cuisine`, `meal_types`, `diet_tags`. Store `ingredients`, `directions`, and other catalog fields MCP will need. Document `_id` = stable `recipe_id` (upsert).

### D5: Batch ≤96 + 429 backoff
Upsert in batches of at most 96 (Pinecone limit when it embeds on ingest); exponential backoff on 429; `--limit` for smoke runs.

### D6: Smoke search before MCP
CLI search scripts prove the index (e.g. “low carb italian dinner” + `carbs_g <= 20`, plus a Spanish query) before Change 5 wraps it in FastMCP.

### D7: Layout
`src/tastyai/index/{client,mapping,ingest,search}.py`, `scripts/ingest_pinecone.py`, `scripts/smoke_pinecone_search.py`, `tests/index/` (mapping/unit with mocks; live smoke manual). `PINECONE_API_KEY` in `.env`; never log the key.
