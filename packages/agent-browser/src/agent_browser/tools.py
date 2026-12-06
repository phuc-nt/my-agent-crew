"""The browser tools one agent is given.

None where the machine has no browser to start, and none where the agent's own file leaves
the browser off. An agent that reads pages gets the six tools that open, look and keep a
copy; one that acts gets the two that do something to a page beside them. The `browser` key
decides this and nothing else does: its `tools:` list neither brings one nor takes one away."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from agent_browser.handoff import Handoff, build_handoff
from agent_browser.kit import Kit
from agent_browser.navigate import build_navigate
from agent_browser.pool import BrowserPool
from agent_browser.ports import Events, Inside, Owner, Vision, inside_workspace, no_owner
from agent_browser.recipe_store import RecipeBook
from agent_browser.screenshot import build_screenshot
from agent_browser.settings import BrowserSettings
from agent_browser.tool import Tool
from agent_browser.tools_act import build_act
from agent_browser.tools_download import build_download
from agent_browser.tools_pdf import build_pdf
from agent_browser.tools_read import build_snapshot, build_tabs, build_text
from agent_browser.tools_recipe import build_recipe
from agent_browser.tools_recipe_fix import build_recipe_fix
from agent_browser.tools_recipe_save import build_recipe_save


def build_browser_tools(
    pool: BrowserPool | None,
    agent_id: str,
    settings: BrowserSettings,
    workspace: Path,
    limit: int,
    *,
    vision: Vision | None = None,
    write_paths: Sequence[str] = (),
    owner: Owner = no_owner,
    inside: Inside = inside_workspace,
    handoff: Handoff | None = None,
    recipes: RecipeBook | None = None,
    events: Events | None = None,
) -> list[Tool]:
    """`settings` are the agent's own; `limit` is what its harness cuts an answer at;
    `vision` what reads its pictures, when the machine has something that does;
    `write_paths` the folders its files are held to; `owner` whose call this is;
    `handoff`, where given, adds the tool that hands the browser to a person;
    `recipes` where its recipes are kept, when it has any; `events` who hears of them."""
    if pool is None or not settings.reads:
        return []
    kit = Kit(pool, agent_id, settings, workspace, limit, vision, owner, inside)
    tools = [
        build_navigate(kit),
        build_snapshot(kit),
        build_text(kit),
        build_tabs(kit),
        build_screenshot(kit, write_paths),
        build_pdf(kit, write_paths),
        *([build_handoff(kit, handoff)] if handoff else []),
    ]
    if recipes is not None:
        tools += [
            build_recipe(kit, recipes, events),
            build_recipe_save(kit, recipes),
            build_recipe_fix(kit, recipes, events),
        ]
    acting = [build_act(kit), build_download(kit, write_paths)]
    return [*tools, *acting] if settings.acts else tools
