"""Remote calls on an agent's browser, as the platform makes them for an MCP client: the
tools an agent lends, a call that runs at once, one that waits on the owner's approval card
and is read back by its id, and the run each one leaves in activity under its caller. Real
Chromium, reaching one local server."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest_asyncio
from agent_browser.kit import ACT, NAVIGATE, SCREENSHOT, SNAPSHOT, TABS, TEXT

from my_agent_crew.server.browser_remote import channel_of
from tests.test_browser_routes import Crew, serving

CALLER = {"x-crew-remote": "mcp-laptop"}
LENT = [NAVIGATE, SNAPSHOT, TEXT, TABS, SCREENSHOT, ACT, "browser_recipe"]


@pytest_asyncio.fixture
async def crew(tmp_path: Path, monkeypatch) -> AsyncIterator[Crew]:
    agents = {"coach": "browser: act\n", "reader": "browser: read\n", "plain": "description: x\n"}
    async with serving(tmp_path, monkeypatch, **agents) as made:
        yield made


async def call(crew: Crew, tool: str, agent: str = "coach", **arguments) -> tuple[int, dict]:
    body = {"tool": tool, "arguments": arguments}
    reply = await crew.client.post(f"/api/agents/{agent}/browser/call", json=body, headers=CALLER)
    return reply.status_code, reply.json()


async def status(crew: Crew, call_id: str, agent: str = "coach") -> dict:
    reply = await crew.client.get(f"/api/agents/{agent}/browser/call/{call_id}")
    assert reply.status_code == 200, reply.text
    return reply.json()


async def decide(crew: Crew, call_id: str, approve: bool, always: bool = False) -> None:
    conv_id = crew.rt.store.latest_for_channel("coach", channel_of("mcp-laptop", "default")).id
    approval = crew.rt.store.approvals.find_for_call(conv_id, call_id)
    body = {"approve": approve, "always": always}
    path = f"/api/conversations/{conv_id}/approvals/{approval.id}"
    reply = await crew.client.post(path, json=body)
    assert reply.status_code == 200, reply.text


async def test_an_agent_lends_the_browser_tools_it_has_and_one_without_a_browser_none(crew: Crew):
    reply = await crew.client.get("/api/agents/coach/browser/tools")
    assert reply.status_code == 200
    listed = reply.json()
    held = crew.rt.deps_for("coach").tools.names()
    assert [tool["name"] for tool in listed] == [name for name in held if name in LENT]
    assert sorted(t["name"] for t in listed) == sorted(LENT)
    assert all(t["description"] and t["input_schema"]["type"] == "object" for t in listed)
    reader = (await crew.client.get("/api/agents/reader/browser/tools")).json()
    assert ACT not in [t["name"] for t in reader]
    for nobody in ("plain", "ghost"):
        assert (await crew.client.get(f"/api/agents/{nobody}/browser/tools")).status_code == 404


async def test_a_call_no_rule_stops_runs_at_once_as_a_run_of_its_caller(crew: Crew):
    code, answer = await call(crew, TABS)

    assert code == 200 and answer["status"] == "done" and answer["output"]
    conv = crew.rt.store.latest_for_channel("coach", channel_of("mcp-laptop", "default"))
    assert conv is not None and not conv.autonomous
    history = crew.rt.store.history(conv.id)
    # The result is the answer: no model was asked to say anything after it.
    assert [m.message.role for m in history] == ["user", "assistant", "tool"]
    run = crew.rt.hub.recent()[0]
    assert run.source == "remote:mcp-laptop" and run.conversation_id == conv.id


async def test_a_call_that_asks_waits_on_the_approval_card_and_is_read_back(crew: Crew):
    code, answer = await call(crew, NAVIGATE, url=crew.site.url("/don"))

    assert code == 202 and answer["status"] == "awaiting_approval" and answer["ask"] is not None
    call_id = answer["call_id"]
    assert await status(crew, call_id) == {"status": "awaiting_approval"}
    # A second call of the same caller waits for the first to be settled.
    assert (await call(crew, TABS))[0] == 409

    await decide(crew, call_id, approve=True, always=True)

    done = await status(crew, call_id)
    assert done["status"] == "done" and "Đơn của tôi" in done["output"]
    # "Always" given on a card does not carry over: the next call asks again.
    code, again = await call(crew, NAVIGATE, url=crew.site.url("/"))
    assert code == 202
    await decide(crew, again["call_id"], approve=False)
    assert await status(crew, again["call_id"]) == {"status": "denied"}


async def test_a_call_it_cannot_make_or_does_not_know_is_a_404(crew: Crew):
    assert (await call(crew, "browser_download", url="x"))[0] == 404
    assert (await call(crew, "workspace_read", path="x"))[0] == 404
    assert (await call(crew, ACT, agent="reader", ref="1", action="click"))[0] == 404
    for unknown in ("remote_nothere_1", "bad.id", "remote_"):
        path = f"/api/agents/coach/browser/call/{unknown}"
        assert (await crew.client.get(path)).status_code == 404, unknown
    # A call of one agent is not read back through another.
    _, answer = await call(crew, NAVIGATE, url=crew.site.url("/"))
    elsewhere = f"/api/agents/reader/browser/call/{answer['call_id']}"
    assert (await crew.client.get(elsewhere)).status_code == 404
