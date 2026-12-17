# session-memory Specification

## Purpose

TBD - created by archiving change add-session-and-user-memory. Update Purpose after archive.

## Requirements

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

### Requirement: Compact profile injection
`load_context` SHALL inject a compact serialization of the user profile (about 150 tokens) into the orchestrator context for the turn.

#### Scenario: Returning preferences
- **WHEN** the profile lists an allergy or diet preference
- **THEN** that information is present in the context passed to the orchestrator for the turn

### Requirement: memory_writer propose and merge
After each orchestrator turn, `memory_writer` SHALL propose structured profile updates with a cheap utility model, apply a deterministic merge, and write to the store only when the merged profile differs from the previous value.

#### Scenario: Preference learned
- **WHEN** the user states a lasting preference (e.g. vegetarian or a disliked ingredient)
- **THEN** a subsequent load of that user's profile reflects the preference after merge

#### Scenario: No-op skip
- **WHEN** the turn adds no new profile facts
- **THEN** the store is not rewritten with a redundant identical profile (no-op / skip write)

### Requirement: Cross-session recall smoke
A smoke script SHALL run a session that establishes preferences, then start a new `thread_id` for the same `user_id` and SHALL show that recalled profile influences the new session (and is attributable in Langfuse via user/session ids).

#### Scenario: New session same user
- **WHEN** smoke completes profile-setting turns then opens a new thread for the same user
- **THEN** `load_context` supplies the remembered preferences
- **AND** the Langfuse trace for the new session is tagged with that `user_id`
