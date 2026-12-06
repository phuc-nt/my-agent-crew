"""What a recipe reads of a page: whether what a step expects is there, the lines a `read`
step keeps, and the page as it is when a step fails."""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any

from agent_browser.kit import Kit, from_browser, look, one_line
from agent_browser.recipe_expect import Expect
from agent_browser.snapshot import Snapshot, same_name
from agent_browser.texts import recipes as r
from agent_browser.tool import ToolError

POLL_SECONDS = 0.25
OUTLINE_CHARS = 6_000


def read_lines(snapshot: Snapshot, query: str) -> str:
    """The lines that hold `query`, each with the lines under it; every line for none."""
    lines, kept, under = snapshot.lines, [], -1
    wanted = query.casefold()
    for line in lines:
        if under >= 0 and line.indent > under:
            kept.append(line)
            continue
        under = -1
        if not wanted or wanted in line.text.casefold():
            kept.append(line)
            under = line.indent if wanted else -1
    return "\n".join(" " * line.indent + line.drawn for line in kept)


async def _there(kit: Kit, tab: Any, expect: Expect) -> bool:
    if expect.url:
        return re.search(expect.url, tab.page.url) is not None
    if expect.text:
        body = await tab.page.locator("body").inner_text()
        return expect.text.casefold() in body.casefold()
    _url, snapshot = await look(kit, tab)
    role = expect.role.casefold()
    return any(
        line.role.casefold() == role and (not expect.name or same_name(line.name, expect.name))
        for line in snapshot.lines
    )


def told(expect: Expect) -> str:
    if expect.url:
        return r.EXPECT_URL.format(pattern=one_line(expect.url, 120))
    if expect.text:
        return r.EXPECT_TEXT.format(text=one_line(expect.text, 120))
    return r.EXPECT_ELEMENT.format(role=expect.role, name=one_line(expect.name, 80))


async def met(kit: Kit, tab: Any, expect: Expect) -> None:
    """Wait until the page has what is expected, or fail the step saying what was not."""
    end = time.monotonic() + expect.seconds
    while True:
        try:
            if await _there(kit, tab, expect):
                return
        except Exception as exc:
            if not from_browser(exc):
                raise
        if time.monotonic() >= end:
            raise ToolError(r.EXPECT_UNMET.format(what=told(expect), seconds=round(expect.seconds)))
        await asyncio.sleep(POLL_SECONDS)


async def outline_of(kit: Kit, tab: Any) -> str:
    """The page as it is when a step failed, cut short; "" for a page that cannot be read."""
    try:
        _url, snapshot = await look(kit, tab)
    except Exception:  # noqa: BLE001 - whatever keeps it from being read, the failure is told
        return ""
    return read_lines(snapshot, "")[:OUTLINE_CHARS]
