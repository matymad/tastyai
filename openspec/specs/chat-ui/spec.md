# chat-ui Specification

## Purpose

TBD - created by archiving change add-chat-ui. Update Purpose after archive.

## Requirements

### Requirement: Streamlit chat main area
The system SHALL provide a Streamlit chat UI that accepts user messages, displays assistant replies, and when a recipe has been presented SHALL show the recipe card content and the dish image when an image file is available.

#### Scenario: Chat turn
- **WHEN** the user sends a message in the chat input
- **THEN** the UI invokes the orchestrator graph for the active session
- **AND** the assistant reply appears in the message list

#### Scenario: Presented recipe
- **WHEN** graph state includes a recipe card (and image path) after selection
- **THEN** the main area shows the card content
- **AND** shows the image if the cached PNG exists

### Requirement: Sidebar session controls
The Streamlit sidebar SHALL allow setting a user id, starting a new conversation (new `thread_id`), and SHALL display the detected session language and active constraints from graph state.

#### Scenario: New conversation
- **WHEN** the user clicks “New conversation”
- **THEN** a new `thread_id` is used for subsequent messages
- **AND** the same `user_id` is retained unless the user changes it

#### Scenario: Language and constraints visible
- **WHEN** the session has a locked language and active constraints
- **THEN** the sidebar shows that language and those constraints

### Requirement: Langfuse session link
The sidebar SHALL provide a link to the Langfuse UI for the current chat session so the demo can open the matching trace/session view.

#### Scenario: Link present
- **WHEN** a session id / thread is active
- **THEN** the sidebar exposes a URL derived from `LANGFUSE_BASE_URL` and that session identifier

### Requirement: Async bridge
The UI SHALL invoke the async orchestrator/MCP stack through a single long-lived asyncio loop (or equivalent bridge) and SHALL NOT call nested `asyncio.run` per chat message in a way that breaks the running loop.

#### Scenario: Multi-turn without loop errors
- **WHEN** the user sends multiple messages in one browser session
- **THEN** each turn completes without asyncio event-loop runtime errors from nested loop creation

### Requirement: End-to-end demo session
A manual (or scripted) browser run of the course-style multi-turn conversation SHALL complete in Streamlit and appear as one Langfuse session for that chat.

#### Scenario: Five-message Spanish flow
- **WHEN** the user runs the demo multi-turn flow in the UI (find → refine → compare → compare → present)
- **THEN** replies and card/image behave coherently in the browser
- **AND** Langfuse shows a single session aggregating those turns
