"""Remote calls on an agent's browser: the tools it lends, a call, and a call's outcome. The
header `x-crew-remote` names the caller; a harness behind a sign-in of its own sets it."""

from __future__ import annotations

import re
from typing import Any

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from agent_browser.web import DoorOf, body_of, error

CALLER = "x-crew-remote"
CALL_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
SESSION = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")


def caller_of(request: Request) -> str:
    """Who calls, as one short plain line."""
    said = (request.headers.get(CALLER) or "").strip()
    return re.sub(r"[^\w.@:-]", "_", said)[:60] or "remote"


def remote_routes(door_of: DoorOf) -> list[Route]:
    def calls_of(request: Request) -> Any:
        door = door_of(request)
        return None if door is None else door.calls

    async def tools(request: Request) -> Response:
        calls = calls_of(request)
        listed = None if calls is None else calls.tools(request.path_params["id"])
        if listed is None:
            return error(404, "NoBrowser")
        return JSONResponse(listed)

    async def call(request: Request) -> Response:
        calls = calls_of(request)
        if calls is None:
            return error(404, "NoBrowser")
        try:
            body = await body_of(request)
        except ValueError as exc:
            return error(400, "BadRequest", str(exc))
        tool, arguments = body.get("tool"), body.get("arguments") or {}
        session = str(body.get("session") or "default")
        if not isinstance(tool, str) or not isinstance(arguments, dict):
            return error(400, "BadRequest", "tool is a name and arguments an object")
        if not SESSION.match(session):
            return error(400, "BadRequest", "session is a short plain name")
        status, answer = await calls.call(
            request.path_params["id"], tool, arguments, caller=caller_of(request), session=session
        )
        return JSONResponse(answer, status)

    async def status(request: Request) -> Response:
        calls, call_id = calls_of(request), request.path_params["call_id"]
        if calls is None or not CALL_ID.match(call_id):
            return error(404, "NoSuchCall")
        found = calls.status(request.path_params["id"], call_id)
        return error(404, "NoSuchCall") if found is None else JSONResponse(found)

    return [
        Route("/agents/{id}/browser/tools", tools, methods=["GET"]),
        Route("/agents/{id}/browser/call", call, methods=["POST"]),
        Route("/agents/{id}/browser/call/{call_id}", status, methods=["GET"]),
    ]
