"""A saved recipe runs again with no model: through the same checks as the agent's own
calls, stopping for a person where its steps say so, and failing clearly at the step the
site changed under. Saved from what was just done, with the values that change made
parameters; fixed by a new version, with the old ones kept."""

from __future__ import annotations

import pytest
import pytest_asyncio
from agent_browser.navigate import build_navigate
from agent_browser.recipe_store import RecipeBook
from agent_browser.tools_read import build_snapshot
from agent_browser.tools_recipe import build_recipe
from agent_browser.tools_recipe_save import build_recipe_save

from my_agent_crew import texts_browser_recipes as r
from my_agent_crew.browser.tools import build_browser_tools
from my_agent_crew.script.scope import scriptable
from my_agent_crew.tools.registry import ToolError
from tests.browser_recipe_site import pages, search_recipe, tag_recipe
from tests.browser_tools import talking, world

ASYNC = pytest.mark.asyncio(loop_scope="module")


class Heard:
    def __init__(self) -> None:
        self.said: list[tuple[str, dict]] = []

    def emit(self, kind: str, **fields) -> None:
        self.said.append((kind, fields))


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def w(tmp_path_factory):
    async with world(tmp_path_factory.mktemp("recipes"), pages()) as made:
        yield made


@pytest.fixture
def book(tmp_path) -> RecipeBook:
    return RecipeBook(tmp_path / "own", tmp_path / "state", tmp_path / "shared", tmp_path / "ss")


def keep(book: RecipeBook, text: str, scope: str = "own") -> None:
    folder = book.own if scope == "own" else book.shared
    folder.mkdir(parents=True, exist_ok=True)
    name = text.split("name: ", 1)[1].split("\n", 1)[0]
    (folder / f"{name}.yaml").write_text(text)


@ASYNC
@talking("recipes-1")
async def test_a_read_recipe_runs_with_no_question_and_answers_what_it_read(w, book):
    keep(book, tag_recipe(w.site.port))
    tool = build_recipe(w.kit(), book)
    args = {"name": "quotes-by-tag", "params": {"tag": "life"}}
    assert tool.ask_when(args) is None
    answer = await tool.run(args)
    assert "Life is short — Seneca" in answer and "Love" not in answer
    rung = book.record("own", "quotes-by-tag")["rungs"]["1"]
    assert rung["runs"] == 1 and rung["ok"] == 1 and rung["seconds"] > 0


@ASYNC
@talking("recipes-2")
async def test_a_value_outside_its_pattern_runs_nothing(w, book):
    keep(book, tag_recipe(w.site.port))
    seen = len(w.site.seen)
    with pytest.raises(ToolError) as error:
        await build_recipe(w.kit(), book).run({"name": "quotes-by-tag", "params": {"tag": "../x"}})
    assert str(error.value) == r.PARAM_PATTERN.format(name="tag")
    assert len(w.site.seen) == seen


@ASYNC
@talking("recipes-3")
async def test_a_recipe_that_acts_fills_and_clicks_by_role_and_name(w, book):
    keep(book, search_recipe(w.site.port))
    tool = build_recipe(w.kit(), book)
    args = {"name": "quote-search", "params": {"q": "trust"}}
    assert tool.ask_when(args) == r.ASK_RECIPE_FIRST.format(name="quote-search")
    answer = await tool.run(args)
    assert "Love all, trust a few" in answer and "Seneca" not in answer
    assert tool.ask_when(args) is None  # it ran once as written
    with pytest.raises(ToolError) as error:
        await build_recipe(w.kit(mode="read"), book).run(args)
    assert str(error.value) == r.RECIPE_NEEDS_ACT.format(name="quote-search")


@ASYNC
@talking("recipes-4")
async def test_a_step_on_an_ask_word_asks_first_and_a_send_always_asks(w, book):
    keep(book, search_recipe(w.site.port, button="Buy now", name="buy"))
    keep(book, tag_recipe(w.site.port, "tell").replace("hosts:", "effect: send\nhosts:"))
    tool = build_recipe(w.kit(ask_patterns=("buy",)), book)
    reason = tool.ask_when({"name": "buy", "params": {"q": "x"}})
    step = r.ASK_RECIPE_STEP.format(name="buy", step=3, element="Buy now", word="buy")
    assert reason == r.ASK_RECIPE_FIRST.format(name="buy") + "\n" + step
    assert not tool.allow_when({"name": "buy", "params": {"q": "x"}})
    told = tool.ask_when({"name": "tell", "params": {"tag": "love"}})
    assert told == r.ASK_RECIPE_EFFECT.format(name="tell", effect="send")


@ASYNC
@talking("recipes-5")
async def test_a_page_that_leaves_the_hosts_stops_and_two_failures_break_it(w, book):
    away = tag_recipe(w.site.port, "away").replace("/tag/{{tag}}/", "/away?t={{tag}}")
    keep(book, away)
    heard = Heard()
    tool = build_recipe(w.kit(), book, heard)
    for _ in range(2):
        with pytest.raises(ToolError) as error:
            await tool.run({"name": "away", "params": {"tag": "love"}})
        assert r.STEP_LEFT_HOSTS.format(host="localhost") in str(error.value)
    assert book.record("own", "away")["status"] == "broken"
    assert heard.said[-1][0] == "recipe_broken" and heard.said[-1][1]["name"] == "away"
    with pytest.raises(ToolError) as error:
        await tool.run({"name": "away", "params": {"tag": "love"}})
    error_said = r.STEP_LEFT_HOSTS.format(host="localhost")
    now = r.RECIPE_NOW.format(yaml=(book.own / "away.yaml").read_text().strip())
    assert (
        str(error.value)
        == r.RECIPE_BROKEN.format(name="away", error=error_said, hours=6) + "\n\n" + now
    )


@ASYNC
@talking("recipes-6")
async def test_a_renamed_button_fails_at_its_step_saying_why(w, book):
    keep(book, search_recipe(w.site.port, button="Search now"))
    with pytest.raises(ToolError) as error:
        await build_recipe(w.kit(), book).run({"name": "quote-search", "params": {"q": "life"}})
    said = str(error.value).split("\n")[0]
    missing = r.TARGET_MISSING.format(role="button", name="Search now")
    assert said == r.RECIPE_FAILED.format(
        name="quote-search", step=3, intent="send the search", reason=missing
    )
    # The fix gives the whole file, so the failure shows it as it is now.
    written = (book.own / "quote-search.yaml").read_text().strip()
    assert r.RECIPE_NOW.format(yaml=written) in str(error.value)


@ASYNC
@talking("recipes-7")
async def test_what_was_just_done_is_saved_with_its_values_made_parameters(w, book):
    kit = w.kit()
    await build_navigate(kit).run({"url": w.site.url("/tag/love/")})
    await build_snapshot(kit).run({"query": "Quotes"})
    save = build_recipe_save(kit, book)
    args = {"name": "by-tag", "params": {"tag": {"value": "love", "pattern": "[a-z]{1,20}"}}}
    assert save.ask_when(args) is None
    said = await save.run(args)
    assert said.startswith(r.RECIPE_SAVED.split("{")[0])
    text = (book.own / "by-tag.yaml").read_text()
    assert "/tag/{{tag}}/" in text and "love" not in text
    answer = await build_recipe(kit, book).run({"name": "by-tag", "params": {"tag": "life"}})
    assert "Seneca" in answer
    with pytest.raises(ToolError) as error:
        await save.run(args)
    assert str(error.value) == r.NOTHING_DONE


@ASYNC
@talking("recipes-8")
async def test_a_recipe_that_acts_changed_behind_the_browser_asks_again(w, book):
    keep(book, search_recipe(w.site.port))
    tool = build_recipe(w.kit(), book)
    args = {"name": "quote-search", "params": {"q": "trust"}}
    await tool.run(args)
    assert tool.ask_when(args) is None
    path = book.own / "quote-search.yaml"
    path.write_text(path.read_text().replace("Results for", "Results  for"))
    assert tool.ask_when(args) == r.ASK_RECIPE_FIRST.format(name="quote-search")


def test_a_script_of_an_agent_whose_calls_are_gated_runs_a_recipe_with_no_model(w, book):
    made = build_browser_tools(w.pool, "coach", w.kit().settings, w.workspace, 20_000, recipes=book)
    by_name = {tool.name: tool for tool in made}
    assert {"browser_recipe", "browser_recipe_save", "browser_recipe_fix"} <= set(by_name)
    recipe = by_name["browser_recipe"]
    assert scriptable(recipe, gated=True) and not scriptable(recipe, gated=False)
    assert "browser_recipe" not in {
        t.name for t in build_browser_tools(w.pool, "coach", w.kit().settings, w.workspace, 20_000)
    }
