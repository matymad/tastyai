## MODIFIED Requirements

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
