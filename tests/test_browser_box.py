"""The session box hands a fresh browser the session cookies it dropped when it stopped,
and what the site set while it was down; it leaves alone what the browser still holds."""

from __future__ import annotations

import asyncio

from agent_browser.api_box import Box, given_to


class Context:
    def __init__(self, cookies: list[dict]) -> None:
        self.held = list(cookies)
        self.added: list[dict] = []

    async def cookies(self) -> list[dict]:
        return list(self.held)

    async def add_cookies(self, cookies: list[dict]) -> None:
        self.added += cookies
        self.held += cookies


class Session:
    def __init__(self, cookies: list[dict]) -> None:
        self.context = Context(cookies)


def cookie(name: str, value: str, expires: float = -1) -> dict:
    return {"name": name, "value": value, "domain": ".site.test", "path": "/", "expires": expires}


def test_a_restarted_browser_gets_back_the_session_cookies_it_dropped(tmp_path):
    box = Box(tmp_path / ".box.json")
    box.write([cookie("sid", "s1"), cookie("pref", "p1", 4e9), cookie("kept", "k1")], False)
    session = Session([{**cookie("kept", "k2"), "domain": "site.test"}])
    asyncio.run(given_to(box, session))
    assert session.context.added == [cookie("sid", "s1")]
    assert box.read() == {
        "cookies": [cookie("sid", "s1"), cookie("pref", "p1", 4e9), cookie("kept", "k1")],
        "dirty": False,
    }


def test_what_was_set_with_the_browser_down_is_given_whole_once(tmp_path):
    box = Box(tmp_path / ".box.json")
    set_then = [cookie("sid", "s2"), cookie("pref", "p2", 4e9)]
    box.write(set_then, True)
    session = Session([cookie("sid", "s1")])
    asyncio.run(given_to(box, session))
    assert session.context.added == set_then and box.read()["dirty"] is False
    asyncio.run(given_to(box, session))
    assert session.context.added == set_then
