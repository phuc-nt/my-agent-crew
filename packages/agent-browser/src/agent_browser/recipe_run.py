"""A recipe run on a page, step by step, with no model: through the same checks as an
agent's own calls (the address rules, the element shown, the fields never typed into) and
stopping where an agent's call would stop for a person.

Nothing the recipe was not asked about goes through: an element whose ask word was not seen
when the run was approved ends the run before it is touched, and so does a page that leaves
the recipe's hosts. The run ends at the first step that fails, saying which and why, with
the page as it is then."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any
from weakref import WeakKeyDictionary

from agent_browser import act as a
from agent_browser.act_page import current, guard, perform
from agent_browser.api_box import given_to, kept_from
from agent_browser.api_map import recorded
from agent_browser.fence import first_line
from agent_browser.kit import Kit, from_browser, look, one_line, settle, show
from agent_browser.navigate import NotLoaded, _blank, _go
from agent_browser.network import check_url
from agent_browser.policy import host_allowed, host_of
from agent_browser.recipe import Recipe, Step
from agent_browser.recipe_check import met, outline_of, read_lines
from agent_browser.recipe_params import RecipeError, fill, fill_url
from agent_browser.targets import Target, find, recipe_target
from agent_browser.texts import recipes as r
from agent_browser.tool import ToolError

RUN_SECONDS, LOAD_SECONDS, ACT_MS = 300.0, 30, 10_000
LABEL = "recipe"
MOST_VALUE = 20_000
_BUSY: WeakKeyDictionary[Any, dict[str, asyncio.Lock]] = WeakKeyDictionary()


class Broke(Exception):
    """A step that failed: which, why, and the page as it was then. `unloaded` when the site
    gave no page: that says nothing of the recipe."""

    def __init__(
        self, step: int, intent: str, reason: str, outline: str, unloaded: bool = False
    ) -> None:
        super().__init__(reason)
        self.unloaded = unloaded
        self.step, self.intent, self.reason, self.outline = step, intent, reason, outline


@dataclass
class Ran:
    values: dict[str, str] = field(default_factory=dict)
    seconds: float = 0.0


def _lock(kit: Kit) -> asyncio.Lock:
    return _BUSY.setdefault(kit.pool, {}).setdefault(kit.agent_id, asyncio.Lock())


def target_in(spec: dict[str, Any], values: dict[str, str]) -> Target:
    target = recipe_target(spec["target"], values)
    assert target is not None
    return Target(target.role, fill(target.name, values), fill(target.within, values), target.nth)


def asks_of(kit: Kit, recipe: Recipe, values: dict[str, str]) -> list[tuple[int, str, str]]:
    """The steps that stop for a person by what the recipe itself says: step, name, word."""
    found = []
    for n, step in enumerate(recipe.steps, 1):
        if step.kind != "act":
            continue
        target, value = target_in(step.spec, values), fill(step.spec.get("value", ""), values)
        word = a.word_for(kit.ask, step.spec["kind"], target.name, value, None)
        if word:
            found.append((n, target.name, word))
    return found


async def _inside(session: Any, tab: Any, recipe: Recipe) -> None:
    host = host_of(tab.page.url)
    if not host_allowed(host, recipe.hosts):
        await _blank(tab)
        raise ToolError(r.STEP_LEFT_HOSTS.format(host=one_line(host, 80)))


async def _act(kit: Kit, tab: Any, step: Step, values: dict[str, str], allowed: set[str]) -> None:
    url, snapshot = await look(kit, tab)
    show(tab, url, snapshot)
    spec = step.spec
    node = find(tab.shown, target_in(spec, values))
    kind, text, value = (
        spec["kind"],
        fill(spec.get("text", ""), values),
        fill(spec.get("value", ""), values),
    )
    word = a.word_for(kit.ask, kind, node.name, value, node)
    if word and word.casefold() not in allowed:
        raise ToolError(r.STEP_ASKS.format(name=one_line(node.name, 80), word=word))
    key = a.key_of(spec["key"]) if kind == "press" else ""
    asked = a.Asked(kind, node.ref, node.name, text, key, value)
    target, node = await current(kit, tab, asked)
    await guard(kit, tab.page, target, asked, node.name, ACT_MS)
    await perform(tab.page, target, asked, ACT_MS)
    await settle(tab.page)


async def _read(kit: Kit, tab: Any, step: Step, values: dict[str, str]) -> str:
    spec = step.spec
    if step.kind == "read":
        url, snapshot = await look(kit, tab)
        show(tab, url, snapshot)
        return read_lines(snapshot, fill(spec["query"], values))
    where = "body"
    if spec.get("target"):
        url, snapshot = await look(kit, tab)
        show(tab, url, snapshot)
        where = f"aria-ref={find(tab.shown, target_in(spec, values)).ref}"
    return (await tab.page.locator(where).first.inner_text()).strip()


async def _step(kit, session, tab, recipe: Recipe, step: Step, values, found, allowed) -> None:
    status = None
    if step.kind == "navigate":
        url = fill_url(step.spec, values)
        if not host_allowed(host_of(url), recipe.hosts):
            raise ToolError(r.STEP_LEFT_HOSTS.format(host=one_line(host_of(url), 80)))
        url = await check_url(url, kit.pool.resolver, kit.pool.allow)
        tab.shown = None
        status = await _go(session, tab, url, LOAD_SECONDS, session.proxy.refused_total, kit.limit)
    elif step.kind == "act":
        await _act(kit, tab, step, values, allowed)
    elif step.kind in ("read", "extract"):
        text = await _read(kit, tab, step, values)
        if not text:
            raise ToolError(r.STEP_READ_NONE)
        found[step.spec.get("as") or f"step{len(found) + 1}"] = text[:MOST_VALUE]
    else:
        await met(kit, tab, step.spec.filled(values))
    await _inside(session, tab, recipe)
    if step.expect is not None:
        try:
            await met(kit, tab, step.expect.filled(values))
        except ToolError as exc:
            if status == 429 or (status or 0) >= 500:  # the site's error page, not its page
                raise NotLoaded(f"{exc} (HTTP {status})") from exc
            raise


async def run_recipe(kit: Kit, recipe: Recipe, values, allowed=frozenset(), *, maps=None, box=None):
    """Run every step on a tab of the recipe's own; `allowed` are the ask words a person
    already said yes to for this run. The calls the pages make are noted in `maps`, and the
    profile's session box is filled after. Raises `Broke` at the first step that fails."""
    lock, started, found = _lock(kit), time.monotonic(), {}
    if lock.locked():
        raise ToolError(r.RECIPE_BUSY)
    async with lock, kit.tab(LABEL, seconds=RUN_SECONDS, make=True) as (session, tab):
        if box is not None:
            await given_to(box, session)
        async with recorded(tab.page, maps, recipe.hosts):
            await _steps(kit, session, tab, recipe, values, found, allowed)
        if box is not None:
            await kept_from(box, session, recipe.hosts)
    return Ran(found, time.monotonic() - started)


async def _steps(kit, session, tab, recipe: Recipe, values, found, allowed) -> None:
    for n, step in enumerate(recipe.steps, 1):
        try:
            await _step(kit, session, tab, recipe, step, values, found, allowed)
        except (ToolError, RecipeError) as exc:
            said, unloaded = str(exc).split("\n")[0], isinstance(exc, NotLoaded)
            raise Broke(n, step.intent, said, await outline_of(kit, tab), unloaded) from exc
        except Exception as exc:
            if not from_browser(exc):
                raise
            said = first_line(exc)
            raise Broke(n, step.intent, said, await outline_of(kit, tab)) from exc
