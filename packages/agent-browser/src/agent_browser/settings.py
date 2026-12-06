"""How a browser is run: which Chromium, how long an unused one stays up, how many tabs it
holds, which words make an action stop for a person, and what one agent may do with it.
Reading these from a file or the environment is the harness's part."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from agent_browser.texts import browser as t

# What an agent's browser may do, from nothing to the most.
BROWSER_OFF, BROWSER_READ, BROWSER_ACT = "off", "read", "act"
BROWSER_MODES = (BROWSER_OFF, BROWSER_READ, BROWSER_ACT)
# The Chromium Playwright ships, pinned with the package, or the Chrome installed here.
CHANNELS = ("chromium", "chrome")


def profile_dir(root: Path, agent_id: str) -> Path:
    """The folder a browser keeps its logins in: one agent's own, or a named profile's
    (`@name`, under `profiles/`). An id that is not one plain name would be a folder somewhere
    else, another agent's among them; `profiles` is the named ones' and no agent's."""
    named = agent_id.startswith("@")
    name = agent_id[1:] if named else agent_id
    if Path(name).name != name or name in ("", ".", "..") or (name == "profiles" and not named):
        raise ValueError(f"not an agent id: {agent_id!r}")
    return root / "profiles" / name if named else root / name


def default_ask_words() -> tuple[str, ...]:
    """Read when settings are made, so the words a harness installed (`texts.use`) count."""
    return tuple(t.DEFAULT_ASK_WORDS)


@dataclass(frozen=True)
class BrowserSettings:
    enabled: bool = False
    channel: str = "chromium"
    # An agent's browser nobody used for this long is stopped; the next call starts it again.
    idle_minutes: int = 10
    # Tabs one agent's browser holds at once, over all its conversations.
    max_tabs: int = 5
    # Element names that stop an action for a person. Empty turns this soft guard off; the
    # hard refusals (private addresses, password fields) are code and stay.
    ask_patterns: tuple[str, ...] = field(default_factory=default_ask_words)
    # The two below are one agent's own.
    mode: str = BROWSER_OFF
    # Hosts the agent goes to without asking, and outside which it always asks. Empty means
    # no list: every navigation is asked for like any other change.
    hosts: tuple[str, ...] = ()
    # Whether recipe runs note the calls the pages make (their shape, never their values).
    map: bool = False
    # Hosts a recipe runs on at most once in so many minutes: (host pattern, minutes).
    paces: tuple[tuple[str, int], ...] = ()

    @property
    def reads(self) -> bool:
        return self.enabled and self.mode != BROWSER_OFF

    @property
    def acts(self) -> bool:
        return self.enabled and self.mode == BROWSER_ACT
