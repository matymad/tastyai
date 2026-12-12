## Context
First change, yay!!. Langfuse runs remotely at https://us.cloud.langfuse.com. OpenRouter is the only LLM provider.

## Goals / Non-Goals
Goals:
- One place to configure models and secrets.
- Every LLM call traced with tokens, cost and user.

## Decisions
### D1: pydantic-settings for configuration
Typed settings, `.env` support and `SecretStr` masking in one library.

### D2: Model registration as a Python dict
- orchestrator: `openai/gpt-4o-mini`, temperature 0.3
- search: `google/gemini-2.5-flash-lite`, temperature 0
- judge: `google/gemini-3.1-flash-lite`, temperature 0
- image: `google/gemini-3.1-flash-lite-image` (registry entry only, no chat model)

### D3: Project structure
`src/tastyai/config.py` (settings and registrations), `src/tastyai/llm.py` (factory), `src/tastyai/tracing.py` (Langfuse helper), `scripts/smoke_llm.py`, `tests/`.