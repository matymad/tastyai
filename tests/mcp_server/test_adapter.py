import asyncio
import json

from langchain.mcp import MCPAdapter

from tastyai.mcp_server.server import build_server
from tests.mcp_server.test_tools import Documents


def test_in_process_adapter_lists_tools_and_searches() -> None:
    asyncio.run(_exercise())


async def _exercise() -> None:
    documents = Documents(
        [
            {
                "_id": "r-1",
                "_score": 0.9,
                "carbs_g": 11,
                "clean_title": "Garlic Chicken",
                "description": "A quick skillet dinner",
                "cuisine": "Italian",
            }
        ]
    )
    server = build_server(type("Index", (), {"documents": documents})())
    async with MCPAdapter(server) as adapter:
        tools = await adapter.list_tools()
        names = sorted(tool.name for tool in tools)
        assert names == ["get_recipe", "list_facets", "search_recipes"]
        search = next(tool for tool in tools if tool.name == "search_recipes")
        result = await search.ainvoke({"query": "low carb italian dinner"})
    text = _text(result)
    assert "r-1" in text
    assert "Garlic Chicken" in text


def _text(result: object) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, list):
        parts: list[str] = []
        for item in result:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                parts.append(str(item.get("text") or item))
            else:
                parts.append(str(getattr(item, "text", item)))
        return "".join(parts)
    return json.dumps(result, default=str)
