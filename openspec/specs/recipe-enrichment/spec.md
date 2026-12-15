# recipe-enrichment Specification

## Purpose

TBD - created by archiving change add-recipe-enrichment. Update Purpose after archive.

## Requirements

### Requirement: OpenRouter enrichment provider
The system SHALL enrich recipes by calling OpenRouter. The default enrichment model SHALL be `google/gemini-2.5-flash-lite`.

#### Scenario: Default enrichment model
- **WHEN** no enrichment model override is set
- **THEN** the enrich script sends chat completions to OpenRouter using model `google/gemini-2.5-flash-lite`

#### Scenario: Override model
- **WHEN** `MODEL_ENRICHMENT` is set to another OpenRouter model ID
- **THEN** enrichment uses that model ID on OpenRouter

### Requirement: Worker prompt and JSON-only output
Each enrichment call SHALL send exactly one recipe (title, ingredients, directions) and SHALL require a single JSON object matching the enrichment schema. The system SHALL NOT use conversational or advisory prompts (for example “how do I enrich 30,000 recipes”).

#### Scenario: JSON object returned
- **WHEN** a valid recipe is sent to the enricher
- **THEN** the parsed response is a JSON object with the enrichment fields
- **AND** the response contains no markdown fences or prose outside the JSON

### Requirement: Enrichment schema
Each successful enrichment SHALL include at least: `is_valid_recipe`, `clean_title`, `description`, `cuisine`, `meal_types`, `diet_tags`, `prep_time_minutes`, `cook_time_minutes`, `total_time_minutes`, `servings`, `difficulty`, `calories_kcal`, `protein_g`, `carbs_g`, `fat_g`, and `confidence` (0–1). Nutrition fields MAY be null when evidence is weak.

#### Scenario: Schema parse
- **WHEN** the model returns valid JSON for those fields
- **THEN** it is accepted into the enrichment cache keyed by `recipe_id`

### Requirement: Idempotent cache
The system SHALL append each attempt/result to `data/interim/enrichment.jsonl` and SHALL skip `recipe_id`s that already have a successful cached enrichment when the script is re-run.

#### Scenario: Resume after interrupt
- **WHEN** enrichment stops after N successful rows and is started again on the same candidates file
- **THEN** those N `recipe_id`s are not sent to the model again
- **AND** new rows continue to be appended to the same JSONL file

### Requirement: Deterministic validation
Before a recipe enters the processed catalog, the system SHALL apply deterministic checks: drop `is_valid_recipe=false`; require `total_time_minutes` in 5–600 when present; if calories and macros are all present, require calories ≈ 4·carbs + 4·protein + 9·fat within ±25%; when `time_minutes_signal` exists, flag or reject large disagreements with model total time per the design threshold.

#### Scenario: Invalid recipe flag
- **WHEN** `is_valid_recipe` is false
- **THEN** the row is excluded from the processed catalog

### Requirement: Processed catalog
The system SHALL write validated recipes to `data/processed/recipes.parquet` with a target of about 20,000 rows suitable for Pinecone, including original candidate fields plus enrichment fields needed for search filters and display.

#### Scenario: Catalog size band
- **WHEN** enrichment and validation finish on the 30k candidates (or a configured subset)
- **THEN** `data/processed/recipes.parquet` exists
- **AND** its row count is within the configured target band (default ~20k) or the run documents why fewer rows passed validation

### Requirement: Estimated nutrition labeling
Any downstream presentation of nutrition from this catalog SHALL treat values as estimates (enforced in later presentation change; enrichment SHALL store a clear estimated/provenance marker or nulls rather than claiming lab-accurate macros).

#### Scenario: Weak evidence
- **WHEN** ingredients do not support confident macro estimates
- **THEN** nutrition fields are null rather than invented precise numbers
