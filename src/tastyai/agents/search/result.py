"""Structured recipes the search agent returns."""

from pydantic import BaseModel, ConfigDict, Field


class SearchCandidate(BaseModel):
    """One catalog hit, short enough for the orchestrator to rank."""

    model_config = ConfigDict(extra="forbid")

    recipe_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    key_facts: str = Field(min_length=1)


class SearchResult(BaseModel):
    """Up to three candidates, plus notes for any constraint that was loosened.

    Fewer than two candidates is valid when the catalog cannot satisfy the brief
    even after the allowed relaxations.
    """

    model_config = ConfigDict(extra="forbid")

    candidates: list[SearchCandidate] = Field(default_factory=list, max_length=3)
    relaxed: list[str] = Field(default_factory=list)
