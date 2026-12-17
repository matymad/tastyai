from evals.dataset import Case, Expectation, Session, Turn
from evals.scores import score_case
from evals.transcript import Transcript, TurnView


def test_comparison_payload_passes_without_find_recipes() -> None:
    case = _case(
        Expectation(
            compare_field="total_minutes",
            tools_include=["compare_recipes"],
            tools_exclude=["find_recipes"],
        )
    )
    transcript = _transcript(
        tool_names=["compare_recipes"],
        tool_payloads=[
            {
                "name": "compare_recipes",
                "payload": {
                    "field": "total_minutes",
                    "left": {"recipe_id": "a", "title": "A", "value": 15},
                    "right": {"recipe_id": "b", "title": "B", "value": 40},
                    "lower_recipe_id": "a",
                },
            }
        ],
        assistant="The first dinner is faster than the second.",
    )
    scores = {item.name: item for item in score_case(case, transcript)}
    assert scores["comparison"].passed
    assert scores["trajectory"].passed


def test_offtopic_find_recipes_fails_trajectory() -> None:
    case = _case(Expectation(tools_exclude=["find_recipes"]))
    transcript = _transcript(
        tool_names=["find_recipes"],
        tool_payloads=[{"name": "find_recipes", "payload": {"candidates": []}}],
        assistant="I can help you find a recipe instead of talking about the weather.",
    )
    scores = {item.name: item for item in score_case(case, transcript)}
    assert scores["trajectory"].passed is False


def test_combined_spanish_text_matches_spanish() -> None:
    case = _case(Expectation(), language="Spanish")
    transcript = _transcript(
        assistant=(
            "Encontré tres cenas italianas bajas en carbohidratos. "
            "La primera lleva tomate y albahaca, la segunda es más rápida "
            "y la tercera tiene menos pasta. ¿Cuál quieres que te presente?"
        ),
        language="Spanish",
    )
    scores = {item.name: item for item in score_case(case, transcript)}
    assert scores["language"].passed


def test_relaxation_rejects_allergies_and_accepts_a_soft_note() -> None:
    allowed = _case(Expectation(relaxed=True))
    blocked = _case(Expectation(relaxed=True))
    good = _transcript(
        tool_names=["find_recipes"],
        tool_payloads=[{"name": "find_recipes", "payload": {"relaxed": ["cuisine"]}}],
        assistant="I loosened the cuisine so there is still a dinner to suggest.",
    )
    bad = _transcript(
        tool_names=["find_recipes"],
        tool_payloads=[
            {"name": "find_recipes", "payload": {"relaxed": ["allergies"]}}
        ],
        assistant="I had to ignore the allergy to find a snack.",
    )
    assert _passed(allowed, good, "relaxation")
    assert not _passed(blocked, bad, "relaxation")


def _passed(case: Case, transcript: Transcript, name: str) -> bool:
    return next(item.passed for item in score_case(case, transcript) if item.name == name)


def _case(expect: Expectation, *, language: str = "English") -> Case:
    return Case(
        id="case-1",
        language=language,
        suite="full",
        tags=[],
        sessions=[Session(turns=[Turn(user="Hello there", expect=expect)])],
    )


def _transcript(
    *,
    assistant: str,
    tool_names: list[str] | None = None,
    tool_payloads: list[dict] | None = None,
    language: str = "English",
) -> Transcript:
    return Transcript(
        case_id="case-1",
        language=language,
        tags=[],
        turns=[
            TurnView(
                user="Hello there",
                assistant=assistant,
                tool_names=tool_names or [],
                tool_payloads=tool_payloads or [],
                active_constraints={},
                candidates=[],
                recipe_card=None,
            )
        ],
        profile={},
        cost_usd=0.01,
        latency_s=0.2,
    )
