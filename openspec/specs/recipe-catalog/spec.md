# recipe-catalog Specification

## Purpose

TBD - created by archiving change add-recipe-catalog-mcp-server. Update Purpose after archive.

## Requirements

### Requirement: MCP server process
The system SHALL run a FastMCP server named `recipe-catalog` over Streamable HTTP on `127.0.0.1:8001` (configurable), exposing the recipe catalog tools to MCP clients.

#### Scenario: Server starts
- **WHEN** the MCP server is started with valid Pinecone settings
- **THEN** it listens on the configured host/port
- **AND** an MCP client can list the catalog tools

### Requirement: search_recipes tool
The system SHALL expose `search_recipes` that accepts a semantic `query` and optional filters (`cuisine`, `meal_type`, `diet_tags`, `max_minutes`, `max_carbs_g`, `max_calories`, `exclude_ingredients`, `exclude_ids`, `top_k`) and SHALL return compact recipe summaries from the Pinecone index.

#### Scenario: Filtered semantic search
- **WHEN** a client calls `search_recipes` with query "low carb italian dinner" and `max_carbs_g=20`
- **THEN** the tool returns one or more summaries with `recipe_id` and title
- **AND** returned recipes respect the carbs filter when carb values are present

#### Scenario: Exclusions
- **WHEN** `exclude_ids` contains a recipe id that would otherwise rank highly
- **THEN** that id is not included in the results

### Requirement: get_recipe tool
The system SHALL expose `get_recipe(recipe_id)` that returns the full stored recipe record needed for presentation (including ingredients and directions).

#### Scenario: Known id
- **WHEN** `get_recipe` is called with an id present in the index
- **THEN** the response includes title, ingredients, directions, and enrichment fields used by the UI/card

#### Scenario: Unknown id
- **WHEN** `get_recipe` is called with an unknown id
- **THEN** the tool returns a clear not-found error (or empty result) without crashing the server

### Requirement: list_facets tool
The system SHALL expose `list_facets` that returns the valid values for filterable fields (at least cuisines, meal types, and diet tags) so clients only use filters that exist in the catalog.

#### Scenario: Facets for agent
- **WHEN** a client calls `list_facets`
- **THEN** the response includes non-empty value lists for the supported facet fields (or an explicit empty list when none exist)

### Requirement: Secrets stay server-side
The MCP tools SHALL NOT return API keys or raw Pinecone credentials in tool payloads.

#### Scenario: Tool payload inspection
- **WHEN** any catalog tool returns successfully
- **THEN** the payload contains recipe data only
- **AND** no `PINECONE_API_KEY` or equivalent secret appears

### Requirement: In-process testability
The catalog server SHALL be testable in-process with an MCP client adapter so automated tests can exercise tools without starting a separate browser session and without calling an LLM.

#### Scenario: Pytest tool list
- **WHEN** tests connect to the server in-process
- **THEN** they observe the three tools `search_recipes`, `get_recipe`, and `list_facets`
