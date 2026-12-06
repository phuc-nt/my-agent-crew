"""An agent's own recipe runs on the browser its pages belong on: the named profile lent to
the agent for its host, where the sign-in is, not the agent's own browser signed in nowhere."""

from __future__ import annotations

import pytest
import pytest_asyncio
from agent_browser.profiles import Profile, Profiles
from agent_browser.recipe_store import RecipeBook
from agent_browser.tools_recipe import build_recipe

from my_agent_crew import texts_browser_recipes as r
from my_agent_crew.tools.registry import ToolError
from tests.browser_recipe_site import pages, tag_recipe
from tests.browser_tools import talking, world

ASYNC = pytest.mark.asyncio(loop_scope="module")
SITE = Profile("site", ("127.0.0.1",), ("coach",))
ARGS = {"name": "tagged", "params": {"tag": "life"}}


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def w(tmp_path_factory):
    folder = tmp_path_factory.mktemp("recipe-profile")
    async with world(folder, pages(), profiles=Profiles([SITE])) as made:
        yield made


def book_with(tmp_path, text: str) -> RecipeBook:
    book = RecipeBook(tmp_path / "own", tmp_path / "state", tmp_path / "shared", tmp_path / "ss")
    book.own.mkdir(parents=True)
    (book.own / "tagged.yaml").write_text(text)
    return book


@ASYNC
@talking("rp-host")
async def test_a_recipe_runs_on_the_profile_lent_for_its_host(w, tmp_path):
    kit = w.kit()
    recipe = tag_recipe(w.site.port, "tagged")
    for text in (recipe, recipe.replace("hosts:", "profile: site\nhosts:")):
        assert "Life is short — Seneca" in await build_recipe(kit, book_with(tmp_path, text)).run(
            ARGS
        )
        assert kit.key() == "@site" and w.pool.running("@site").tabs.all()
        assert w.pool.running("coach") is None  # its own browser was never started
        tmp_path = tmp_path / "again"


@ASYNC
@talking("rp-not-lent")
async def test_a_recipe_naming_a_profile_not_lent_is_refused_and_moves_nothing(w, tmp_path):
    kit = w.kit()
    text = tag_recipe(w.site.port, "tagged").replace("hosts:", "profile: bank\nhosts:")
    with pytest.raises(ToolError) as refused:
        await build_recipe(kit, book_with(tmp_path, text)).run(ARGS)
    said = r.RECIPE_PROFILE_NOT.format(name="tagged", profile="bank", granted="site")
    assert said in str(refused.value)
    assert kit.key() == "coach"
