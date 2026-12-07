"""A recipe picks one of several alike elements by a parameter: `nth: "{{n}}"` is read as 1
while the recipe is checked and as the count given when it runs, so one recipe serves every
row of a list. Anything but a count from 1 fails the step; the agent's own calls still take
a number only."""

from __future__ import annotations

import pytest
import pytest_asyncio
from agent_browser.recipe import parse
from agent_browser.recipe_params import RecipeError
from agent_browser.recipe_store import RecipeBook
from agent_browser.targets import MOST_NTH, recipe_target, target_of
from agent_browser.tools_recipe import build_recipe

from my_agent_crew import texts_browser_recipes as r
from my_agent_crew.tools.registry import ToolError
from tests.browser_recipe_site import pages
from tests.browser_tools import talking, world

ASYNC = pytest.mark.asyncio(loop_scope="module")

BOXES = "<title>Boxes</title><p>None picked</p>" + "".join(
    f"<button onclick=\"document.querySelector('p').textContent='Picked {n}'\">Pick</button>"
    for n in (1, 2, 3)
)


def pick_recipe(port: int, nth: str = '"{{n}}"') -> str:
    return f"""
name: pick-box
hosts: [127.0.0.1]
params:
  n: {{type: integer}}
steps:
  - navigate: "http://127.0.0.1:{port}/boxes"
    expect: {{text: None picked}}
  - act: {{kind: click, target: {{role: button, name: Pick, nth: {nth}}}}}
    expect: {{text: "Picked {{{{n}}}}", seconds: 5}}
"""


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def w(tmp_path_factory):
    async with world(tmp_path_factory.mktemp("nth"), {**pages(), "/boxes": BOXES}) as made:
        yield made


@pytest.fixture
def book(tmp_path) -> RecipeBook:
    made = RecipeBook(tmp_path / "own", tmp_path / "state", tmp_path / "shared", tmp_path / "ss")
    made.own.mkdir(parents=True)
    return made


@ASYNC
@talking("nth-1")
async def test_the_parameter_picks_which_of_the_alike_elements_is_clicked(w, book):
    (book.own / "pick-box.yaml").write_text(pick_recipe(w.site.port))
    tool = build_recipe(w.kit(), book)
    await tool.run({"name": "pick-box", "params": {"n": 2}})
    await tool.run({"name": "pick-box", "params": {"n": "3"}})  # each run waits for its own


@ASYNC
@talking("nth-2")
async def test_a_count_past_the_elements_or_below_one_fails_the_step(w, book):
    (book.own / "pick-box.yaml").write_text(pick_recipe(w.site.port))
    tool = build_recipe(w.kit(), book)
    for n in (4, 0):
        with pytest.raises(ToolError):
            await tool.run({"name": "pick-box", "params": {"n": n}})


@pytest.mark.parametrize("nth", ['"n"', '"{{n}}{{n}}"', '"2{{n}}"', '"{{m}}"'])
def test_an_nth_that_is_not_one_parameter_alone_is_refused_when_read(nth):
    with pytest.raises(RecipeError):
        parse(pick_recipe(8000, nth))


def test_the_count_is_checked_when_it_is_put_in():
    value = {"role": "button", "name": "Pick", "nth": "{{n}}"}
    assert recipe_target(value).nth == 1
    assert recipe_target(value, {"n": "7"}).nth == 7
    for bad in ("-1", "x", "²", str(MOST_NTH + 1)):
        with pytest.raises(ToolError) as error:
            recipe_target(value, {"n": bad})
        assert "`nth`" in str(error.value)
    assert r.TARGET_NTH


def test_the_agents_own_target_still_takes_a_number_only():
    with pytest.raises(ToolError, match="target"):
        target_of({"role": "button", "name": "Pick", "nth": "{{n}}"})
