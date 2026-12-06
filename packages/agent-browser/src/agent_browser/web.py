"""The browser's HTTP routes, for any harness that serves Starlette or FastAPI: the Live View
(`web_live.py`) and remote calls (`web_remote.py`). Paths have no prefix; a harness mounts
them under its own (`/api`) and behind its own sign-in, which these routes never check.

`app()` is a whole app for a harness with nothing of its own to mount them in."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from agent_browser.live import LiveViews
from agent_browser.remote import Calls


@dataclass
class Door:
    """What the routes reach: the Live Views, the remote calls, and the harness's word on
    which profile names are real (named ones and its agents' own)."""

    live: LiveViews | None = None
    calls: Calls | None = None
    exists: Callable[[str], bool] = lambda name: True
    # Profiles an agent asked a person to take over, not yet answered (`handoff.py`).
    waiting: Callable[[], list[dict[str, Any]]] = field(default=lambda: [])


DoorOf = Callable[[Request], Door | None]


def error(status: int, code: str, message: str = "") -> JSONResponse:
    return JSONResponse({"error": code, **({"message": message} if message else {})}, status)


async def body_of(request: Request) -> dict[str, Any]:
    """The JSON object a request sent; an empty body is an empty object."""
    raw = await request.body()
    if not raw.strip():
        return {}
    try:
        body = await request.json()
    except ValueError as exc:
        raise ValueError("the body is not JSON") from exc
    if not isinstance(body, dict):
        raise ValueError("the body is not a JSON object")
    return body


def routes(door_of: DoorOf) -> list[Route]:
    from agent_browser.web_live import live_routes
    from agent_browser.web_remote import remote_routes

    return [*live_routes(door_of), *remote_routes(door_of)]


def app(door: Door, prefix: str = "/api") -> Starlette:
    return Starlette(routes=[Mount(prefix, routes=routes(lambda _request: door))])
