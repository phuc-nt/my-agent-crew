"""The browser speaks the engine's language: every word of `agent_browser.texts` is taken
from the engine's own text modules, as the package is first imported with the engine."""

from __future__ import annotations

from types import SimpleNamespace

from agent_browser import texts as words

from my_agent_crew import (
    texts,
    texts_browser,
    texts_browser_fence,
    texts_browser_files,
    texts_browser_live,
    texts_browser_login,
    texts_browser_recipes,
    texts_browser_tools,
)


def common() -> SimpleNamespace:
    """The few words the browser shares with the rest of the engine."""
    return SimpleNamespace(
        TOOL_FAILED=texts.TOOL_FAILED,
        OUTPUT_TRUNCATED=texts.OUTPUT_TRUNCATED,
        WORKSPACE_ESCAPE=texts.WORKSPACE_ESCAPE,
        WORKSPACE_WRITE_OUTSIDE=texts.WORKSPACE_WRITE_OUTSIDE,
        IMAGE_EMPTY=texts.IMAGE_EMPTY,
        LOGIN_OPEN=texts_browser_login.LOGIN_OPEN,
    )


def install() -> None:
    words.use(
        browser=texts_browser,
        common=common(),
        fence=texts_browser_fence,
        files=texts_browser_files,
        live=texts_browser_live,
        recipes=texts_browser_recipes,
        tools=texts_browser_tools,
    )
