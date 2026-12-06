"""How one call is given the browser it asked for: started if it is not up, refused in words
the model can act on when a person holds it, another agent holds its named profile, or it
went away as it came up. The pool's errors stay the pool's; these are the tools'."""

from __future__ import annotations

from typing import TYPE_CHECKING

from agent_browser.fence import first_line
from agent_browser.profiles import Busy, claim
from agent_browser.session import Held, Reserved, Session
from agent_browser.texts import browser as t
from agent_browser.texts import common as c
from agent_browser.texts import live as v
from agent_browser.tool import ToolError

if TYPE_CHECKING:
    from agent_browser.kit import Kit


async def started(kit: Kit, key: str) -> Session:
    """The browser `key` for the agent of `kit`, lent to it when it is a named profile."""
    pool = kit.pool
    try:
        session = await pool.session(key)
    except Reserved as exc:  # a person is signing in on the agent's profile
        raise ToolError(c.LOGIN_OPEN) from exc
    except Held as exc:  # a person drives it in a Live View
        raise ToolError(v.HELD) from exc
    except Exception as exc:  # noqa: BLE001 - whatever kept it from starting
        raise ToolError(t.BROWSER_DOWN.format(error=first_line(exc))) from exc
    if pool.running(key) is not session:  # stopped as it came up
        gone = pool.left[kit.agent_id] != kit.born
        raise ToolError(t.BROWSER_GONE if gone else t.BROWSER_STOPPED)
    if key != kit.agent_id:
        try:
            await claim(session, kit.agent_id, pool.clock())
        except Busy as exc:
            raise ToolError(v.BUSY.format(profile=exc.profile, holder=exc.holder)) from exc
    return session
