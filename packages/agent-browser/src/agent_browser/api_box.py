"""A profile's session box: the cookies of a recipe's hosts, for a call made with no browser.

There is one writer at a time. While the profile's browser is up, Chromium holds the cookies
and the box is filled from it after each run; with the browser down, a call made without it
reads the box and writes back what the site set. The next browser run takes those back
first, and a browser that restarted gets back the session cookies it dropped. The box is
kept beside the recipes' records, where the agent's file tools do not reach, and holds
values: it is a sign-in like the profile itself."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


def _for(domain: str, host: str) -> bool:
    domain = domain.lstrip(".").lower()
    return host == domain or host.endswith("." + domain)


def _of(domain: str, hosts: tuple[str, ...]) -> bool:
    return any(
        _for(domain, h.removeprefix("*.")) or _for(h.removeprefix("*."), domain.lstrip("."))
        for h in hosts
    )


@dataclass(frozen=True)
class Box:
    path: Path

    def read(self) -> dict[str, Any]:
        try:
            found = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            found = {}
        return {"cookies": found.get("cookies", []), "dirty": bool(found.get("dirty"))}

    @property
    def filled(self) -> bool:
        return bool(self.read()["cookies"])

    def write(self, cookies: list[dict[str, Any]], dirty: bool) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_name(f".{self.path.name}.{os.getpid()}.tmp")
        temp.write_text(json.dumps({"cookies": cookies, "dirty": dirty}), encoding="utf-8")
        os.chmod(temp, 0o600)
        temp.replace(self.path)

    def header(self, url: str) -> str:
        """The `cookie` header a request to `url` carries."""
        parts, now = urlsplit(url), time.time()
        host, path = (parts.hostname or "").lower(), parts.path or "/"
        sent = [
            f"{c['name']}={c['value']}"
            for c in self.read()["cookies"]
            if _for(c.get("domain", ""), host)
            and path.startswith(c.get("path") or "/")
            and (not c.get("secure") or parts.scheme == "https")
            and (c.get("expires", -1) in (-1, None) or c["expires"] > now)
        ]
        return "; ".join(sent)

    def took(self, url: str, set_cookies: list[str]) -> None:
        """Keep what an answer set, to be handed to the browser when it next runs."""
        if not set_cookies:
            return
        host, cookies = (urlsplit(url).hostname or "").lower(), self.read()["cookies"]
        for line in set_cookies:
            try:
                parsed = SimpleCookie()
                parsed.load(line)
            except CookieError:
                continue
            for name, morsel in parsed.items():
                domain = morsel["domain"] or host
                path = morsel["path"] or "/"
                cookies = [
                    c
                    for c in cookies
                    if (c["name"], c.get("domain", "").lstrip("."), c.get("path"))
                    != (name, domain.lstrip("."), path)
                ]
                age = str(morsel["max-age"])
                if age.lstrip("-").isdigit() and int(age) <= 0:
                    continue  # the site took it back
                expires = time.time() + int(age) if age.isdigit() else -1
                cookies.append(
                    {
                        "name": name,
                        "value": morsel.value,
                        "domain": domain,
                        "path": path,
                        "expires": expires,
                        "secure": bool(morsel["secure"]),
                        "httpOnly": bool(morsel["httponly"]),
                        "sameSite": "Lax",
                    }
                )
        self.write(cookies, True)


async def kept_from(box: Box, session: Any, hosts: tuple[str, ...]) -> None:
    """Fill the box from the browser, which holds the profile's cookies while it is up."""
    if box.read()["dirty"]:
        await given_to(box, session)
    cookies = await session.context.cookies()
    box.write([c for c in cookies if _of(c.get("domain", ""), hosts)], False)


def _key(cookie: dict[str, Any]) -> tuple[str, str, str]:
    return (cookie["name"], cookie.get("domain", "").lstrip("."), cookie.get("path") or "/")


async def given_to(box: Box, session: Any) -> None:
    """Hand the browser what was set while it was down, and the sign-ins it lost.

    Chromium drops session cookies (no expiry) when it stops, which it does after an idle
    while; the box kept them from its last run, so a fresh browser gets back those it lacks."""
    found = box.read()
    cookies = found["cookies"]
    if found["dirty"]:
        given = cookies
    else:
        have = {_key(c) for c in await session.context.cookies()}
        given = [c for c in cookies if c.get("expires", -1) in (-1, None) and _key(c) not in have]
    if given:
        await session.context.add_cookies(given)
    if found["dirty"]:
        box.write(cookies, False)
