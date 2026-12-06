"""The browser tool that fixes a broken recipe, written by the model that saw it fail.

A fix keeps what the recipe does (`effect`) and the hosts it goes to. A fix of a recipe that
only reads is tried at once and becomes its next version when it runs; a fix of one that
acts, or one that adds a host, waits for a person as a proposal and changes nothing yet.
The versions before it are kept, and a person can go back to one."""

from __future__ import annotations

from typing import Any

from agent_browser import kit as k
from agent_browser.kit import Kit, text_of
from agent_browser.ports import Events, NoEvents
from agent_browser.recipe import Recipe, parse
from agent_browser.recipe_params import RecipeError, values_for
from agent_browser.recipe_run import Broke
from agent_browser.recipe_store import SHARED, RecipeBook
from agent_browser.texts import recipes as r
from agent_browser.tool import Tool, ToolError
from agent_browser.tools_recipe import broke_answer, reasons, run_kept

FIX = k.RECIPE_TOOLS[2]


def build_recipe_fix(kit: Kit, book: RecipeBook, events: Events | None = None) -> Tool:
    events = events or NoEvents()

    def made(args: dict[str, Any]) -> tuple[Recipe, Recipe, str, dict[str, str] | None]:
        old, scope = book.find(text_of(args, "name"))
        new = parse(text_of(args, "yaml"), shared=scope == SHARED)
        if new.name != old.name:
            raise RecipeError(r.RECIPE_NAME_FILE.format(name=old.name))
        if new.effect != old.effect:
            raise RecipeError(r.RECIPE_FIX_EFFECT.format(effect=old.effect))
        if new.acts or old.effect != "read" or not set(new.hosts) <= set(old.hosts):
            return old, new, scope, None  # a person decides
        given = args.get("values") if isinstance(args.get("values"), dict) else {}
        return old, new, scope, values_for(new.params, given)

    def ask(args: dict[str, Any]) -> str | None:
        try:
            _old, new, _scope, values = made(args)
        except (RecipeError, ToolError):
            return None
        return None if values is None else "\n".join(reasons(kit, new, values)) or None

    async def run(args: dict[str, Any]) -> str:
        try:
            old, new, scope, values = made(args)
        except RecipeError as exc:
            raise ToolError(str(exc)) from exc
        why = text_of(args, "why")
        if values is None:
            version = book.propose(scope, new, why)
            events.emit(
                "recipe_proposal", agent=kit.agent_id, name=old.name, version=version, why=why
            )
            return r.RECIPE_PROPOSED.format(name=old.name, version=version)
        try:
            await run_kept(kit, book, new, scope, values, set())
        except Broke as broke:
            raise broke_answer(kit, new, broke) from broke
        version = book.save(scope, new, "ok")
        events.emit("recipe_fixed", agent=kit.agent_id, name=old.name, version=version, why=why)
        return r.RECIPE_FIXED.format(name=old.name, version=version)

    return Tool(
        name=FIX,
        description=r.FIX_DESCRIPTION,
        parameters=k.schema(
            ("name", "yaml", "why"),
            name=("string", r.PARAM_RECIPE_NAME),
            yaml=("string", r.PARAM_SAVE_YAML),
            why=("string", r.PARAM_FIX_WHY),
            values=("object", r.PARAM_SAVE_VALUES),
        ),
        run=run,
        requires_approval=True,
        ask_when=ask,
        allow_when=lambda args: ask(args) is None,
    )
