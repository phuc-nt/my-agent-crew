"""A Live View as the server holds it: the owner opens an agent's profile, sees it as
pictures, types into it, extends it and lets it go, while the agent's own tools wait. What
the owner types reaches the page and nothing else: no log line, no event. Real Chromium."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from agent_browser.kit import NAVIGATE

from my_agent_crew import texts_browser_live as said
from my_agent_crew.tools.registry import ToolError
from tests import test_browser_routes
from tests.test_browser_routes import PAGES, Crew, serving, until

SECRET = "mat-khau-9137"
FORM = '<title>Đăng nhập</title><input id="o" style="width:600px;height:200px" autofocus>'
MINUTE_MS = 60_000


@pytest_asyncio.fixture
async def crew(tmp_path: Path, monkeypatch) -> AsyncIterator[Crew]:
    monkeypatch.setattr(test_browser_routes, "PAGES", {**PAGES, "/form": FORM})
    agents = {"coach": "browser: act\n", "plain": "description: x\n"}
    async with serving(tmp_path, monkeypatch, **agents) as made:
        yield made


async def open_live(crew: Crew, url: str = "") -> int:
    body = {"url": crew.site.url(url)} if url else {}
    reply = await crew.client.post("/api/browser/profiles/coach/live", json=body)
    assert reply.status_code == 200, reply.text
    return reply.json()["until"]


async def test_the_owner_types_into_the_page_and_nothing_else_hears_it(crew: Crew, caplog):
    caplog.set_level(logging.DEBUG)
    until_ms = await open_live(crew, "/form")
    view = crew.rt.browsers.live.views["coach"]

    held = (await crew.client.get("/api/browser/held")).json()["held"]
    assert held == [{"profile": "coach", "agent": "coach", "until": until_ms}]
    # A click in the box, then the words, as the page's pointer and text box send them.
    click = {"kind": "mouse", "type": "click", "x": 0.1, "y": 0.1}
    for body in (click, {"kind": "text", "text": SECRET}):
        reply = await crew.client.post("/api/browser/profiles/coach/live/input", json=body)
        assert reply.status_code == 204, reply.text

    typed = await view.page.evaluate("document.getElementById('o').value")
    assert typed == SECRET
    assert SECRET not in caplog.text
    assert "live_start" in caplog.text


async def test_the_agents_tools_wait_while_the_owner_holds_the_profile(crew: Crew):
    await crew.call("coach", NAVIGATE, "c1", url=crew.site.url("/"))
    await open_live(crew)

    with pytest.raises(ToolError) as refused:
        await crew.call("coach", NAVIGATE, "c1", url=crew.site.url("/don"))
    assert str(refused.value) == said.HELD

    reply = await crew.client.post("/api/browser/profiles/coach/live/done")
    assert reply.json() == {"done": True}
    assert (await crew.client.get("/api/browser/held")).json()["held"] == []
    assert crew.rt.browsers.live.pool.running("coach") is not None  # the agent's tab is kept
    assert "Đơn của tôi" in await crew.call("coach", NAVIGATE, "c1", url=crew.site.url("/don"))


async def test_a_sign_in_with_no_agent_tab_open_stops_the_browser_so_it_is_on_disk(crew: Crew):
    await open_live(crew, "/form")
    pool = crew.rt.browsers.live.pool
    assert pool.running("coach") is not None

    reply = await crew.client.post("/api/browser/profiles/coach/live/done")
    assert reply.json() == {"done": True} and pool.running("coach") is None
    assert "Cửa hàng" in await crew.call("coach", NAVIGATE, "c1", url=crew.site.url("/"))


async def test_the_viewer_is_sent_the_state_pictures_and_the_end(crew: Crew):
    await open_live(crew, "/form")
    live = crew.rt.browsers.live

    watching = asyncio.ensure_future(crew.client.get("/api/browser/profiles/coach/live/frames"))
    await until(lambda: live.views["coach"].viewers and live.views["coach"].frame)
    await crew.client.post("/api/browser/profiles/coach/live/done")
    stream = (await asyncio.wait_for(watching, 10)).text

    events = [line.removeprefix("event: ") for line in stream.splitlines() if line[:6] == "event:"]
    assert events[0] == "state" and events[-1] == "end" and "frame" in events
    frame = live_frame(stream)
    assert frame["w"] > 0 and frame["h"] > 0 and frame["jpeg"].startswith("/9j/")


def live_frame(stream: str) -> dict:

    lines = stream.splitlines()
    at = lines.index("event: frame")
    return json.loads(lines[at + 1].removeprefix("data: "))


async def test_extend_adds_its_minutes_up_to_the_most_and_time_ends_it(crew: Crew):
    first = await open_live(crew)

    extended = (await crew.client.post("/api/browser/profiles/coach/live/extend")).json()
    assert extended["until"] - first == 15 * MINUTE_MS
    for _ in range(5):
        last = (await crew.client.post("/api/browser/profiles/coach/live/extend")).json()
    assert last["until"] - first == 45 * MINUTE_MS  # an hour from the start, at most

    crew.clock.now += 61 * 60
    assert (await crew.client.get("/api/browser/held")).json()["held"] == []
    body = {"kind": "text", "text": "x"}
    reply = await crew.client.post("/api/browser/profiles/coach/live/input", json=body)
    assert reply.status_code == 404 and reply.json()["error"] == "NotLive"
    assert "Cửa hàng" in await crew.call("coach", NAVIGATE, "c1", url=crew.site.url("/"))


async def test_a_profile_nobody_has_or_a_bad_input_is_refused(crew: Crew):
    for name in ("plain", "ghost"):
        reply = await crew.client.post(f"/api/browser/profiles/{name}/live", json={})
        assert reply.status_code == 404 and reply.json()["error"] == "NoSuchProfile", name
    reply = await crew.client.post("/api/browser/profiles/coach/live/done")
    assert reply.json() == {"done": False}
    await open_live(crew)
    for bad in ({"kind": "paste"}, {"kind": "text", "text": "x" * 2001}, []):
        reply = await crew.client.post("/api/browser/profiles/coach/live/input", json=bad)
        assert reply.status_code == 400, bad
    page = await crew.client.get("/api/browser/profiles/coach/live")
    assert page.status_code == 200 and "live.js" in page.text
    script = await crew.client.get("/api/browser/live.js")
    assert script.status_code == 200 and "EventSource" in script.text
