# recipe-index Specification

## Purpose

TBD - created by archiving change add-pinecone-recipe-index. Update Purpose after archive.

## Requirements

### Requirement: Index creation
The system SHALL create (or reuse) a Pinecone Documents API index named `tastyai-recipes` configured for embeddings with model `llama-text-embed-v2`, using the Pinecone Python SDK 10.1 or newer.

#### Scenario: Fresh project
- **WHEN** the index does not exist and the ingest/setup script runs with a valid API key
- **THEN** index `tastyai-recipes` exists and is ready to accept documents

### Requirement: Document mapping
Each ingested recipe SHALL become one document whose `_id` is the stable `recipe_id`, with:
- an embedded text field `search_text` built from title, description, cuisine, meal types, diet tags, main ingredients, and total time (not full directions/steps).
- filterable fields including at least `total_minutes`, `carbs_g`, `calories` (or `calories_kcal`), `cuisine`, `meal_types`, and `diet_tags`.
- stored display fields including `ingredients` and `directions` (and other catalog fields needed for later MCP `get_recipe`).

#### Scenario: search_text omits steps
- **WHEN** a recipe with long directions is mapped
- **THEN** `search_text` includes title, description, cuisine, meal, diet, main ingredients, cooking time
- **AND** `search_text` does not include the full step-by-step directions

#### Scenario: Stable IDs
- **WHEN** the same `recipe_id` is ingested twice
- **THEN** Pinecone retains a single document for that id (upsert semantics)

### Requirement: Batched idempotent ingest
The system SHALL read `data/processed/recipes.parquet` and upsert documents in batches of at most 96, with retry/backoff on HTTP 429, and SHALL support `--limit` for partial runs.

#### Scenario: Small ingest
- **WHEN** ingest runs with `--limit 200`
- **THEN** at most 200 documents are upserted
- **AND** the script exits successfully after retries if transient 429s occur

#### Scenario: Full catalog
- **WHEN** ingest runs without a limiting flag on a ~30k catalog
- **THEN** each catalog `recipe_id` is represented in the index (upserted at least once)

### Requirement: Filtered semantic search
The system SHALL support querying by semantic text plus metadata filters (e.g. max carbs, cuisine) and return ranked hits with ids and stored fields needed for routine checks.

#### Scenario: Low-carb Italian dinner
- **WHEN** the query is approximately "low carb italian dinner" with filter `carbs_g <= 20` (and Italian/cuisine constraint as designed)
- **THEN** returned recipes are plausible matches
- **AND** each hit satisfies the carbs filter when `carbs_g` is present

#### Scenario: Non-English query
- **WHEN** a Spanish (or other non-English) food query is issued against the English catalog text
- **THEN** the search still returns relevant recipe ids (cross-lingual integrated embedding behavior)

### Requirement: Secrets and config
The system SHALL load `PINECONE_API_KEY` from the environment and SHALL NOT log or send the key to Langfuse.

#### Scenario: Missing key
- **WHEN** `PINECONE_API_KEY` is unset
- **THEN** setup/ingest fails fast with a message that names the variable
