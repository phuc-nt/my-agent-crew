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
from collections.abc import AsyncIterator
from typing import Any

from agent_browser import kit as k
from agent_browser.fence import answer, failure, room
from agent_browser.kit import Kit, one_line, text_of
from agent_browser.policy import host_allowed
from agent_browser.ports import Events, NoEvents
from agent_browser.recipe import Recipe
from agent_browser.recipe_params import RecipeError, values_for
from agent_browser.recipe_run import Broke, asks_of, run_recipe
from agent_browser.recipe_store import OWN, RecipeBook
from agent_browser.texts import recipes as r
from agent_browser.tool import Tool, ToolError

RECIPE = k.RECIPE_TOOLS[0]
SHARED_PREFIX = ".shared-"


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


async def run_kept(
    kit: Kit,
    book: RecipeBook,
    recipe: Recipe,
    scope: str,
    values: dict[str, str],
    allowed: set[str],
):
    """Run a kept recipe on the right profile and count how it went."""
    try:
        if scope == OWN:
            ran = await run_recipe(kit, recipe, values, allowed)
        else:
            async with fresh_kit(kit) as fresh:
                ran = await run_recipe(fresh, recipe, values, allowed)
    except Broke as broke:
        book.ran(scope, recipe, 1, False, error=broke.reason)
        raise
    book.ran(scope, recipe, 1, True, seconds=ran.seconds)
    return ran


def told_values(kit: Kit, recipe: Recipe, values: dict[str, str], head: str) -> str:
    if recipe.returns:
        body = values.get(recipe.returns, "")
    else:
        body = "\n\n".join(f"## {name}\n{text}" for name, text in values.items())
    return answer(kit.limit, [head], body[: room(kit.limit, head)])


def broke_answer(kit: Kit, recipe: Recipe, broke: Broke) -> ToolError:
    said = r.RECIPE_FAILED.format(
        name=recipe.name,
        step=broke.step,
        intent=one_line(broke.intent, 120) or "—",
        reason=broke.reason,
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
        status = book.status(scope, recipe)
        return "\n".join(reasons(kit, recipe, values, status)) or None

    async def run(args: dict[str, Any]) -> str:
        try:
            recipe, scope, values = plan(args)
        except RecipeError as exc:
            raise ToolError(str(exc)) from exc
        if recipe.acts and not kit.settings.acts:
            raise ToolError(r.RECIPE_NEEDS_ACT.format(name=recipe.name))
        record = book.record(scope, recipe.name)
        if record["status"] == "broken":
            raise ToolError(r.RECIPE_BROKEN.format(name=recipe.name, error=record.get("error", "")))
        allowed = {word.casefold() for _step, _name, word in asks_of(kit, recipe, values)}
        try:
            ran = await run_kept(kit, book, recipe, scope, values, allowed)
        except Broke as broke:
            if book.record(scope, recipe.name)["status"] == "broken":
                events.emit(
                    "recipe_broken", agent=kit.agent_id, name=recipe.name, error=broke.reason
                )
            raise broke_answer(kit, recipe, broke) from broke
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
