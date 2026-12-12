# observability Specification

## Purpose

TBD - created by archiving change add-project-foundation. Update Purpose after archive.

## Requirements

### Requirement: Every LLM call is traced
The system SHALL record every chat model call made through the factory as a Langfuse generation that includes the model ID and token usage.

#### Scenario: Smoke call
- **WHEN** `scripts/smoke_llm.py` runs successfully
- **THEN** Langfuse shows one new trace containing the request with the model ID and token usage.

### Requirement: Session and user attribution
The system SHALL add a user ID and tags to a call, and SHALL apply them to the resulting trace.

#### Scenario: Session and user set
- **WHEN** a call runs with user ID `mati`
- **THEN** the trace appears under that session and that user in Langfuse

### Requirement: Cost is visible
Each traced generation SHALL show a cost in USD greater than zero.

#### Scenario: Cost after the smoke call
- **WHEN** the smoke call's generation is opened in Langfuse
- **THEN** its cost is greater than $0 and close to the charge on the OpenRouter activity page
