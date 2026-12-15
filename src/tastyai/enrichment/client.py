"""OpenRouter client for one-recipe JSON enrichment."""

from collections.abc import Callable, Mapping
from typing import Any

from langchain_openai import ChatOpenAI
from langchain_openai.chat_models.base import OpenAIConnectionError
from langfuse import propagate_attributes
from pydantic import ValidationError

from tastyai.config import Settings
from tastyai.enrichment.prompt import build_messages
from tastyai.enrichment.schema import RecipeEnrichment, message_text, parse_enrichment
from tastyai.llm import OPENROUTER_BASE_URL
from tastyai.tracing import Tracing, trace_metadata

ENRICHMENT_TAG = "enrichment"
JSON_RESPONSE_FORMAT = {"type": "json_object"}
Completer = Callable[[list[dict[str, str]]], str]


class EnrichmentParseError(ValueError):
    """The model did not return a RecipeEnrichment after the allowed retry."""


class EnrichmentRequestError(ConnectionError):
    """OpenRouter refused or could not be reached for an enrichment call."""

    def __init__(self, model: str) -> None:
        super().__init__(
            f"Could not reach OpenRouter at {OPENROUTER_BASE_URL} for model {model}."
        )


class EnrichmentClient:
    """Send one recipe per call and parse the JSON response."""

    def __init__(
        self,
        complete: Completer,
        *,
        cost_usd: Callable[[], float | None] | None = None,
    ) -> None:
        self._complete = complete
        self._cost_usd = cost_usd
        self.last_cost_usd: float | None = None

    def enrich(self, recipe: Mapping[str, object]) -> RecipeEnrichment:
        """Parse one recipe. Retry once when the response is not valid JSON."""
        messages = build_messages(recipe)
        last_error: Exception | None = None
        for _attempt in range(2):
            raw = self._complete(messages)
            if self._cost_usd is not None:
                self.last_cost_usd = self._cost_usd()
            try:
                return parse_enrichment(raw)
            except (ValueError, ValidationError, TypeError) as exc:
                last_error = exc
        raise EnrichmentParseError(
            "response was not a valid enrichment object"
        ) from last_error


class OpenRouterEnrichmentModel:
    """Chat completions on OpenRouter. JSON mode, optional Langfuse tag."""

    def __init__(
        self, settings: Settings, *, tracing_enabled: bool | None = None
    ) -> None:
        enabled = (
            settings.enrichment_tracing if tracing_enabled is None else tracing_enabled
        )
        self.model_id = settings.enrichment_model
        self.tracing_enabled = enabled
        self.last_cost_usd: float | None = None
        self._tracing: Tracing | None = Tracing(settings) if enabled else None
        self._llm = ChatOpenAI(**chat_model_kwargs(settings, tracing=self._tracing))

    def complete(self, messages: list[dict[str, str]]) -> str:
        try:
            response = self._invoke(messages)
        except OpenAIConnectionError as exc:
            raise EnrichmentRequestError(self.model_id) from exc
        self.last_cost_usd = message_cost(response)
        return message_text(response.content)

    def _invoke(self, messages: list[dict[str, str]]) -> Any:
        if self._tracing is None:
            return self._llm.invoke(messages)
        with propagate_attributes(tags=[ENRICHMENT_TAG], session_id=ENRICHMENT_TAG):
            return self._llm.invoke(messages)


def chat_model_kwargs(
    settings: Settings, *, tracing: Tracing | None = None
) -> dict[str, Any]:
    """Arguments for the OpenRouter JSON-mode chat model."""
    kwargs: dict[str, Any] = {
        "model": settings.enrichment_model,
        "temperature": 0,
        "api_key": settings.openrouter_api_key,
        "base_url": OPENROUTER_BASE_URL,
        "model_kwargs": {"response_format": JSON_RESPONSE_FORMAT},
        "extra_body": {"usage": {"include": True}},
    }
    if tracing is not None:
        metadata = trace_metadata(tags=[ENRICHMENT_TAG])
        metadata["langfuse_session_id"] = ENRICHMENT_TAG
        kwargs["callbacks"] = [tracing.handler]
        kwargs["metadata"] = metadata
    return kwargs


def message_cost(message: Any) -> float | None:
    """Read OpenRouter's reported cost from a chat response, when present."""
    for usage in _usage_dicts(message):
        cost = usage.get("cost")
        if isinstance(cost, (int, float)) and not isinstance(cost, bool) and cost > 0:
            return float(cost)
    return None


def _usage_dicts(message: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for attr in ("response_metadata", "usage_metadata"):
        _collect_usage(getattr(message, attr, None), found)
    return found


def _collect_usage(value: object, found: list[dict[str, Any]]) -> None:
    payload = _as_dict(value)
    if payload is None:
        return
    found.append(payload)
    for key in ("token_usage", "usage"):
        nested = _as_dict(payload.get(key))
        if nested is not None:
            found.append(nested)


def _as_dict(value: object) -> dict[str, Any] | None:
    if isinstance(value, dict):
        return value
    dump = getattr(value, "model_dump", None)
    if callable(dump):
        dumped = dump()
        if isinstance(dumped, dict):
            return dumped
    return None
