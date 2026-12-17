"""One judge call per case. Facts are the user text, the reply, and tool payloads."""

import json
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from evals.dataset import Case
from evals.transcript import Transcript

JUDGE_FIELDS = ("relevance", "coherence", "faithfulness", "fluency")


class JudgeScores(BaseModel):
    """Four integers from 1 to 5, plus the reason for the scores."""

    model_config = ConfigDict(extra="forbid")

    relevance: int = Field(ge=1, le=5)
    coherence: int = Field(ge=1, le=5)
    faithfulness: int = Field(ge=1, le=5)
    fluency: int = Field(ge=1, le=5)
    reason: str


@dataclass(frozen=True)
class Judgement:
    case_id: str
    relevance: int
    coherence: int
    faithfulness: int
    fluency: int
    reason: str


def build_judge_prompt(transcript: Transcript) -> str:
    """User text, assistant text, and tool payloads. No catalog fields."""
    users = "\n".join(turn.user for turn in transcript.turns)
    assistants = "\n".join(turn.assistant for turn in transcript.turns)
    payloads = [turn.tool_payloads for turn in transcript.turns]
    return "\n\n".join(
        (
            "Score this recipe conversation.",
            "Give relevance, coherence, faithfulness, and fluency, each an integer from 1 to 5.",
            "Faithfulness uses only the tool payloads.",
            f"User:\n{users}",
            f"Assistant:\n{assistants}",
            f"Tool payloads:\n{json.dumps(payloads)}",
        )
    )


def judge_case(
    case: Case,
    transcript: Transcript,
    *,
    model: Any | None = None,
) -> Judgement:
    """Score the case once. The live model is the judge role at temperature 0."""
    if model is None:
        from tastyai.llm import get_chat_model

        model = get_chat_model("judge", user_id=f"eval-{case.id}", tags=["eval"])
    prompt = build_judge_prompt(transcript)
    raw = _invoke(model, prompt)
    if isinstance(raw, JudgeScores):
        scores = raw
    elif isinstance(raw, BaseModel):
        scores = JudgeScores.model_validate(raw.model_dump())
    else:
        scores = JudgeScores.model_validate(raw)
    return Judgement(
        case_id=case.id,
        relevance=scores.relevance,
        coherence=scores.coherence,
        faithfulness=scores.faithfulness,
        fluency=scores.fluency,
        reason=scores.reason,
    )


def _invoke(model: Any, prompt: str) -> Any:
    structured = getattr(model, "with_structured_output", None)
    if structured is None:
        return model.invoke(prompt)
    return structured(JudgeScores).invoke(prompt)
