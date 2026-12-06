"""The browser speaks the engine's words: each group of `agent_browser.texts` is taken whole
from an engine module, with the same placeholders as the package's English, so a word the
package formats never misses a field."""

from __future__ import annotations

import importlib
import string

import pytest
from agent_browser import texts
from agent_browser.texts import browser

import my_agent_crew  # noqa: F401 - installs the words
from my_agent_crew import texts_browser
from my_agent_crew.browser.words import common, install

GROUPS = {
    "browser": "texts_browser",
    "fence": "texts_browser_fence",
    "files": "texts_browser_files",
    "live": "texts_browser_live",
    "recipes": "texts_browser_recipes",
    "tools": "texts_browser_tools",
}


def fields(word: object) -> set[str]:
    if not isinstance(word, str):
        return set()
    return {name for _, name, _, _ in string.Formatter().parse(word) if name is not None}


def english(group: str) -> dict[str, object]:
    module = importlib.reload(importlib.import_module(f"agent_browser.texts.{group}"))
    words = {n: getattr(module, n) for n in texts.names(module)}
    install()  # the reload put the English back
    return words


@pytest.mark.parametrize("group", [*GROUPS, "common"])
def test_every_word_has_the_placeholders_of_the_english(group):
    source = (
        common() if group == "common" else importlib.import_module(f"my_agent_crew.{GROUPS[group]}")
    )
    for name, word in english(group).items():
        assert fields(getattr(source, name)) == fields(word), name


def test_the_engine_words_are_the_ones_said():
    assert browser.NO_TAB == texts_browser.NO_TAB
    assert browser.DEFAULT_ASK_WORDS == texts_browser.DEFAULT_ASK_WORDS
