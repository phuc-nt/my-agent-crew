"""Where an agent's browser recipes are kept on this machine, and who hears of them.

An agent's recipes are files in its folder (`agents/<id>/recipes/*.yaml`), and the crew's
shared ones are `recipes/*.yaml` under the home. What the browser knows of each (runs per
rung, broken, the last versions, a fix waiting) lives under the browser root, where no file
tool goes. A recipe that broke, and a fix of one that acts, are notices in the inbox."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any
from weakref import WeakKeyDictionary

from agent_browser.ports import Events, NoEvents
from agent_browser.recipe_store import RecipeBook

from my_agent_crew import texts_browser_recipes as words
from my_agent_crew.activity.notices import record_notice

if TYPE_CHECKING:
    from agent_browser.pool import BrowserPool

    from my_agent_crew.activity.hub import ActivityHub

STATE = ".recipes"
SHARED_STATE = ".shared"
_HEARD: WeakKeyDictionary[Any, Events] = WeakKeyDictionary()


def shared_folder(home: Path) -> Path:
    return home / "recipes"


def own_folder(home: Path, agent_id: str) -> Path:
    """Under `agents/<id>/` for every agent, the master too: its own folder is the home,
    where `recipes/` is the crew's."""
    return home / "agents" / agent_id / "recipes"


def book_for(root: Path, agent_id: str) -> RecipeBook:
    """`root` is the browser root (`<home>/browser`)."""
    state, home = root / STATE, root.parent
    return RecipeBook(
        own_folder(home, agent_id), state / agent_id, shared_folder(home), state / SHARED_STATE
    )


class NoticeEvents:
    """The package's events, the ones a person acts on as notices in the inbox."""

    def __init__(self, hub: ActivityHub) -> None:
        self.hub = hub

    def emit(self, kind: str, **fields: Any) -> None:
        agent, name = str(fields.get("agent", "")), str(fields.get("name", ""))
        if kind == "recipe_broken":
            title = words.NOTICE_BROKEN_TITLE.format(name=name)
            text = words.NOTICE_BROKEN.format(name=name, error=fields.get("error", ""))
        elif kind == "recipe_proposal":
            title = words.NOTICE_PROPOSAL_TITLE.format(name=name)
            text = words.NOTICE_PROPOSAL.format(
                name=name, version=fields.get("version", ""), why=fields.get("why", "")
            )
        else:
            return
        record_notice(self.hub, agent, title, text)


def hear(pool: BrowserPool | None, hub: ActivityHub) -> None:
    if pool is not None:
        _HEARD[pool] = NoticeEvents(hub)


class Heard:
    """The events of a pool, told to whoever hears it when they happen: the tools are
    built before the hub that keeps notices is."""

    def __init__(self, pool: BrowserPool) -> None:
        self.pool = pool

    def emit(self, kind: str, **fields: Any) -> None:
        _HEARD.get(self.pool, NoEvents()).emit(kind, **fields)


def events_of(pool: BrowserPool | None) -> Events:
    return NoEvents() if pool is None else Heard(pool)
