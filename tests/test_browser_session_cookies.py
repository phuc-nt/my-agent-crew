"""A sign-in kept by a session cookie (one with no expiry) outlasts the browser's restarts:
the browser that closes writes it beside its profile, the next one on that profile gets it
back, and one the site set again since is not overwritten."""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any

from agent_browser.session_cookies import FILE, given_back, keep

from my_agent_crew.config_browser import profile_dir
from tests.browser_servers import Site, browsers

SIGNS_IN = {
    "/": lambda site: (
        200,
        {
            # No Max-Age, no Expires: the browser drops it when it stops.
            "set-cookie": "sid=dang-nhap-1; HttpOnly; SameSite=Lax; Path=/",
            "cache-control": "no-store",
        },
        "<title>Đã vào</title>ok",
    )
}


def session_cookie(value: str, **own: Any) -> dict[str, Any]:
    made = {"name": "sid", "value": value, "domain": "127.0.0.1", "path": "/", "expires": -1}
    return made | {"httpOnly": True, "secure": False, "sameSite": "Lax"} | own


class Context:
    def __init__(self, cookies: list[dict[str, Any]] | Exception) -> None:
        self.held, self.added = cookies, []

    async def cookies(self) -> list[dict[str, Any]]:
        if isinstance(self.held, Exception):
            raise self.held
        await asyncio.sleep(0)
        return self.held

    async def add_cookies(self, cookies: list[dict[str, Any]]) -> None:
        self.added.extend(cookies)


async def test_a_session_sign_in_outlasts_a_restart_of_the_browser(tmp_path):
    site = Site(SIGNS_IN)
    try:
        async with browsers(tmp_path, site) as pool:
            profile = profile_dir(pool.root, "coach")
            page = await (await pool.session("coach")).context.new_page()
            await page.goto(site.url("/"))
            assert await pool.stop("coach") is True

            assert os.stat(profile / FILE).st_mode & 0o777 == 0o600
            again = await pool.session("coach")
            held = {c["name"]: c["value"] for c in await again.context.cookies()}
            assert held == {"sid": "dang-nhap-1"}
    finally:
        site.close()


async def test_only_session_cookies_are_kept_and_one_set_again_since_stays(tmp_path):
    lasting = session_cookie("con-han", name="theme", expires=2_000_000_000)
    await keep(Context([session_cookie("cu"), lasting]), tmp_path)
    kept = json.loads((tmp_path / FILE).read_text())["cookies"]
    assert [c["name"] for c in kept] == ["sid"]

    fresh = Context([])
    assert await given_back(fresh, tmp_path) == 1 and fresh.added[0]["value"] == "cu"
    # The site signed the person in again since: what the browser has wins.
    set_again = Context([session_cookie("moi")])
    assert await given_back(set_again, tmp_path) == 0 and set_again.added == []


async def test_a_browser_that_will_not_say_leaves_what_was_kept(tmp_path):
    await keep(Context([session_cookie("cu")]), tmp_path)
    await keep(Context(RuntimeError("gone")), tmp_path)
    assert json.loads((tmp_path / FILE).read_text())["cookies"][0]["value"] == "cu"
    await keep(Context([session_cookie("x")]), None)  # no profile: nothing is written
    (tmp_path / FILE).write_text("not json")
    assert await given_back(Context([]), tmp_path) == 0
