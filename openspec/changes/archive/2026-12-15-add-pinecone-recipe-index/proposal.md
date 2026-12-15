# Add Pinecone recipe index

## Why
The search agent must find recipes by meaning and filters (cooking time, carbohidrats, cuisine, diet). Pinecone will be used for that purpose, to make search easy and cheap to find text through embeddings.

## What Changes
- Create a Documents API index `tastyai-recipes` with integrated embedding (`llama-text-embed-v2`).
- Map each recipe from the ~30k list to a document: embedded `search_text`, filterable metadata, and display fields (`ingredients`, `directions`).
- Idempotent batched ingest from `data/processed/recipes.parquet` (batch size 96, retry on 429, stable document IDs).
- Smoke searches proving semantic + filter behavior.

## Capabilities
### New Capabilities
- `recipe-index`: Pinecone index lifecycle, document mapping, ingest, and smoke search.

## Impact
- New code: `src/tastyai/index/` (client, mapping, ingest, search helpers), `scripts/ingest_pinecone.py`, `scripts/smoke_pinecone_search.py`, `tests/index/`.
- New dependency: `pinecone` (SDK ≥ 10.1).
- External: Pinecone Starter; ~23k docs.
- Secrets: `PINECONE_API_KEY` (and optional index/host overrides) in `.env` / `.env.example`.