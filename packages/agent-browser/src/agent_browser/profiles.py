"""Named profiles: a login kept under a name, for the hosts it belongs to, lent to the agents
granted it. An agent granted none keeps the profile named after itself, as before.

A named profile's browser is the pool's `@<name>` and keeps its folder under
`profiles/<name>/`. It opens its own hosts and no other (`confine`), and one agent holds it at
a time (`claim`): another that asks while the holder is at work is told who holds it."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from html import escape
from typing import Any

from agent_browser.policy import host_allowed, host_of
from agent_browser.texts import live as v

NAMED = "@"
# How long a profile stays with the agent that used it last before another may take it.
HOLD_SECONDS = 120.0


def plain(name: str) -> str:
    """A name that is one folder and nothing else."""
    if not name or name in (".", "..") or "/" in name or "\\" in name or name.startswith(NAMED):
        raise ValueError(f"not a plain name: {name!r}")
    return name


@dataclass(frozen=True)
class Profile:
    name: str
    hosts: tuple[str, ...]
    agents: tuple[str, ...] = ()
    # How often a login is sent again from the owner's own browser ("30m"); kept for that.
    refresh: str = ""

    @property
    def key(self) -> str:
        return NAMED + self.name

    def serves(self, host: str) -> bool:
        return host_allowed(host, self.hosts)


class Busy(RuntimeError):
    """A named profile another agent holds."""

    def __init__(self, profile: str, holder: str) -> None:
        super().__init__(profile, holder)
        self.profile, self.holder = profile, holder


def _overlap(one: Profile, other: Profile) -> bool:
    bare = [h.removeprefix("*.") for h in one.hosts]
    return any(other.serves(h) for h in bare) or any(
        one.serves(h.removeprefix("*.")) for h in other.hosts
    )


class Profiles:
    """The named profiles of a crew, checked as they are read: plain names, hosts given, and no
    host in two profiles granted to one agent (which of them would it open on?)."""

    def __init__(self, profiles: Iterable[Profile] = ()) -> None:
        self.named: dict[str, Profile] = {}
        for profile in profiles:
            plain(profile.name)
            if not profile.hosts:
                raise ValueError(f"browser profile {profile.name}: hosts must not be empty")
            if profile.name in self.named:
                raise ValueError(f"browser profile {profile.name} is named twice")
            self.named[profile.name] = profile
        for agent in {a for p in self.named.values() for a in p.agents}:
            mine = self.granted(agent)
            for i, one in enumerate(mine):
                for other in mine[i + 1 :]:
                    if _overlap(one, other):
                        raise ValueError(
                            f"agent {agent}: browser profiles {one.name} and {other.name}"
                            " share a host"
                        )

    def granted(self, agent_id: str) -> list[Profile]:
        return [p for p in self.named.values() if agent_id in p.agents]

    def for_host(self, agent_id: str, host: str) -> Profile | None:
        """The profile a page of `host` opens on for this agent, None for its own."""
        return next((p for p in self.granted(agent_id) if p.serves(host)), None)

    def hosts_of(self, agent_id: str) -> tuple[str, ...]:
        return tuple(h for p in self.granted(agent_id) for h in p.hosts)

    def by_key(self, key: str) -> Profile | None:
        return self.named.get(key[len(NAMED) :]) if key.startswith(NAMED) else None

    def key_of(self, name: str) -> str:
        """The pool's key for a profile a person names: a named one, or an agent's own."""
        return self.named[name].key if name in self.named else plain(name)


# The page a refused address shows instead, to the agent and to a person in a Live View.
CONFINED_PAGE = "<!doctype html><meta charset=utf-8><title>{title}</title><p>{said}</p>"


async def confine(context: Any, profile: Profile) -> None:
    """A named profile's pages go to its hosts and nowhere else: a page of any other host is
    refused before it is asked for, so the login never travels with it, and the tab shows a
    page that says which host and why. What a page of its own loads from elsewhere
    (pictures, scripts) still loads."""

    def outside(url: str) -> bool:
        host = host_of(url)
        return bool(host) and not host_allowed(host, profile.hosts)

    async def refuse(route: Any) -> None:
        request = route.request
        if request.is_navigation_request() and request.frame.parent_frame is None:
            said = v.CONFINED.format(
                profile=profile.name, host=host_of(request.url), hosts=", ".join(profile.hosts)
            )
            page = CONFINED_PAGE.format(title=escape(v.CONFINED_TITLE), said=escape(said))
            await route.fulfill(status=403, content_type="text/html", body=page)
        else:
            await route.fallback()

    await context.route(outside, refuse)


async def claim(session: Any, agent_id: str, now: float) -> None:
    """Give a named profile's browser to `agent_id`, or raise `Busy` while another holds it:
    one with a call under way, or one that used it within `HOLD_SECONDS`. A profile taken
    from an agent that left it loses that agent's tabs."""
    holder = session.holder
    if holder and holder != agent_id:
        if session.busy or now - session.used < HOLD_SECONDS:
            raise Busy(session.agent_id.removeprefix(NAMED), holder)
        for tab in session.tabs.all():
            await session.tabs.close(tab)
    session.holder = agent_id
