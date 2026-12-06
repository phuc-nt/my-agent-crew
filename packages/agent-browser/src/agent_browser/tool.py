"""What a browser tool is, in no harness's terms: a name, a JSON schema, an async runner and
what decides whether a person is asked first. A harness wraps these in its own tool type
(the MCP server in `mcp_server.py` is one such harness)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any


class ToolError(Exception):
    """A failure the model should read about and react to, not a bug."""


@dataclass(frozen=True)
class ToolResult:
    """What a run returns when it has more to say than text: what a model it paid charged."""

    ok: bool
    output: str
    cost_usd: float | None = None
    metered: bool = False


Runner = Callable[[dict[str, Any]], Awaitable["str | ToolResult"]]


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    run: Runner
    # The call changes something: a person decides, unless the harness's own rules waive it.
    requires_approval: bool = False
    # A reason to stop for a person that depends on the call and that no waiver lifts; None
    # leaves the ordinary rules to decide.
    ask_when: Callable[[dict[str, Any]], str | None] | None = None
    # A call the owner's own settings mark routine: it runs without asking.
    allow_when: Callable[[dict[str, Any]], bool] | None = None
    # May be made again when a restart cut it before its result: it only reads.
    replay_safe: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "requires_approval": self.requires_approval,
            "with_browser": True,
        }
