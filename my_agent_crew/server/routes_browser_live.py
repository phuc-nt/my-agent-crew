"""The browser package's own routes (`agent_browser.web`): the Live View of a profile and
remote calls on an agent's browser, mounted under `/api` behind the server's sign-in like
every other route. Only the platform's Durable Object reaches them, with the control key."""

from __future__ import annotations

from agent_browser.handoff import waiting
from agent_browser.web import Door, routes
from fastapi import APIRouter, Request

from my_agent_crew.server.browser_remote import RemoteCalls

router = APIRouter()


def door_of(request: Request) -> Door | None:
    rt = getattr(request.app.state, "runtime", None)
    browsers = None if rt is None else rt.browsers
    if browsers is None or browsers.pool is None:
        return None
    pool = browsers.pool

    def exists(name: str) -> bool:
        if name in browsers.profiles.named:
            return True
        try:
            return bool(rt.deps_for(name).agent.settings.browser.reads)
        except KeyError:
            return False

    return Door(
        live=browsers.live,
        calls=RemoteCalls(rt),
        exists=exists,
        waiting=lambda: waiting(pool),
    )


router.routes.extend(routes(door_of))
