"""The browsers of the crew: one Chromium a profile, an agent's own (`<agent_id>`) or a named
one (`@<name>`, `profiles.py`), started at its first call and stopped when idle or as the
server stops. Each goes out through a proxy of its own that refuses private addresses. An
agent whose profile a person signs in on (`login.py`) has no browser until that window
closes; one a person drives in a Live View (`held`) serves no agent's tool meanwhile."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections import Counter
from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path

from agent_browser.downloads import Downloads, fresh
from agent_browser.launch import Driver, launch
from agent_browser.network import Allow
from agent_browser.ports import Egress
from agent_browser.profiles import Profiles, confine
from agent_browser.proxy import FilteringProxy
from agent_browser.resolve import Resolver, resolve_host
from agent_browser.session import Held, Reserved, Session
from agent_browser.settings import BrowserSettings, profile_dir
from agent_browser.tabs import Tab, Tabs

log = logging.getLogger(__name__)


class BrowserPool:
    def __init__(
        self,
        root: Path,
        settings: BrowserSettings,
        *,
        clock: Callable[[], float] = time.monotonic,
        resolver: Resolver = resolve_host,
        allow: Allow | None = None,
        egress: Egress | None = None,
        profiles: Profiles | None = None,
    ) -> None:
        self.root = root
        self.settings = settings
        self.clock = clock
        self.resolver = resolver
        self.allow, self.egress = allow, egress
        self.profiles = profiles or Profiles()
        self.driver = Driver(self._lost)
        self.on_lost: list[Callable[[], None]] = []  # told when the driver went away
        # Agents whose profile a person holds: `login.py` adds and removes them.
        self.reserved: set[str] = set()
        # Browsers a person drives in a Live View, until when by `clock` (`live.py`).
        self.held: dict[str, float] = {}
        self._sessions: dict[str, asyncio.Future[Session]] = {}
        self._closing: dict[str, asyncio.Future[bool]] = {}
        # Times an agent was taken off the browser: tools made before the last start none.
        self.left: Counter[str] = Counter()
        self.calls: Counter[str] = Counter()  # calls under way (`calling`)
        self.shut = False  # set as the server stops: no browser starts after

    async def session(self, agent_id: str, *, person: bool = False) -> Session:
        """The browser, started now if it is not up; taken before the first await, so two
        turns that ask at once wait for one. Only a `person` has one that is held."""
        if agent_id in self.reserved:
            raise Reserved(agent_id)
        if not person and self.is_held(agent_id):
            raise Held(agent_id)
        task = self._sessions.get(agent_id)
        if task is None:
            if self.shut:
                raise RuntimeError("the server is stopping")
            start = self._launch(agent_id, self._closing.get(agent_id))
            task = self._sessions[agent_id] = asyncio.ensure_future(start)
            task.add_done_callback(lambda done: self._failed(agent_id, done))
        return await asyncio.shield(task)

    def is_held(self, key: str) -> bool:
        return self.held.get(key, float("-inf")) > self.clock()

    @contextlib.contextmanager
    def calling(self, agent_id: str) -> Iterator[None]:
        """A call that asks for the browser, counted from before its first await, so the
        browser never looks like nobody's between coming up and being held."""
        self.calls[agent_id] += 1
        try:
            yield
        finally:
            self.calls[agent_id] -= 1

    @contextlib.asynccontextmanager
    async def hold(self, session: Session) -> AsyncIterator[Session]:
        """A browser for the length of one call: not stopped for being idle meanwhile."""
        session.busy += 1
        try:
            yield session
        finally:
            session.busy -= 1
            session.used = self.clock()

    def running(self, agent_id: str) -> Session | None:
        task = self._sessions.get(agent_id)
        if task is None or not task.done() or task.cancelled() or task.exception():
            return None
        return task.result()

    def in_use(self, agent_id: str) -> bool:
        """Whether a call for the browser is under way, or it is starting or busy."""
        task = self._sessions.get(agent_id)
        session = self.running(agent_id)
        held = task is not None and (not task.done() or bool(session and session.busy))
        return held or bool(self.calls[agent_id])

    def peek(self, agent_id: str, owner: str, label: str = "") -> Tab | None:
        """A tab as it is now, starting nothing: what the approval gate reads."""
        session = self.running(agent_id)
        return session.tabs.find(owner, label) if session else None

    async def stop(self, agent_id: str) -> bool:
        """Whether this call stopped it; a stop someone else began is waited for."""
        task = self._sessions.pop(agent_id, None)
        if task is None:
            if agent_id in self._closing:
                await asyncio.wait({self._closing[agent_id]})
            return False
        closing = self._closing[agent_id] = asyncio.ensure_future(self._close(task))
        closing.add_done_callback(
            lambda done: self._closing.get(agent_id) is done and self._closing.pop(agent_id)
        )
        return await asyncio.shield(closing)

    async def _close(self, task: asyncio.Future[Session]) -> bool:
        try:
            session = await task
        except Exception:  # noqa: BLE001 - a browser that never came up has nothing to stop
            return False
        await session.close()
        return True

    async def stop_all(self) -> None:
        for agent_id in list(self._sessions):
            await self.stop(agent_id)
        await asyncio.gather(*self._closing.values(), return_exceptions=True)
        await self.driver.stop()

    async def reap(self) -> list[str]:
        """Stop the browsers idle `idle_minutes` (not one held), close others' cold tabs."""
        now, stopped = self.clock(), []
        for agent_id in list(self._sessions):
            session = self.running(agent_id)
            if session is None or session.busy or self.is_held(agent_id):
                continue
            if now - session.used >= self.settings.idle_minutes * 60:
                stopped += [agent_id] if await self.stop(agent_id) else []
            else:
                await session.tabs.close_cold()
        return stopped

    async def _launch(self, agent_id: str, stopping: asyncio.Future[bool] | None) -> Session:
        # `stopping`: the stop under way as this start was asked for (one browser a profile).
        profile = profile_dir(self.root, agent_id)
        if stopping is not None:
            await asyncio.wait({stopping})
        driver = await self.driver.get()
        proxy = FilteringProxy(self.resolver, self.allow, self.egress)
        await proxy.start()
        try:
            held = await asyncio.to_thread(fresh, profile)
            option, channel = proxy.launch_option, self.settings.channel
            context = await launch(driver, profile, channel, option, downloads=held)
        except BaseException:
            await proxy.stop()
            raise
        tabs = Tabs(context, self.settings.max_tabs, self.clock)
        if named := self.profiles.by_key(agent_id):
            await confine(context, named.hosts)
        session = Session(agent_id, context, proxy, tabs, self.clock(), profile=profile)
        session.downloads = Downloads(context, held)
        context.on("close", lambda _context: self._closed(session))
        log.info("browser started for agent %s (%s)", agent_id, self.settings.channel)
        return session

    def _failed(self, agent_id: str, task: asyncio.Future[Session]) -> None:
        """A start that failed leaves no place taken."""
        if (task.cancelled() or task.exception()) and self._sessions.get(agent_id) is task:
            del self._sessions[agent_id]

    def _closed(self, session: Session) -> None:
        """A browser that went away by itself is forgotten with its proxy."""
        if self.running(session.agent_id) is session:
            del self._sessions[session.agent_id]
            closing = asyncio.ensure_future(session.proxy.stop())
            closing.add_done_callback(lambda done: done.exception())

    def _lost(self) -> None:
        """The driver went away: every browser it started is forgotten."""
        for session in filter(None, map(self.running, list(self._sessions))):
            self._closed(session)
        for told in self.on_lost:
            told()
