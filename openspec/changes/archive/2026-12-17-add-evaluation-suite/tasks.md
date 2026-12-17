# Tasks

## 1. Isolated state directory

- [x] 1.1 Add `state_dir: Path | None = None` to `run_orchestrator_turn`. When it is set, pass `state_dir / "checkpoints.sqlite"` and `state_dir / "memory.sqlite"` to `open_checkpointer` and `open_store`. When it is omitted, keep `data/state/checkpoints.sqlite` and `data/state/memory.sqlite`. Verify in a temp-directory test that both files are created only under the given directory, and that calling the path helper with no directory still returns the `data/state` paths. The test must not create the `data/state` files.

## 2. Image switch

- [x] 2.1 Add `image: bool = True` to `present_recipe`. `False` still returns the translated card and markdown and does not call the Images API or `poster`. The default stays `True`, including the existing cache-hit path. Verify in `tests/presentation/` that `image=False` never calls the poster and still returns markdown, and that the existing first-image and cache-hit tests still pass.

## 3. Dataset

- [x] 3.1 Add `evals/datasets/conversations.jsonl` with exactly 20 lines. Each line has `id`, `language` (a lingua name), `suite` (`smoke` or `full`), `tags`, and `sessions`. Each session has `turns` of `{user, expect}`. `expect` may set `tools_include`, `tools_exclude`, `min_candidates`, `max_candidates`, `allow_fewer`, `constraints`, `exclude_shown`, `refinement` (`field` + `lower`), `compare_field`, `present`, `relaxed`, and `profile_contains`.
- [x] 3.2 Line 1 is the Spanish course scenario: Italian low-carb dinner, something quicker, compare time, compare carbs, then present one option. `suite` is `smoke`. The other smoke cases are one English find, one quicker refinement, one comparison, and one off-topic conversation. Smoke is exactly those 5. Full is all 20, and every smoke case is also in full.
- [x] 3.3 The other 15 cases cover Portuguese, French, and Italian conversations; fewer carbs; vegetarian; an allergy; an ingredient exclusion; an impossible request whose `expect.relaxed` is true; memory across two sessions with the same `user_id`; and exactly one case tagged `image`. That image case is `suite: full`. Use extra cases in these same situations until the file has 20 lines. Verify a schema test, with no network, parses 20 cases, checks line 1, checks the smoke set of 5, and checks that the only `image` tag is outside smoke.

## 4. Experiment runner

- [x] 4.1 Add `evals/` as a package (`dataset`, `transcript`, `run`). The task plays each user turn with `run_orchestrator_turn` on one `thread_id` per session. A memory case uses a second thread and the same `user_id`. Pass the run's temp `state_dir`. Pass a present function with `image=False` unless the case is tagged `image`. Copy cuisine, diet tags, and ingredients from `get_recipe` into the transcript after the turn. Return assistant text, tool names, tool payloads, `active_constraints`, candidates, `recipe_card`, profile, catalog fields, `cost_usd`, and `latency_s`.
- [x] 4.2 Sync the file into the Langfuse dataset `tastyai-conversations`, then call `dataset.run_experiment` with `max_concurrency=1`. Name the run `{short_sha}-{suite}-{orchestrator_model}-{search_model}` and put the full model registry in metadata. Use user id `eval-{case_id}`, session id `eval-{sha}-{case_id}`, and tag `eval`. `cost_usd` is the summed `cost_details` for that session after a flush. Verify `uv run python -m evals.run --help` exits 0 without a model call, and a unit test asserts the run name and the eval ids from a fake SHA and registry.

## 5. Deterministic evaluators

- [x] 5.1 Score a transcript with pure functions. No LLM, Langfuse, MCP, or Pinecone calls. Scores: language (lingua on the combined assistant text equals the case language), constraints (stored caps and the catalog snapshot), refinement direction, shown ids excluded, candidate count, tool trajectory, comparison numbers, card schema, relaxation, profile contents, cost, and latency. Comparison numbers come from the `compare_recipes` payload (`left`, `right`, `lower_recipe_id`). A relaxation passes only when `relaxed` is non-empty and does not list allergies, `exclude_ids`, or `exclude_ingredients`. Verify fixture transcripts in `tests/evals/`: a comparison turn with no `find_recipes` passes on the payload numbers, an off-topic turn with `find_recipes` fails, and combined Spanish assistant text matches language `Spanish`.

## 6. Judge

- [x] 6.1 Score each case once with `get_chat_model("judge")` at temperature 0. Structured output is `relevance`, `coherence`, `faithfulness`, and `fluency`, each an int from 1 to 5, plus a reason. The prompt contains the user text, the assistant text, and the tool payloads, and no other catalog fields. Inject the model in tests. Verify a stub that returns four scores maps them onto the case, and a score outside 1–5 is rejected.

## 7. Regression gate

- [x] 7.1 Exit 0 only when language passes for every case, constraints pass for at least 90% of cases that declare them, mean relevance is at least 4, and every case not tagged `image` costs at most $0.05. A case that raises counts as failed. Print each failed condition. Record option count, trajectory, card schema, comparison numbers, relaxation, latency, and the other judge scores, and do not fail the process on those alone. An `image` case over $0.05 does not fail the cost gate; include its cost in the summary. Verify a fixture set that misses language exits non-zero and names that condition, and a fixture set whose only cost miss is an `image` case exits 0.

## 8. Automated checks and CI

- [x] 8.1 Mark the live suite test `eval` in `pyproject.toml`. `uv run pytest -m "not eval"` must not collect it. Add `.github/workflows/ci.yml` that runs `uv run pytest -m "not eval"` and does not need API keys or MCP.
- [x] 8.2 Ensure `uv run pytest tests/evals tests/presentation tests/memory -m "not eval"` passes with no network.
- [x] 8.3 Ensure `uv run ruff check evals src/tastyai/agents/orchestrator src/tastyai/presentation tests/evals` passes.
- [x] 8.4 Document in `README.md`: MCP on port 8001 must already be running, then `uv run python -m evals.run --suite smoke` and `--suite full`.

## 9. Manual verification (done by me, not the agent)

- [x] 9.1 Hand-score the 5 smoke cases on relevance, coherence, faithfulness, and fluency (1–5). Compare those scores with the judge before treating mean relevance as a gate.
- [x] 9.2 With MCP running, run `uv run python -m evals.run --suite smoke`. Confirm it exits 0, Langfuse shows one experiment named with that git SHA, the Spanish case is five turns in one session, no Images API call was made, and `data/state/checkpoints.sqlite` and `data/state/memory.sqlite` were not modified.
- [x] 9.3 Run `--suite full`. Confirm the `image` case generates one image when no PNG is cached, its cost appears in the summary, and the printed gate result matches the thresholds.
