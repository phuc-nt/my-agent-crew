"""The crew's named browser profiles and Live View minutes as `config.yaml` and the
environment set them, what is refused, and where a named profile's login is kept: under the
browser folder no agent's shell may read."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from agent_browser.settings import profile_dir

from my_agent_crew.config_browser_profiles import (
    browser_profiles,
    crew_browser,
    live_minutes,
    parse_profiles,
)
from my_agent_crew.server.routes_browser import read_browser
from my_agent_crew.tools.private_paths import is_private
from tests.browser_crew import built, crew_home

BANK = "browser_enabled: true\nbrowser_live_minutes: 20\nbrowser_profiles:\n  bank:\n" + (
    "    hosts: [Bank.example]\n    agents: [coach]\n    refresh: 30m\n"
)


def test_the_file_names_profiles_and_the_environment_replaces_them(tmp_path: Path):
    env = crew_home(tmp_path, BANK, coach="browser: read\n")
    profiles, minutes = crew_browser(Path(env["MY_AGENT_HOME"]), env)

    [bank] = profiles.named.values()
    assert (bank.name, bank.hosts, bank.agents, bank.refresh) == (
        "bank",
        ("bank.example",),
        ("coach",),
        "30m",
    )
    assert minutes == 20
    shop = {"shop": {"hosts": "shop.example", "agents": ["coach"]}}
    over = {"MY_AGENT_BROWSER_PROFILES": json.dumps(shop), "MY_AGENT_BROWSER_LIVE_MINUTES": "5"}
    replaced = browser_profiles(over, {"browser_profiles": {"bank": {"hosts": ["b"]}}})
    assert list(replaced.named) == ["shop"] and live_minutes(over, {}) == 5
    assert not parse_profiles(None).named and live_minutes({}, {}) == 15


@pytest.mark.parametrize(
    "raw",
    [
        ["bank"],
        {"bank": "bank.example"},
        {"bank": {"hosts": []}},
        {"bank": {"hosts": ["b.example"], "cookies": "x"}},
        {"bank": {"hosts": ["b.example"], "agents": [1]}},
    ],
)
def test_a_profile_said_wrong_is_refused(raw):
    with pytest.raises(ValueError):
        parse_profiles(raw)


def test_live_minutes_out_of_range_and_env_that_is_no_json_are_refused():
    for minutes in ("0", "61"):
        with pytest.raises(ValueError):
            live_minutes({"MY_AGENT_BROWSER_LIVE_MINUTES": minutes}, {})
    with pytest.raises(ValueError):
        browser_profiles({"MY_AGENT_BROWSER_PROFILES": "bank"}, {})


def test_the_server_holds_the_profiles_and_their_logins_are_closed_to_the_shell(tmp_path):
    env = crew_home(tmp_path, BANK, coach="browser: read\n")

    rt = built(env)

    pool = rt.browsers.pool
    assert list(pool.profiles.named) == ["bank"] and rt.browsers.live.minutes == 20
    kept = profile_dir(pool.root, "@bank")
    assert kept == Path(env["MY_AGENT_HOME"]) / "browser" / "profiles" / "bank"
    assert is_private(kept / "Cookies")


async def test_an_agent_s_browser_names_the_profiles_lent_to_it_for_their_live_views(tmp_path):
    rt = built(crew_home(tmp_path, BANK, coach="browser: read\n", scout="browser: read\n"))

    assert (await read_browser("coach", rt))["profiles"] == ["bank"]
    assert (await read_browser("scout", rt))["profiles"] == []
