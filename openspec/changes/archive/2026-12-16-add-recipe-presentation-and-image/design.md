## Context
Change 8 enriches the recipe-seeker experience by fetching a generated image from a LLM for the selected dish.

## Goals / Non-Goals
Goals:
- `present_recipe` tool: fetch → card → translate → markdown; set `selected_recipe_id` / `recipe_card`.
- Cached OpenRouter image generation with Langfuse cost visibility.
- Nutrition shown as estimated.

## Decisions
### D1: `present_recipe` is a tool/pipeline, not an agent
Fixed steps: MCP `get_recipe` → build `RecipeCard` → one utility-model translation to session language → render markdown. No ReAct loop.

### D2: `RecipeCard` schema
Include title, description, servings, prep/cook/total time, estimated nutrition (calories/macros), ingredients, numbered steps, source link, and a clear estimated-nutrition marker. Write structured card + markdown into state.

### D3: Translate once per presentation
Card content is translated into the locked session language (utility role).

### D4: Image via OpenRouter Images API
`POST https://openrouter.ai/api/v1/images` with `google/gemini-3.1-flash-lite-image` (registry `image` role). English prompt from title, description, main ingredients. Save `data/images/<recipe_id>.png` and reuse if present.

### D5: Cache before generate
If the PNG exists for `recipe_id`, skip the API call. Record `usage.cost` in Langfuse only when a new image is generated (and still attach the cached path when reused).

### D6: Orchestrator wiring
MODIFIED orchestrator: when the user selects a recipe, call `present_recipe` (and image generation as part of that tool or a sibling step). Do not search again just to present.

### D7: Layout
`src/tastyai/presentation/{card,translate,render,image}.py`, tests with fixtures/mocks (no live image in unit tests), smoke script for Spanish card + image + Langfuse cost check.
