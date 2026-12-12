from typing import Any
from uuid import UUID

from langchain_core.outputs import LLMResult
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler

from tastyai.config import Settings


def trace_metadata(
    *, user_id: str | None = None, tags: list[str] | None = None
) -> dict[str, Any]:
    metadata: dict[str, Any] = {}
    if user_id is not None:
        metadata["langfuse_user_id"] = user_id
    if tags is not None:
        metadata["langfuse_tags"] = list(tags)
    return metadata


class _GenerationHandler(CallbackHandler):
    def on_llm_end(
        self,
        response: LLMResult,
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        **kwargs: Any,
    ) -> Any:
        cost = _extract_cost(response)
        generation = self._runs.get(run_id)
        # Attach OpenRouter's charge before the handler ends the generation.
        if generation is not None and cost is not None:
            generation.update(cost_details={"total": cost})
        return super().on_llm_end(
            response,
            run_id=run_id,
            parent_run_id=parent_run_id,
            **kwargs,
        )


class Tracing:
    def __init__(self, settings: Settings) -> None:
        self.base_url = settings.langfuse_base_url
        self.public_key = settings.langfuse_public_key
        self.secret_key = settings.langfuse_secret_key
        secrets = (
            self.public_key.get_secret_value(),
            self.secret_key.get_secret_value(),
            settings.openrouter_api_key.get_secret_value(),
        )

        def mask(data: Any, **_: Any) -> Any:
            if not isinstance(data, str):
                return data
            redacted = data
            for secret in secrets:
                if secret:
                    redacted = redacted.replace(secret, "**********")
            return redacted

        self.client = Langfuse(
            public_key=secrets[0],
            secret_key=secrets[1],
            base_url=self.base_url,
            mask=mask,
        )
        self.handler = _GenerationHandler(public_key=secrets[0])

    def metadata_for_call(
        self, *, user_id: str | None = None, tags: list[str] | None = None
    ) -> dict[str, Any]:
        return trace_metadata(user_id=user_id, tags=tags)

    def flush(self) -> None:
        self.client.flush()
        self.handler._langfuse_client.flush()

    def __str__(self) -> str:
        return (
            f"Tracing(base_url={self.base_url!r}, "
            "public_key='**********', secret_key='**********')"
        )

    def __repr__(self) -> str:
        return str(self)


def _usage_dicts(response: LLMResult) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    llm_output = response.llm_output or {}
    if isinstance(llm_output, dict):
        found.append(llm_output)
        token_usage = llm_output.get("token_usage")
        if isinstance(token_usage, dict):
            found.append(token_usage)
    try:
        message = response.generations[-1][-1].message
    except (AttributeError, IndexError, TypeError):
        message = None
    if message is not None:
        for attr in ("response_metadata", "usage_metadata"):
            value = getattr(message, attr, None)
            if isinstance(value, dict):
                found.append(value)
                for key in ("token_usage", "usage"):
                    nested = value.get(key)
                    if isinstance(nested, dict):
                        found.append(nested)
    return found


def _extract_cost(response: LLMResult) -> float | None:
    for usage in _usage_dicts(response):
        cost = usage.get("cost")
        if isinstance(cost, (int, float)) and not isinstance(cost, bool) and cost > 0:
            return float(cost)
    return None
