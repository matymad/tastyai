## Context
Score the archived stack with multi-turn cases. A turn goes through `run_orchestrator_turn`, which opens `data/state/*.sqlite` and, on present, calls the Images API. Judge role is `google/gemini-3.1-flash-lite` at temperature 0. Langfuse 5.3.0 runs experiments with `dataset.run_experiment`.

## Goals / Non-Goals
Goals:
- A committed dataset, a Langfuse experiment per run, deterministic scores plus four judge scores, and a non-zero exit when the gate fails.
- Eval runs that do not touch the demo SQLite files or spend image budget, except on `image` cases.

Non-goals: prompt or search changes (later `refine-*`), running the suite in CI, driving Streamlit.

## Decisions
### D1: JSONL is the source of truth
`evals/datasets/conversations.jsonl` (20 cases) is committed and upserted into Langfuse dataset `tastyai-conversations`. Each line has `id`, `language` (lingua name), `suite`, `tags`, and `sessions[].turns[]` of `{user, expect}`. `expect` may set tools, candidate bounds, `constraints`, `exclude_shown`, `refinement`, `compare_field`, `present`, `relaxed`, and `profile_contains`.

Case 1 is the Spanish course scenario. `smoke` is that case plus one English find, one refinement, one comparison, and one off-topic case. `full` is every case, including PT/FR/IT, fewer carbs, vegetarian, allergy, ingredient exclusion, forced relaxation, two-thread memory, and one `image` case.

### D2: One task per case, concurrency 1
An async task plays turns with `run_orchestrator_turn` (one `thread_id` per session; memory cases reuse `user_id`). It returns one transcript: assistant text, tool names and payloads, constraints, candidates, card, profile, catalog fields, `cost_usd`, `latency_s`. Cuisine, diet, and ingredients come from `get_recipe` into that transcript. Evaluators only read it.

### D3: Run name and trace ids
Name `{short_sha}-{suite}-{orchestrator_model}-{search_model}`. Metadata holds the full registry. User `eval-{case_id}`, session `eval-{sha}-{case_id}`, tag `eval`.

### D4: Isolated state
`run_orchestrator_turn(..., state_dir=None)` passes the directory to the checkpointer and profile store. The runner uses a fresh temp directory. Default stays `data/state`.

### D5: Images off unless tagged
`present_recipe(..., image=True)`. `image=False` still returns the translated card and skips the Images API. The runner disables images except on `image` cases, which are full-suite only.

### D6: Deterministic scores read the transcript
Language is lingua on the combined assistant text. Constraints use stored caps plus the catalog snapshot. Comparison numbers come from the `compare_recipes` payload, not the reply prose. A relaxation passes only when `relaxed` is non-empty and does not list allergies or exclusions.

### D7: One judge call per case
The judge scores the transcript once: `relevance`, `coherence`, `faithfulness`, `fluency`, each 1–5 with a reason. Facts are the tool payloads only. The same model translates cards and writes memory; treat scores as a trend and hand-check the 5 smoke cases once.

### D8: Gate
Exit 0 only when language is 100%, constraints hold on at least 90% of cases that declare them, mean relevance is at least 4, and every non-image case costs at most $0.05. Image cases are reported separately (one image is about $0.034). A raised case counts as failed. Other scores and latency are stored, not gated. Cost is the Langfuse session `cost_details` sum after flush.

### D9: Offline tests and CI
Schema and evaluator tests use fixture transcripts. The live test is marked `eval`. CI runs `uv run pytest -m "not eval"`. Commands: `uv run python -m evals.run --suite smoke` and `--suite full`, with MCP already running.
