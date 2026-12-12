# Add project foundation

## Why
Every call made to a LLM will go through OpenRouter with a tight budget and must be traced in LangFuse with cost and used tokens.

## What Changes
- Load configuration and secrets from `.env`.
- There will be several agents (orchestrator, search, LLM-as-a-judge, image generation) in OpenRouter.
- Add a factory that returns a ready-to-use chat model for a role.
- Add a tracing helper so every LLM call is recorded in Langfuse.
- Add a smoke script to test the setup end to end.

## Capabilities
### New Capabilities
- `llm-gateway`: configuration, model registration by role, and chat model factory.
- `observability`: Langfuse tracing for every LLM call.

## Impact
- New code: `src/tastyai/config.py`, `src/tastyai/llm.py`, `src/tastyai/tracing.py`, `scripts/smoke_llm.py`, `tests/`.
- New dependencies: `langchain`, `langchain-openai`,  `pydantic-settings`, `langfuse`; dev: `pytest`, `ruff`.