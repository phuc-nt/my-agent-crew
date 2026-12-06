"""Where an agent's browser may still be signed in, as its browser card is told: by host and
the moment it runs out, never what a cookie says; asked of the browser while it is up, read
from what it wrote as it last closed after. Real Chromium, reaching one local server."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest_asyncio
from agent_browser.kit import NAVIGATE
from agent_browser.logins import FILE, TOLD, read

from my_agent_crew.config_browser import browser_root
from tests.test_browser_routes import Crew, serving

SECRETS = ("phien", "bi-mat-123")
# How a site keeps a person signed in: a cookie no script reads, that outlasts the browser.
SIGNS_IN = (
    200,
    {
        "set-cookie": "phien=bi-mat-123; Max-Age=3600; HttpOnly; SameSite=Lax; Path=/",
        "cache-control": "no-store",
    },
    "<title>Đã vào</title>ok",
)


@pytest_asyncio.fixture
async def crew(tmp_path: Path, monkeypatch) -> AsyncIterator[Crew]:
    agents = {"coach": "browser: act\n", "reader": "browser: read\n", "plain": "description: x\n"}
    async with serving(tmp_path, monkeypatch, **agents) as made:
        made.site.pages["/vao"] = lambda site: SIGNS_IN
        yield made


async def signed_in(crew: Crew, agent_id: str) -> None:
    """The agent's browser goes to the page that signs it in, and holds what it was given."""
    await crew.call(agent_id, NAVIGATE, "conv-1", url=crew.site.url("/vao"))
    context = crew.pool.running(agent_id).context
    async with asyncio.timeout(10):
        while not await read(context):
            await asyncio.sleep(0.02)


async def stop(crew: Crew, agent_id: str) -> dict[str, Any]:
    return (await crew.client.post(f"/api/agents/{agent_id}/browser/stop")).json()


async def test_where_the_browser_may_be_signed_in_is_told_by_host_and_moment_and_nothing_more(
    crew: Crew,
):
    # Of a profile no browser ever closed on nothing is known, and nothing is made up.
    assert (await crew.told("coach"))["logins"] is None
    before = time.time()
    await signed_in(crew, "coach")

    # Asked of the browser while it is up.
    reply = await crew.client.get("/api/agents/coach/browser")
    (held,) = reply.json()["logins"]
    assert held.keys() == {"host", "until"} and held["host"] == "127.0.0.1"
    assert held["until"].endswith("+00:00")
    assert before + 3_590 < datetime.fromisoformat(held["until"]).timestamp() < time.time() + 3_610
    # Read from what was written as it closed.
    assert await stop(crew, "coach") == {"stopped": True}
    closed = await crew.client.get("/api/agents/coach/browser")
    assert (closed.json()["running"], closed.json()["logins"]) == (False, [held])
    # And asked again once a call has started it, signed in as it was left.
    await crew.call("coach", NAVIGATE, "conv-1", url=crew.site.url("/"))
    running = await crew.client.get("/api/agents/coach/browser")
    assert (running.json()["running"], running.json()["logins"]) == (True, [held])
    assert "phien=bi-mat-123" in crew.site.heads[-1]["cookie"]

    # What signs the person in is in none of it: not the name of the cookie, not what it says.
    written = (browser_root(crew.home) / "coach" / FILE).read_text()
    for text in (reply.text, closed.text, running.text, written):
        assert not [secret for secret in SECRETS if secret in text]
    # Another agent's profile is another browser's: it is signed in nowhere.
    assert (await crew.told("reader"))["logins"] is None


async def test_the_hosts_a_long_list_leaves_out_are_told_as_a_number_beside_it(crew: Crew):
    # Nothing is known of the profile yet, so nothing was left out of it either.
    assert (await crew.told("coach"))["logins_more"] == 0
    later, profile = time.time() + 3_600, browser_root(crew.home) / "coach"
    held = {f"h{n:03}.example": later for n in range(TOLD + 7)} | {"a-ran-out.example": 1.0}
    profile.mkdir(parents=True, exist_ok=True)
    (profile / FILE).write_text(json.dumps({"hosts": held}))

    told = await crew.told("coach")

    # The first by name, as before, and how many more hold something.
    assert [row["host"] for row in told["logins"]] == sorted(held)[1 : TOLD + 1]
    assert told["logins_more"] == 7
    # A list that was not cut leaves none out.
    few = dict(sorted(held.items())[: TOLD + 1])
    (profile / FILE).write_text(json.dumps({"hosts": few}))
    told = await crew.told("coach")
    assert (len(told["logins"]), told["logins_more"]) == (TOLD, 0)
    # An agent that has no browser has no list, and nothing left out of it.
    told = await crew.told("plain")
    assert (told["logins"], told["logins_more"]) == (None, 0)


async def test_an_agent_with_hosts_of_its_own_is_told_of_each_of_them_signed_in_or_not(
    tmp_path: Path, monkeypatch
):
    own = "browser: act\nbrowser_hosts: ['127.0.0.1', shop.example, '*.pay.example']\n"
    async with serving(tmp_path, monkeypatch, shop=own) as c:
        c.site.pages["/vao"] = lambda site: SIGNS_IN
        assert (await c.told("shop"))["logins"] is None
        await signed_in(c, "shop")

        for up in (True, False):
            here, *others = (await c.told("shop"))["logins"]

            assert here["host"] == "127.0.0.1" and here["until"] is not None, up
            assert others == [
                {"host": "shop.example", "until": None},
                {"host": "*.pay.example", "until": None},
            ]
            assert await stop(c, "shop") == {"stopped": up}
