from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_ENRICHMENT = "google/gemini-2.5-flash-lite"
DEFAULT_MODEL_SEARCH = "google/gemini-2.5-flash-lite"
DEFAULT_PINECONE_INDEX = "tastyai-recipes"
DEFAULT_MCP_SERVER_URL = "http://127.0.0.1:8001/mcp"
DEFAULT_MCP_HOST = "127.0.0.1"
DEFAULT_MCP_PORT = 8001

MODEL_REGISTRY: dict[str, dict[str, str | float]] = {
    "orchestrator": {"model_id": "openai/gpt-4o-mini", "temperature": 0.3},
    "search": {"model_id": DEFAULT_MODEL_SEARCH, "temperature": 0.0},
    "judge": {"model_id": "google/gemini-3.1-flash-lite", "temperature": 0.0},
    "image": {"model_id": "google/gemini-3.1-flash-lite-image"},
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    openrouter_api_key: SecretStr
    langfuse_public_key: SecretStr
    langfuse_secret_key: SecretStr
    langfuse_base_url: str
    enrichment_model: str = Field(
        default=DEFAULT_MODEL_ENRICHMENT,
        validation_alias="MODEL_ENRICHMENT",
    )
    enrichment_tracing: bool = False
    search_model: str = Field(
        default=DEFAULT_MODEL_SEARCH,
        validation_alias="MODEL_SEARCH",
    )
    pinecone_api_key: SecretStr | None = Field(
        default=None,
        validation_alias="PINECONE_API_KEY",
    )
    pinecone_index: str = Field(
        default=DEFAULT_PINECONE_INDEX,
        validation_alias="PINECONE_INDEX",
    )
    pinecone_host: str | None = Field(
        default=None,
        validation_alias="PINECONE_HOST",
    )
    mcp_server_url: str = Field(
        default=DEFAULT_MCP_SERVER_URL,
        validation_alias="MCP_SERVER_URL",
    )
    mcp_host: str = Field(
        default=DEFAULT_MCP_HOST,
        validation_alias="MCP_HOST",
    )
    mcp_port: int = Field(
        default=DEFAULT_MCP_PORT,
        validation_alias="MCP_PORT",
    )

    @field_validator("enrichment_model", mode="before")
    @classmethod
    def _blank_enrichment_model(cls, value: object) -> object:
        if isinstance(value, str) and value.strip():
            return value
        return DEFAULT_MODEL_ENRICHMENT

    @field_validator("search_model", mode="before")
    @classmethod
    def _blank_search_model(cls, value: object) -> object:
        if isinstance(value, str) and value.strip():
            return value.strip()
        return DEFAULT_MODEL_SEARCH

    @field_validator("pinecone_api_key", "pinecone_host", mode="before")
    @classmethod
    def _blank_optional_secret(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        return value

    @field_validator("pinecone_index", mode="before")
    @classmethod
    def _blank_pinecone_index(cls, value: object) -> object:
        if isinstance(value, str) and value.strip():
            return value.strip()
        return DEFAULT_PINECONE_INDEX

    @field_validator("mcp_server_url", mode="before")
    @classmethod
    def _blank_mcp_server_url(cls, value: object) -> object:
        if isinstance(value, str) and value.strip():
            return value.strip()
        if value is None or isinstance(value, str):
            return DEFAULT_MCP_SERVER_URL
        return value

    @field_validator("mcp_host", mode="before")
    @classmethod
    def _blank_mcp_host(cls, value: object) -> object:
        if isinstance(value, str) and value.strip():
            return value.strip()
        if value is None or isinstance(value, str):
            return DEFAULT_MCP_HOST
        return value

    @field_validator("mcp_port", mode="before")
    @classmethod
    def _blank_mcp_port(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return DEFAULT_MCP_PORT
        return value


def load_settings() -> Settings:
    return Settings()
