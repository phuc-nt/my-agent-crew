"""A browser's session cookies, kept across its restarts.

Chromium drops a cookie with no expiry (a session cookie) when it stops, and here it stops
often: after an idle while, when a Live View ends, when the machine it runs on sleeps. Many
sites keep a person signed in with just such a cookie, so a sign-in made in a Live View would
be gone by the next run. A browser that closes writes its session cookies beside its profile,
and the next browser on that profile gets back those it lacks, as a desktop browser that
continues where it left off does. The file holds values: it is a sign-in like the profile
itself, private to the owner, and lies where the profile does."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

FILE = "crew-session-cookies.json"
READ_SECONDS = 2.0


def _session(cookie: dict[str, Any]) -> bool:
    # A cookie that ends with the browser says -1 here.
    return cookie.get("expires", -1) in (-1, None) and bool(cookie.get("name"))


def _key(cookie: dict[str, Any]) -> tuple[str, str, str]:
    domain = str(cookie.get("domain", "")).lstrip(".")
    return (str(cookie["name"]), domain, cookie.get("path") or "/")


def _write(profile: Path, cookies: list[dict[str, Any]]) -> None:
    half = profile / f"{FILE}.part"
    with os.fdopen(os.open(half, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as handle:
        json.dump({"cookies": cookies}, handle)
    os.replace(half, profile / FILE)


def _read(profile: Path) -> list[dict[str, Any]]:
    try:
        found = json.loads((profile / FILE).read_text(encoding="utf-8"))["cookies"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return [c for c in found if isinstance(c, dict) and _session(c) and c.get("domain")]


async def keep(context: Any, profile: Path | None) -> None:
    """Write down the session cookies of a browser about to close. One that will not say
    leaves what was written before."""
    if profile is None:
        return
    try:
        cookies = await asyncio.wait_for(context.cookies(), READ_SECONDS)
    except Exception:  # noqa: BLE001 - a browser that closed, crashed or hangs tells nothing
        return
    try:
        await asyncio.to_thread(_write, profile, [c for c in cookies if _session(c)])
    except OSError as error:
        log.warning("the session cookies of the browser on %s were not kept: %s", profile, error)


async def given_back(context: Any, profile: Path) -> int:
    """Give a browser just started on `profile` the session cookies its last one held and it
    lacks; how many it was given. One the site set again since is left as the browser has it."""
    kept = await asyncio.to_thread(_read, profile)
    if not kept:
        return 0
    try:
        have = {_key(c) for c in await context.cookies()}
        given = [c for c in kept if _key(c) not in have]
        if given:
            await context.add_cookies(given)
    except Exception as error:  # noqa: BLE001 - a browser that will not take them starts without
        log.warning("the session cookies of %s were not given back: %s", profile, error)
        return 0
    return len(given)
