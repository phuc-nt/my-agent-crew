"""The user agent a browser of the crew gives: the one its Chromium sends, with
`HeadlessChrome` said as `Chrome`. A browser nobody sees still browses for its owner, on the
sites the owner signs in to, and some of them (Goodreads, behind its firewall) answer a browser
that names itself headless with an empty page. Nothing else is hidden: the page can still tell
it is driven (`navigator.webdriver`)."""

from __future__ import annotations

from typing import Any

HEADLESS, PLAIN = "HeadlessChrome/", "Chrome/"
# Asked once a process for each channel: the installed browser does not change while the
# server runs (an install asks for a restart).
_KNOWN: dict[str, str] = {}


async def user_agent(chromium: Any, *, channel: str, **options: Any) -> str:
    """What a Chromium of `channel` gives as its user agent, without `Headless`. It is asked of
    one started with `options`, the proxy and switches of the browser it is for, so the one
    asked runs no errand around them either."""
    if (known := _KNOWN.get(channel)) is None:
        browser = await chromium.launch(channel=channel, **options)
        try:
            page = await browser.new_page()
            known = str(await page.evaluate("navigator.userAgent")).replace(HEADLESS, PLAIN)
        finally:
            await browser.close()
        _KNOWN[channel] = known
    return known
