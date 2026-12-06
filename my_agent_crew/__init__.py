"""my-agent-crew: one general-purpose agent, tools, skills, and a web UI."""

__version__ = "0.48.2"

# The browser package speaks English until told otherwise; every part of the engine that
# uses it (the browser tools, the web fence, the outbound check) speaks the engine's words.
# A script's child runs with no site packages, and so with no browser package: it has
# none of those parts to speak for, and must still import the engine.
try:
    from my_agent_crew.browser.words import install as _install_browser_words
except ModuleNotFoundError as missing:
    if missing.name != "agent_browser":
        raise
else:
    _install_browser_words()
