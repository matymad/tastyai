## MODIFIED Requirements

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
