"""Committed conversation cases. The JSONL file is the source of truth."""

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

DATASET_PATH = Path(__file__).resolve().parent / "datasets" / "conversations.jsonl"
DATASET_NAME = "tastyai-conversations"


class Refinement(BaseModel):
    """A later find should move one numeric field."""

    model_config = ConfigDict(extra="forbid")

    field: str = Field(min_length=1)
    lower: bool


class Expectation(BaseModel):
    """What one turn should show in the transcript. Omitted checks are skipped."""

    model_config = ConfigDict(extra="forbid")

    tools_include: list[str] = Field(default_factory=list)
    tools_exclude: list[str] = Field(default_factory=list)
    min_candidates: int | None = None
    max_candidates: int | None = None
    allow_fewer: bool = False
    constraints: dict[str, Any] | None = None
    exclude_shown: bool = False
    refinement: Refinement | None = None
    compare_field: str | None = None
    present: bool = False
    relaxed: bool = False
    profile_contains: dict[str, Any] | None = None


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user: str = Field(min_length=1)
    expect: Expectation = Field(default_factory=Expectation)


class Session(BaseModel):
    model_config = ConfigDict(extra="forbid")

    turns: list[Turn] = Field(min_length=1)


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    language: str = Field(min_length=1)
    suite: Literal["smoke", "full"]
    tags: list[str] = Field(default_factory=list)
    sessions: list[Session] = Field(min_length=1)

    def declares_constraints(self) -> bool:
        return any(turn.expect.constraints for session in self.sessions for turn in session.turns)


def load_cases(path: Path = DATASET_PATH) -> list[Case]:
    """Parse the committed file. This does not touch the network."""
    cases: list[Case] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            raise ValueError(f"{path} line {line_number} is blank")
        cases.append(Case.model_validate(json.loads(line)))
    return cases


def select_suite(cases: list[Case], suite: str) -> list[Case]:
    """Smoke is the five smoke cases. Full is every case, including smoke."""
    if suite == "full":
        return list(cases)
    if suite == "smoke":
        return [case for case in cases if case.suite == "smoke"]
    raise ValueError(f"Unknown suite {suite!r}")


def case_by_id(cases: list[Case] | None = None) -> dict[str, Case]:
    loaded = load_cases() if cases is None else cases
    return {case.id: case for case in loaded}
