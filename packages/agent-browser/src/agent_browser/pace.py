"""The first guard against looking like a bot: a host the settings name gets a recipe run no
more often than its interval, as one person would visit it a few times a day. A run counts
when it starts, so a failed one paces as much as one that went; the times are kept beside
the agent's recipes, one per host."""

from __future__ import annotations

import json
import math
import os
from collections.abc import Iterable
from pathlib import Path

from agent_browser.policy import host_allowed

PACED = ".paced.json"


def _read(path: Path) -> dict[str, float]:
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {str(h): float(t) for h, t in found.items()} if isinstance(found, dict) else {}


def paced(paces: Iterable[tuple[str, int]], hosts: Iterable[str]) -> dict[str, int]:
    """The recipe's hosts that have an interval, with its minutes (the longest that matches)."""
    found: dict[str, int] = {}
    for host in (h.removeprefix("*.") for h in hosts):
        for pattern, minutes in paces:
            if host_allowed(host, (pattern,)):
                found[host] = max(found.get(host, 0), minutes)
    return found


def too_soon(state: Path, intervals: dict[str, int], now: float) -> tuple[str, int, int] | None:
    """The first host visited too recently: it, its interval and the minutes still to wait."""
    last = _read(state / PACED)
    for host, minutes in sorted(intervals.items()):
        left = last.get(host, -math.inf) + minutes * 60 - now
        if left > 0:
            return host, minutes, math.ceil(left / 60)
    return None


def visited(state: Path, intervals: dict[str, int], now: float) -> None:
    if not intervals:
        return
    path = state / PACED
    kept = _read(path) | {host: now for host in intervals}
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temp.write_text(json.dumps(kept, sort_keys=True), encoding="utf-8")
    temp.replace(path)
