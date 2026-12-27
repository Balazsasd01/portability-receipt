"""Check the real stdio server with the sample receipt."""

import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check():
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "portability_receipt.tools", "mcp", "sample/report.json"],
    )
    async with stdio_client(server) as streams, ClientSession(*streams) as client:
        await client.initialize()
        tools = await client.list_tools()
        for tool in tools.tools:
            args = {"profile": "external-cwd"} if tool.name == "inspect_probe" else {}
            response = await client.call_tool(tool.name, args)
            assert not response.isError and response.content
            print(tool.name)
        assert len(tools.tools) == 3


async def check_comparison():
    server = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m",
            "portability_receipt.tools",
            "mcp",
            "benchmarks/diagnostics/humanize-regression.json",
        ],
    )
    async with stdio_client(server) as streams, ClientSession(*streams) as client:
        await client.initialize()
        tools = await client.list_tools()
        assert {tool.name for tool in tools.tools} == {
            "regression_summary",
            "list_tests",
        }
        summary = await client.call_tool("regression_summary", {})
        assert summary.structuredContent["boundary"]["first_bad"].startswith("fb61d5a")
        assert summary.structuredContent["changes"]["regression"] == 2
        first = await client.call_tool(
            "list_tests", {"change": "regression", "limit": 1}
        )
        assert first.structuredContent["next_offset"] == 1
        second = await client.call_tool(
            "list_tests", {"change": "regression", "limit": 1, "offset": 1}
        )
        assert second.structuredContent["next_offset"] is None
        assert first.structuredContent["rows"] != second.structuredContent["rows"]
        invalid = await client.call_tool("list_tests", {"limit": 51})
        assert invalid.isError
        print("Comparison summary, pagination and limit verified")


asyncio.run(check())
asyncio.run(check_comparison())
