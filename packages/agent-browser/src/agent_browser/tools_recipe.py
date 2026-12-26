"""The browser tool that runs a recipe: a task saved once, done again with no model.

A person is asked before a run for what the recipe itself says (an element named with an
ask word, a host outside the agent's, a recipe that sends or deletes), and a yes covers
those words for that run alone. A word the page shows that the recipe did not say ends the
run before anything is done. A recipe of the crew's, shared by all agents, runs on a fresh
profile that is thrown away after: it never sees what an agent is signed in to."""

from __future__ import annotations

import contextlib
import secrets
import shutil
import time
from collections.abc import AsyncIterator
from typing import Any

from agent_browser import kit as k
from agent_browser.api_asks import api_reasons
from agent_browser.fence import answer, failure, room
from agent_browser.kit import Kit, one_line, text_of
from agent_browser.pace import paced, too_soon, visited
from agent_browser.policy import host_allowed
from agent_browser.ports import Events, NoEvents
from agent_browser.recipe import Recipe
from agent_browser.recipe_params import RecipeError, values_for
from agent_browser.recipe_run import Broke, asks_of
from agent_browser.recipe_rungs import run_ladder
from agent_browser.recipe_store import OWN, RecipeBook
from agent_browser.texts import recipes as r
from agent_browser.tool import Tool, ToolError

RECIPE = k.RECIPE_TOOLS[0]
SHARED_PREFIX = ".shared-"
# How much of a recipe's file a failure shows, for the fix that has to give it whole.
RECIPE_TEXT_CHARS = 4000


def reasons(kit: Kit, recipe: Recipe, values: dict[str, str], status: str = "ok") -> list[str]:
    """Why a run of this recipe stops for a person first, by what the recipe says: a recipe
    that acts and never ran is asked about whole the first time."""
    said = [r.ASK_RECIPE_FIRST.format(name=recipe.name)] if recipe.acts and status != "ok" else []
    if recipe.effect in ("send", "delete"):
        said.append(r.ASK_RECIPE_EFFECT.format(name=recipe.name, effect=recipe.effect))
    hosts = kit.settings.hosts
    outside = [h for h in recipe.hosts if hosts and not host_allowed(h.removeprefix("*."), hosts)]
    if outside:
        said.append(r.ASK_RECIPE_HOSTS.format(name=recipe.name, hosts=", ".join(outside)))
    for step, name, word in asks_of(kit, recipe, values):
        element = one_line(name.translate(str.maketrans("", "", "«»")), 80)
        said.append(
            r.ASK_RECIPE_STEP.format(name=recipe.name, step=step, element=element, word=word)
        )
    return said


@contextlib.asynccontextmanager
async def fresh_kit(kit: Kit) -> AsyncIterator[Kit]:
    """A kit on a profile of its own, signed in nowhere, gone when the run is over."""
    agent = SHARED_PREFIX + secrets.token_hex(6)
    made = Kit(
        kit.pool, agent, kit.settings, kit.workspace, kit.limit, None, kit.owner_of, kit.inside
    )
    try:
        yield made
    finally:
        await kit.pool.stop(agent)
        shutil.rmtree(kit.pool.root / agent, ignore_errors=True)


def browser_for(kit: Kit, recipe: Recipe) -> str:
    """The named profile an agent's own recipe names, else the one its first host opens on."""
    if not recipe.profile:
        return kit.key_for(recipe.hosts[0].removeprefix("*."))
    granted = {p.name: p.key for p in kit.pool.profiles.granted(kit.agent_id)}
    if recipe.profile not in granted:
        names = ", ".join(sorted(granted)) or "—"
        said = r.RECIPE_PROFILE_NOT.format(name=recipe.name, profile=recipe.profile, granted=names)
        raise ToolError(said)
    return granted[recipe.profile]


async def run_kept(
    kit: Kit,
    book: RecipeBook,
    recipe: Recipe,
    scope: str,
    values: dict[str, str],
    allowed: set[str],
):
    """Run a kept recipe on the right profile, on the highest rung it may, and count it."""
    if scope == OWN:
        owner = kit.owner()
        before, kit.where[owner] = kit.key(), browser_for(kit, recipe)
        try:
            return await run_ladder(kit, book, recipe, scope, values, allowed)
        except BaseException:  # a run that failed leaves the conversation where it was
            kit.where[owner] = before
            raise
    async with fresh_kit(kit) as fresh:
        return await run_ladder(fresh, book, recipe, scope, values, allowed)


def told_values(kit: Kit, recipe: Recipe, values: dict[str, str], head: str) -> str:
    if recipe.returns:
        body = values.get(recipe.returns, "")
    else:
        body = "\n\n".join(f"## {name}\n{text}" for name, text in values.items())
    return answer(kit.limit, [head], body[: room(kit.limit, head)])


def as_written(book: RecipeBook, scope: str, recipe: Recipe) -> str:
    """The recipe's file as it is now, under a failure: a fix gives the whole file, and the
    model that saw the run fail has no other way to read it."""
    try:
        text = book.path(scope, recipe.name).read_text(encoding="utf-8").strip()
    except (RecipeError, OSError):
        return ""
    if len(text) > RECIPE_TEXT_CHARS:
        text = text[:RECIPE_TEXT_CHARS] + "\n# …"
    return "\n\n" + r.RECIPE_NOW.format(yaml=text)


def broke_answer(kit: Kit, recipe: Recipe, broke: Broke, now: str = "") -> ToolError:
    said = (
        r.RECIPE_FAILED.format(
            name=recipe.name,
            step=broke.step,
            intent=one_line(broke.intent, 120) or "—",
            reason=broke.reason,
        )
        + now
    )
    return failure(kit.limit, said, broke.outline) if broke.outline else ToolError(said)


def build_recipe(kit: Kit, book: RecipeBook, events: Events | None = None) -> Tool:
    events = events or NoEvents()

    def plan(args: dict[str, Any]) -> tuple[Recipe, str, dict[str, str]]:
        params = args.get("params") or {}
        if not isinstance(params, dict):
            raise RecipeError(r.PARAM_WRONG.format(name="params"))
        recipe, scope = book.find(text_of(args, "name"))
        return recipe, scope, values_for(recipe.params, params)

    def ask(args: dict[str, Any]) -> str | None:
        try:
            recipe, scope, values = plan(args)
        except (RecipeError, ToolError):
            return None  # nothing will run: the call refuses by itself
        said = reasons(kit, recipe, values, book.status(scope, recipe))
        return "\n".join(said + api_reasons(kit, book, scope, recipe, values)) or None

    async def run(args: dict[str, Any]) -> str:
        try:
            recipe, scope, values = plan(args)
        except RecipeError as exc:
            raise ToolError(str(exc)) from exc
        if recipe.acts and not kit.settings.acts:
            raise ToolError(r.RECIPE_NEEDS_ACT.format(name=recipe.name))
        name, record = recipe.name, book.record(scope, recipe.name)
        if hours := book.rests(scope, recipe):  # a file changed by hand is tried afresh
            said = r.RECIPE_BROKEN.format(name=name, error=record.get("error", ""), hours=hours)
            raise ToolError(said + as_written(book, scope, recipe))
        was_broken = book.status(scope, recipe) == "broken"
        allowed = {word.casefold() for _step, _name, word in asks_of(kit, recipe, values)}
        intervals, now = paced(kit.settings.paces, recipe.hosts), time.time()
        soon = too_soon(book.state, intervals, now)
        if soon is not None:
            host, minutes, left = soon
            said = r.RECIPE_PACED.format(name=recipe.name, host=host, minutes=minutes, left=left)
            raise ToolError(said)
        visited(book.state, intervals, now)
        try:
            ran = await run_kept(kit, book, recipe, scope, values, allowed)
        except Broke as broke:
            now_broken = book.record(scope, recipe.name)["status"] == "broken"
            if now_broken and not was_broken:  # told once, not at every try after
                events.emit(
                    "recipe_broken", agent=kit.agent_id, name=recipe.name, error=broke.reason
                )
            raise broke_answer(kit, recipe, broke, as_written(book, scope, recipe)) from broke
        head = r.RECIPE_DONE.format(name=recipe.name, seconds=round(ran.seconds, 1))
        return told_values(kit, recipe, ran.values, head)

    listed = ", ".join(book.names(OWN) + [f"{n} (shared)" for n in book.names("shared")])
    return Tool(
        name=RECIPE,
        description=r.RECIPE_DESCRIPTION.format(names=listed or "—"),
        parameters=k.schema(
            ("name",),
            name=("string", r.PARAM_RECIPE_NAME),
            params=("object", r.PARAM_RECIPE_PARAMS),
        ),
        run=run,
        requires_approval=True,
        ask_when=ask,
        allow_when=lambda args: ask(args) is None,
    )
