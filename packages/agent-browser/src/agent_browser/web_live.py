"""The Live View's routes: which profiles a person holds, the page, and opening, watching,
driving, extending and ending one. What a person sends to `input` is passed on and
dropped: no route logs a body."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response, StreamingResponse
from starlette.routing import Route

from agent_browser.live import InUse, LiveViews, NotLive
from agent_browser.live_page import page, script
from agent_browser.tool import ToolError
from agent_browser.web import Door, DoorOf, body_of, error

PROFILE = "/browser/profiles/{name}/live"
Handler = Callable[[Request, Door, LiveViews, str], Awaitable[Response]]


def _guarded(door_of: DoorOf, handler: Handler) -> Callable[[Request], Awaitable[Response]]:
    """A route on one profile's Live View: one the harness knows, on a machine with one."""

    async def endpoint(request: Request) -> Response:
        door = door_of(request)
        if door is None or door.live is None:
            return error(404, "NoBrowser")
        name = request.path_params["name"]
        if not door.exists(name):
            return error(404, "NoSuchProfile")
        try:
            return await handler(request, door, door.live, name)
        except NotLive:
            return error(404, "NotLive")
        except InUse:
            return error(409, "LoginOpen")
        except (ValueError, ToolError) as exc:
            return error(400, "BadRequest", str(exc))

    return endpoint


async def _page(request: Request, door: Door, live: LiveViews, name: str) -> Response:
    script = str(request.url_for("browser_live_script").path)
    return HTMLResponse(page(name, script), headers={"cache-control": "no-store"})


async def _start(request: Request, door: Door, live: LiveViews, name: str) -> Response:
    url = (await body_of(request)).get("url")
    if url is not None and not isinstance(url, str):
        raise ValueError("url is a string")
    return JSONResponse({"until": await live.start(name, url or None)})


async def _frames(request: Request, door: Door, live: LiveViews, name: str) -> Response:
    stream = live.frames(name)
    first = await anext(stream)  # NotLive before the response starts

    async def told() -> AsyncIterator[str]:
        try:
            for event, data in [first]:
                yield f"event: {event}\ndata: {json.dumps(data)}\n\n"
            async for event, data in stream:
                yield f"event: {event}\ndata: {json.dumps(data)}\n\n"
        finally:
            await stream.aclose()

    headers = {"cache-control": "no-store", "x-accel-buffering": "no"}
    return StreamingResponse(told(), media_type="text/event-stream", headers=headers)


async def _input(request: Request, door: Door, live: LiveViews, name: str) -> Response:
    await live.input(name, await body_of(request))
    return Response(status_code=204)


async def _done(request: Request, door: Door, live: LiveViews, name: str) -> Response:
    return JSONResponse({"done": await live.done(name)})


async def _extend(request: Request, door: Door, live: LiveViews, name: str) -> Response:
    return JSONResponse({"until": live.extend(name)})


def live_routes(door_of: DoorOf) -> list[Route]:
    async def held(request: Request) -> Response:
        door = door_of(request)
        if door is None or door.live is None:
            return JSONResponse({"held": []})
        waiting: list[dict[str, Any]] = door.waiting()
        more = {"waiting": waiting} if waiting else {}
        return JSONResponse({"held": door.live.held(), **more})

    async def code(request: Request) -> Response:
        headers = {"cache-control": "no-store"}
        return Response(script(), media_type="text/javascript", headers=headers)

    def on(path: str, handler: Handler, method: str) -> Route:
        return Route(PROFILE + path, _guarded(door_of, handler), methods=[method])

    return [
        Route("/browser/held", held, methods=["GET"]),
        Route("/browser/live.js", code, methods=["GET"], name="browser_live_script"),
        on("", _page, "GET"),
        on("", _start, "POST"),
        on("/frames", _frames, "GET"),
        on("/input", _input, "POST"),
        on("/done", _done, "POST"),
        on("/extend", _extend, "POST"),
    ]
