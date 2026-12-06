"""Tool registry. A tool is a name, a JSON-schema, an async runner and a flag saying
whether a human confirms it first. Output is capped so one tool cannot flood the context."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

# A failure the model should read about and react to, not a bug. One class with the browser
# package's, so a browser tool's failure is the registry's like any other.
from agent_browser.tool import ToolError

from my_agent_crew.config import DEFAULT_TOOL_OUTPUT_CHARS
from my_agent_crew.llm.types import ToolSpec
from my_agent_crew.texts import TOOL_BLOCKED_BY_HOOK, TOOL_FAILED, UNKNOWN_TOOL
from my_agent_crew.tools.output_shaping import cut, whole_characters
from my_agent_crew.tools.output_spill import shape_with_spill
from my_agent_crew.tools.result import ToolResult

if TYPE_CHECKING:
    from my_agent_crew.tools.hooks import HookRunner
    from my_agent_crew.tools.output_spill import Spill
    from my_agent_crew.tools.output_summary import Summariser

logger = logging.getLogger(__name__)

# The default cap; a profile's `tool_output_chars` sets its own registry's limit.
MAX_OUTPUT_CHARS = DEFAULT_TOOL_OUTPUT_CHARS


# A runner returns its text, or a `ToolResult` when it has more to say than text.
ToolRunner = Callable[[dict[str, Any]], Awaitable[str | ToolResult]]


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    run: ToolRunner
    requires_approval: bool = False
    # Safe to run at the same time as the other parallel calls in the same message. Only
    # for tools that spend most of their time waiting and do not race each other.
    parallel: bool = False
    # Set only by a tool that must always stop for a person: `tool_gate.needs_decision`
    # treats a non-empty return here as a reason to ask, ahead of the allow list, autonomy
    # and `auto_approve` — none of which can waive it. None means the ordinary rules apply.
    ask_reason: Callable[[dict[str, Any]], str] | None = None
    # A reason to stop for a person that depends on the call. It outranks the same three
    # waivers, and unlike `ask_reason` an empty return leaves the ordinary rules to decide.
    ask_when: Callable[[dict[str, Any]], str | None] | None = None
    # A call the owner's own settings mark routine: it runs in a supervised conversation
    # too. Below `ask_when`, as the shell's allow list is below its ask list.
    allow_when: Callable[[dict[str, Any]], bool] | None = None
    # May be made again when a restart cut it before its result: it only reads (`replay.py`).
    replay_safe: bool = False

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(name=self.name, description=self.description, parameters=self.parameters)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "requires_approval": self.requires_approval,
        }


def truncate(text: str, limit: int = MAX_OUTPUT_CHARS) -> str:
    """A cut that ignores what the text is. Used for a tool's error and the control messages
    a hook or a block adds; tool output itself goes through `shape_output`, which keeps JSON
    parseable instead of leaving the model a fragment."""
    if len(text) <= limit:
        return text
    return cut(text, limit)


def _add_cost(first: float | None, second: float | None) -> float | None:
    """Two prices added, where None means "nothing to charge for".

    Only one of the two is normally set: a tool that paid for a model, or a summary that
    did. When neither did the answer is None, which is what keeps an ordinary tool call
    out of the metered count entirely."""
    if first is None:
        return second
    if second is None:
        return first
    return first + second


class ToolRegistry:
    def __init__(
        self,
        tools: list[Tool] | None = None,
        limit: int = MAX_OUTPUT_CHARS,
        hooks: HookRunner | None = None,
        summariser: Summariser | None = None,
        spill: Spill | None = None,
    ):
        # The cap is per registry, so an agent whose scripts print long JSON can raise it
        # in its profile without every other agent paying the context for it. The hooks
        # are the agent's kit hooks, asked before and after every call. The summariser,
        # when one is wired in, rewrites the middle of an over-cap text output instead of
        # dropping it; without one the output is simply cut, as it always was. The spill,
        # when wired in, keeps the true original of a cut output on disk so the model can
        # ask for it back instead of losing it for good.
        self.limit = limit
        self.hooks = hooks
        self.summariser = summariser
        self.spill = spill
        self._tools: dict[str, Tool] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def without(self, *names: str) -> ToolRegistry:
        """A copy missing the tools named. How a delegated agent is handed the same toolbox
        minus `delegate`, so the chain stops one level down."""
        gone = set(names)
        kept = [t for t in self._tools.values() if t.name not in gone]
        return ToolRegistry(kept, self.limit, self.hooks, self.summariser, self.spill)

    def specs(self) -> list[ToolSpec]:
        return [t.spec for t in self._tools.values()]

    def describe(self) -> list[dict[str, Any]]:
        return [t.to_dict() for t in self._tools.values()]

    async def execute(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult(ok=False, output=UNKNOWN_TOOL.format(name=name))
        if self.hooks is not None:
            reason = await self.hooks.before(name, arguments)
            if reason is not None:
                blocked = TOOL_BLOCKED_BY_HOOK.format(name=name, reason=reason)
                return ToolResult(ok=False, output=truncate(blocked, self.limit))
        result = await self._run(name, tool, arguments)
        if self.hooks is not None:
            note = await self.hooks.after(name, arguments, result.ok, result.output)
            if note:
                result = replace(result, output=truncate(result.output + note, self.limit))
        return result

    async def _run(self, name: str, tool: Tool, arguments: dict[str, Any]) -> ToolResult:
        try:
            output = await tool.run(arguments)
        except ToolError as exc:
            failed = TOOL_FAILED.format(error=whole_characters(str(exc)))
            return ToolResult(ok=False, output=truncate(failed, self.limit))
        except Exception as exc:  # a bug in a tool must not take the turn down with it
            logger.exception("tool %s crashed", name)
            return ToolResult(ok=False, output=TOOL_FAILED.format(error=type(exc).__name__))
        # Whatever a tool answered is kept, stored and sent on from here: made of whole
        # characters first, or one half of an emoji would break the turn that reads it.
        text = whole_characters(output.output if isinstance(output, ToolResult) else output)
        shaped = await shape_with_spill(self.spill, name, text, self.limit, self.summariser)
        if isinstance(output, ToolResult):
            return replace(
                output,
                output=shaped.text,
                shaped_kind=shaped.kind,
                original_chars=shaped.original_chars,
                # A tool that paid for a model itself keeps its own price; summarising is
                # added on top, because both calls happened and both are owed.
                cost_usd=_add_cost(output.cost_usd, shaped.cost_usd),
                metered=output.metered or shaped.kind == "summary",
            )
        return ToolResult(
            ok=True,
            output=shaped.text,
            shaped_kind=shaped.kind,
            original_chars=shaped.original_chars,
            cost_usd=shaped.cost_usd,
            # A summary is a model call even when its provider put no price on it: counted
            # as one of unknown cost, never as free.
            metered=shaped.kind == "summary",
        )
