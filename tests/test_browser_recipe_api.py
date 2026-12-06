"""A recipe with a call runs by its steps until the call gave what they read five times on
two sets of values, then by the call made from a page, then with no browser at all; and goes
down a rung in the same run when a call fails. A call that writes is used once the site's own
page was seen making it, asked for whole the first time, and never falls back to the steps."""

from __future__ import annotations

import json

import pytest
import pytest_asyncio
from agent_browser.api_box import Box, given_to
from agent_browser.recipe_rungs import api_state
from agent_browser.recipe_store import RecipeBook
from agent_browser.tools_recipe import build_recipe

from my_agent_crew import texts_browser_recipes as r
from my_agent_crew.tools.registry import ToolError
from tests.browser_recipe_site import like_recipe, pages, scroll_recipe
from tests.browser_tools import talking, world
from tests.test_browser_recipes import keep

ASYNC = pytest.mark.asyncio(loop_scope="module")


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def w(tmp_path_factory):
    async with world(tmp_path_factory.mktemp("api"), pages()) as made:
        yield made


@pytest.fixture
def book(tmp_path) -> RecipeBook:
    return RecipeBook(tmp_path / "own", tmp_path / "state", tmp_path / "shared", tmp_path / "ss")


def trusted(book: RecipeBook, name: str, **state) -> None:
    recipe, scope = book.find(name)
    record = book.record(scope, name)
    record["api"] = {**api_state(book, scope, recipe), "status": "verified", **state}
    book.keep(scope, name, record)


def rungs(book: RecipeBook, name: str) -> dict:
    return book.record("own", name)["rungs"]


def asked(w, since: int) -> list[str]:
    seen = [line.split("?")[0] for line in w.site.seen[since:]]
    return [line for line in seen if not line.endswith("/favicon.ico")]


@ASYNC
@talking("api-1")
async def test_the_call_is_trusted_after_five_runs_that_agree_on_two_sets_of_values(w, book):
    keep(book, scroll_recipe(w.site.port))
    tool = build_recipe(w.kit(map=True), book)
    for page in ("1", "2", "1", "2"):
        answer = await tool.run({"name": "scroll-quotes", "params": {"page": page}})
        assert ("Love is patient" in answer) == (page == "1")
        assert api_state(book, "own", book.find("scroll-quotes")[0])["status"] == "candidate"
    await tool.run({"name": "scroll-quotes", "params": {"page": "1"}})
    assert api_state(book, "own", book.find("scroll-quotes")[0])["status"] == "verified"
    assert rungs(book, "scroll-quotes")["2"]["ok"] == 5

    since = len(w.site.seen)
    answer = await tool.run({"name": "scroll-quotes", "params": {"page": "2"}})
    assert "Life is short — Seneca" in answer
    assert asked(w, since) == ["GET /", "GET /api/quotes"]  # no /scroll: the steps did not run
    # The map the steps' runs drew: the call's shape, none of its values.
    written = (book.state / ".maps" / "127.0.0.1.json").read_text()
    entry = json.loads(written)["GET /api/quotes"]
    assert entry["query"] == ["page"] and "quotes[].text" in entry["returns"]
    assert "Seneca" not in written and "Paul" not in written


@ASYNC
@talking("api-2")
async def test_a_trusted_call_that_fails_goes_down_to_the_steps_in_the_same_run(w, book):
    keep(book, scroll_recipe(w.site.port, url="/api/gone?page={{page}}"))
    trusted(book, "scroll-quotes")
    answer = await build_recipe(w.kit(), book).run(
        {"name": "scroll-quotes", "params": {"page": "1"}}
    )
    assert "Love is patient — Paul" in answer
    counted = rungs(book, "scroll-quotes")
    assert counted["2"]["fallbacks"] == 1 and counted["1"]["ok"] == 1
    assert book.record("own", "scroll-quotes")["fails"] == 0  # going down is not failing
    assert not (book.state / ".maps").exists()  # nobody asked for a map


@ASYNC
@talking("api-3")
async def test_with_the_browser_down_the_call_goes_out_from_the_box_and_hands_back_cookies(w, book):
    me = (
        scroll_recipe(w.site.port, url="/api/me")
        .replace("{{page}}", "1")
        .replace('  page: {type: string, pattern: "[0-9]"}\n', "")
        .replace("params:\n", "")
    )
    keep(book, me)
    kit = w.kit()
    await w.pool.stop("coach")
    session = await w.pool.session("coach")
    await session.context.add_cookies([{"name": "who", "value": "reader", "url": w.site.url("/")}])
    trusted(book, "scroll-quotes", browserless="verified")
    tool = build_recipe(kit, book)
    first = await tool.run({"name": "scroll-quotes"})  # the browser is up: from a page
    assert "who=reader" in first and rungs(book, "scroll-quotes")["2"]["ok"] == 1

    counted: list[str] = []
    egress, w.pool.egress = (
        w.pool.egress,
        type("Count", (), {"count": lambda s, h: counted.append(h)})(),
    )
    try:
        await w.pool.stop("coach")
        since = len(w.site.seen)
        second = await tool.run({"name": "scroll-quotes"})
    finally:
        w.pool.egress = egress
    assert "who=reader" in second and asked(w, since) == ["GET /api/me"]
    assert rungs(book, "scroll-quotes")["3"]["ok"] == 1 and w.pool.running("coach") is None
    assert counted and set(counted) <= {"127.0.0.1"}
    # What the site set while the browser was down is the browser's when it is up again.
    set_then = len(w.site.seen)  # the request count the site wrote into its cookie
    session = await w.pool.session("coach")
    await given_to(Box(book.state / ".box.json"), session)
    cookies = {c["name"]: c["value"] for c in await session.context.cookies()}
    assert cookies["who"] == "reader" and cookies["n"] == str(set_then)


@ASYNC
@talking("api-4")
async def test_a_call_that_writes_waits_for_the_sites_own_page_and_is_asked_for_whole(w, book):
    keep(book, like_recipe(w.site.port))
    tool = build_recipe(w.kit(map=True), book)
    args = {"name": "like-love", "params": {}}
    first = tool.ask_when(args)
    assert r.ASK_RECIPE_FIRST.format(name="like-love") in first
    assert "POST" in first and '"quote": "Love"' in first
    since = len(w.site.seen)
    assert "Liked Love" in await tool.run(args)  # by its steps: the call was never seen
    assert "GET /like" in asked(w, since) and "POST /api/like" in asked(w, since)

    since = len(w.site.seen)
    assert "Love" in await tool.run(args)
    assert asked(w, since).count("POST /api/like") == 1  # once, by the call, with the token
    posted = max(i for i, line in enumerate(w.site.seen) if line == "POST /api/like")
    assert w.site.heads[posted]["x-csrf-token"] == "t0k"
    assert api_state(book, "own", book.find("like-love")[0])["status"] == "verified"
    assert "POST" not in (tool.ask_when(args) or "")


@ASYNC
@talking("api-5")
async def test_a_call_that_writes_and_fails_does_not_do_it_again_by_the_steps(w, book):
    keep(book, like_recipe(w.site.port, url="/api/nothing"))
    trusted(book, "like-love")
    since = len(w.site.seen)
    with pytest.raises(ToolError):
        await build_recipe(w.kit(), book).run({"name": "like-love", "params": {}})
    assert "POST /api/like" not in asked(w, since) and "POST /api/nothing" in asked(w, since)


@ASYNC
async def test_a_word_of_the_ask_list_in_a_calls_path_or_keys_asks_whatever_its_label(w, book):
    keep(book, like_recipe(w.site.port))
    trusted(book, "like-love")
    said = build_recipe(w.kit(ask_patterns=("quote",)), book).ask_when({"name": "like-love"})
    assert r.ASK_API_WORD.format(name="like-love", word="quote", part="quote") in said


@ASYNC
@talking("api-6")
async def test_a_run_that_falls_two_rungs_counts_one_fall_on_each_and_one_run_by_steps(w, book):
    keep(book, scroll_recipe(w.site.port, url="/api/gone?page={{page}}"))
    trusted(book, "scroll-quotes", browserless="verified")
    host = {"domain": "127.0.0.1", "path": "/", "expires": -1}
    Box(book.state / ".box.json").write([{"name": "who", "value": "reader", **host}], False)
    await w.pool.stop("coach")
    answer = await build_recipe(w.kit(), book).run(
        {"name": "scroll-quotes", "params": {"page": "1"}}
    )
    assert "Love is patient — Paul" in answer
    counted = rungs(book, "scroll-quotes")
    assert [counted[n]["fallbacks"] for n in ("3", "2")] == [1, 1]
    assert [counted[n]["ok"] for n in ("3", "2", "1")] == [0, 0, 1]
    assert counted["1"]["runs"] == 1 and counted["1"]["fallbacks"] == 0
    assert book.record("own", "scroll-quotes")["fails"] == 0  # going down is not failing
