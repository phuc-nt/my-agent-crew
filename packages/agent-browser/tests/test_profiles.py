"""Named profiles: read and checked once, found by host for the agents granted them, kept in
a folder of their own, and lent to one agent at a time."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from agent_browser.profiles import HOLD_SECONDS, Busy, Profile, Profiles, claim
from agent_browser.settings import profile_dir

BANK = Profile("bank", ("bank.example", "*.bank.example"), ("coach", "scout"))
MAIL = Profile("mail", ("mail.example",), ("coach",))


def test_a_profile_is_found_by_host_for_the_agents_granted_it():
    profiles = Profiles([BANK, MAIL])

    assert profiles.for_host("coach", "login.bank.example") is BANK
    assert profiles.for_host("coach", "mail.example") is MAIL
    assert profiles.for_host("scout", "mail.example") is None
    assert profiles.for_host("other", "bank.example") is None
    assert profiles.hosts_of("scout") == BANK.hosts
    assert profiles.by_key("@bank") is BANK and profiles.by_key("bank") is None
    assert profiles.key_of("bank") == "@bank" and profiles.key_of("coach") == "coach"


@pytest.mark.parametrize(
    "made",
    [
        [Profile("a/b", ("x.example",))],
        [Profile("@a", ("x.example",))],
        [Profile("..", ("x.example",))],
        [Profile("a", ())],
        [Profile("a", ("x.example",)), Profile("a", ("y.example",))],
        [Profile("a", ("*.x.example",), ("coach",)), Profile("b", ("pay.x.example",), ("coach",))],
    ],
)
def test_a_profile_that_could_not_be_told_apart_is_refused(made):
    with pytest.raises(ValueError):
        Profiles(made)


def test_two_agents_may_each_have_a_profile_for_one_host():
    Profiles([Profile("a", ("x.example",), ("coach",)), Profile("b", ("x.example",), ("scout",))])


def test_a_named_profile_keeps_its_folder_apart_from_the_agents():
    root = Path("/b")

    assert profile_dir(root, "@bank") == root / "profiles" / "bank"
    assert profile_dir(root, "coach") == root / "coach"
    for bad in ("profiles", "@", "@..", "@a/b"):
        with pytest.raises(ValueError):
            profile_dir(root, bad)


class Tabs:
    def __init__(self) -> None:
        self.open = ["t1", "t2"]

    def all(self) -> list[str]:
        return list(self.open)

    async def close(self, tab: str) -> None:
        self.open.remove(tab)


async def test_one_agent_holds_a_profile_and_another_takes_it_once_left():
    session = SimpleNamespace(agent_id="@bank", holder="", busy=0, used=100.0, tabs=Tabs())

    await claim(session, "coach", 100.0)
    await claim(session, "coach", 101.0)
    with pytest.raises(Busy) as busy:
        await claim(session, "scout", 100.0 + HOLD_SECONDS - 1)
    session.busy = 1
    with pytest.raises(Busy):
        await claim(session, "scout", 100.0 + HOLD_SECONDS + 1)
    session.busy = 0
    await claim(session, "scout", 100.0 + HOLD_SECONDS + 1)

    assert (busy.value.profile, busy.value.holder) == ("bank", "coach")
    assert session.holder == "scout" and session.tabs.open == []
