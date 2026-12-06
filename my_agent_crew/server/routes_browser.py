"""An agent's browser as a person sees it: whether it is up, what each of its tabs shows, where
it may still be signed in, and the two things a person may do to it — stop it, and close one
tab. A person signs it in through a Live View (`agent_browser.web_live`).

Nothing here starts a browser or sends a tab anywhere: an agent's own call does that, through
the gate. A tab is told by its host and its title and not by its whole address, which may
carry what signs a person in, and of a cookie only its host and when it runs out are ever told
(`agent_browser.logins`). What a person stops or closes goes at once, a call that is
using it included: that call ends in words that say the browser failed it.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

from agent_browser import logins
from agent_browser.policy import host_of
from agent_browser.pool import Session
from agent_browser.tabs import JOB_OWNER, Tab
from fastapi import APIRouter, HTTPException

from my_agent_crew import texts_browser_web as t
from my_agent_crew.config_browser import profile_dir
from my_agent_crew.server.agent_edit_common import existing
from my_agent_crew.server.deps import Rt
from my_agent_crew.server.runtime import Runtime

router = APIRouter(tags=["agents"])
# How long a page is waited on for its title: one that hangs is told without one.
TITLE_SECONDS = 1.0
TITLE_CHARS = 200


def _session(rt: Runtime, agent_id: str) -> Session | None:
    """The agent's browser if it is up now. An agent the crew does not have is a 404."""
    existing(rt, agent_id)
    pool = rt.browsers.pool
    return pool.running(agent_id) if pool is not None else None


async def _title(page: Any) -> str:
    try:
        return (await asyncio.wait_for(page.title(), TITLE_SECONDS))[:TITLE_CHARS]
    except Exception:  # noqa: BLE001 - a page that closed, crashed or hangs has none to tell
        return ""


def _idle(now: float, used: float) -> int:
    return max(0, int(now - used))


def _told(tab: Tab, title: str, now: float) -> dict[str, Any]:
    return {
        "id": tab.id,
        "label": tab.label,
        # A tab a scheduled run opened belongs to no conversation.
        "conversation_id": None if tab.owner == JOB_OWNER else tab.owner,
        "host": host_of(tab.page.url),
        "title": title,
        "idle_seconds": _idle(now, tab.used),
        "busy": tab.lock.locked(),
    }


async def _logins(rt: Runtime, agent_id: str, session: Session | None) -> dict[str, Any]:
    """The hosts the agent's browser may still be signed in to (`logins`) and how many more
    hold something than that list names (`logins_more`): asked of the browser that is up now,
    else read from what was written when it last closed. No list where the agent has no
    browser, and where none has ever closed on its profile."""
    nothing = {"logins": None, "logins_more": 0}
    pool, browser = rt.browsers.pool, rt.deps_for(agent_id).agent.settings.browser
    if pool is None or not browser.reads:
        return nothing
    hosts = await logins.read(session.context) if session is not None else None
    if hosts is None:
        hosts = await asyncio.to_thread(logins.recalled, profile_dir(pool.root, agent_id))
    if hosts is None:
        return nothing
    own, now = browser.hosts, time.time()
    return {"logins": logins.told(hosts, own, now), "logins_more": logins.untold(hosts, own, now)}


@router.get("/agents/{agent_id}/browser")
async def read_browser(agent_id: str, rt: Rt) -> dict[str, Any]:
    session, browsers = _session(rt, agent_id), rt.browsers
    now = browsers.pool.clock() if browsers.pool is not None else 0.0
    tabs = session.tabs.all() if session else []
    tabs.sort(key=lambda tab: (tab.used, tab.id), reverse=True)
    titles = await asyncio.gather(*(_title(tab.page) for tab in tabs))
    return {
        "mode": rt.deps_for(agent_id).agent.settings.browser.mode,
        # Why an agent that asks for a browser has none: the machine's file, or what is missing.
        "enabled": browsers.settings.enabled,
        "installed": browsers.found.ok,
        "running": session is not None,
        "busy": bool(session and session.busy),
        "idle_seconds": _idle(now, session.used) if session else None,
        "tabs": [_told(tab, title, now) for tab, title in zip(tabs, titles, strict=True)],
        **await _logins(rt, agent_id, session),
        # The named profiles lent to the agent, each a login a person signs in to in a Live View.
        "profiles": [p.name for p in browsers.profiles.granted(agent_id)],
    }


@router.post("/agents/{agent_id}/browser/stop")
async def stop_browser(agent_id: str, rt: Rt) -> dict[str, bool]:
    """What it is signed in to stays in its profile; its next call starts it again."""
    existing(rt, agent_id)
    return {"stopped": await rt.browsers.stop(agent_id)}


@router.delete("/agents/{agent_id}/browser/tabs/{tab_id}")
async def close_tab(agent_id: str, tab_id: int, rt: Rt) -> dict[str, int]:
    session = _session(rt, agent_id)
    tab = next((tab for tab in session.tabs.all() if tab.id == tab_id), None) if session else None
    if session is None or tab is None:
        raise HTTPException(404, t.TAB_UNKNOWN)
    await session.tabs.close(tab)
    return {"closed": tab_id}
