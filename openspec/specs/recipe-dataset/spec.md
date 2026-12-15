# recipe-dataset Specification

## Purpose

TBD - created by archiving change app-recipe-data-prep. Update Purpose after archive.

## Requirements

### Requirement: Dataset download
The system SHALL download the RecipeNLG dataset into `data/raw/` and SHALL skip a shard that is already present.

#### Scenario: Fresh download
- **WHEN** `data/raw/` is empty and the prepare script runs
- **THEN** all shards are saved under `data/raw/`

#### Scenario: Resume
- **WHEN** a shard file is already present and non-empty
- **THEN** that shard is not downloaded again

### Requirement: Dataset profile with pandas and NumPy
The system SHALL profile the dataset with pandas and NumPy and produce a report that includes row count, null/empty rates per column, counts per `source`, title and text-length distributions (min, max, mean, percentiles), duplicate-title count, and at least twenty examples of rejected rows.

#### Scenario: Profile notebook
- **WHEN** `notebooks/01_profile_recipenlg.ipynb` is run against the downloaded shards
- **THEN** the report shows N rows and both `Gathered` and `Recipes1M` sources
- **AND** it includes NumPy-backed length percentiles for `title`, `ingredients`, and `directions`

### Requirement: Pandas cleanup
The system SHALL clean rows with pandas and NumPy before the catalog filters: parse JSON-encoded lists, drop null or empty titles, drop junk rows, and drop titles outside 3–100 characters. The default prefilter SHALL keep at most 60,000 recipes, and each kept recipe SHALL have a non-empty title and parseable ingredients and directions lists.

#### Scenario: Caps prefilter volume
- **WHEN** the prepare script runs with defaults
- **THEN** the prefilter output has at most 60,000 recipes
- **AND** each kept recipe has a non-empty title and parseable ingredients and directions lists

#### Scenario: Drops obvious junk early
- **WHEN** a row has title "x" or directions equal to "Double recipe for more chicken."
- **THEN** that row is excluded during cleanup

#### Scenario: Vectorized length filter
- **WHEN** titles shorter than 3 or longer than 100 characters are present
- **THEN** those rows are dropped during the pandas cleanup step

### Requirement: Post-filter
After cleanup, the system SHALL drop recipes with fewer than 3 or more than 20 ingredients, fewer than 2 direction steps, title length outside 3–80 characters, directions text outside 100–3,000 characters, missing cooking verbs, or a hit on the non-food blocklist, and SHALL deduplicate on normalized title plus ingredient set.

#### Scenario: Non-food blocklist
- **WHEN** a recipe's ingredients include "soap"
- **THEN** it is excluded from `candidates.parquet`

### Requirement: Free signals
The system SHALL extract an optional total-time signal from direction text with regex, and a boolean high-carb signal from NER or ingredients using a fixed carb-heavy term list.

#### Scenario: Time signal
- **WHEN** directions contain "Bake at 350 for 1 hour"
- **THEN** `time_minutes_signal` is 60

#### Scenario: High-carb signal
- **WHEN** a recipe's ingredients or NER include a carb-heavy term such as "pasta" or "rice"
- **THEN** `high_carb_signal` is true

### Requirement: Candidate catalog schema
Each candidate recipe SHALL include `recipe_id`, `title`, `ingredients` (list of strings), `directions` (list of strings), `ner` (list of strings), `link`, `source`, `time_minutes_signal`, and `high_carb_signal`.

#### Scenario: Output file
- **WHEN** preparation finishes successfully
- **THEN** `data/interim/candidates.parquet` exists
- **AND** every row has the required fields above

### Requirement: Diversity sample
The final candidate set SHALL contain 30,000 recipes drawn across cuisine and meal keyword categories, and SHALL force-include recipes matching the demo keywords `cacciatore`, `lasagna`, `zucchini`, `parmesan`/`parmigiana`, and `skillet` when present after filtering.

#### Scenario: Demo keywords present
- **WHEN** preparation finishes and the filtered set is large enough to sample
- **THEN** the candidate set includes at least one recipe whose title or ingredients match each demo keyword that existed in the filtered set

#### Scenario: Bucket coverage
- **WHEN** preparation finishes and the filtered set contains matches for at least eight keyword categories
- **THEN** at least eight keyword categories each contribute one or more recipes
