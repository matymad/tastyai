"""Sync the conversation dataset and run one Langfuse experiment."""

import argparse
import json
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from evals.dataset import DATASET_NAME, Case, load_cases, select_suite
from evals.gate import ScoredCase, decide
from evals.judge import JUDGE_FIELDS, judge_case
from evals.scores import score_case
from evals.transcript import Transcript, play_case

EVAL_TAG = "eval"
COST_ATTEMPTS = 5


@dataclass(frozen=True)
class ExperimentIdentity:
    run_name: str
    user_id: str
    session_id: str
    tag: str
    metadata: dict[str, Any]


def experiment_identity(
    sha: str,
    suite: str,
    registry: dict[str, Any],
    case_id: str,
) -> ExperimentIdentity:
    """Run name, eval ids, and the registry stored on the experiment."""
    short = sha[:7]
    orchestrator = registry["orchestrator"]["model_id"]
    search = registry["search"]["model_id"]
    return ExperimentIdentity(
        run_name=f"{short}-{suite}-{orchestrator}-{search}",
        user_id=f"eval-{case_id}",
        session_id=f"eval-{sha}-{case_id}",
        tag=EVAL_TAG,
        metadata=registry,
    )


def git_sha(root: Path | None = None) -> str:
    from tastyai.config import PROJECT_ROOT

    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root or PROJECT_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def registry_for_run(settings: Any | None = None) -> dict[str, Any]:
    from tastyai.config import MODEL_REGISTRY

    registry = {role: dict(values) for role, values in MODEL_REGISTRY.items()}
    if settings is not None:
        registry["search"]["model_id"] = settings.search_model
    return registry


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m evals.run",
        description=(
            "Run a TastyAI conversation suite. The catalog MCP server must already "
            "be listening on port 8001."
        ),
    )
    parser.add_argument("--suite", choices=("smoke", "full"), required=True)
    args = parser.parse_args(argv)
    return execute(args.suite)


def execute(suite: str) -> int:
    import tempfile

    from langfuse import propagate_attributes

    from tastyai.config import load_settings
    from tastyai.tracing import Tracing

    settings = load_settings()
    registry = registry_for_run(settings)
    sha = git_sha()
    cases = select_suite(load_cases(), suite)
    by_id = {case.id: case for case in cases}
    tracing = Tracing(settings)
    client = tracing.client
    sync_dataset(client, load_cases())
    dataset = client.get_dataset(DATASET_NAME)
    wanted = set(by_id)
    dataset.items = [item for item in dataset.items if _item_case_id(item) in wanted]
    if not dataset.items:
        raise RuntimeError(f"Langfuse dataset {DATASET_NAME} has no items for {suite}")
    run_name = experiment_identity(sha, suite, registry, cases[0].id).run_name
    print(f"Experiment {run_name}")

    async def task(*, item: Any, **_: Any) -> dict[str, Any]:
        case = by_id[_item_case_id(item) or ""]
        identity = experiment_identity(sha, suite, registry, case.id)
        with propagate_attributes(
            user_id=identity.user_id,
            session_id=identity.session_id,
            tags=[identity.tag],
        ):
            transcript = await play_case(
                case,
                state_dir=state_dir,
                user_id=identity.user_id,
                session_id=identity.session_id,
            )
        return transcript.as_dict()

    def deterministic_evaluator(*, output: Any, **_: Any) -> list[dict[str, Any]]:
        transcript = _transcript_from_output(output)
        if transcript is None:
            return [{"name": "language", "value": 0, "comment": "case raised"}]
        case = by_id.get(transcript.case_id)
        if case is None:
            return [{"name": "language", "value": 0, "comment": "unknown case"}]
        return [
            {
                "name": score.name,
                "value": 1.0 if score.passed else 0.0,
                "comment": score.comment,
            }
            for score in score_case(case, transcript)
        ]

    def judge_evaluator(*, output: Any, **_: Any) -> list[dict[str, Any]]:
        transcript = _transcript_from_output(output)
        if transcript is None or transcript.error:
            return []
        case = by_id.get(transcript.case_id)
        if case is None:
            return []
        judgement = judge_case(case, transcript)
        return [
            {
                "name": name,
                "value": getattr(judgement, name),
                "comment": judgement.reason,
            }
            for name in JUDGE_FIELDS
        ]

    with tempfile.TemporaryDirectory(prefix="tastyai-eval-") as directory:
        state_dir = Path(directory)
        result = dataset.run_experiment(
            name=run_name,
            run_name=run_name,
            description=f"TastyAI {suite} suite at {sha}",
            task=task,
            evaluators=[deterministic_evaluator, judge_evaluator],
            max_concurrency=1,
            metadata={"model_registry": json.dumps(registry)},
        )
    if getattr(result, "experiment_url", None):
        print(result.experiment_url)
    client.flush()
    scored = _scored_cases(cases, result, client, sha)
    return decide(scored)


def sync_dataset(client: Any, cases: list[Case]) -> None:
    """Upsert every committed case into the Langfuse dataset."""
    from langfuse.api import Error

    try:
        client.create_dataset(
            name=DATASET_NAME,
            description="TastyAI multi-turn recipe conversations",
        )
    except Error as exc:
        if "already exists" not in str(exc).casefold():
            raise
    for case in cases:
        client.create_dataset_item(
            dataset_name=DATASET_NAME,
            id=f"{DATASET_NAME}-{case.id}",
            input={"id": case.id},
            expected_output={"language": case.language},
            metadata={
                "suite": case.suite,
                "tags": list(case.tags),
                "language": case.language,
            },
        )


def session_cost_usd(client: Any, session_id: str) -> float:
    """Sum generation `cost_details.total` for one Langfuse session."""
    total = 0.0
    seen: set[str] = set()
    for page in client.iter_observation_pages(
        session_id=session_id,
        fields="core,basic,usage",
        limit=100,
    ):
        for observation in page.data:
            identity = str(getattr(observation, "id", "") or "")
            if identity and identity in seen:
                continue
            if identity:
                seen.add(identity)
            kind = str(getattr(observation, "type", "") or "").upper()
            if kind and kind != "GENERATION":
                continue
            details = getattr(observation, "cost_details", None) or {}
            if not isinstance(details, dict):
                continue
            value = details.get("total")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                total += float(value)
    return total


def _scored_cases(cases: list[Case], result: Any, client: Any, sha: str) -> list[ScoredCase]:
    produced: dict[str, tuple[Transcript, Any]] = {}
    for item_result in result.item_results:
        transcript = _transcript_from_output(getattr(item_result, "output", None))
        if transcript is None:
            continue
        produced[transcript.case_id] = (transcript, item_result)
    pending = [pair[0] for pair in produced.values()]
    _fill_costs(client, pending, sha)
    scored: list[ScoredCase] = []
    for case in cases:
        pair = produced.get(case.id)
        if pair is None:
            scored.append(
                ScoredCase(
                    case_id=case.id,
                    tags=list(case.tags),
                    scores=score_case(
                        case,
                        Transcript(
                            case_id=case.id,
                            language=case.language,
                            tags=list(case.tags),
                            turns=[],
                            profile={},
                            cost_usd=0.0,
                            latency_s=0.0,
                            error="case raised",
                        ),
                    ),
                    error="case raised",
                )
            )
            continue
        transcript, item_result = pair
        judgement = {name: _evaluation_value(item_result, name) for name in JUDGE_FIELDS}
        scored.append(
            ScoredCase(
                case_id=case.id,
                tags=list(case.tags),
                scores=score_case(case, transcript),
                relevance=judgement["relevance"],
                coherence=judgement["coherence"],
                faithfulness=judgement["faithfulness"],
                fluency=judgement["fluency"],
                error=transcript.error,
            )
        )
    return scored


def _fill_costs(client: Any, transcripts: list[Transcript], sha: str) -> None:
    client.flush()
    for _attempt in range(COST_ATTEMPTS):
        for transcript in transcripts:
            transcript.cost_usd = session_cost_usd(client, f"eval-{sha}-{transcript.case_id}")
        if any(transcript.cost_usd > 0 for transcript in transcripts):
            return
        time.sleep(1)


def _transcript_from_output(output: Any) -> Transcript | None:
    if not isinstance(output, dict) or "case_id" not in output:
        return None
    return Transcript.from_dict(output)


def _item_case_id(item: Any) -> str | None:
    raw = item.get("input") if isinstance(item, dict) else getattr(item, "input", None)
    if isinstance(raw, dict) and raw.get("id"):
        return str(raw["id"])
    return None


def _evaluation_value(result: Any, name: str) -> float | None:
    for evaluation in getattr(result, "evaluations", []) or []:
        eval_name = getattr(evaluation, "name", None)
        value = getattr(evaluation, "value", None)
        if isinstance(evaluation, dict):
            eval_name = evaluation.get("name")
            value = evaluation.get("value")
        if eval_name != name:
            continue
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
    return None


if __name__ == "__main__":
    raise SystemExit(main())
