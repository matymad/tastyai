## MODIFIED Requirements

### Requirement: Session checkpointer
The system SHALL persist orchestrator graph state per chat session using `AsyncSqliteSaver`, keyed by `thread_id`. The default path SHALL be `data/state/checkpoints.sqlite`. A caller SHALL be able to pass a different state directory, and when it does the checkpointer file SHALL be created in that directory and the default file SHALL NOT be opened.

#### Scenario: Resume same thread
- **WHEN** a user continues an existing `thread_id` after a process restart
- **THEN** prior messages and structured state fields for that thread are available to the graph

#### Scenario: New thread is isolated
- **WHEN** a new `thread_id` is started for the same `user_id`
- **THEN** that thread does not reuse the previous thread's message checkpoint
- **AND** long-term profile for the user may still load via `load_context`

#### Scenario: Overridden state directory
- **WHEN** a caller passes a state directory other than `data/state`
- **THEN** the checkpointer file is created in that directory
- **AND** `data/state/checkpoints.sqlite` is not opened

### Requirement: User profile store
The system SHALL store one `UserProfile` per `user_id` in `AsyncSqliteStore` under namespace `("users", user_id)`, including at least language, diet, allergies, dislikes, favorite cuisines, usual time budget, chosen recipes, and a one-line last-session summary. The default path SHALL be `data/state/memory.sqlite`. A caller SHALL be able to pass a different state directory, and when it does the profile store SHALL be created in that directory and the default file SHALL NOT be opened.

#### Scenario: New user
- **WHEN** no profile exists for `user_id`
- **THEN** `load_context` uses an empty/default profile without failing

#### Scenario: Profile round-trip
- **WHEN** a profile is written for a user
- **THEN** a later `load_context` for that `user_id` returns the stored fields

#### Scenario: Overridden state directory
- **WHEN** a caller passes a state directory other than `data/state`
- **THEN** the profile store is created in that directory
- **AND** `data/state/memory.sqlite` is not opened
