"""The ways a harness shapes the browser: its words, its approvals and its places."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from agent_browser import texts
from agent_browser.gate import DenyGate, call, reason_to_ask
from agent_browser.ports import HomePlaces, JsonLinesEvents, NoEgress, inside_workspace
from agent_browser.texts import common
from agent_browser.tool import Tool, ToolError


async def ran(args: dict) -> str:
    return "ran"


def test_a_source_that_lacks_a_word_is_refused_whole():
    before = common.TOOL_FAILED
    with pytest.raises(ValueError, match="common lacks"):
        texts.use(common=SimpleNamespace(TOOL_FAILED="x"))
    assert common.TOOL_FAILED == before
    with pytest.raises(ValueError, match="no such group"):
        texts.use(nothing=common)


def test_words_taken_from_a_source_are_read_where_they_are_said(monkeypatch):
    words = {n: getattr(common, n) for n in texts.names(common)}
    for name in words:
        monkeypatch.setattr(common, name, words[name])  # put back after the test
    texts.use(common=SimpleNamespace(**{**words, "WORKSPACE_ESCAPE": "out!"}))
    with pytest.raises(ToolError, match="out!"):
        inside_workspace(Path("/tmp"), "../etc")


def test_every_group_holds_words():
    assert all(texts.names(group) for group in texts.GROUPS.values())


def test_a_path_is_held_to_the_workspace(tmp_path):
    assert inside_workspace(tmp_path, "a/b.txt") == tmp_path.resolve() / "a" / "b.txt"
    assert inside_workspace(tmp_path, str(tmp_path / "c")) == tmp_path.resolve() / "c"
    for path in ("../x", "/etc/passwd", "a/../../x"):
        with pytest.raises(ToolError):
            inside_workspace(tmp_path, path)


async def test_the_deny_gate_refuses_what_would_ask_and_runs_the_rest():
    plain = Tool("look", "", {}, ran)
    changes = Tool("change", "", {}, ran, requires_approval=True)
    routine = Tool("go", "", {}, ran, requires_approval=True, allow_when=lambda a: a.get("ok"))
    asks = Tool("ask", "", {}, ran, ask_when=lambda a: "why not")
    assert await call(plain, {}, DenyGate()) == "ran"
    assert await call(routine, {"ok": True}, DenyGate()) == "ran"
    for tool, args in ((changes, {}), (routine, {}), (asks, {})):
        assert reason_to_ask(tool, args)
        with pytest.raises(ToolError, match="must approve"):
            await call(tool, args, DenyGate())


def test_a_tool_says_it_comes_with_the_browser():
    assert Tool("look", "d", {}, ran).to_dict()["with_browser"] is True


def test_home_places_sit_under_one_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_BROWSER_HOME", str(tmp_path))
    places = HomePlaces.default()
    assert (places.profiles, places.recipes, places.maps) == (
        tmp_path / "profiles",
        tmp_path / "recipes",
        tmp_path / "maps",
    )


def test_events_are_one_json_object_a_line(tmp_path):
    log = JsonLinesEvents(tmp_path / "runs" / "events.jsonl")
    log.emit("navigate", host="example.org")
    log.emit("refused", host="10.0.0.1")
    lines = [json.loads(x) for x in log.path.read_text().splitlines()]
    assert [(x["kind"], x["host"]) for x in lines] == [
        ("navigate", "example.org"),
        ("refused", "10.0.0.1"),
    ]
    NoEgress().count("example.org")
