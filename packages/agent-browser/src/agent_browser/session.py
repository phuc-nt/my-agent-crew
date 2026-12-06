"""One browser while it is up (an agent's own or a named profile's): the context it runs in,
the proxy it goes out through, its tabs and the files it was sent. `pool.py` starts one and
stops it."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent_browser.downloads import Downloads
from agent_browser.launch import shut_down
from agent_browser.logins import remember
from agent_browser.proxy import FilteringProxy
from agent_browser.tabs import Tabs


class Reserved(RuntimeError):
    """The agent's profile is in a person's hands: no browser is started on it."""


class Held(RuntimeError):
    """A person drives this browser in a Live View: the agent's tools wait their turn."""


@dataclass
class Session:
    agent_id: str
    context: Any
    proxy: FilteringProxy
    tabs: Tabs
    used: float
    busy: int = 0
    downloads: Downloads | None = None
    profile: Path | None = None
    # The agent a named profile's browser is lent to now (`profiles.claim`).
    holder: str = ""

    async def close(self) -> None:
        # Where it is signed in is read while it can still say (`logins.py`).
        await remember(self.context, self.profile)
        await shut_down(self.context)
        await self.proxy.stop()
