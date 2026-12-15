from scripts.run_recipe_catalog import main
from tastyai.config import DEFAULT_MCP_HOST, DEFAULT_MCP_PORT, Settings
from tastyai.mcp_server.server import SERVER_NAME, build_server, run_server
from tests.mcp_server.test_tools import Documents
from tests.support import TEST_VALUES

MCP_KEYS = ("MCP_SERVER_URL", "MCP_HOST", "MCP_PORT", "PINECONE_API_KEY")


def test_server_name_host_and_port_without_binding(monkeypatch) -> None:
    for key in MCP_KEYS:
        monkeypatch.delenv(key, raising=False)
    server = build_server(type("Index", (), {"documents": Documents([])})())
    assert server.name == SERVER_NAME
    captured: dict = {}

    def runner(**kwargs: object) -> None:
        captured.update(kwargs)

    settings = Settings(
        _env_file=None,
        openrouter_api_key=TEST_VALUES["OPENROUTER_API_KEY"],
        langfuse_public_key=TEST_VALUES["LANGFUSE_PUBLIC_KEY"],
        langfuse_secret_key=TEST_VALUES["LANGFUSE_SECRET_KEY"],
        langfuse_base_url=TEST_VALUES["LANGFUSE_BASE_URL"],
    )
    run_server(server, host=settings.mcp_host, port=settings.mcp_port, runner=runner)
    assert captured == {
        "transport": "http",
        "host": DEFAULT_MCP_HOST,
        "port": DEFAULT_MCP_PORT,
    }


def test_script_exits_when_pinecone_key_is_unset(monkeypatch, capsys) -> None:
    for key, value in TEST_VALUES.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("PINECONE_API_KEY", " ")
    code = main([])
    assert code == 1
    assert "PINECONE_API_KEY" in capsys.readouterr().err
