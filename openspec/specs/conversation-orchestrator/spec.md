# conversation-orchestrator Specification

## Purpose

TBD - created by archiving change add-conversation-orchestrator. Update Purpose after archive.

## Requirements

### Requirement: Orchestrator graph and state
The system SHALL run a LangGraph `StateGraph` that loads context, runs an orchestrator agent with tools, and ends with a real `memory_writer` after each turn. Graph state SHALL include messages, user_id, language, active_constraints, candidates, selected_recipe_id, and recipe_card.

#### Scenario: Graph runs a turn
- **WHEN** a user message is submitted for a session
- **THEN** the graph executes load_context and the orchestrator path
- **AND** state after the turn contains an assistant reply in `messages`

#### Scenario: Present without searching again
- **WHEN** candidates already exist and the user selects one
- **THEN** `present_recipe` runs
- **AND** state `selected_recipe_id` and `recipe_card` are written for that choice
- **AND** a new `find_recipes` search is not required for that presentation turn

#### Scenario: Stub replaced
- **WHEN** a turn completes successfully
- **THEN** `memory_writer` runs the propose/merge path
- **AND** graph state for the `thread_id` is checkpointed for later resume

### Requirement: Session language lock
The system SHALL detect the language of the user's first message (lingua) and SHALL reply in that language for the rest of the session.

#### Scenario: Spanish request
- **WHEN** the first message is Spanish (e.g. seeking an Italian low-carb dinner)
- **THEN** every orchestrator user-facing reply in that session is in Spanish

### Requirement: find_recipes tool
The orchestrator SHALL expose `find_recipes`, which builds a `SearchBrief` from state, calls the recipe search agent, and writes 2–3 candidates into state (including exclude_ids for recipes already shown when refining).

#### Scenario: First search
- **WHEN** the user asks for recipes matching constraints and no candidates exist yet
- **THEN** the orchestrator calls `find_recipes`
- **AND** state `candidates` contains 2 or 3 options (or fewer only if the catalog cannot provide more after search rules)

#### Scenario: Refinement
- **WHEN** the user asks for something quicker (or similar) after suggestions
- **THEN** `find_recipes` merges prior constraints with the new constraint
- **AND** previously shown recipe ids are excluded
- **AND** new suggestions remain consistent with earlier hard constraints unless the search agent reported a relaxation

### Requirement: compare_recipes tool
The orchestrator SHALL expose `compare_recipes` as a deterministic function over current candidates (and selection references), returning exact numeric comparisons without calling the search agent.

#### Scenario: Compare prep time
- **WHEN** the user asks how prep/total time of the first option compares to the second
- **THEN** the orchestrator uses `compare_recipes` on state candidates
- **AND** no new catalog search is performed for that turn

#### Scenario: Compare carbs
- **WHEN** the user asks which option has fewer carbohydrates
- **THEN** the reply uses catalog/candidate carb values via `compare_recipes`

### Requirement: Off-topic handling
The orchestrator SHALL politely redirect messages that are not about finding, refining, comparing, or choosing recipes, without inventing catalog results.

#### Scenario: Off-topic
- **WHEN** the user asks something unrelated to meals/recipes
- **THEN** the assistant redirects to recipe help
- **AND** does not call `find_recipes` solely for that off-topic ask

### Requirement: Spanish demo smoke test
A terminal smoke script SHALL run the multi-turn Spanish conversation from the course brief (find Italian low-carb dinner → ask for something quicker → compare times → compare carbs) and SHALL produce coherent Spanish replies with candidates in state after the find turn.

#### Scenario: Four-turn Spanish demo
- **WHEN** the smoke script runs one session that asks for an Italian low-carb dinner, then something quicker, then how the first option's time compares with the second, then which option has fewer carbohydrates
- **THEN** every user-facing reply is in Spanish
- **AND** the find turn leaves 2 or 3 candidates in state, or fewer when the catalog cannot provide more after search rules
- **AND** the quicker turn excludes the recipes already shown and keeps the earlier hard constraints unless the search agent reported a relaxation
- **AND** the time and carbohydrate turns use `compare_recipes` on those candidates and do not start a new catalog search
