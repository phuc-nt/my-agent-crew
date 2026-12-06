"""Remote calls for a harness whose approvals are a `Gate`: a call that needs nobody runs at
once, one that does waits for the person and is read by its id, and only the tools lent to
callers are reachable."""

from __future__ import annotations

import asyncio

from agent_browser import remote
from agent_browser.remote import REMOTE_TOOLS, GateCalls, expose, listed
from agent_browser.tool import Tool, ToolError


async def read(args: dict) -> str:
    return f"read {args.get('tab', '')}"


async def broken(args: dict) -> str:
    raise ToolError("no tab")


TOOLS = [
    Tool("browser_text", "Read", {"type": "object"}, read),
    Tool("browser_act", "Act", {"type": "object"}, read, requires_approval=True),
    Tool("browser_snapshot", "Look", {"type": "object"}, broken),
    Tool("browser_pdf", "Keep", {"type": "object"}, read),
]


class Person:
    def __init__(self, answer: bool) -> None:
        self.answer, self.asked = answer, asyncio.Event()
        self.go = asyncio.Event()

    def needs_ask(self, tool, args):
        return "ask?" if tool.requires_approval else None

    async def decide(self, tool, args, reason):
        self.asked.set()
        await self.go.wait()
        return self.answer


def calls(person: Person) -> GateCalls:
    return GateCalls(lambda agent: TOOLS if agent == "coach" else None, person)


async def test_a_call_that_needs_nobody_runs_at_once():
    made = calls(Person(True))

    assert await made.call("coach", "browser_text", {"tab": "t1"}, caller="x", session="s") == (
        200,
        {"status": "done", "output": "read t1"},
    )
    assert (await made.call("coach", "browser_snapshot", {}, caller="x", session="s"))[1] == {
        "status": "done",
        "output": "no tab",
    }
    assert (await made.call("coach", "browser_pdf", {}, caller="x", session="s"))[0] == 404
    assert (await made.call("ghost", "browser_text", {}, caller="x", session="s"))[0] == 404
    assert [t["name"] for t in made.tools("coach")] == [
        "browser_text",
        "browser_act",
        "browser_snapshot",
    ]
    assert made.tools("ghost") is None


async def test_a_call_that_asks_waits_for_the_person():
    yes, no = Person(True), Person(False)
    for person, outcome in (
        (yes, {"status": "done", "output": "read "}),
        (no, {"status": "denied"}),
    ):
        made = calls(person)
        status, answer = await made.call("coach", "browser_act", {}, caller="x", session="s")
        assert (status, answer["status"], answer["ask"]) == (202, "awaiting_approval", "ask?")
        await person.asked.wait()
        assert made.status("coach", answer["call_id"]) == {"status": "awaiting_approval"}
        assert made.status("scout", answer["call_id"]) is None
        person.go.set()
        await made.calls[answer["call_id"]].task
        assert made.status("coach", answer["call_id"]) == outcome


def test_a_harness_lends_more_tools_by_name(monkeypatch):
    monkeypatch.setattr(remote, "REMOTE_TOOLS", list(REMOTE_TOOLS))
    expose("browser_pdf", "browser_text")

    assert remote.REMOTE_TOOLS.count("browser_text") == 1
    assert [t["name"] for t in listed(TOOLS)][-1] == "browser_pdf"
