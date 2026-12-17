from evals.gate import ScoredCase, decide
from evals.scores import Score


def test_language_miss_exits_nonzero_and_names_the_condition(capsys) -> None:
    code = decide(
        [
            ScoredCase(
                case_id="es-course",
                tags=[],
                scores=[
                    Score("language", False, comment="detected English"),
                    Score("constraints", True, applies=True),
                    Score("cost", True, value=0.01),
                    Score("trajectory", False, applies=True),
                ],
                relevance=5,
                coherence=5,
                faithfulness=5,
                fluency=5,
            )
        ]
    )
    assert code != 0
    assert "language" in capsys.readouterr().out.casefold()


def test_crash_under_budget_does_not_fail_cost_or_relevance(capsys) -> None:
    code = decide(
        [
            ScoredCase(
                case_id="en-quicker",
                tags=[],
                scores=[
                    Score("language", False),
                    Score("constraints", True, applies=False),
                    Score("cost", True, value=0.0058),
                ],
                relevance=None,
                error="ValidationError: usual_time_budget",
            ),
            ScoredCase(
                case_id="en-find",
                tags=[],
                scores=[
                    Score("language", True),
                    Score("constraints", True, applies=False),
                    Score("cost", True, value=0.002),
                ],
                relevance=5,
            ),
        ]
    )
    output = capsys.readouterr().out
    assert code != 0
    assert "language" in output.casefold()
    assert "Failed condition: cost" not in output
    assert "Failed condition: relevance" not in output


def test_image_cost_over_budget_still_exits_zero(capsys) -> None:
    code = decide(
        [
            ScoredCase(
                case_id="en-image",
                tags=["image"],
                scores=[
                    Score("language", True),
                    Score("constraints", True, applies=False),
                    Score("cost", False, value=0.08),
                    Score("trajectory", False, applies=True),
                    Score("card", False, applies=True),
                    Score("latency", True, value=1.5),
                ],
                relevance=4,
                coherence=4,
                faithfulness=4,
                fluency=4,
            ),
            ScoredCase(
                case_id="en-find",
                tags=[],
                scores=[
                    Score("language", True),
                    Score("constraints", True, applies=True),
                    Score("cost", True, value=0.02),
                    Score("candidate_count", False, applies=True),
                ],
                relevance=5,
                coherence=4,
                faithfulness=4,
                fluency=5,
            ),
        ]
    )
    output = capsys.readouterr().out
    assert code == 0
    assert "en-image" in output
    assert "0.08" in output
    assert "Failed condition" not in output
