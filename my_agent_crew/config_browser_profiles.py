"""The crew's named browser profiles and its Live View, as `config.yaml` (or the environment)
sets them. A named profile is a login kept under a name, for its hosts, lent to the agents
it lists:

    browser_profiles:
      bank:
        hosts: [bank.example, "*.bank.example"]
        agents: [finance]
      goodreads: {hosts: [goodreads.com], agents: [reader, coach], refresh: 30m}

`MY_AGENT_BROWSER_PROFILES` holds the same mapping as JSON and replaces the file's.
`browser_live_minutes` is how long a Live View lasts before it must be extended."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from agent_browser.profiles import Profile, Profiles

from my_agent_crew.config_yaml import from_yaml

KEYS = ("hosts", "agents", "refresh")
LIVE_MINUTES, LIVE_MOST = 15, 60


def _names(value: object, what: str) -> tuple[str, ...]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
        raise ValueError(f"{what} must be a list of names")
    return tuple(v.strip().lower() if what.endswith("hosts") else v.strip() for v in value)


def parse_profiles(raw: object) -> Profiles:
    if raw in (None, ""):
        return Profiles()
    if not isinstance(raw, Mapping):
        raise ValueError("browser_profiles must map a profile name to its hosts and agents")
    made = []
    for name, spec in raw.items():
        where = f"browser_profiles.{name}"
        if not isinstance(spec, Mapping):
            raise ValueError(f"{where} must hold hosts and agents")
        unknown = set(spec) - set(KEYS)
        if unknown:
            raise ValueError(f"{where}: unknown keys {sorted(unknown)}")
        made.append(
            Profile(
                str(name),
                _names(spec.get("hosts"), f"{where}.hosts"),
                _names(spec.get("agents") or [], f"{where}.agents"),
                str(spec.get("refresh") or ""),
            )
        )
    return Profiles(made)


def browser_profiles(env: Mapping[str, str], file_values: Mapping[str, object]) -> Profiles:
    raw = env.get("MY_AGENT_BROWSER_PROFILES")
    if raw:
        try:
            return parse_profiles(json.loads(raw))
        except json.JSONDecodeError as exc:
            raise ValueError("MY_AGENT_BROWSER_PROFILES is not JSON") from exc
    return parse_profiles(file_values.get("browser_profiles"))


def live_minutes(env: Mapping[str, str], file_values: Mapping[str, object]) -> int:
    raw = env.get("MY_AGENT_BROWSER_LIVE_MINUTES") or file_values.get("browser_live_minutes")
    minutes = int(raw or LIVE_MINUTES)
    if not 1 <= minutes <= LIVE_MOST:
        raise ValueError(f"browser_live_minutes must be from 1 to {LIVE_MOST}")
    return minutes


def crew_browser(home: Path, env: Mapping[str, str]) -> tuple[Profiles, int]:
    """The named profiles and the Live View minutes of the crew whose home is `home`."""
    file_values = from_yaml(home)
    return browser_profiles(env, file_values), live_minutes(env, file_values)
