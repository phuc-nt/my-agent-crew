"""The read tools over MCP: a page opened, outlined, read, pictured or kept as a PDF, for any
client that speaks the protocol. Nothing here acts on a page.

The server has no person to ask (`gate.DenyGate`): a call that would stop for one is refused.
Opening a page is one such call unless its host is one the server was started with, so a
client reaches only those hosts. Every default port serves: no owner, no vision, no egress
record, the workspace and profiles under one folder (`ports.HomePlaces`)."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from mcp import types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from agent_browser.gate import DenyGate, Gate, call
from agent_browser.pool import BrowserPool
from agent_browser.ports import HomePlaces, Places
from agent_browser.settings import BROWSER_READ, BrowserSettings
from agent_browser.tool import Tool, ToolError, ToolResult
from agent_browser.tools import build_browser_tools

NAME = "agent-browser"
# The one agent of this server: its profile, and so its sign-ins, are kept under this name.
AGENT = "mcp"
# What an answer is cut at: a page is sized to fit under it whole.
LIMIT = 40_000
REAP_SECONDS = 60.0


def read_settings(hosts: Sequence[str] = ()) -> BrowserSettings:
    return BrowserSettings(enabled=True, mode=BROWSER_READ, hosts=tuple(hosts))


def read_tools(pool: BrowserPool, workspace: Path, limit: int = LIMIT) -> list[Tool]:
    return build_browser_tools(pool, AGENT, pool.settings, workspace, limit)


def described(tool: Tool) -> types.Tool:
    return types.Tool(name=tool.name, description=tool.description, input_schema=tool.parameters)


def said(text: str, failed: bool = False) -> types.CallToolResult:
    content = [types.TextContent(type="text", text=text)]
    return types.CallToolResult(content=content, is_error=failed)


def make_server(tools: Sequence[Tool], gate: Gate | None = None) -> Server[Any]:
    """An MCP server for `tools`, each call run through `gate` (refusing by default)."""
    by_name = {tool.name: tool for tool in tools}
    guard = gate or DenyGate()

    async def list_tools(_ctx: Any, _params: Any) -> types.ListToolsResult:
        return types.ListToolsResult(tools=[described(tool) for tool in tools])

    async def call_tool(_ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
        tool = by_name.get(params.name)
        if tool is None:
            return said(f"no such tool: {params.name}", failed=True)
        try:
            out = await call(tool, dict(params.arguments or {}), guard)
        except ToolError as exc:
            return said(str(exc), failed=True)
        if isinstance(out, ToolResult):
            return said(out.output, failed=not out.ok)
        return said(out)

    return Server(NAME, on_list_tools=list_tools, on_call_tool=call_tool)


async def _reap(pool: BrowserPool) -> None:
    while True:
        await asyncio.sleep(REAP_SECONDS)
        with contextlib.suppress(Exception):
            await pool.reap()


async def serve(hosts: Sequence[str] = (), places: Places | None = None) -> None:
    """Serve on stdin and stdout until the client goes; the browser stops with the server."""
    where = places or HomePlaces.default()
    workspace = where.profiles.parent / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    pool = BrowserPool(where.profiles, read_settings(hosts))
    server = make_server(read_tools(pool, workspace))
    reaper = asyncio.create_task(_reap(pool))
    try:
        async with stdio_server() as (reader, writer):
            await server.run(reader, writer, server.create_initialization_options())
    finally:
        reaper.cancel()
        pool.shut = True
        await pool.stop_all()
