"""The read tools over MCP, seen by a client in the same process: nothing is started until a
page is asked for, and a call that would stop for a person is refused."""

from __future__ import annotations

from agent_browser.kit import ACT, DOWNLOAD, READ_TOOLS
from agent_browser.mcp_server import make_server, read_settings, read_tools
from agent_browser.pool import BrowserPool
from mcp import Client


def server(tmp_path, hosts=()):
    pool = BrowserPool(tmp_path / "profiles", read_settings(hosts))
    return pool, make_server(read_tools(pool, tmp_path / "workspace"))


async def test_a_client_lists_the_read_tools_and_none_that_acts(tmp_path):
    pool, made = server(tmp_path)
    async with Client(made) as client:
        listed = await client.list_tools()
    names = [tool.name for tool in listed.tools]
    assert names == list(READ_TOOLS) and ACT not in names and DOWNLOAD not in names
    assert all(tool.input_schema["type"] == "object" for tool in listed.tools)
    assert pool.running("mcp") is None


async def test_a_page_on_a_host_not_given_is_refused_without_a_browser(tmp_path):
    pool, made = server(tmp_path, hosts=("example.org",))
    async with Client(made) as client:
        refused = await client.call_tool(READ_TOOLS[0], {"url": "https://example.com/"})
        unknown = await client.call_tool("browser_act", {})
    assert refused.is_error and "must approve" in refused.content[0].text
    assert unknown.is_error and "no such tool" in unknown.content[0].text
    assert pool.running("mcp") is None
