"""Named profiles on a real browser: a page of a profile's host opens on that profile for an
agent granted it, the profile opens no other host, one agent holds it at a time, and a
profile a person drives serves no agent meanwhile."""

from __future__ import annotations

import pytest
import pytest_asyncio
from agent_browser.navigate import build_navigate
from agent_browser.profiles import HOLD_SECONDS, Profile, Profiles
from agent_browser.tools_read import build_tabs

from my_agent_crew import texts_browser_live as v
from my_agent_crew.agent.turn_context import reading_as
from my_agent_crew.tools.registry import ToolError
from tests.browser_servers import Clock
from tests.browser_tools import world

pytestmark = pytest.mark.asyncio(loop_scope="module")

PAGES = {"/": "<title>Ngân hàng</title><a href='/'>Trang</a>"}
BANK = Profile("bank", ("localhost",), ("coach", "scout"))


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def w(tmp_path_factory):
    clock = Clock()
    async with world(
        tmp_path_factory.mktemp("profiles"), PAGES, profiles=Profiles([BANK]), clock=clock
    ) as made:
        made.clock = clock
        yield made


def bank(w):
    return w.site.url("/", host="localhost")


async def test_a_page_of_a_profile_host_opens_on_that_profile(w):
    with reading_as("pr-open"):
        kit = w.kit()
        go = build_navigate(kit)
        await go.run({"url": bank(w)})
        assert kit.key() == "@bank"
        named = w.pool.running("@bank")
        assert named.tabs.of("pr-open") and named.holder == "coach"
        assert (w.pool.root / "profiles" / "bank").is_dir()
        listed = await build_tabs(kit).run({})
        assert "t1" in listed

        await go.run({"url": w.site.url("/")})  # 127.0.0.1 is no host of the profile
        assert kit.key() == "coach" and w.pool.running("coach").tabs.of("pr-open")

    with reading_as("pr-other"):
        other = w.kit("other")
        await build_navigate(other).run({"url": bank(w)})
        assert other.key() == "other"  # not granted: its own profile, as before


async def test_a_named_profile_opens_no_page_of_another_host(w):
    named = w.pool.running("@bank") or await w.pool.session("@bank")
    page, own = await named.context.new_page(), await named.context.new_page()
    try:
        since = len(w.site.seen)
        refused = await page.goto(w.site.url("/"))
        assert w.site.seen[since:] == []  # the site was never asked
        assert refused.status == 403 and await page.title() == v.CONFINED_TITLE
        said = v.CONFINED.format(profile="bank", host="127.0.0.1", hosts="localhost")
        assert await page.inner_text("p") == said
        assert (await own.goto(bank(w))).status == 200
    finally:
        await page.close()
        await own.close()


async def test_another_agent_waits_until_the_holder_left_the_profile(w):
    with reading_as("pr-busy"):
        coach = build_navigate(w.kit())
        await coach.run({"url": bank(w)})
        with pytest.raises(ToolError) as busy:
            await build_navigate(w.kit("scout")).run({"url": bank(w)})
        assert str(busy.value) == v.BUSY.format(profile="bank", holder="coach")

        w.clock.now += HOLD_SECONDS + 1
        await build_navigate(w.kit("scout")).run({"url": bank(w)})
        named = w.pool.running("@bank")
        assert named.holder == "scout"
        assert [t.owner for t in named.tabs.all()] == ["pr-busy"]  # coach's tabs closed


async def test_a_profile_a_person_drives_serves_no_agent(w):
    w.pool.held["@bank"] = w.clock() + 60
    try:
        with reading_as("pr-held"), pytest.raises(ToolError) as held:
            await build_navigate(w.kit("scout")).run({"url": bank(w)})
        assert str(held.value) == v.HELD
        assert w.pool.running("@bank") is not None  # the person's browser stays up
        assert "@bank" not in await w.pool.reap()
    finally:
        del w.pool.held["@bank"]
