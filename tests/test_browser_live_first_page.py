"""Where a Live View starts: on a named profile with nothing open, the profile's first host
rather than a blank page; and a link that names a page is sent there even when a view is
already open, through the Open button, since only it carries the page."""

from __future__ import annotations

from pathlib import Path

from agent_browser import live as live_module
from agent_browser.live import LiveViews, first_page
from agent_browser.profiles import Profile, Profiles

from tests.browser_servers import Clock
from tests.browser_tools import world

PAGES = {"/": "<title>Tin</title>", "/khac": "<title>Khác</title>"}
NEWS = Profile("news", ("*.news.example", "news.example", "localhost"), ("coach",))
SCRIPT = Path(live_module.__file__).with_name("live.js")


def test_the_first_page_is_the_first_host_that_is_no_wildcard():
    assert first_page(NEWS) == "https://news.example/"
    assert first_page(Profile("w", ("*.only.example",), ("coach",))) is None
    assert first_page(None) is None  # an agent's own profile has no hosts of its own


async def test_a_view_on_a_profile_with_no_tab_opens_its_first_host(tmp_path, monkeypatch):
    async with world(tmp_path, PAGES, profiles=Profiles([NEWS]), clock=Clock()) as w:
        home = w.site.url("/", host="localhost")
        monkeypatch.setattr(live_module, "first_page", lambda p: home if p else None)
        live = LiveViews(w.pool)
        try:
            await live.start("news")
            assert await live.views["@news"].page.title() == "Tin"
            await live.start("news", w.site.url("/khac", host="localhost"))  # already open
            assert await live.views["@news"].page.title() == "Khác"
        finally:
            await live.done("news")


def test_the_page_does_not_just_watch_a_held_view_when_its_link_names_a_page():
    script = SCRIPT.read_text(encoding="utf-8")
    assert "if (!wanted() && (d.held || []).some(" in script
