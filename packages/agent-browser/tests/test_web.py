"""The browser's HTTP routes, on fakes of what they reach: the Live View's and the remote
calls', their answers and their refusals, with the paths a platform calls."""

from __future__ import annotations

import pytest
from agent_browser.live import NotLive
from agent_browser.web import Door, app
from starlette.testclient import TestClient

PROFILE = "/api/browser/profiles/bank/live"


class FakeLive:
    def __init__(self) -> None:
        self.inputs: list[dict] = []
        self.live = False

    def held(self) -> list[dict]:
        return [{"profile": "bank", "agent": "coach", "until": 5}] if self.live else []

    async def start(self, name: str, url: str | None) -> int:
        if url == "bad":
            raise ValueError("not an address")
        self.live = True
        return 5

    def _on(self, name: str) -> None:
        if not self.live:
            raise NotLive(name)

    async def input(self, name: str, body: dict) -> None:
        self._on(name)
        self.inputs.append(body)

    def extend(self, name: str) -> int:
        self._on(name)
        return 9

    async def done(self, name: str) -> bool:
        was, self.live = self.live, False
        return was

    async def frames(self, name: str):
        self._on(name)
        yield "state", {"profile": name, "until": 5}
        yield "frame", {"jpeg": "AAAA", "w": 2, "h": 1}
        yield "end", {"profile": name}


class FakeCalls:
    def __init__(self) -> None:
        self.asked: list[tuple] = []

    def tools(self, agent_id: str):
        return [{"name": "browser_text"}] if agent_id == "coach" else None

    async def call(self, agent_id, tool, arguments, *, caller, session):
        self.asked.append((agent_id, tool, arguments, caller, session))
        if tool == "browser_act":
            return 202, {"status": "awaiting_approval", "call_id": "remote_1", "ask": "?"}
        return 200, {"status": "done", "output": "ok"}

    def status(self, agent_id, call_id):
        return {"status": "denied"} if call_id == "remote_1" else None


@pytest.fixture
def made():
    live, calls = FakeLive(), FakeCalls()
    door = Door(live=live, calls=calls, exists=lambda name: name != "ghost")
    door.waiting = lambda: [{"profile": "bank", "agent": "coach"}]
    return TestClient(app(door)), live, calls


def test_a_live_view_is_opened_watched_driven_extended_and_ended(made):
    client, live, _ = made

    assert client.get("/api/browser/held").json()["held"] == []
    assert client.post(PROFILE + "/input", json={"kind": "text"}).status_code == 404
    assert client.post(PROFILE, json={"url": "https://bank.example/"}).json() == {"until": 5}
    held = client.get("/api/browser/held").json()
    assert held["held"][0]["profile"] == "bank" and held["waiting"][0]["agent"] == "coach"
    assert client.post(PROFILE + "/input", json={"kind": "text", "text": "x"}).status_code == 204
    assert live.inputs == [{"kind": "text", "text": "x"}]
    assert client.post(PROFILE + "/extend").json() == {"until": 9}
    stream = client.get(PROFILE + "/frames")
    assert stream.headers["content-type"].startswith("text/event-stream")
    assert stream.text.split("\n\n")[:3] == [
        'event: state\ndata: {"profile": "bank", "until": 5}',
        'event: frame\ndata: {"jpeg": "AAAA", "w": 2, "h": 1}',
        'event: end\ndata: {"profile": "bank"}',
    ]
    assert client.post(PROFILE + "/done").json() == {"done": True}
    assert client.get(PROFILE + "/frames").status_code == 404


def test_the_page_and_its_script_are_served(made):
    client, _, _ = made

    page = client.get(PROFILE)
    assert page.status_code == 200 and "<canvas" in page.text
    assert 'src="/api/browser/live.js"' in page.text
    # Until the view is open (a password may come first) only the way in is shown.
    assert '<span id="controls" hidden>' in page.text and 'id="screen"' in page.text
    assert page.text.index('id="gate"') < page.text.index('id="controls"')
    assert 'id="refused" hidden' in page.text and 'height="720" hidden' in page.text
    # A shown element's own display must not undo `hidden` (the screen is a block).
    assert "[hidden]{display:none!important}" in page.text
    script = client.get("/api/browser/live.js")
    assert script.headers["content-type"].startswith("text/javascript")
    assert "EventSource" in script.text
    # While a cold browser starts, the last try's refusal is not shown and Open waits.
    assert "$('refused').hidden = true;" in script.text
    assert "$('open').disabled = true;" in script.text


def test_a_live_view_is_refused_in_words_a_page_can_show(made):
    client, _, _ = made

    assert client.post("/api/browser/profiles/ghost/live").json()["error"] == "NoSuchProfile"
    bad = client.post(PROFILE, json={"url": "bad"})
    assert bad.status_code == 400 and bad.json()["message"] == "not an address"
    assert client.post(PROFILE, content=b"[1]").status_code == 400
    assert client.post(PROFILE + "/input", content=b"nope").status_code == 400


def test_a_remote_call_names_its_caller_and_is_answered_now_or_later(made):
    client, _, calls = made
    base = "/api/agents/coach/browser"

    assert client.get(base + "/tools").json() == [{"name": "browser_text"}]
    assert client.get("/api/agents/ghost/browser/tools").status_code == 404
    done = client.post(
        base + "/call",
        json={"tool": "browser_text", "arguments": {"tab": "t1"}, "session": "s-1"},
        headers={"x-crew-remote": "laptop script"},
    )
    later = client.post(base + "/call", json={"tool": "browser_act"})

    assert done.status_code == 200 and done.json() == {"status": "done", "output": "ok"}
    assert later.status_code == 202 and later.json()["call_id"] == "remote_1"
    assert calls.asked[0] == ("coach", "browser_text", {"tab": "t1"}, "laptop_script", "s-1")
    assert calls.asked[1][3:] == ("remote", "default")
    assert client.get(base + "/call/remote_1").json() == {"status": "denied"}
    assert client.get(base + "/call/remote_2").status_code == 404
    assert client.get(base + "/call/bad%20id").status_code == 404
    assert client.post(base + "/call", json={"tool": 3}).status_code == 400
    assert client.post(base + "/call", json={"tool": "x", "session": "a b"}).status_code == 400


def test_a_machine_without_a_browser_answers_without_one():
    client = TestClient(app(Door()))

    assert client.get("/api/browser/held").json() == {"held": []}
    assert client.post(PROFILE).status_code == 404
    assert client.get("/api/agents/coach/browser/tools").status_code == 404
