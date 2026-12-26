"""A broken recipe is not lost for good: it is tried again after a rest, and a page the site
did not give is no failure of the recipe."""

from __future__ import annotations

import pytest
import pytest_asyncio
from agent_browser.recipe_store import REST_HOURS, RecipeBook
from agent_browser.tools_recipe import build_recipe

from my_agent_crew import texts_browser as t
from my_agent_crew.tools.registry import ToolError
from tests.browser_recipe_site import pages, tag_page, tag_recipe
from tests.browser_servers import Site
from tests.browser_tools import talking, world

ASYNC = pytest.mark.asyncio(loop_scope="module")
ARGS = {"name": "flaky", "params": {"tag": "love"}}
ANSWER: dict[str, tuple[int, str]] = {}
GOOD = (200, tag_page("love"))


class Heard:
    def __init__(self) -> None:
        self.kinds: list[str] = []

    def emit(self, kind: str, **_fields) -> None:
        self.kinds.append(kind)


def flaky(_site):
    status, body = ANSWER["now"]
    return status, {}, body


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def w(tmp_path_factory):
    async with world(tmp_path_factory.mktemp("retry"), {**pages(), "/flaky": flaky}) as made:
        yield made


@pytest.fixture
def book(tmp_path) -> RecipeBook:
    return RecipeBook(tmp_path / "own", tmp_path / "state", tmp_path / "shared", tmp_path / "ss")


def keep(book: RecipeBook, port: int) -> None:
    text = tag_recipe(port, "flaky").replace("/tag/{{tag}}/", "/flaky?t={{tag}}")
    text = text.replace('name: "Viewing tag: {{tag}}"', 'name: "Viewing tag: {{tag}}", seconds: 0')
    assert "/flaky?" in text and "seconds: 0" in text
    book.own.mkdir(parents=True)
    (book.own / "flaky.yaml").write_text(text)


def rested(book: RecipeBook, hours: float) -> None:
    record = book.record("own", "flaky")
    record["last_broken"] -= hours * 3600
    book.keep("own", "flaky", record)


async def fails(tool, w) -> bool:
    """The call fails; whether it opened the site."""
    seen = len(w.site.seen)
    with pytest.raises(ToolError):
        await tool.run(ARGS)
    return len(w.site.seen) > seen


@ASYNC
@talking("retry-1")
async def test_a_broken_recipe_is_tried_again_after_its_rest(w, book):
    keep(book, w.site.port)
    heard = Heard()
    tool = build_recipe(w.kit(), book, heard)
    ANSWER["now"] = (200, "<h1>Something else</h1>")
    assert await fails(tool, w) and await fails(tool, w)
    assert book.record("own", "flaky")["status"] == "broken"
    assert not await fails(tool, w)
    rested(book, REST_HOURS - 1)
    assert not await fails(tool, w)

    # Rested and still wrong: one try, then another rest, and nobody is told a second time.
    rested(book, 1)
    assert await fails(tool, w) and not await fails(tool, w)
    assert heard.kinds == ["recipe_broken"]

    rested(book, REST_HOURS)
    ANSWER["now"] = GOOD
    assert "Love is patient" in await tool.run(ARGS)
    record = book.record("own", "flaky")
    assert record["status"] == "ok" and record["fails"] == 0


@ASYNC
@talking("retry-2")
@pytest.mark.parametrize("answer", [(503, ""), (503, "<h1>Down</h1>"), (429, "<h1>Slow</h1>")])
async def test_a_page_the_site_did_not_give_does_not_break_the_recipe(w, book, answer):
    keep(book, w.site.port)
    tool = build_recipe(w.kit(), book)
    ANSWER["now"] = answer
    for _ in range(3):
        assert await fails(tool, w)
    record = book.record("own", "flaky")
    assert record["status"] == "new" and record["fails"] == 0
    assert record["rungs"]["1"]["runs"] == 3 and record["rungs"]["1"]["ok"] == 0
    ANSWER["now"] = GOOD
    assert "Love is patient" in await tool.run(ARGS)


@ASYNC
@talking("retry-3")
async def test_a_site_that_cannot_be_reached_does_not_break_the_recipe(w, book):
    dead = Site()
    dead.close()
    w.ports.add(dead.port)
    keep(book, dead.port)
    tool = build_recipe(w.kit(), book)
    for _ in range(3):
        with pytest.raises(ToolError) as error:
            await tool.run(ARGS)
        assert t.NAV_UNREACHABLE in str(error.value)
    assert book.record("own", "flaky")["status"] == "new"
