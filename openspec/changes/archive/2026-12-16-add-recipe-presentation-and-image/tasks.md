# Tasks

## 1. Layout

- [x] 1.1 Create `src/tastyai/presentation/` (`card`, `translate`, `render`, `image`), `tests/presentation/`, and `scripts/smoke_present_recipe.py`. Generated PNGs stay under `data/images/`, which the existing `data/**` gitignore already covers. Do not commit image files. Verify `uv run python -c "import tastyai.presentation"` exits 0. Do not import `pinecone` or `tastyai.index` from this package.

## 2. Recipe card

- [x] 2.1 Define `RecipeCard` with title, description, servings, prep/cook/total minutes, estimated nutrition (`calories_kcal`, `protein_g`, `carbs_g`, `fat_g`), ingredients, numbered steps, and an optional source. Nutrition fields are optional. Verify a card round-trips in `tests/presentation/test_card.py`, including one macro left unset.
- [x] 2.2 Build a card from a catalog `get_recipe` record (`title`, `description`, `ingredients`, `directions`, `prep_time_minutes`, `cook_time_minutes`, `total_time_minutes`, `servings`, nutrition fields, and `source` when that field is present). Do not invent a source or a missing number. Verify a fixture record maps onto those fields and a missing calorie stays unset.
- [x] 2.3 Render the card to markdown. When a calorie or macro is present, the markdown says it is estimated. Omit nutrition lines whose value is unset. Verify `tests/presentation/test_render.py` shows the estimated label for a card with calories, and that a card with no nutrition values has no nutrition line.

## 3. Translation

- [x] 3.1 Translate the user-facing card text once into the locked session language with one `get_chat_model("judge")` call (temperature stays 0). This is the utility translator. Do not call the `image` role. Inject the model in tests so they stay offline. Verify a Spanish session language produces Spanish title and steps from a fake model, and that the model is invoked once. English catalog fields used for the image prompt stay untranslated.

## 4. Cached image

- [x] 4.1 Generate a dish image with `POST https://openrouter.ai/api/v1/images` and the registry `image` model id (`google/gemini-3.1-flash-lite-image`). The prompt is English and is built from the catalog title, description, and main ingredients. Write the bytes to `data/images/<recipe_id>.png`. If that file already exists, do not call the API and return the existing path. Inject the HTTP client and the cache directory in tests. Verify a first call writes the PNG and hits the client once, and a second call for the same id does not call the client and returns that path. No live OpenRouter call.
- [x] 4.2 When a new image is generated, record the provider-reported cost on the Langfuse trace for that run. A cache hit records no new image cost and still returns the cached path. Verify a fake response with `usage.cost` greater than zero is what gets recorded, and a cache hit records nothing.

## 5. present_recipe pipeline

- [x] 5.1 Add `present_recipe` in `src/tastyai/presentation/` that runs fetch → card → English image prompt → one translation → markdown → cached image. Fetch goes through the catalog MCP `get_recipe` tool. Inject the fetcher, translator, and image client in tests. The result includes the structured card, the markdown, and the image path. Verify a fake Spanish presentation stores those pieces and does not call the image client twice for the same id. Do not import `pinecone` or `tastyai.index`.

## 6. Orchestrator wiring

- [x] 6.1 Register `present_recipe` on the orchestrator next to `find_recipes` and `compare_recipes`. When the user selects a current candidate, the tool runs the pipeline, sets `selected_recipe_id` to that id, and writes `recipe_card` (structured card, markdown, and image path). It MUST NOT call `find_recipes` for that turn. Update the system prompt: drop `recipe_card is unused`, and tell the model to call `present_recipe` for a selection. Verify `tests/agents/orchestrator/test_prompt.py` no longer requires the unused wording and does require `present_recipe`. Verify a stubbed selection turn writes `selected_recipe_id` and `recipe_card` and does not call `find_recipes`.

## 7. Smoke script

- [x] 7.1 Add `scripts/smoke_present_recipe.py` that continues a Spanish session: find a recipe, then choose one of the suggestions. Print the card markdown and the image path. Verify `uv run python scripts/smoke_present_recipe.py --help` exits 0 without calling a model, the catalog, or the Images API.

## 8. Automated checks

- [x] 8.1 Ensure `uv run pytest tests/presentation tests/agents/orchestrator` passes with fakes only (no live OpenRouter, MCP server, Pinecone, or Langfuse).
- [x] 8.2 Ensure `uv run ruff check src/tastyai/presentation src/tastyai/agents/orchestrator scripts/smoke_present_recipe.py tests/presentation tests/agents/orchestrator` passes.

## 9. Manual verification (done by me, not the agent)

- [x] 9.1 With `OPENROUTER_API_KEY`, Langfuse, and the recipe catalog running, run `uv run python scripts/smoke_present_recipe.py`. Confirm the reply is Spanish, the printed card includes ingredients, steps, times, and an estimated-nutrition label, `selected_recipe_id` matches the choice, and a PNG exists at `data/images/<recipe_id>.png`.
- [x] 9.2 In Langfuse, confirm that run shows an image cost greater than zero when the PNG was newly generated. Run the smoke once more for the same recipe and confirm the second presentation reuses the file and does not add another image charge.
