"""The actual MCP host-side client: spawns mcp_server as a subprocess over stdio
and drives it through a real `ClientSession`, exactly like Claude Desktop or any
other MCP host would — no shortcut importing of server-side functions.

Streamlit's execution model is synchronous and reruns the script top-to-bottom on
every interaction, but the MCP SDK is async-only. This class runs its own event
loop on a background thread and bridges calls across with
asyncio.run_coroutine_threadsafe, so the subprocess + session are created once
and kept alive for the app's lifetime instead of being re-spawned every rerun.
"""
import asyncio
import sys
import threading
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

REPO_ROOT = Path(__file__).resolve().parent.parent


class MCPClient:
    def __init__(self):
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._thread.start()
        self._stack: AsyncExitStack | None = None
        self._session: ClientSession | None = None
        self._tools_cache: list[dict] | None = None
        self._run(self._connect())

    def _run(self, coro):
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result()

    async def _connect(self):
        self._stack = AsyncExitStack()
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "mcp_server.server"],
            cwd=str(REPO_ROOT),
        )
        read, write = await self._stack.enter_async_context(stdio_client(params))
        self._session = await self._stack.enter_async_context(ClientSession(read, write))
        await self._session.initialize()

    def list_tools(self) -> list[dict]:
        """Ask the server what tools it exposes (real MCP tool discovery, not hardcoded)."""
        if self._tools_cache is None:
            result = self._run(self._session.list_tools())
            self._tools_cache = [
                {"name": t.name, "description": t.description or "", "input_schema": t.inputSchema}
                for t in result.tools
            ]
        return self._tools_cache

    def call_tool(self, name: str, arguments: dict) -> str:
        result = self._run(self._session.call_tool(name, arguments))
        parts = [c.text for c in result.content if hasattr(c, "text")]
        return "\n".join(parts) if parts else "(no output)"

    def close(self):
        if self._stack is not None:
            try:
                self._run(self._stack.aclose())
            except Exception:
                pass
        self._loop.call_soon_threadsafe(self._loop.stop)
