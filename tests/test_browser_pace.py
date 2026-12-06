"""`browser_min_interval`: a host it names gets a recipe run at most once in its minutes,
counted from when a run starts; hosts it does not name are never held back."""

from __future__ import annotations

from pathlib import Path

import pytest
import pytest_asyncio
from agent_browser.pace import paced, too_soon, visited
from agent_browser.recipe_store import RecipeBook
from agent_browser.tools_recipe import build_recipe

from my_agent_crew.config import load_settings
from my_agent_crew.tools.registry import ToolError
from tests.browser_recipe_site import pages, scroll_recipe
from tests.browser_tools import talking, world
from tests.test_browser_recipes import keep

ASYNC = pytest.mark.asyncio(loop_scope="module")
HOUR = (("127.0.0.1", 60),)


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def w(tmp_path_factory):
    async with world(tmp_path_factory.mktemp("pace"), pages()) as made:
        yield made


@pytest.fixture
def book(tmp_path) -> RecipeBook:
    return RecipeBook(tmp_path / "own", tmp_path / "state", tmp_path / "shared", tmp_path / "ss")


def test_a_host_is_paced_by_the_longest_interval_that_names_it():
    paces = (("*.shop.example", 30), ("www.shop.example", 90), ("news.example", 5))
    hosts = ("www.shop.example", "*.cdn.example", "notshop.example")
    assert paced(paces, hosts) == {"www.shop.example": 90}
    assert paced((), hosts) == {}


def test_a_visit_holds_its_host_for_the_minutes_and_no_longer(tmp_path: Path):
    intervals = {"www.shop.example": 90}
    assert too_soon(tmp_path, intervals, 1000.0) is None
    visited(tmp_path, intervals, 1000.0)
    assert too_soon(tmp_path, intervals, 1000.0 + 60) == ("www.shop.example", 90, 89)
    assert too_soon(tmp_path, intervals, 1000.0 + 90 * 60) is None
    assert too_soon(tmp_path, {"other.example": 90}, 1000.0 + 60) is None


@pytest.mark.parametrize(
    ("line", "env", "said"),
    [
        ("browser_min_interval: {goodreads.com: 0}", None, "whole minutes >= 1"),
        ("browser_min_interval: {goodreads.com: '5'}", None, "whole minutes >= 1"),
        ("browser_min_interval: [goodreads.com]", None, "maps a host to minutes"),
        ("", "goodreads.com=5", "is not JSON"),
    ],
)
def test_an_interval_that_is_not_whole_minutes_stops_the_start(tmp_path, line, env, said):
    (tmp_path / "config.yaml").write_text(line + "\n", encoding="utf-8")
    home = {"MY_AGENT_HOME": str(tmp_path)}
    with pytest.raises(ValueError, match=said):
        load_settings(env=home | ({"MY_AGENT_BROWSER_MIN_INTERVAL": env} if env else {}))


def test_the_file_paces_hosts_and_the_environment_replaces_it(tmp_path: Path):
    home = {"MY_AGENT_HOME": str(tmp_path)}
    (tmp_path / "config.yaml").write_text(
        "browser_min_interval: {Goodreads.com: 120, '*.shop.example': 30}\n", encoding="utf-8"
    )
    assert load_settings(env=home).browser.paces == (("*.shop.example", 30), ("goodreads.com", 120))
    env = home | {"MY_AGENT_BROWSER_MIN_INTERVAL": '{"news.example": 5}'}
    assert load_settings(env=env).browser.paces == (("news.example", 5),)


@ASYNC
@talking("pace-1")
async def test_a_second_run_inside_the_interval_is_refused_before_the_browser_goes(w, book):
    keep(book, scroll_recipe(w.site.port))
    tool = build_recipe(w.kit(paces=HOUR), book)
    args = {"name": "scroll-quotes", "params": {"page": "1"}}
    assert "Love is patient" in await tool.run(args)
    since = len(w.site.seen)
    with pytest.raises(ToolError, match="127.0.0.1") as refusal:
        await tool.run(args)
    assert "60" in str(refusal.value) and len(w.site.seen) == since
    assert "Love is patient" in await build_recipe(w.kit(), book).run(args)  # no interval set
