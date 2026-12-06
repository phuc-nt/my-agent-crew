"""A recipe that acts is saved only after a person reads its steps; a broken recipe that
only reads is fixed by the model and used once the fix runs, while a fix of one that acts
waits for a person; old versions are kept to go back to. A recipe of the crew's runs on a
fresh profile and never sees what an agent is signed in to."""

from __future__ import annotations

import pytest
import pytest_asyncio
from agent_browser.navigate import build_navigate
from agent_browser.recipe import parse
from agent_browser.recipe_store import RecipeBook
from agent_browser.tools_act import build_act
from agent_browser.tools_read import build_snapshot
from agent_browser.tools_recipe import build_recipe
from agent_browser.tools_recipe_fix import build_recipe_fix
from agent_browser.tools_recipe_save import build_recipe_save

from my_agent_crew import texts_browser_recipes as r
from my_agent_crew.tools.registry import ToolError
from tests.browser_recipe_site import pages, search_recipe, tag_recipe
from tests.browser_tools import talking, world
from tests.test_browser_recipes import Heard, keep

ASYNC = pytest.mark.asyncio(loop_scope="module")
WHO = """
name: who
hosts: [127.0.0.1]
steps:
  - navigate: "http://127.0.0.1:{port}/whoami"
  - read: {{query: Cookie, as: who}}
returns: who
"""


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def w(tmp_path_factory):
    async with world(tmp_path_factory.mktemp("heal"), pages()) as made:
        yield made


@pytest.fixture
def book(tmp_path) -> RecipeBook:
    return RecipeBook(tmp_path / "own", tmp_path / "state", tmp_path / "shared", tmp_path / "ss")


@ASYNC
@talking("heal-1")
async def test_a_recipe_that_acts_is_saved_after_a_person_reads_its_steps(w, book):
    kit = w.kit()
    await build_navigate(kit).run({"url": w.site.url("/")})
    act = build_act(kit)
    await act.run(
        {"kind": "fill", "target": {"role": "textbox", "name": "Search"}, "text": "trust"}
    )
    await act.run({"kind": "click", "target": {"role": "button", "name": "Go"}})
    await build_snapshot(kit).run({"query": "Quotes"})
    save = build_recipe_save(kit, book)
    args = {"name": "find", "params": {"q": {"value": "trust", "pattern": "[a-z]{1,20}"}}}
    asked = save.ask_when(args)
    assert asked.startswith(r.ASK_RECIPE_SAVE.split("{")[0] + "find (write")
    assert "fill textbox «Search» text='{{q}}'" in asked and "click button «Go»" in asked
    said = await save.run(args)
    assert said.startswith(r.RECIPE_SAVED_UNTRIED.split("{")[0])
    assert book.record("own", "find")["status"] == "unverified"
    run = build_recipe(kit, book)
    answer = await run.run({"name": "find", "params": {"q": "short"}})
    assert "Life is short" in answer and book.record("own", "find")["status"] == "ok"


@ASYNC
@talking("heal-2")
async def test_a_broken_read_recipe_is_fixed_by_a_new_version_and_can_go_back(w, book):
    good = tag_recipe(w.site.port).strip()
    bad = good.replace('name: "Viewing tag: {{tag}}"', 'name: "Tag: {{tag}}", seconds: 1')
    book.save("own", parse(bad), "ok")
    heard, kit = Heard(), w.kit()
    for _ in range(2):
        with pytest.raises(ToolError):
            await build_recipe(kit, book, heard).run(
                {"name": "quotes-by-tag", "params": {"tag": "love"}}
            )
    assert book.record("own", "quotes-by-tag")["status"] == "broken"
    fix = build_recipe_fix(kit, book, heard)
    args = {"name": "quotes-by-tag", "yaml": good, "why": "heading", "values": {"tag": "life"}}
    assert fix.ask_when(args) is None
    said = await fix.run(args)
    assert said.startswith(r.RECIPE_FIXED.split("{")[0])
    record = book.record("own", "quotes-by-tag")
    assert record["status"] == "ok" and len(record["versions"]) == 2
    assert (book.own / "quotes-by-tag.yaml").read_text() == good
    book.rollback("own", "quotes-by-tag")
    assert (book.own / "quotes-by-tag.yaml").read_text() == bad
    worse = good.replace("hosts:", "effect: write\nhosts:")
    with pytest.raises(ToolError) as error:
        await fix.run({**args, "yaml": worse})
    assert str(error.value) == r.RECIPE_FIX_EFFECT.format(effect="read")


@ASYNC
@talking("heal-3")
async def test_a_fix_of_a_recipe_that_acts_waits_for_a_person(w, book):
    written = search_recipe(w.site.port, button="Search now").strip()
    book.save("own", parse(written), "ok")
    heard = Heard()
    fixed = search_recipe(w.site.port).strip()
    args = {"name": "quote-search", "yaml": fixed, "why": "the button is Go now"}
    said = await build_recipe_fix(w.kit(), book, heard).run(args)
    proposal = book.record("own", "quote-search")["proposal"]
    assert said == r.RECIPE_PROPOSED.format(name="quote-search", version=proposal["version"])
    assert heard.said[-1][0] == "recipe_proposal"
    assert (book.own / "quote-search.yaml").read_text() == written
    book.accept("own", "quote-search", proposal["version"])
    assert (book.own / "quote-search.yaml").read_text() == fixed
    assert book.record("own", "quote-search")["status"] == "unverified"


@ASYNC
@talking("heal-4")
async def test_a_shared_recipe_runs_on_a_fresh_profile_that_is_thrown_away(w, book):
    kit = w.kit()
    await build_navigate(kit).run({"url": w.site.url("/login")})
    keep(book, WHO.format(port=w.site.port))
    own = await build_recipe(kit, book).run({"name": "who"})
    assert "who=reader" in own
    (book.own / "who.yaml").unlink()
    keep(book, WHO.format(port=w.site.port), scope="shared")
    shared = await build_recipe(kit, book).run({"name": "who"})
    assert "Cookie: []" in shared
    assert not [p for p in w.pool.root.iterdir() if p.name.startswith(".shared-")]
    assert book.record("shared", "who")["rungs"]["1"]["ok"] == 1
