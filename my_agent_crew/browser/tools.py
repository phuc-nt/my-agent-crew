"""The browser tools one agent is given, as the registry's tools.

The package builds them with the engine's ports: whose tabs a call sees is its
conversation's, a path the model gives is held to the workspace as every file tool holds it,
pictures are read by the agent's vision chain, and every host is counted like any other
call out. What each tool decides about asking first carries over as it is."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent_browser import tool as package
from agent_browser.handoff import Handoff, live_link
from agent_browser.pool import BrowserPool
from agent_browser.ports import Events, VisionError
from agent_browser.recipe_store import RecipeBook
from agent_browser.settings import BrowserSettings
from agent_browser.tools import build_browser_tools as build_package_tools

from my_agent_crew.agent.turn_context import JOB, turn_conversation_id, turn_source
from my_agent_crew.llm.provider import ProviderError
from my_agent_crew.script.limits import RAW_LIMIT
from my_agent_crew.tools.image import describe
from my_agent_crew.tools.registry import Tool, ToolRunner
from my_agent_crew.tools.result import ToolResult
from my_agent_crew.tools.workspace import resolve_inside


@dataclass(frozen=True)
class BrowserTool(Tool):
    """A tool that comes with an agent's `browser` key instead of from its own list."""

    def to_dict(self) -> dict[str, Any]:
        # For the owner's screens: it follows the agent's `browser` key, not its allow-list.
        return {**super().to_dict(), "with_browser": True}


@dataclass(frozen=True)
class ChainVision:
    """The agent's vision chain, as the package's `Vision` port."""

    chain: Any

    async def describe(self, url: str, question: str) -> tuple[str, float | None]:
        try:
            return await describe(self.chain, url, question)
        except ProviderError as exc:
            raise VisionError(str(exc)) from exc


def owner() -> str | None:
    return turn_conversation_id() or None


def handoff_for(web_url: str) -> Handoff:
    """A job has nobody to hand the browser to; every other turn has the owner, who opens
    the Live View from the link on the approval card."""
    return Handoff(
        attended=lambda: turn_source() != JOB,
        link=lambda profile: web_url.rstrip("/") + live_link(profile),
    )


def engine_runner(run: package.Runner) -> ToolRunner:
    async def wrapped(args: dict[str, Any]) -> str | ToolResult:
        out = await run(args)
        if isinstance(out, package.ToolResult):
            return ToolResult(out.ok, out.output, cost_usd=out.cost_usd, metered=out.metered)
        return out

    return wrapped


def engine_tool(made: package.Tool) -> BrowserTool:
    return BrowserTool(
        name=made.name,
        description=made.description,
        parameters=made.parameters,
        run=engine_runner(made.run),
        requires_approval=made.requires_approval,
        ask_when=made.ask_when,
        allow_when=made.allow_when,
        replay_safe=made.replay_safe,
    )


def build_browser_tools(
    pool: BrowserPool | None,
    agent_id: str,
    settings: BrowserSettings,
    workspace: Path,
    limit: int,
    *,
    vision: Any = None,
    write_paths: Sequence[str] = (),
    handoff: Handoff | None = None,
    recipes: RecipeBook | None = None,
    events: Events | None = None,
) -> list[Tool]:
    """`limit` is what the agent's registry cuts an answer at; `vision` its vision chain,
    when the machine has one."""
    made = build_package_tools(
        pool,
        agent_id,
        settings,
        workspace,
        # A script reads an answer through a registry of its own and keeps this much of it:
        # an answer sized to an agent's cap above that would be cut there, fence and all.
        min(limit, RAW_LIMIT),
        vision=None if vision is None else ChainVision(vision),
        write_paths=write_paths,
        owner=owner,
        inside=resolve_inside,
        handoff=handoff,
        recipes=recipes,
        events=events,
    )
    return [engine_tool(tool) for tool in made]
