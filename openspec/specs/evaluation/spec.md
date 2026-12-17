# evaluation Specification

## Purpose

TBD - created by archiving change add-evaluation-suite. Update Purpose after archive.

## Requirements

### Requirement: Conversation dataset
The system SHALL keep a committed JSONL dataset of 20 multi-turn recipe conversations at `evals/datasets/conversations.jsonl`. Case 1 SHALL be the course Spanish scenario (Italian low-carb dinner, then something quicker, then compare time, then compare carbs, then present one option). The dataset SHALL also include English, Portuguese, French, and Italian conversations; refinements for quicker, fewer carbs, and vegetarian; a comparison of two suggested options; an allergy; an ingredient exclusion; an impossible request that requires relaxing a soft preference; an off-topic message; a memory case with two threads for the same user; and one case tagged for image generation.

#### Scenario: Dataset loads offline
- **WHEN** the dataset file is read without network access
- **THEN** it parses as 20 cases
- **AND** the first case is the Spanish course scenario

#### Scenario: Suites
- **WHEN** the smoke suite is selected
- **THEN** it contains exactly 5 cases: the Spanish course scenario, one English find, one refinement, one comparison, and one off-topic conversation
- **AND** the full suite contains every case in the file, including the smoke cases

### Requirement: Langfuse experiment run
The system SHALL sync the dataset to a Langfuse dataset named `tastyai-conversations` and SHALL run the selected suite with the Langfuse experiment runner. Each case SHALL be executed as sequential `run_orchestrator_turn` calls. The experiment name SHALL include the git SHA, the suite name, and the orchestrator and search model ids. Traces SHALL use an `eval-` user id, an `eval-` session id, and the tag `eval`.

#### Scenario: Smoke run
- **WHEN** `python -m evals.run --suite smoke` finishes against a running catalog server
- **THEN** Langfuse shows one experiment for that git SHA and suite
- **AND** the Spanish course scenario was played as one session of five user turns

#### Scenario: Cases do not run in parallel
- **WHEN** a suite run starts
- **THEN** at most one case is in progress at a time

### Requirement: Isolated eval state
An experiment SHALL write its checkpointer and profile store to a fresh directory for that run, and SHALL NOT open `data/state/checkpoints.sqlite` or `data/state/memory.sqlite`.

#### Scenario: Demo state untouched
- **WHEN** a suite run completes
- **THEN** the demo state files were not created or modified by the run

### Requirement: Images off by default
The runner SHALL present recipes without calling the Images API, except for cases tagged `image`. Image-tagged cases SHALL NOT be part of the smoke suite.

#### Scenario: Smoke makes no image request
- **WHEN** the smoke suite runs
- **THEN** no OpenRouter Images API call is made

#### Scenario: Tagged case generates an image
- **WHEN** the full suite runs a case tagged `image` and no cached PNG exists for the presented recipe
- **THEN** one image is generated for that recipe

### Requirement: Deterministic evaluators
The runner SHALL attach deterministic scores for each case from the graph transcript: reply language, constraints satisfied against stored caps and catalog fields, refinement direction, exclusion of recipes already shown, candidate count, tool trajectory, comparison-payload numbers, recipe-card schema, reported relaxation, profile contents on memory cases, cost in USD, and latency. Comparison numbers SHALL be read from the `compare_recipes` tool payload. Scores SHALL be pure functions of the transcript.

#### Scenario: Comparison turn
- **WHEN** a case expects a comparison on `total_minutes` or `carbs_g`
- **THEN** the score uses the numbers in the `compare_recipes` payload
- **AND** the transcript for that turn does not include `find_recipes`

#### Scenario: Off-topic turn
- **WHEN** a case expects an off-topic reply
- **THEN** the transcript does not include `find_recipes`

#### Scenario: Language
- **WHEN** a case declares a language
- **THEN** the combined assistant text of that case is detected as that language

### Requirement: LLM-judge evaluators
The runner SHALL score each case once with the judge role at temperature 0, using structured output, on relevance, coherence with earlier turns, faithfulness to the retrieved recipe facts, and language fluency. Each score SHALL be an integer from 1 to 5. The judge SHALL receive the transcript and tool payloads as its source of facts.

#### Scenario: Judge output
- **WHEN** a case completes and the judge call succeeds
- **THEN** the experiment item has four scores, each from 1 to 5

#### Scenario: Calibration
- **WHEN** the judge is used to gate a run for the first time
- **THEN** the 5 smoke cases have been hand-scored by the author and compared with the judge scores

### Requirement: Regression gate
The suite command SHALL exit 0 only when every case matches the declared language, at least 90% of cases that declare constraints meet them, the mean relevance score is at least 4, and every case not tagged `image` costs at most $0.05. A case that raises SHALL count as failed. Other deterministic and judge scores SHALL be recorded and SHALL NOT on their own change the exit code.

#### Scenario: Threshold miss
- **WHEN** any gated condition fails
- **THEN** the process exits with a non-zero status
- **AND** prints which condition failed

#### Scenario: Image case cost
- **WHEN** an `image` case costs more than $0.05 and every other gate passes
- **THEN** the process still exits 0
- **AND** that case's cost is included in the printed summary

### Requirement: Offline tests and CI
Unit tests for the dataset schema and the evaluators SHALL make no LLM, Langfuse, MCP, or Pinecone calls. A live suite test SHALL be marked `eval`. CI SHALL run `pytest -m "not eval"`.

#### Scenario: Default test run
- **WHEN** pytest runs without `-m eval`
- **THEN** no test contacts OpenRouter or Langfuse

#### Scenario: Pull request
- **WHEN** CI runs on a push
- **THEN** it runs the offline tests only
