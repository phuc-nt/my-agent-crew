"""A browser of the crew does not say it is headless: Goodreads answers one that does with an
empty page. The user agent is the installed Chromium's own, asked once for each channel, of a
browser started with the same proxy and switches as the one it is for."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from agent_browser import ua as ua_module
from agent_browser.launch import launch
from agent_browser.ua import user_agent

from tests.browser_servers import FakeBrowser, Recorder, browsers

PROXY = {"server": "http://127.0.0.1:9"}


class Asked:
    """A driver's Chromium that counts the browsers started to be asked."""

    def __init__(self) -> None:
        self.started: list[dict] = []
        self.made: list[FakeBrowser] = []

    async def launch(self, **options) -> FakeBrowser:
        self.started.append(options)
        self.made.append(FakeBrowser())
        return self.made[-1]


@pytest.fixture(autouse=True)
def asked_afresh(monkeypatch):
    monkeypatch.setattr(ua_module, "_KNOWN", {})


async def test_the_user_agent_is_chromiums_own_without_headless_and_asked_once_a_channel():
    chromium = Asked()

    first = await user_agent(chromium, channel="chromium", headless=True, proxy=PROXY)
    again = await user_agent(chromium, channel="chromium", headless=True, proxy=PROXY)
    other = await user_agent(chromium, channel="chrome", headless=True, proxy=PROXY)

    assert first == again == other == FakeBrowser.GIVEN.replace("HeadlessChrome/", "Chrome/")
    assert "Headless" not in first and "Chrome/153.0.0.0" in first
    assert [s["channel"] for s in chromium.started] == ["chromium", "chrome"]
    assert chromium.started[0]["proxy"] is PROXY and all(b.closed for b in chromium.made)


async def test_the_browser_asked_is_started_like_the_one_it_is_for(tmp_path):
    class Both(Asked):
        async def launch_persistent_context(self, profile: str, **options):
            self.persistent = options
            return SimpleNamespace(set_default_timeout=id, set_default_navigation_timeout=id)

    chromium = Both()
    await launch(SimpleNamespace(chromium=chromium), tmp_path / "coach", "chromium", PROXY)

    probe, used = chromium.started[0], chromium.persistent
    assert probe == {k: used[k] for k in probe}, "the same proxy, switches and channel"
    assert used["user_agent"] == FakeBrowser.GIVEN.replace("HeadlessChrome/", "Chrome/")


async def test_a_site_and_its_pages_see_a_browser_that_does_not_say_headless(tmp_path):
    async with Recorder() as site, browsers(tmp_path / "browser", site) as pool:
        tab = await (await pool.session("coach")).tabs.open("c1")
        await tab.page.goto(f"http://127.0.0.1:{site.port}/")
        said = await tab.page.evaluate("navigator.userAgent")

    sent = site.received.decode("latin-1")
    header = next(line for line in sent.split("\r\n") if line.lower().startswith("user-agent:"))
    assert "Chrome/" in said and "Headless" not in said
    assert header.split(":", 1)[1].strip() == said
