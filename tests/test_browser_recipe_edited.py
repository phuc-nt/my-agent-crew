"""A broken recipe whose file was changed by hand (a pull of the home, an editor) is a new
version: it runs again, and only two failures of that version break it again."""

from __future__ import annotations

import pytest
import pytest_asyncio
from agent_browser.recipe_store import RecipeBook
from agent_browser.tools_recipe import build_recipe

from my_agent_crew import texts_browser_recipes as r
from my_agent_crew.tools.registry import ToolError
from tests.browser_recipe_site import pages, tag_recipe
from tests.browser_tools import talking, world

ASYNC = pytest.mark.asyncio(loop_scope="module")


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def w(tmp_path_factory):
    async with world(tmp_path_factory.mktemp("edited"), pages()) as made:
        yield made


@ASYNC
@talking("edited-1")
async def test_a_broken_recipe_fixed_by_hand_runs_again(w, tmp_path):
    book = RecipeBook(tmp_path / "own", tmp_path / "state", tmp_path / "shared", tmp_path / "ss")
    book.own.mkdir(parents=True)
    path, tool = book.own / "away.yaml", build_recipe(w.kit(), book)
    good = tag_recipe(w.site.port, "away")
    args = {"name": "away", "params": {"tag": "life"}}
    left = r.STEP_LEFT_HOSTS.format(host="localhost")

    path.write_text(good.replace("/tag/{{tag}}/", "/away?t={{tag}}"))
    for _ in range(2):
        with pytest.raises(ToolError):
            await tool.run(args)
    assert book.record("own", "away")["status"] == "broken"

    # Changed by hand but still wrong: it runs, fails at its step, and is not broken yet.
    path.write_text(good.replace("/tag/{{tag}}/", "/away?u={{tag}}"))
    with pytest.raises(ToolError) as error:
        await tool.run(args)
    assert left in str(error.value) and "đang hỏng" not in str(error.value)
    assert book.record("own", "away")["status"] != "broken"

    path.write_text(good)
    assert "Life is short — Seneca" in await tool.run(args)
    assert book.record("own", "away")["status"] == "ok"
