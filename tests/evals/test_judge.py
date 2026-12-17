import pytest
from pydantic import ValidationError

from evals.dataset import Case, Session, Turn
from evals.judge import judge_case
from evals.transcript import Transcript, TurnView
from tastyai.config import MODEL_REGISTRY


def test_stub_scores_map_onto_the_case_and_out_of_range_is_rejected() -> None:
    assert MODEL_REGISTRY["judge"]["temperature"] == 0.0
    case = Case(
        id="en-find",
        language="English",
        suite="smoke",
        tags=[],
        sessions=[Session(turns=[Turn(user="Find me a soup.")])],
    )
    transcript = Transcript(
        case_id=case.id,
        language="English",
        tags=[],
        turns=[
            TurnView(
                user="Find me a soup.",
                assistant="Here are two chicken soups.",
                tool_names=["find_recipes"],
                tool_payloads=[{"name": "find_recipes", "payload": {"marker": "TOOL_FACT"}}],
                active_constraints={},
                candidates=[],
                recipe_card=None,
                catalog={"r-1": {"cuisine": "SECRET_CUISINE", "diet_tags": [], "ingredients": []}},
            )
        ],
        profile={},
        cost_usd=0.01,
        latency_s=0.4,
    )
    stub = _Stub(
        {
            "relevance": 5,
            "coherence": 4,
            "faithfulness": 3,
            "fluency": 5,
            "reason": "The reply stays with the soups.",
        }
    )
    judgement = judge_case(case, transcript, model=stub)
    assert judgement.case_id == "en-find"
    assert judgement.relevance == 5
    assert judgement.coherence == 4
    assert judgement.faithfulness == 3
    assert judgement.fluency == 5
    assert len(stub.prompts) == 1
    prompt = stub.prompts[0]
    assert "Find me a soup." in prompt
    assert "Here are two chicken soups." in prompt
    assert "TOOL_FACT" in prompt
    assert "SECRET_CUISINE" not in prompt

    rejected = _Stub(
        {
            "relevance": 6,
            "coherence": 4,
            "faithfulness": 3,
            "fluency": 5,
            "reason": "too high",
        }
    )
    with pytest.raises(ValidationError):
        judge_case(case, transcript, model=rejected)


class _Stub:
    def __init__(self, payload: dict) -> None:
        self.payload = payload
        self.prompts: list[str] = []
        self.schema = None

    def with_structured_output(self, schema):
        self.schema = schema
        return self

    def invoke(self, prompt: str):
        self.prompts.append(prompt)
        return self.schema.model_validate(self.payload)
