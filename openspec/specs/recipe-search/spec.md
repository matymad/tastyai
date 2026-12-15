# recipe-search Specification

## Purpose

TBD - created by archiving change add-recipe-search-agent. Update Purpose after archive.

## Requirements

### Requirement: Search brief and result schemas
The system SHALL accept a `SearchBrief` (English semantic query, hard constraints, soft preferences, desired option count to 2–3) and SHALL return a structured `SearchResult` with up to that many candidates (id, title, key facts) plus notes on any constraints that were relaxed.

#### Scenario: Structured output
- **WHEN** the search agent completes successfully for a valid brief
- **THEN** the response parses as `SearchResult`
- **AND** it contains 2 or 3 candidates unless the catalog cannot satisfy the brief even after allowed relaxations

#### Scenario: Tool usage
- **WHEN** the agent needs catalog data
- **THEN** its tool calls target the MCP catalog tools
- **AND** no Pinecone client is invoked inside the search agent module

### Requirement: Query reformulation
When initial results are empty or clearly miss the brief, the agent SHALL reformulate the semantic query and/or filters (including consulting `list_facets` when filter values are uncertain) before giving up or relaxing constraints.

#### Scenario: Poor first hit
- **WHEN** the first `search_recipes` call returns irrelevant or empty results for a feasible brief
- **THEN** the agent performs at least one additional search with a rewritten query or adjusted filters

### Requirement: Ordered constraint relaxation
The agent SHALL relax the least important soft preference before relaxing hard constraints, SHALL record what was relaxed in `SearchResult`, and SHALL NEVER relax allergy constraints or `exclude_ids` / hard ingredient exclusions.

#### Scenario: Impossible search needs relaxation
- **WHEN** the brief combines constraints that yield no hits (e.g. vegan, low-carb, Mexican, under 20 minutes)
- **THEN** the agent may relax a non-allergy constraint
- **AND** the result notes which constraint(s) were relaxed
- **AND** excluded ids and allergy exclusions remain honored

### Requirement: Catalog tool budget
Structured output requires a tool call on every model turn. The agent SHALL enforce a per-tool call budget and SHALL return a `SearchResult` when that budget is spent, rather than continuing until the graph recursion limit. `search_recipes` SHALL be called at most 3 times: the first search, one rewrite, and one relaxation search. `list_facets` SHALL be called at most once. `get_recipe` SHALL be called at most `k` times, and only for a candidate the agent will return. Once a catalog tool reaches its budget, the agent SHALL NOT call it again. When every catalog tool is spent, the agent SHALL return a `SearchResult`, with fewer than `k` candidates if the catalog still falls short.

#### Scenario: Search budget
- **WHEN** the agent has already called `search_recipes` three times
- **THEN** it does not call `search_recipes` again
- **AND** the run still completes with a `SearchResult`

#### Scenario: Facet and recipe budgets
- **WHEN** the agent has called `list_facets` once and `get_recipe` `k` times
- **THEN** it does not call `list_facets` or `get_recipe` again

#### Scenario: Short catalog
- **WHEN** the catalog still cannot fill `k` candidates after the allowed searches
- **THEN** the agent returns a `SearchResult` with fewer candidates
- **AND** it does not keep calling catalog tools

### Requirement: Traced smoke run
A smoke script SHALL run the search agent on a hard multi-constraint brief and SHALL emit a Langfuse trace that shows multiple tool iterations when reformulation or relaxation occurs.

#### Scenario: Hard query visible in Langfuse
- **WHEN** smoke runs a brief such as "vegan low-carb Mexican under 20 minutes"
- **THEN** Langfuse shows a trace for that run
- **AND** the trace includes more than one catalog tool call when the first search is insufficient
- **AND** the result includes a relaxation note if constraints were loosened
