"""The pictures of a Live View: one page of a browser streamed as JPEG frames to whoever
watches, acknowledged as they come so the browser sends the next, and moved to the page it
opens as a popup."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from agent_browser.session import Session

SCREENCAST = {"format": "jpeg", "quality": 60, "maxWidth": 1280, "maxHeight": 1280}
END = object()  # what a viewer is told last


@dataclass
class View:
    name: str
    key: str
    session: Session
    page: Any
    opened: bool  # the page is the view's own, closed with it
    began: float
    until: float
    cdp: Any = None
    frame: dict[str, Any] | None = None
    viewers: list[asyncio.Queue] = field(default_factory=list)
    ender: asyncio.Task | None = None


def _quiet(done: asyncio.Future) -> None:
    """An answer the browser did not take (it closed meanwhile) is nobody's concern."""
    if not done.cancelled():
        done.exception()


def tell(view: View, item: Any) -> None:
    for queue in view.viewers:
        if queue.full():
            with contextlib.suppress(asyncio.QueueEmpty):
                queue.get_nowait()  # a slow viewer misses a picture, never the end
        queue.put_nowait(item)


async def watch(view: View, page: Any, current: Callable[[], bool]) -> None:
    """Stream `page`, and the page it opens next, to the viewers."""
    cdp = await view.session.context.new_cdp_session(page)
    view.page, view.cdp = page, cdp

    def framed(params: dict[str, Any]) -> None:
        ack = cdp.send("Page.screencastFrameAck", {"sessionId": params["sessionId"]})
        asyncio.ensure_future(ack).add_done_callback(
            lambda done: done.cancelled() or done.exception()
        )
        meta = params.get("metadata") or {}
        w, h = round(meta.get("deviceWidth") or 0), round(meta.get("deviceHeight") or 0)
        view.frame = {"jpeg": params["data"], "w": w, "h": h}
        tell(view, ("frame", view.frame))

    cdp.on("Page.screencastFrame", framed)
    page.on("popup", lambda popup: asyncio.ensure_future(_follow(view, popup, current)))
    await cdp.send("Page.startScreencast", SCREENCAST)


async def _follow(view: View, popup: Any, current: Callable[[], bool]) -> None:
    if current():
        await unwatch(view)
        await watch(view, popup, current)


async def unwatch(view: View) -> None:
    with contextlib.suppress(Exception):
        await view.cdp.send("Page.stopScreencast")
        await view.cdp.detach()
