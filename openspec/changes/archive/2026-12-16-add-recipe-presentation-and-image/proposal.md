# Add recipe presentation and image

## Why
After the user picks a recipe, the assistant must show a full card in the session language and a food image. Fetching, translating, and formatting are a fixed pipeline (not an agent). Images will be cached for cost purposes.

## What Changes
- Add orchestrator tool `present_recipe`: MCP `get_recipe` → `RecipeCard` → one translation into session language → markdown in state.
- Add `generate_image`: OpenRouter Images API (`google/gemini-3.1-flash-lite-image`), English prompt from title/description/ingredients, disk cache under `data/images/<recipe_id>.png`, cost recorded in Langfuse.
- Label nutrition as estimated on the card.
- Smoke: choose a recipe in Spanish → card + image + visible image cost in the trace.

## Capabilities
### New Capabilities
- `recipe-presentation`: RecipeCard build/translate/render and cached image generation.

### Modified Capabilities
- `conversation-orchestrator`: add `present_recipe` integration; write `recipe_card` / selected id into state when the user selects a recipe.

## Impact
- New code: `src/tastyai/presentation/` (card schema, translate, render, image client/cache), orchestrator tool wiring, `scripts/smoke_present_recipe.py`, `tests/presentation/`.
- External: MCP catalog, OpenRouter chat (utility/translate) + Images API, Langfuse.
- Disk: `data/images/` (gitignored).
