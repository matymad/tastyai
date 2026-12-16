## Context
Changes 7–9 deliver orchestrator, presentation, and durable memory via scripts. Change 10 is the demo-facing Streamlit shell: same graph, visible card/image, user/session controls, and a Langfuse deep link.

## Goals / Non-Goals
Goals:
- Chat UI with card + image; sidebar user / new session / language / constraints / Langfuse link.
- One background asyncio loop for graph + MCP.
- Full 5-message session in browser = one Langfuse session.

## Decisions
### D1: Streamlit as the only UI
Single `app/streamlit_app.py` entrypoint.

### D2: Background asyncio loop
Streamlit is sync; LangGraph tools/MCP are async. Keep one long-lived event loop (thread or `asyncio.run_coroutine_threadsafe` pattern) for graph invokes. Do not nest `asyncio.run` per message.

### D3: Session mapping
Sidebar `user_id` → memory store / Langfuse user. “New conversation” → new `thread_id` (checkpointer) while keeping the same user. Chat messages drive `graph.ainvoke` / equivalent with config `{configurable: {thread_id}, ...}` + Langfuse session id aligned to the thread.

### D4: Main area content
Show conversation messages; when `recipe_card` / image path exist in state, render markdown card and `st.image` for `data/images/<id>.png`.

### D5: Sidebar observability
Display detected language and active constraints from state; link to Langfuse UI for the current session (`LANGFUSE_BASE_URL` + session id).

### D6: Process topology
Document: Docker Langfuse up → MCP server on `:8001` → `uv run streamlit run app/streamlit_app.py`. UI does not start MCP itself.

### D7: Layout
`app/streamlit_app.py` (+ optional `app/` helpers), minimal tests for pure helpers; manual browser verification for the 5-message demo.
