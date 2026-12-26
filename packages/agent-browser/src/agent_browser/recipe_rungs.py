"""Which way a recipe runs: by its steps (rung 1), by its call made from a page of the site
(rung 2), or by its call with no browser (rung 3). The highest rung the browser trusts goes
first, and a failure goes down a rung in the same run.

A call is trusted once it gave what the steps read, five runs in a row on at least two sets
of values (one, for a recipe that takes none): until then it runs beside the rung that
answers and is only compared. A call that writes cannot run twice to be compared: it is
used once the site's own page was seen making it, its first run is asked for with the call
shown, and it is trusted once the answer is the expected one. It never falls back to the
steps, which would do the same thing a second time."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from agent_browser.api_box import Box
from agent_browser.api_call import in_browser, without_browser
from agent_browser.api_map import SiteMaps
from agent_browser.api_request import ApiFailed, request_of
from agent_browser.json_pick import leaves
from agent_browser.kit import Kit, one_line
from agent_browser.recipe import Recipe
from agent_browser.recipe_run import Broke, Ran, run_recipe
from agent_browser.recipe_store import RecipeBook
from agent_browser.tool import ToolError

MATCHES, MISSES = 5, 2
STEPS, API, HTTP = 1, 2, 3


def api_state(book: RecipeBook, scope: str, recipe: Recipe) -> dict[str, Any]:
    """What is known of the recipe's call; a call written anew starts over."""
    mark = hashlib.sha256(repr(recipe.api).encode()).hexdigest()[:12]
    state = book.record(scope, recipe.name).get("api") or {}
    if state.get("for") != mark:
        state = {"for": mark, "status": "candidate", "browserless": "candidate"}
    return state


def _kept(book: RecipeBook, scope: str, recipe: Recipe, state: dict[str, Any]) -> None:
    record = book.record(scope, recipe.name)
    record["api"] = state
    book.keep(scope, recipe.name, record)


def _plain(text: str) -> list[str]:
    try:
        found = leaves([json.loads(text)])
    except ValueError:
        found = text.splitlines()
    return [" ".join(x.split()) for x in found if x.strip()]


def same(called: dict[str, str], read: dict[str, str]) -> bool:
    """Whether every value the call gave shows in what the other rung read."""
    for name, text in called.items():
        plain, shown = _plain(text), " ".join(read.get(name, "").split())
        if not plain or not all(value in shown for value in plain[:50]):
            return False
    return bool(called)


def _matched(state: dict[str, Any], key: str, ok: bool, values: dict[str, str], recipe: Recipe):
    sets = state.get(f"{key}_sets") or []
    count = state.get(f"{key}_matched", 0) + 1 if ok else 0
    mark = json.dumps(values, sort_keys=True)
    sets = (sets + [mark] if mark not in sets else sets)[-MATCHES:] if ok else []
    state[f"{key}_matched"], state[f"{key}_sets"] = count, sets
    if count >= MATCHES and len(sets) >= min(2, 1 + bool(recipe.params)):
        state[key] = "verified"


async def _try(book, scope, recipe, rung, call, beside: bool = False) -> Ran | None:
    """One try on a rung that may fail: going down a rung, or only compared (`beside`)."""
    started = time.monotonic()
    try:
        found = await call
    except (ApiFailed, ToolError) as exc:
        seconds = time.monotonic() - started
        how = {"beside": True} if beside else {"fell": True}
        book.ran(scope, recipe, rung, False, seconds=seconds, error=str(exc), **how)
        return None
    seconds = time.monotonic() - started
    book.ran(scope, recipe, rung, True, seconds=seconds, beside=beside)
    return Ran(found, seconds)


async def _steps(kit, book, scope, recipe, values, allowed, maps, box) -> Ran:
    try:
        ran = await run_recipe(kit, recipe, values, allowed, maps=maps, box=box)
    except Broke as broke:
        book.ran(scope, recipe, STEPS, False, error=broke.reason, unloaded=broke.unloaded)
        raise
    book.ran(scope, recipe, STEPS, True, seconds=ran.seconds)
    return ran


def _missed(state: dict[str, Any], key: str, ok: bool) -> None:
    """A trusted call that failed twice in a row is compared again before it is trusted."""
    state[f"{key}_missed"] = 0 if ok else state.get(f"{key}_missed", 0) + 1
    if state[f"{key}_missed"] >= MISSES:
        state[key], state[f"{key}_matched"], state[f"{key}_sets"] = "candidate", 0, []


async def _written(kit, book, scope, recipe, values, allowed, maps, noted, box, state) -> Ran:
    api = recipe.api
    if state["status"] != "verified" and not maps.knows(api.method, request_of(api, values).url):
        return await _steps(kit, book, scope, recipe, values, allowed, noted, box)
    started = time.monotonic()
    try:
        found = await in_browser(kit, recipe, values, box)
    except (ApiFailed, ToolError) as exc:
        book.ran(scope, recipe, API, False, error=str(exc))
        raise Broke(0, "api", one_line(str(exc), 300), "") from exc
    ran = Ran(found, time.monotonic() - started)
    book.ran(scope, recipe, API, True, seconds=ran.seconds)
    state["status"] = "verified"
    _kept(book, scope, recipe, state)
    return ran


async def run_ladder(
    kit: Kit,
    book: RecipeBook,
    recipe: Recipe,
    scope: str,
    values: dict[str, str],
    allowed: set[str],
) -> Ran:
    """Run the recipe on the highest rung it may, going down at a failure; count each try."""
    own = scope == "own"
    base = book.state if own else (book.shared_state or book.state / ".shared")
    maps, box = SiteMaps(base / ".maps"), Box(book.state / ".box.json") if own else None
    noted = maps if kit.settings.map else None
    api = recipe.api
    if api is None:
        return await _steps(kit, book, scope, recipe, values, allowed, noted, box)
    state = api_state(book, scope, recipe)
    if api.effect != "read":
        return await _written(kit, book, scope, recipe, values, allowed, maps, noted, box, state)
    if state["status"] != "verified":
        ran = await _steps(kit, book, scope, recipe, values, allowed, noted, box)
        call = in_browser(kit, recipe, values, box)
        beside = await _try(book, scope, recipe, API, call, beside=True)
        agreed = beside is not None and same(beside.values, ran.values)
        _matched(state, "status", agreed, values, recipe)
        _kept(book, scope, recipe, state)
        return ran
    http, up = None, kit.pool.running(kit.agent_id) is not None
    tried = box is not None and api.browserless and not up and box.filled
    if tried:
        alone = state["browserless"] != "verified"
        call = without_browser(kit, recipe, values, box)
        http = await _try(book, scope, recipe, HTTP, call, beside=alone)
        if not alone:
            _missed(state, "browserless", http is not None)
            if http is not None:
                _kept(book, scope, recipe, state)
                return http
    ran = await _try(book, scope, recipe, API, in_browser(kit, recipe, values, box))
    _missed(state, "status", ran is not None)
    if tried and ran is not None and state["browserless"] != "verified":
        agreed = http is not None and same(http.values, ran.values)
        _matched(state, "browserless", agreed, values, recipe)
    _kept(book, scope, recipe, state)
    if ran is not None:
        return ran
    return await _steps(kit, book, scope, recipe, values, allowed, noted, box)
