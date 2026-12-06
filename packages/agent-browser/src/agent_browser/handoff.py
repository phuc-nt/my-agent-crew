"""`browser_handoff`: the agent hands its browser to a person for a step only a person can
do (a sign-in, a code, a captcha). The call stops for the person like any approval, with a
link to the Live View of the profile the agent is on; a yes means they are done, a no or no
answer in time refuses it. A run nobody watches (a job) has nobody to hand to: the call ends
with a `fix:` line that names the profile, for the person who reads the job's result."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from weakref import WeakKeyDictionary

from agent_browser.kit import Kit, one_line, schema, text_of
from agent_browser.pool import BrowserPool
from agent_browser.profiles import NAMED
from agent_browser.texts import live as v
from agent_browser.tool import Tool, ToolError

HANDOFF = "browser_handoff"
REASON_CHARS = 300
# How long a hand-off nobody answered is still shown as waiting.
WAITING_SECONDS = 3600.0
_waiting: WeakKeyDictionary[BrowserPool, dict[str, dict[str, Any]]] = WeakKeyDictionary()


def live_link(profile: str) -> str:
    return f"/api/browser/profiles/{profile}/live"


@dataclass(frozen=True)
class Handoff:
    """What the harness says of a call: whether a person is there to answer it (False in a
    job), and where its Live View of a profile opens."""

    attended: Callable[[], bool] = lambda: True
    link: Callable[[str], str] = live_link


def waiting(pool: BrowserPool, wall: Callable[[], float] = time.time) -> list[dict[str, Any]]:
    """The hand-offs not answered yet: {profile, agent, reason, since (epoch ms)}."""
    mine = _waiting.get(pool, {})
    for key, entry in list(mine.items()):
        if wall() * 1000 - entry["since"] > WAITING_SECONDS * 1000:
            del mine[key]
    return list(mine.values())


def build_handoff(kit: Kit, handoff: Handoff) -> Tool:
    def profile() -> str:
        return kit.key().removeprefix(NAMED)

    def reason_of(args: dict[str, Any]) -> str:
        return one_line(text_of(args, "reason"), REASON_CHARS)

    def ask(args: dict[str, Any]) -> str | None:
        if not handoff.attended():
            return None
        name = profile()
        _waiting.setdefault(kit.pool, {})[kit.key()] = {
            "profile": name,
            "agent": kit.agent_id,
            "reason": reason_of(args),
            "since": int(time.time() * 1000),
        }
        return v.ASK_HANDOFF.format(profile=name, reason=reason_of(args), link=handoff.link(name))

    def unattended(args: dict[str, Any]) -> bool:
        return not handoff.attended()

    async def run(args: dict[str, Any]) -> str:
        name = profile()
        if not handoff.attended():
            raise ToolError(v.HANDOFF_IN_JOB.format(profile=name, reason=reason_of(args)))
        _waiting.get(kit.pool, {}).pop(kit.key(), None)
        return v.HANDOFF_DONE.format(profile=name)

    return Tool(
        name=HANDOFF,
        description=v.HANDOFF_DESCRIPTION,
        parameters=schema(("reason",), reason=("string", v.PARAM_REASON)),
        run=run,
        requires_approval=True,
        ask_when=ask,
        allow_when=unattended,
    )
