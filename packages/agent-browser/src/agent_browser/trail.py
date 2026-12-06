"""What an agent did in the browser in one conversation, as a recipe would say it: the
addresses it opened, and each element it acted on by role and name and not by the ref of
one outline. A recipe is saved from this trail and never from what the model remembers.

The trail lives as long as the browser pool and is kept per agent and conversation, short."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any
from weakref import WeakKeyDictionary

MOST = 60

_TRAILS: WeakKeyDictionary[Any, dict[tuple[str, str], deque[Done]]] = WeakKeyDictionary()


@dataclass(frozen=True)
class Done:
    kind: str  # navigate, act, read or extract
    fields: dict[str, Any] = field(default_factory=dict)


def _of(pool: Any, agent: str, owner: str) -> deque[Done]:
    trails = _TRAILS.setdefault(pool, {})
    return trails.setdefault((agent, owner), deque(maxlen=MOST))


def note(pool: Any, agent: str, owner: str, done: str, **fields: Any) -> None:
    _of(pool, agent, owner).append(Done(done, {k: v for k, v in fields.items() if v != ""}))


def trail(pool: Any, agent: str, owner: str) -> list[Done]:
    return list(_of(pool, agent, owner))


def clear(pool: Any, agent: str, owner: str) -> None:
    _of(pool, agent, owner).clear()
