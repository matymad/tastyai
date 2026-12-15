"""Run the recipe-catalog MCP server over Streamable HTTP."""

import argparse
import sys

from tastyai.config import load_settings
from tastyai.index.client import PineconeConfigError, open_index
from tastyai.mcp_server.server import build_server, run_server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the recipe-catalog MCP server over Streamable HTTP."
    )
    parser.parse_args(argv)
    try:
        settings = load_settings()
        index = open_index(settings)
    except PineconeConfigError as exc:
        print(exc, file=sys.stderr)
        return 1
    server = build_server(index)
    run_server(server, host=settings.mcp_host, port=settings.mcp_port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
