"""The words of the browser: English here, replaced as a whole by a harness that speaks
another language.

Each module of this folder is one group of words. Every module of the package reads a word
at the moment it says it (`t.NO_TAB`, never a name imported once), so `use` takes effect for
all of them, the tools already built included."""

from __future__ import annotations

from types import ModuleType
from typing import Any

from agent_browser.texts import browser, common, fence, files, live, recipes, tools

GROUPS: dict[str, ModuleType] = {
    "browser": browser,
    "common": common,
    "fence": fence,
    "files": files,
    "live": live,
    "recipes": recipes,
    "tools": tools,
}


def names(group: ModuleType) -> list[str]:
    return [n for n in vars(group) if n.isupper() and not n.startswith("_")]


def use(**sources: Any) -> None:
    """Take every word of the named groups from `sources` (a module or any object with the
    same names). A source that lacks a word is refused whole, so a harness never speaks half
    in one language: `use(browser=my_texts.browser, fence=my_texts.fence)`."""
    unknown = set(sources) - set(GROUPS)
    if unknown:
        raise ValueError(f"no such group of words: {', '.join(sorted(unknown))}")
    for group, source in sources.items():
        missing = [n for n in names(GROUPS[group]) if not hasattr(source, n)]
        if missing:
            raise ValueError(f"{group} lacks {', '.join(missing)}")
    for group, source in sources.items():
        for name in names(GROUPS[group]):
            setattr(GROUPS[group], name, getattr(source, name))
