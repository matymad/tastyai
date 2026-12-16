# Tasks

## 1. Dependency and layout

- [x] 1.1 Add `streamlit`. Verify `uv sync` completes and `uv run python -c "import streamlit"` exits 0.
- [x] 1.2 Create `app/streamlit_app.py` and pure helpers under `app/` for the async bridge, the Langfuse session URL, and the card/image payload. Verify `uv run python -c "import app.async_bridge"` exits 0. The UI must not start the MCP server.

## 2. Async bridge

- [x] 2.1 Run orchestrator turns on one long-lived background asyncio loop (`asyncio.run_coroutine_threadsafe` or the same pattern). Do not call `run_orchestrator` from the Streamlit process: that helper wraps each turn in `asyncio.run`. Submit the existing durable `graph.ainvoke` path (thread id, user id, Langfuse session id equal to the thread) onto the bridge. Verify in `tests/app/test_async_bridge.py` that two submitted coroutines report the same running loop, and that a second turn does not create a new loop.

## 3. Session controls and sidebar

- [x] 3.1 Keep a sidebar `user_id`. “New conversation” allocates a new `thread_id` and keeps the current `user_id` until the user edits it. Verify a pure helper returns a different thread id and the same user id.
- [x] 3.2 After each turn, show the locked language and `active_constraints` from graph state in the sidebar. Verify a fixture state with language `Spanish` and a cuisine constraint renders those values, and an empty state shows a blank language and no constraints.
- [x] 3.3 Build the Langfuse session link from `LANGFUSE_BASE_URL` and the active thread id. Verify the URL contains that base (no trailing slash) and the thread id. When the base URL is missing, the sidebar does not show a broken link.

## 4. Main chat area

- [x] 4.1 Chat input submits the message through the bridge and appends the assistant reply to the message list. Render `recipe_card` markdown when state has a card. Show `st.image` only when `recipe_card.image_path` points at a file that exists. Verify a helper returns the markdown and the image path for a real PNG, and returns no image path when the file is missing.

## 5. Run instructions

- [x] 5.1 Document the start order in `README.md`: Langfuse, then the recipe catalog on port 8001, then `uv run streamlit run app/streamlit_app.py`. State that the UI does not launch MCP.

## 6. Automated checks

- [x] 6.1 Ensure `uv run pytest tests/app` passes without a browser, a live model, the MCP server, or Langfuse.
- [x] 6.2 Ensure `uv run ruff check app tests/app` passes.

## 7. Manual verification (done by me, not the agent)

- [x] 7.1 From the project directory, run `docker compose up -d --build`. Open `http://localhost:8501` (the `chat` service). The `catalog` service listens on port 8001 and the chat container calls it at `http://catalog:8001/mcp`. In one conversation run the five-message Spanish flow: find, refine, compare time, compare carbs, then select a recipe. Confirm the replies stay in Spanish, the sidebar shows the locked language and constraints, a new conversation keeps the user id and clears the thread, and the card plus dish image appear after selection.
- [x] 7.2 Open the sidebar Langfuse link for that conversation. Confirm those five turns are one session whose id is the thread id.
