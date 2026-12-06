"""The browser tool that saves a recipe: from what the agent just did, or from YAML.

A recipe that only reads is tried at once with the values of this time and kept only when
it runs. One that acts is shown to a person before it is kept, step by step, and is kept
untried: running it is a call of its own, asked about again where its steps say so."""

from __future__ import annotations

from typing import Any

from agent_browser import kit as k
from agent_browser import trail
from agent_browser.kit import Kit, one_line, text_of
from agent_browser.recipe import Recipe, parse
from agent_browser.recipe_build import literal_values, written
from agent_browser.recipe_params import RecipeError, values_for
from agent_browser.recipe_run import Broke
from agent_browser.recipe_store import OWN, RecipeBook
from agent_browser.texts import recipes as r
from agent_browser.tool import Tool, ToolError
from agent_browser.tools_recipe import broke_answer, reasons, run_kept

SAVE = k.RECIPE_TOOLS[1]


def summary(recipe: Recipe) -> str:
    """The steps as a person reads them before saying yes."""
    lines = []
    for n, step in enumerate(recipe.steps, 1):
        spec = step.spec
        if step.kind == "act":
            target = spec["target"]
            said = f"{spec['kind']} {target['role']} «{target['name']}»"
            said += "".join(
                f" {key}={spec[key]!r}" for key in ("text", "value", "key") if key in spec
            )
        elif step.kind == "navigate":
            said = f"navigate {spec}"
        else:
            said = step.kind
        lines.append(f"{n}. {one_line(said, 160)}")
    return "\n".join(lines)


def save_ask(recipe: Recipe) -> str | None:
    if not recipe.acts and recipe.effect == "read":
        return None
    hosts = ", ".join(recipe.hosts)
    return r.ASK_RECIPE_SAVE.format(
        name=recipe.name, effect=recipe.effect, hosts=hosts, steps=summary(recipe)
    )


async def tried(kit: Kit, book: RecipeBook, recipe: Recipe, given: dict[str, Any]) -> str:
    """Run a recipe that only reads with the values given, and keep it when it ran."""
    values = values_for(recipe.params, given)
    try:
        await run_kept(kit, book, recipe, OWN, values, set())
    except Broke as broke:
        raise broke_answer(kit, recipe, broke) from broke
    return book.save(OWN, recipe, "ok")


def build_recipe_save(kit: Kit, book: RecipeBook) -> Tool:
    def made(args: dict[str, Any]) -> tuple[Recipe, dict[str, Any]]:
        name = text_of(args, "name")
        text = text_of(args, "yaml")
        if not text:
            done = trail.trail(kit.pool, kit.agent_id, kit.owner())
            text = written(name, done, args)
        recipe = parse(text)
        if recipe.name != name:
            raise RecipeError(r.RECIPE_NAME_FILE.format(name=one_line(name, 60)))
        given = args.get("values") if isinstance(args.get("values"), dict) else None
        return recipe, given if given is not None else literal_values(args)

    def ask(args: dict[str, Any]) -> str | None:
        try:
            recipe, given = made(args)
        except (RecipeError, ToolError):
            return None
        said = [save_ask(recipe)]
        if not recipe.acts:  # tried at once, so asked about like a run
            try:
                said += reasons(kit, recipe, values_for(recipe.params, given))
            except RecipeError:
                pass
        return "\n".join(s for s in said if s) or None

    async def run(args: dict[str, Any]) -> str:
        try:
            recipe, given = made(args)
            if recipe.acts or recipe.effect != "read":
                version = book.save(OWN, recipe, "unverified")
                said = r.RECIPE_SAVED_UNTRIED.format(name=recipe.name, version=version)
            else:
                version = await tried(kit, book, recipe, given)
                said = r.RECIPE_SAVED.format(name=recipe.name, version=version)
        except RecipeError as exc:
            raise ToolError(str(exc)) from exc
        trail.clear(kit.pool, kit.agent_id, kit.owner())
        return said

    return Tool(
        name=SAVE,
        description=r.SAVE_DESCRIPTION,
        parameters=k.schema(
            ("name",),
            name=("string", r.PARAM_RECIPE_NAME),
            description=("string", r.PARAM_SAVE_DESCRIPTION),
            params=("object", r.PARAM_SAVE_PARAMS),
            expect=("object", r.EXPECT_BAD),
            returns=("string", r.PARAM_SAVE_RETURNS),
            effect=("string", r.RECIPE_EFFECT.format(effects="read, write, send, delete")),
            values=("object", r.PARAM_SAVE_VALUES),
            yaml=("string", r.PARAM_SAVE_YAML),
        ),
        run=run,
        requires_approval=True,
        ask_when=ask,
        allow_when=lambda args: ask(args) is None,
    )
