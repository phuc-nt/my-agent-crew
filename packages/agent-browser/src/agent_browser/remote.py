"""Browser calls from outside the harness: another program (an MCP client, a script) asks an
agent's browser to do one thing. A call the agent's own rules would stop for a person stops
the same way here and is answered later; none is let through for coming from outside.

`REMOTE_TOOLS` is what such a caller may use; `expose` adds more (a harness's recipes). A
harness with approvals of its own implements `Calls` on them; `GateCalls` is the one for a
harness that has only a `Gate`."""

from __future__ import annotations

import asyncio
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from agent_browser import kit as k
from agent_browser.gate import Gate
from agent_browser.tool import Tool, ToolError, ToolResult

REMOTE_TOOLS: list[str] = [
    k.NAVIGATE,
    k.SNAPSHOT,
    k.TEXT,
    k.TABS,
    k.ACT,
    k.SCREENSHOT,
    k.RECIPE_TOOLS[0],
]
DONE, AWAITING, DENIED, EXPIRED, RUNNING = (
    "done",
    "awaiting_approval",
    "denied",
    "expired",
    "running",
)


def expose(*names: str) -> None:
    """Let remote callers use these tools too, where an agent has them."""
    REMOTE_TOOLS.extend(n for n in names if n not in REMOTE_TOOLS)


def exposed(tools: list[Tool]) -> dict[str, Tool]:
    return {t.name: t for t in tools if t.name in REMOTE_TOOLS}


def listed(tools: list[Tool]) -> list[dict[str, Any]]:
    """What a caller is told of the tools it may use."""
    return [
        {"name": t.name, "description": t.description, "input_schema": t.parameters}
        for t in exposed(tools).values()
    ]


def output_of(result: str | ToolResult) -> str:
    return result if isinstance(result, str) else result.output


class Calls(Protocol):
    async def call(
        self, agent_id: str, tool: str, arguments: dict[str, Any], *, caller: str, session: str
    ) -> tuple[int, dict[str, Any]]:
        """200 with {status: done, output}, 202 with {status: awaiting_approval, call_id,
        ask}, or an error status with {error}."""
        ...

    def status(self, agent_id: str, call_id: str) -> dict[str, Any] | None:
        """{status, output?} of a call answered 202, None for a call it does not know."""
        ...

    def tools(self, agent_id: str) -> list[dict[str, Any]] | None:
        """The tools the agent lends, None for no such agent."""
        ...


@dataclass
class _Pending:
    agent_id: str
    status: str = AWAITING
    output: str = ""
    task: asyncio.Task | None = None


class GateCalls:
    """Remote calls for a harness whose approvals are a `Gate`: a call that asks waits for
    `decide` in the background, and its caller reads the outcome by its id."""

    def __init__(self, tools_of: Callable[[str], list[Tool] | None], gate: Gate) -> None:
        self.tools_of, self.gate = tools_of, gate
        self.calls: dict[str, _Pending] = {}

    def tools(self, agent_id: str) -> list[dict[str, Any]] | None:
        tools = self.tools_of(agent_id)
        return None if tools is None else listed(tools)

    async def call(
        self, agent_id: str, tool: str, arguments: dict[str, Any], *, caller: str, session: str
    ) -> tuple[int, dict[str, Any]]:
        tools = self.tools_of(agent_id)
        found = exposed(tools or []).get(tool)
        if tools is None or found is None:
            return 404, {"error": "NoSuchTool"}
        reason = self.gate.needs_ask(found, arguments)
        if not reason:
            try:
                return 200, {"status": DONE, "output": output_of(await found.run(arguments))}
            except ToolError as exc:
                return 200, {"status": DONE, "output": str(exc)}
        call_id = "remote_" + secrets.token_hex(8)
        pending = self.calls[call_id] = _Pending(agent_id)
        pending.task = asyncio.ensure_future(self._settle(pending, found, arguments, reason))
        return 202, {"status": AWAITING, "call_id": call_id, "ask": reason}

    async def _settle(self, pending: _Pending, tool: Tool, args: dict, reason: str) -> None:
        if not await self.gate.decide(tool, args, reason):
            pending.status = DENIED
            return
        pending.status = RUNNING
        try:
            pending.output = output_of(await tool.run(args))
        except ToolError as exc:
            pending.output = str(exc)
        pending.status = DONE

    def status(self, agent_id: str, call_id: str) -> dict[str, Any] | None:
        pending = self.calls.get(call_id)
        if pending is None or pending.agent_id != agent_id:
            return None
        return {
            "status": pending.status,
            **({"output": pending.output} if pending.status == DONE else {}),
        }
