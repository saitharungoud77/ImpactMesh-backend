"""Async MCP client used by the Database agent. Spawns the server over stdio, pointed at one data source."""
import json
import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from mcp import Client, StdioServerParameters

from app.core import sources
from app.core.config import BACKEND_DIR


class McpDatabase:
    def __init__(self, client: Client):
        self._client = client
        self.calls = 0

    async def call(self, tool: str, **args: Any) -> Any:
        self.calls += 1
        result = await self._client.call_tool(tool, args)
        text = result.content[0].text if result.content else "null"
        if result.is_error:
            raise RuntimeError(f"MCP tool {tool} failed: {text}")
        return json.loads(text)

    async def query(self, sql: str) -> list[dict]:
        return await self.call("run_readonly_query", sql=sql)


@asynccontextmanager
async def mcp_database(source: dict | None = None) -> AsyncIterator[McpDatabase]:
    """source: from app.core.sources; default is the active one. The server reads only its schema."""
    src = source or sources.active()
    env = {**os.environ, "DATABASE_URL": src["dsn"], "MCP_ALLOWED_SCHEMAS": src["allowed"]}
    params = StdioServerParameters(command=sys.executable, args=["-m", "app.mcp_tools.server"],
                                   env=env, cwd=str(BACKEND_DIR))
    async with Client(params) as client:
        yield McpDatabase(client)
