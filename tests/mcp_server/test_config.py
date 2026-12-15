from tastyai.config import (
    DEFAULT_MCP_HOST,
    DEFAULT_MCP_PORT,
    DEFAULT_MCP_SERVER_URL,
    Settings,
)
from tests.support import ENV_KEYS, TEST_VALUES

MCP_KEYS = ("MCP_SERVER_URL", "MCP_HOST", "MCP_PORT")


def _settings(tmp_path, monkeypatch, extra: dict[str, str] | None = None) -> Settings:
    for key in (*ENV_KEYS, *MCP_KEYS):
        monkeypatch.delenv(key, raising=False)
    lines = [f"{key}={value}" for key, value in TEST_VALUES.items()]
    for key, value in (extra or {}).items():
        lines.append(f"{key}={value}")
    env_file = tmp_path / ".env"
    env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return Settings(_env_file=env_file)


def test_mcp_settings_default_when_unset(tmp_path, monkeypatch) -> None:
    settings = _settings(tmp_path, monkeypatch)
    assert settings.mcp_server_url == DEFAULT_MCP_SERVER_URL
    assert settings.mcp_host == DEFAULT_MCP_HOST
    assert settings.mcp_port == DEFAULT_MCP_PORT


def test_mcp_server_url_override(tmp_path, monkeypatch) -> None:
    settings = _settings(
        tmp_path,
        monkeypatch,
        {"MCP_SERVER_URL": "http://127.0.0.1:9001/mcp"},
    )
    assert settings.mcp_server_url == "http://127.0.0.1:9001/mcp"
    assert settings.mcp_host == DEFAULT_MCP_HOST
    assert settings.mcp_port == DEFAULT_MCP_PORT


def test_blank_mcp_values_keep_defaults(tmp_path, monkeypatch) -> None:
    settings = _settings(
        tmp_path,
        monkeypatch,
        {"MCP_SERVER_URL": "  ", "MCP_HOST": "  ", "MCP_PORT": "  "},
    )
    assert settings.mcp_server_url == DEFAULT_MCP_SERVER_URL
    assert settings.mcp_host == DEFAULT_MCP_HOST
    assert settings.mcp_port == DEFAULT_MCP_PORT
