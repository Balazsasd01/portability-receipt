"""Check the real stdio server with the sample receipt."""
import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check():
    server=StdioServerParameters(command=sys.executable,args=["-m","portability_receipt.tools","mcp","sample/report.json"])
    async with stdio_client(server) as streams, ClientSession(*streams) as client:
        await client.initialize()
        tools=await client.list_tools()
        for tool in tools.tools:
            args={"profile":"external-cwd"} if tool.name=="inspect_probe" else {}
            response=await client.call_tool(tool.name,args)
            assert not response.isError and response.content
            print(tool.name)
        assert len(tools.tools)==3


asyncio.run(check())
