from contextlib import contextmanager, nullcontext
from typing import Any

from langchain_openai import ChatOpenAI
from langfuse import propagate_attributes
from pydantic import PrivateAttr

from tastyai.config import MODEL_REGISTRY, Settings, load_settings
from tastyai.tracing import Tracing

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


class ChatModelUnavailableError(ValueError):
    """Raised when a registry role has no chat model."""


class OpenRouterChatModel(ChatOpenAI):
    _tracing: Tracing = PrivateAttr()
    _user_id: str | None = PrivateAttr(default=None)
    _tags: list[str] | None = PrivateAttr(default=None)

    @property
    def tracing(self) -> Tracing:
        return self._tracing

    def invoke(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        with self._observe():
            return super().invoke(input, self._merge_config(config), **kwargs)

    async def ainvoke(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        with self._observe():
            return await super().ainvoke(input, self._merge_config(config), **kwargs)

    def stream(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        with self._observe():
            yield from super().stream(input, self._merge_config(config), **kwargs)

    async def astream(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        with self._observe():
            async for chunk in super().astream(
                input, self._merge_config(config), **kwargs
            ):
                yield chunk

    @contextmanager
    def _observe(self):
        with self._propagation():
            if self._user_id is None and not self._tags:
                yield
                return
            with self._tracing.client.start_as_current_observation(
                name="chat-model",
                as_type="span",
            ) as span:
                span.update(
                    metadata=self._tracing.metadata_for_call(
                        user_id=self._user_id,
                        tags=self._tags,
                    )
                )
                yield

    def _propagation(self) -> Any:
        kwargs: dict[str, Any] = {}
        if self._user_id is not None:
            kwargs["user_id"] = self._user_id
        if self._tags is not None:
            kwargs["tags"] = self._tags
        if not kwargs:
            return nullcontext()
        return propagate_attributes(**kwargs)

    def _merge_config(self, config: Any) -> dict[str, Any]:
        merged = dict(config or {})
        metadata = dict(merged.get("metadata") or {})
        metadata.update(
            self._tracing.metadata_for_call(user_id=self._user_id, tags=self._tags)
        )
        if metadata:
            merged["metadata"] = metadata
        return merged


def get_chat_model(
    role: str,
    *,
    user_id: str | None = None,
    tags: list[str] | None = None,
    settings: Settings | None = None,
) -> OpenRouterChatModel:
    settings = settings or load_settings()
    try:
        registration = MODEL_REGISTRY[role]
    except KeyError as exc:
        raise ValueError(f"Unknown role {role!r}") from exc
    if "temperature" not in registration:
        raise ChatModelUnavailableError(
            f"Role {role!r} is a registry entry only and has no chat model"
        )

    model_id = str(registration["model_id"])
    temperature = float(registration["temperature"])
    if role == "search":
        model_id = settings.search_model
        temperature = 0.0

    tracing = Tracing(settings)
    metadata = tracing.metadata_for_call(user_id=user_id, tags=tags)
    model = OpenRouterChatModel(
        model=model_id,
        temperature=temperature,
        api_key=settings.openrouter_api_key,
        base_url=OPENROUTER_BASE_URL,
        callbacks=[tracing.handler],
        metadata=metadata or None,
        extra_body={"usage": {"include": True}},
        stream_usage=True,
    )
    model._tracing = tracing
    model._user_id = user_id
    model._tags = list(tags) if tags is not None else None
    return model
