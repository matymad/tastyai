# llm-gateway Specification

## Purpose

TBD - created by archiving change add-project-foundation. Update Purpose after archive.

## Requirements

### Requirement: Configuration from environment
The system SHALL load settings from environment variables and the project's `.env` file, and SHALL stop at startup with an error when a variable is missing.

#### Scenario: All variables present
- **WHEN** `.env` defines `OPENROUTER_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_BASE_URL`
- **THEN** settings load without error

### Requirement: Model registration by role
The system SHALL map each role (`orchestrator`, `search`, `judge`, `image`) to an OpenRouter model ID and temperature.

#### Scenario: Default model
- **WHEN** setting a model for `orchestrator`
- **THEN** the registry returns `openai/gpt-4o-mini` for that role

### Requirement: Chat model factory
The system SHALL provide one function that returns a chat model for a given role, configured to call OpenRouter with that role's model ID and temperature.

#### Scenario: Orchestrator model
- **WHEN** code requests the chat model for `orchestrator`
- **THEN** it receives a model that targets OpenRouter with the default's model ID which is `openai/gpt-4o-mini`

### Requirement: Secrets stay out of logs and traces
The system SHALL NOT print API keys or send them to Langfuse.

#### Scenario: Settings are displayed
- **WHEN** the settings object is printed or logged
- **THEN** API keys appear masked
