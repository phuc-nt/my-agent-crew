"""An agent's browser recipes as a person sees and keeps them: the list with how each one
runs, its file, a new file of the person's own, going back a version, and taking a fix the
model proposed. The crew's shared recipes are exported and imported by file; an import is
shown first and kept only when the person confirms the version they were shown.

Nothing here runs a recipe: a run is an agent's call, through the gate. A file a person
writes is kept untried, so its first run is asked about like any other."""

from __future__ import annotations

from typing import Any

from agent_browser.recipe import parse
from agent_browser.recipe_params import RecipeError
from agent_browser.recipe_store import OWN, SHARED, RecipeBook, version_of
from agent_browser.recipe_told import recipe_told, recipes_told
from agent_browser.tools_recipe_save import summary
from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from my_agent_crew import texts_browser_recipes as words
from my_agent_crew.browser.recipes import book_for
from my_agent_crew.config_browser import browser_root
from my_agent_crew.server.agent_edit_common import existing
from my_agent_crew.server.deps import Rt
from my_agent_crew.server.runtime import Runtime

router = APIRouter(tags=["agents"])
MOST_CHARS = 50_000


class Written(BaseModel):
    yaml: str = Field(min_length=1, max_length=MOST_CHARS)


class Taken(BaseModel):
    version: str = Field(min_length=1, max_length=64)


class Imported(Written):
    version: str = Field("", max_length=64)  # the version a person was shown; "" to be shown


def _book(rt: Runtime, agent_id: str) -> RecipeBook:
    profile = existing(rt, agent_id)
    return book_for(browser_root(rt.settings.home), profile.id)


def _master_book(rt: Runtime) -> RecipeBook:
    return book_for(browser_root(rt.settings.home), ".none")  # only its shared half is used


def _known(book: RecipeBook, scope: str, name: str) -> None:
    try:
        if book.path(scope, name).is_file():
            return
    except RecipeError:
        pass
    raise HTTPException(404, words.RECIPE_UNKNOWN.format(name=name[:60]))


def _parsed(text: str, *, shared: bool = False):
    try:
        return parse(text, shared=shared)
    except RecipeError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/agents/{agent_id}/recipes")
def list_recipes(agent_id: str, rt: Rt) -> dict[str, Any]:
    return {"recipes": recipes_told(_book(rt, agent_id))}


@router.get("/agents/{agent_id}/recipes/{name}")
def read_recipe(agent_id: str, name: str, rt: Rt, scope: str = OWN) -> dict[str, Any]:
    book = _book(rt, agent_id)
    _known(book, scope, name)
    return recipe_told(book, scope, name, text=True)


@router.put("/agents/{agent_id}/recipes/{name}")
def write_recipe(agent_id: str, name: str, body: Written, rt: Rt) -> dict[str, Any]:
    book, recipe = _book(rt, agent_id), _parsed(body.yaml)
    if recipe.name != name:
        raise HTTPException(422, words.RECIPE_NAME_FILE.format(name=name))
    book.save(OWN, recipe, "unverified")
    return recipe_told(book, OWN, name, text=True)


@router.post("/agents/{agent_id}/recipes/{name}/rollback")
def roll_back(agent_id: str, name: str, rt: Rt, scope: str = OWN) -> dict[str, Any]:
    book = _book(rt, agent_id)
    _known(book, scope, name)
    try:
        book.rollback(scope, name)
    except RecipeError as exc:
        raise HTTPException(409, str(exc)) from exc
    return recipe_told(book, scope, name, text=True)


@router.post("/agents/{agent_id}/recipes/{name}/accept")
def accept_fix(agent_id: str, name: str, body: Taken, rt: Rt, scope: str = OWN) -> dict[str, Any]:
    book = _book(rt, agent_id)
    _known(book, scope, name)
    try:
        book.accept(scope, name, body.version)
    except RecipeError as exc:
        raise HTTPException(409, str(exc)) from exc
    return recipe_told(book, scope, name, text=True)


@router.get("/recipes")
def list_shared(rt: Rt) -> dict[str, Any]:
    book = _master_book(rt)
    return {"recipes": [recipe_told(book, SHARED, n) for n in book.names(SHARED)]}


@router.get("/recipes/{name}/export", response_class=PlainTextResponse)
def export_shared(name: str, rt: Rt) -> str:
    book = _master_book(rt)
    _known(book, SHARED, name)
    return book.path(SHARED, name).read_text(encoding="utf-8")


@router.post("/recipes/import")
def import_shared(body: Imported, rt: Rt) -> dict[str, Any]:
    """Shown first: what it does, where it goes, its steps. Kept when the version confirmed
    is the one shown, untried."""
    recipe, version = _parsed(body.yaml, shared=True), version_of(body.yaml)
    shown = {"name": recipe.name, "effect": recipe.effect, "hosts": list(recipe.hosts)}
    shown |= {"steps": summary(recipe), "version": version}
    if body.version != version:
        return {"kept": False, **shown}
    _master_book(rt).save(SHARED, recipe, "unverified")
    return {"kept": True, **shown}
