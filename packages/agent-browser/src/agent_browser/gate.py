"""Whether a call stops for a person, and what happens when it does. A harness with its own
approvals reads `requires_approval`, `ask_when` and `allow_when` off each tool and never
uses this; one without (the MCP server) runs every call through `call`."""

from __future__ import annotations

from typing import Any, Protocol

from agent_browser.tool import Tool, ToolError, ToolResult

ASKED = "{tool} changes something, and must be approved by a person."
REFUSED = "Not done: a person must approve this call and none did. {reason}"


class Gate(Protocol):
    def needs_ask(self, tool: Tool, args: dict[str, Any]) -> str | None:
        """Why this call stops for a person, or None when it runs as it is."""
        ...

    async def decide(self, tool: Tool, args: dict[str, Any], reason: str) -> bool:
        """The person's answer: True runs the call."""
        ...


def reason_to_ask(tool: Tool, args: dict[str, Any]) -> str | None:
    """The tool's own rules: a reason it gives always asks; otherwise a tool that changes
    something asks unless the call is one marked routine."""
    reason = tool.ask_when(args) if tool.ask_when else None
    if reason:
        return reason
    if tool.requires_approval and not (tool.allow_when and tool.allow_when(args)):
        return ASKED.format(tool=tool.name)
    return None


class DenyGate:
    """No person to ask: every call that would stop for one is refused."""

    def needs_ask(self, tool: Tool, args: dict[str, Any]) -> str | None:
        return reason_to_ask(tool, args)

    async def decide(self, tool: Tool, args: dict[str, Any], reason: str) -> bool:
        return False


async def call(tool: Tool, args: dict[str, Any], gate: Gate) -> str | ToolResult:
    reason = gate.needs_ask(tool, args)
    if reason and not await gate.decide(tool, args, reason):
        raise ToolError(REFUSED.format(reason=reason))
    return await tool.run(args)
