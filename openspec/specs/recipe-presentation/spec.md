# recipe-presentation Specification

## Purpose

TBD - created by archiving change add-recipe-presentation-and-image. Update Purpose after archive.

## Requirements

### Requirement: present_recipe pipeline
The system SHALL provide a `present_recipe` flow that fetches a recipe by id via MCP `get_recipe`, builds a `RecipeCard`, translates user-facing card text into the session language, and stores the card (and markdown render) on orchestrator state.

#### Scenario: User selects a recipe
- **WHEN** the user chooses one of the suggested recipes
- **THEN** the system fetches that recipe over MCP
- **AND** state `selected_recipe_id` matches the choice
- **AND** state `recipe_card` contains title, ingredients, steps, times, and estimated nutrition fields

#### Scenario: Card language
- **WHEN** the session language is Spanish
- **THEN** the presented card text shown to the user is in Spanish

### Requirement: Estimated nutrition on the card
The RecipeCard SHALL label nutrition values as estimates (or omit nulls) and SHALL NOT present them as lab-measured facts.

#### Scenario: Nutrition label
- **WHEN** a card includes calorie or macro fields
- **THEN** the rendered card indicates they are estimated

### Requirement: Cached image generation
The system SHALL generate a dish image with the OpenRouter Images API using the configured image model, with an English prompt derived from title, description, and main ingredients, and SHALL save it to `data/images/<recipe_id>.png`, reusing the file on later presentations of the same id. Image generation SHALL be enabled by default. When a caller disables it, `present_recipe` SHALL still return the translated card and markdown and SHALL NOT call the Images API.

#### Scenario: First image
- **WHEN** a recipe is presented, image generation is enabled, and no cached image exists for its id
- **THEN** an image is requested from OpenRouter
- **AND** a PNG is written under `data/images/` for that `recipe_id`

#### Scenario: Cache hit
- **WHEN** the same `recipe_id` is presented again, image generation is enabled, and the PNG already exists
- **THEN** no new Images API call is made
- **AND** the existing file path is used

#### Scenario: Generation disabled
- **WHEN** image generation is disabled and a recipe is presented
- **THEN** no Images API call is made
- **AND** the translated card and markdown are still returned

### Requirement: Image cost in Langfuse
When a new image is generated, the system SHALL record the provider-reported cost (or equivalent usage cost) on the Langfuse trace for that run.

#### Scenario: Cost visible after generate
- **WHEN** smoke presents a recipe that triggers a new image
- **THEN** the Langfuse trace shows an image-related cost greater than zero (or the OpenRouter usage cost attached to the generation).
