# Add chat UI

## Why
The course demo and day-to-day use need a browser chat, not only terminal smokes. A Streamlit UI lets the user run the full Spanish multi-turn flow, see the recipe card and image, switch user/session, and open the matching Langfuse session—while the orchestrator graph and MCP stack stay unchanged underneath.

## What Changes
- Add `app/streamlit_app.py`: main chat area (messages, recipe card markdown, dish image) and sidebar (user id, new conversation, language, active constraints, Langfuse link).
- Bridge Streamlit’s sync model to the async LangGraph/MCP stack via one long-lived background asyncio loop.
- Wire UI sessions to checkpointer `thread_id` + `user_id` and Langfuse session attribution.
- Document run order: Langfuse Docker, MCP server, then Streamlit.

## Capabilities
### New Capabilities
- `chat-ui`: Streamlit chat surface, sidebar controls, async bridge, Langfuse session link.

## Impact
- New code: `app/streamlit_app.py`, small UI helpers if needed, light UI tests or smoke checklist.
- Dependency: `streamlit`.
- External: Langfuse, MCP catalog server, OpenRouter (via existing graph).
