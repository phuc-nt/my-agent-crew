"""A Live View: a person drives one browser profile from a page, seeing it as a stream of
pictures and sending it pointer, wheel and keys. While it is open the profile is `held`, so
no agent's tool uses it; it ends when the person is done or when its time is up (`minutes`,
moved on by `extend` up to `most`). What the person types goes to the page and nowhere
else: it is not logged, not kept and not told to `events`."""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import AsyncIterator, Callable
from typing import Any

from agent_browser.live_input import commands
from agent_browser.live_stream import END, View, tell, unwatch, watch
from agent_browser.network import check_url
from agent_browser.pool import BrowserPool
from agent_browser.ports import Events, NoEvents
from agent_browser.profiles import Profile

KEEPALIVE_SECONDS = 15.0


def first_page(profile: Profile | None) -> str | None:
    """Where a Live View on a named profile with nothing open starts: its first host that is
    no wildcard. A blank page leaves the person nowhere to go, the view having no address bar."""
    plain = [host for host in profile.hosts if not host.startswith("*.")] if profile else []
    return f"https://{plain[0]}/" if plain else None


class NotLive(LookupError):
    """No Live View is open on that profile."""


class LiveViews:
    def __init__(
        self,
        pool: BrowserPool,
        *,
        minutes: int = 15,
        most: int = 60,
        events: Events | None = None,
        wall: Callable[[], float] = time.time,
    ) -> None:
        self.pool, self.minutes, self.most = pool, minutes, most
        self.events = events or NoEvents()
        self.views: dict[str, View] = {}
        self._wall, self._offset = wall, None

    def _key(self, name: str) -> str:
        return self.pool.profiles.key_of(name)

    def _ms(self, until: float) -> int:
        # Read once, on the first view, so a time is told the same each time it is asked for.
        if self._offset is None:
            self._offset = self._wall() - self.pool.clock()
        return int((until + self._offset) * 1000)

    def _view(self, name: str) -> View:
        view = self.views.get(self._key(name))
        if view is None or view.until <= self.pool.clock():
            raise NotLive(name)
        return view

    def state(self, view: View) -> dict[str, Any]:
        named = self.pool.profiles.by_key(view.key)
        agent = view.session.holder if named else view.key
        return {
            "profile": view.name,
            "until": self._ms(view.until),
            **({"agent": agent} if agent else {}),
        }

    def held(self) -> list[dict[str, Any]]:
        now = self.pool.clock()
        return [self.state(v) for v in self.views.values() if v.until > now]

    async def start(self, name: str, url: str | None = None) -> int:
        """Open a Live View on profile `name` (a named profile or an agent's own), on `url`
        or on the page its agent used last; the time it ends, in epoch milliseconds. One
        already open is given again, sent to `url` if there is one."""
        key, now = self._key(name), self.pool.clock()
        if url:
            url = await check_url(url, self.pool.resolver, self.pool.allow)
        if (view := self.views.get(key)) and view.until > now:
            if url:
                await view.page.goto(url, wait_until="domcontentloaded")
            return self._ms(view.until)
        if view:
            await self.done(name, "expired")
        session = await self.pool.session(key, person=True)
        tabs = sorted(session.tabs.all(), key=lambda tab: tab.used)
        if not url and not tabs and (first := first_page(self.pool.profiles.by_key(key))):
            url = await check_url(first, self.pool.resolver, self.pool.allow)
        opened = bool(url) or not tabs
        page = await session.context.new_page() if opened else tabs[-1].page
        view = View(name, key, session, page, opened, now, now + self.minutes * 60)
        self.views[key] = view
        self.pool.held[key] = view.until
        if url:
            await page.goto(url, wait_until="domcontentloaded")
        await watch(view, page, lambda: self.views.get(key) is view)
        view.ender = asyncio.ensure_future(self._end_in_time(view))
        self.events.emit("live_start", profile=name)
        return self._ms(view.until)

    def extend(self, name: str) -> int:
        view = self._view(name)
        view.until = min(view.until + self.minutes * 60, view.began + self.most * 60)
        self.pool.held[view.key] = view.until
        tell(view, ("state", self.state(view)))
        return self._ms(view.until)

    async def done(self, name: str, reason: str = "done") -> bool:
        """End the Live View on `name`, if one is open: the profile goes back to the agents,
        and its browser stops when no agent has a tab in it."""
        view = self.views.pop(self._key(name), None)
        if view is None:
            return False
        self.pool.held.pop(view.key, None)
        view.session.used = self.pool.clock()
        if view.ender and view.ender is not asyncio.current_task():
            view.ender.cancel()
        await unwatch(view)
        if view.opened:
            with contextlib.suppress(Exception):
                await view.page.close()
        tell(view, END)
        self.events.emit("live_end", profile=view.name, reason=reason)
        if reason != "closed" and not view.session.tabs.all():
            # Nothing of an agent's is open: the browser stops, so what the person signed in
            # to is on disk, closed, and a harness can keep it now rather than at an idle stop.
            await self.pool.stop(view.key)
        return True

    async def close_all(self) -> None:
        for view in list(self.views.values()):
            await self.done(view.name, "closed")

    async def input(self, name: str, body: dict[str, Any]) -> None:
        """Do what the person did; ValueError for a body that is no input. Never logged."""
        view = self._view(name)
        frame = view.frame or {}
        size = view.page.viewport_size or {}
        width, height = frame.get("w") or size.get("width"), frame.get("h") or size.get("height")
        for method, params in commands(body, (width or 1280, height or 720)):
            await view.cdp.send(method, params)

    async def frames(
        self, name: str, keepalive: float = KEEPALIVE_SECONDS
    ) -> AsyncIterator[tuple[str, dict]]:
        """What the viewer of the Live View is sent: its state, the latest picture, then each
        new one as the page changes, and `end` when it is over. One person watches at a
        time: a new viewer ends the one before."""
        view = self._view(name)
        queue: asyncio.Queue = asyncio.Queue(maxsize=4)
        tell(view, ("end", {"profile": view.name, "reason": "replaced"}))
        view.viewers.append(queue)
        try:
            yield "state", self.state(view)
            if view.frame:
                yield "frame", view.frame
            while True:
                try:
                    item = await asyncio.wait_for(queue.get(), keepalive)
                except TimeoutError:
                    item = ("state", self.state(view))
                if item is END:
                    item = ("end", {"profile": view.name})
                yield item
                if item[0] == "end":
                    return
        finally:
            with contextlib.suppress(ValueError):
                view.viewers.remove(queue)

    async def _end_in_time(self, view: View) -> None:
        while (left := view.until - self.pool.clock()) > 0:
            await asyncio.sleep(min(left, KEEPALIVE_SECONDS))
        await self.done(view.name, "expired")
