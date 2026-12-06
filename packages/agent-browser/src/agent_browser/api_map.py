"""The calls a site's pages make behind them, as the browser saw them during recipe runs:
their shape and never their values.

For each host, one entry per method and path, with numbers and ids in the path written
`{id}`: the names of its query keys, of the keys it sends and gets back, its last status,
and the names of the cookies and headers it carried. Of a header's value only the few a
call needs again are kept (`accept`, `content-type`, `x-requested-with`)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from agent_browser.json_pick import shape
from agent_browser.policy import host_allowed, host_of
from agent_browser.recipe_api import HEADERS

ID = re.compile(r"^(\d+|[0-9a-fA-F-]{16,}|[A-Za-z0-9_-]*\d[A-Za-z0-9_-]{7,})$")
KINDS = ("xhr", "fetch")
MOST_BODY = 2_000_000
MOST_CALLS = 200


def template(path: str) -> str:
    return "/".join("{id}" if ID.match(part) else part for part in path.split("/"))


def _sent(text: str | None) -> tuple[list[str], str]:
    try:
        body = json.loads(text or "")
    except ValueError:
        return sorted(k for k, _ in parse_qsl(text or "")), ""
    if not isinstance(body, dict):
        return [], ""
    operation = body.get("operationName")
    return sorted(map(str, body)), operation if isinstance(operation, str) else ""


def entry_of(
    method: str, url: str, status: int, headers: dict[str, str], sent: str | None, data: Any
) -> dict[str, Any]:
    keys, operation = _sent(sent)
    cookies = [c.split("=", 1)[0].strip() for c in headers.get("cookie", "").split(";")]
    return {
        "method": method,
        "path": template(urlsplit(url).path or "/"),
        "query": sorted({k for k, _ in parse_qsl(urlsplit(url).query)}),
        "sends": keys,
        "operation": operation,
        "status": status,
        "returns": sorted(shape(data)),
        "cookies": sorted(c for c in cookies if c),
        "headers": sorted(h for h in headers if h != "cookie"),
        "keep": {h: headers[h][:100] for h in HEADERS if h in headers},
    }


class SiteMaps:
    """One file a host, in a folder the agent's file tools do not reach."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def _path(self, host: str) -> Path:
        return self.folder / f"{re.sub(r'[^a-z0-9.-]', '_', host.lower())[:120]}.json"

    def of(self, host: str) -> dict[str, Any]:
        try:
            return json.loads(self._path(host).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def add(self, host: str, entry: dict[str, Any]) -> None:
        calls = self.of(host)
        key = f"{entry['method']} {entry['path']}"
        entry["runs"] = calls.get(key, {}).get("runs", 0) + 1
        calls[key] = entry
        self.folder.mkdir(parents=True, exist_ok=True)
        kept = dict(list(calls.items())[-MOST_CALLS:])
        self._path(host).write_text(json.dumps(kept, indent=1, sort_keys=True), "utf-8")

    def knows(self, method: str, url: str) -> bool:
        """Whether a call of this method and path was seen made by the site's own page."""
        path = template(urlsplit(url).path or "/")
        return f"{method} {path}" in self.of(host_of(url))


async def _noted(maps: SiteMaps, response: Any) -> None:
    request = response.request
    if "json" not in (response.headers.get("content-type") or ""):
        return
    try:
        data = await response.json()
    except Exception:  # an answer that says JSON and is not, or one gone with its page
        return
    headers = await request.all_headers()
    entry = entry_of(request.method, request.url, response.status, headers, request.post_data, data)
    maps.add(host_of(request.url), entry)


@contextlib.asynccontextmanager
async def recorded(page: Any, maps: SiteMaps | None, hosts: tuple[str, ...]) -> AsyncIterator[None]:
    """Note the calls the page makes to the recipe's hosts while the block runs."""
    if maps is None:
        yield
        return
    waiting: set[asyncio.Task[None]] = set()

    def heard(response: Any) -> None:
        request = response.request
        if request.resource_type in KINDS and host_allowed(host_of(request.url), hosts):
            task = asyncio.ensure_future(_noted(maps, response))
            waiting.add(task)
            task.add_done_callback(waiting.discard)

    page.on("response", heard)
    try:
        yield
    finally:
        page.remove_listener("response", heard)
        if waiting:
            await asyncio.wait(set(waiting), timeout=5)
