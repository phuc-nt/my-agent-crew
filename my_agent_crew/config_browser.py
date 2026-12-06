"""The browser the crew owns, as its config file and environment set it: whether the machine
has one at all, which Chromium it starts and how long an unused one stays up. The settings
themselves are the `agent_browser` package's. An agent's own file says whether that agent may
read pages or also act on them (`agents/profile_browser.py`); nothing here turns it on.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

from agent_browser.settings import (  # noqa: F401  (the crew names them from here)
    BROWSER_ACT,
    BROWSER_MODES,
    BROWSER_OFF,
    BROWSER_READ,
    CHANNELS,
    BrowserSettings,
    profile_dir,
)

from my_agent_crew.config_parse import as_bool
from my_agent_crew.texts_browser import DEFAULT_ASK_WORDS


def browser_root(home: Path) -> Path:
    """Where the browsers keep what they are signed in to, one folder an agent. It is the
    one place under the crew home no file tool and no sandboxed command goes into, and it
    is named here once so the server that closes it and the browser that fills it agree."""
    return home / "browser"


def browser_settings(env: Mapping[str, str], file_values: Mapping[str, object]) -> BrowserSettings:
    channel = str(env.get("MY_AGENT_BROWSER_CHANNEL") or file_values.get("browser_channel", ""))
    channel = channel.strip() or CHANNELS[0]
    if channel not in CHANNELS:
        raise ValueError(f"browser_channel must be {' or '.join(CHANNELS)}, got {channel!r}")
    idle = int(
        env.get("MY_AGENT_BROWSER_IDLE_MINUTES") or file_values.get("browser_idle_minutes", 10)
    )
    tabs = int(env.get("MY_AGENT_BROWSER_MAX_TABS") or file_values.get("browser_max_tabs", 5))
    if min(idle, tabs) < 1:
        raise ValueError("browser_idle_minutes and browser_max_tabs must be >= 1")
    return BrowserSettings(
        enabled=as_bool(
            env.get("MY_AGENT_BROWSER_ENABLED", file_values.get("browser_enabled", False))
        ),
        channel=channel,
        idle_minutes=idle,
        max_tabs=tabs,
        ask_patterns=_ask_patterns(
            env.get("MY_AGENT_BROWSER_ASK_PATTERNS"), file_values.get("browser_ask_patterns")
        ),
        paces=_paces(
            env.get("MY_AGENT_BROWSER_MIN_INTERVAL"), file_values.get("browser_min_interval")
        ),
    )


def _paces(from_env: str | None, from_file: object) -> tuple[tuple[str, int], ...]:
    """`browser_min_interval`: host pattern to minutes between two recipe runs on it; the env
    value is the same mapping as JSON and replaces the file's."""
    raw: object = from_file or {}
    if from_env:
        try:
            raw = json.loads(from_env)
        except ValueError as exc:
            raise ValueError("MY_AGENT_BROWSER_MIN_INTERVAL is not JSON") from exc
    if not isinstance(raw, Mapping):
        raise ValueError("browser_min_interval maps a host to minutes")
    paces = []
    for host, minutes in raw.items():
        if not isinstance(minutes, int) or isinstance(minutes, bool) or minutes < 1:
            raise ValueError(f"browser_min_interval: {host} needs whole minutes >= 1")
        paces.append((str(host).strip().lower(), minutes))
    return tuple(sorted(paces))


def _ask_patterns(from_env: str | None, from_file: object) -> tuple[str, ...]:
    """An empty env value or an empty yaml list turns the guard off on purpose; only an
    absent setting falls back to the defaults."""
    if from_env is not None:
        return tuple(p.strip() for p in from_env.split(";") if p.strip())
    if isinstance(from_file, Sequence) and not isinstance(from_file, str):
        return tuple(str(p).strip() for p in from_file if str(p).strip())
    return DEFAULT_ASK_WORDS
