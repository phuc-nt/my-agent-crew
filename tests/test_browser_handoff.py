"""`browser_handoff`: an agent asks the owner to do a step in its browser. In a chat the
turn waits on an approval card that links the Live View, the profile shows as waiting, and
approving means the owner is done; in a job nobody is there, so the call ends with a fix line
naming the profile. Real Chromium."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from pathlib import Path

import pytest_asyncio
from agent_browser.handoff import HANDOFF

from my_agent_crew import texts_browser_live as said
from my_agent_crew.agent.events import ApprovalRequiredEvent
from my_agent_crew.agent.loop import run_turn
from my_agent_crew.agent.resume import resolve_approval
from tests.test_browser_routes import Crew, serving

REASON = "nhập mã OTP gửi về điện thoại"
ASKS = f"/tool {HANDOFF} " + json.dumps({"reason": REASON}, ensure_ascii=False)


@pytest_asyncio.fixture
async def crew(tmp_path: Path, monkeypatch) -> AsyncIterator[Crew]:
    async with serving(tmp_path, monkeypatch, coach="browser: read\n") as made:
        yield made


def conversation(crew: Crew) -> str:
    deps = crew.rt.deps_for("coach")
    return deps.store.create(title="t", autonomous=True, agent_id="coach").id


async def test_in_a_chat_the_owner_is_asked_on_a_card_and_approving_means_done(crew: Crew):
    deps, conv_id = crew.rt.deps_for("coach"), conversation(crew)

    events = [e async for e in run_turn(deps, conv_id, ASKS)]

    [asked] = [e for e in events if isinstance(e, ApprovalRequiredEvent)]
    assert REASON in asked.reason and "/api/browser/profiles/coach/live" in asked.reason
    held = (await crew.client.get("/api/browser/held")).json()
    assert [(w["profile"], w["agent"], w["reason"]) for w in held["waiting"]] == [
        ("coach", "coach", REASON)
    ]

    async for _ in resolve_approval(deps, conv_id, asked.approval_id, approve=True):
        pass

    [result] = [m.message for m in deps.store.history(conv_id) if m.message.role == "tool"]
    assert result.content.startswith(said.HANDOFF_DONE.format(profile="coach"))
    assert "waiting" not in (await crew.client.get("/api/browser/held")).json()


async def test_in_a_job_nobody_is_asked_and_the_call_ends_with_a_fix_line(crew: Crew):
    deps, conv_id = crew.rt.deps_for("coach"), conversation(crew)

    events = [e async for e in run_turn(deps, conv_id, ASKS, source="job:coach/sang")]

    assert not any(isinstance(e, ApprovalRequiredEvent) for e in events)
    [result] = [m.message for m in deps.store.history(conv_id) if m.message.role == "tool"]
    assert "fix: " in result.content and "coach" in result.content and REASON in result.content
