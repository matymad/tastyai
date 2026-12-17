"""Exit 0 only when the gated conditions hold. Other scores are printed."""

from dataclasses import dataclass, field

from evals.scores import Score

COST_LIMIT_USD = 0.05
RELEVANCE_FLOOR = 4.0
CONSTRAINTS_FLOOR = 0.9
RECORDED = (
    "constraints",
    "candidate_count",
    "trajectory",
    "card",
    "comparison",
    "relaxation",
    "latency",
)
JUDGE_RECORDED = ("coherence", "faithfulness", "fluency")


@dataclass
class ScoredCase:
    case_id: str
    tags: list[str]
    scores: list[Score] = field(default_factory=list)
    relevance: float | None = None
    coherence: float | None = None
    faithfulness: float | None = None
    fluency: float | None = None
    error: str | None = None


def decide(cases: list[ScoredCase]) -> int:
    """Print the summary and return the process status."""
    failures = failed_conditions(cases)
    print(render_summary(cases, failures))
    return 0 if not failures else 1


def failed_conditions(cases: list[ScoredCase]) -> list[str]:
    failures: list[str] = []
    language_misses = [case.case_id for case in cases if not _language_ok(case)]
    if language_misses:
        failures.append("language: " + ", ".join(language_misses))
    declared = [case for case in cases if _constraints_apply(case)]
    if declared:
        passed = sum(1 for case in declared if _constraints_ok(case))
        ratio = passed / len(declared)
        if ratio < CONSTRAINTS_FLOOR:
            failures.append(f"constraints: {passed}/{len(declared)} passed ({ratio:.0%})")
    relevances = [case.relevance for case in cases if case.relevance is not None]
    mean = sum(relevances) / len(relevances) if relevances else 0.0
    if mean < RELEVANCE_FLOOR:
        failures.append(f"relevance: mean {mean:.2f}")
    cost_misses = [case.case_id for case in cases if _cost_fails(case)]
    if cost_misses:
        failures.append("cost: " + ", ".join(cost_misses))
    return failures


def render_summary(cases: list[ScoredCase], failures: list[str]) -> str:
    lines = ["Evaluation summary"]
    for case in cases:
        cost = _cost_value(case)
        cost_text = "unknown" if cost is None else f"{cost:.4f}"
        lines.append(
            f"{case.case_id}: language={'pass' if _language_ok(case) else 'fail'} "
            f"relevance={case.relevance} cost={cost_text}"
        )
        if case.error:
            lines.append(f"  error: {case.error}")
        for name in RECORDED:
            score = _named(case, name)
            if score is None:
                continue
            state = "pass" if score.passed else "fail"
            if not score.applies:
                state = "n/a"
            value = "" if score.value is None else f" {score.value:.4f}"
            lines.append(f"  recorded {name}={state}{value}")
        for name in JUDGE_RECORDED:
            lines.append(f"  recorded {name}={getattr(case, name)}")
        if "image" in case.tags:
            image_cost = "unknown" if cost is None else f"{cost:.4f}"
            lines.append(f"image cost: {case.case_id} {image_cost}")
    if failures:
        lines.append("Failed conditions:")
        lines.extend(f"Failed condition: {item}" for item in failures)
    else:
        lines.append("Gate passed.")
    return "\n".join(lines)


def _language_ok(case: ScoredCase) -> bool:
    if case.error:
        return False
    score = _named(case, "language")
    return score is not None and score.passed


def _constraints_apply(case: ScoredCase) -> bool:
    score = _named(case, "constraints")
    return score is not None and score.applies


def _constraints_ok(case: ScoredCase) -> bool:
    if case.error:
        return False
    score = _named(case, "constraints")
    return score is not None and score.passed


def _cost_fails(case: ScoredCase) -> bool:
    if "image" in case.tags:
        return False
    value = _cost_value(case)
    return value is None or value > COST_LIMIT_USD


def _cost_value(case: ScoredCase) -> float | None:
    score = _named(case, "cost")
    if score is None:
        return None
    return score.value


def _named(case: ScoredCase, name: str) -> Score | None:
    for score in case.scores:
        if score.name == name:
            return score
    return None
