# Add evaluation suite

## Why
The demo works from the terminal and from Streamlit UI, but nothing checks that the next change still does.

## What Changes
- Commit 20 multi-turn cases in `evals/datasets/conversations.jsonl`, including the course Spanish scenario, and sync them to a Langfuse dataset.
- Run each case through `run_orchestrator_turn` with the Langfuse 5 experiment runner. Name the run with the git SHA, the suite, and the model ids.
- Score language, catalog constraints, refinements, option count, tool trajectory, comparison numbers, the recipe card, and cost with deterministic code. Score relevance, coherence, faithfulness, and fluency with the judge model.
- Exit non-zero when a run misses the thresholds.
- Give the eval runner its own SQLite directory and turn image generation off.

## Capabilities
### New Capabilities
- `evaluation`: conversation dataset, experiment runner, deterministic and judge evaluator, regression gate, offline tests.

### Modified Capabilities
- `session-memory`: the checkpointer and profile store keep their `data/state` default paths, and a caller can pass a different state directory.
- `recipe-presentation`: `present_recipe` can skip the Images API. Generation stays on by default.

## Impact
- New code: `evals/` (dataset, runner, evaluators) and `.github/workflows/ci.yml`.
- Existing code: `run_orchestrator_turn` accepts a state directory and a present function.
- Tests: evaluator unit tests make no network calls. The live suite is marked `eval` and is not part of CI.
