"""The page a person drives a Live View from: a picture of the browser that takes the
pointer, the wheel and the keys, a box for text, and Done and Extend, shown once the view is
open (a password may come first). Its script is served
apart (`live.js`), so a page that allows no inline script still runs it. The page finds its
routes from its own address, wherever a harness mounts them."""

from __future__ import annotations

from html import escape
from importlib.resources import files

from agent_browser.texts import live as v

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{title}</title>
<style>
[hidden]{{display:none!important}}
body{{margin:0;font:14px system-ui,sans-serif;background:#111;color:#eee}}
header{{display:flex;gap:8px;align-items:center;padding:6px 8px;flex-wrap:wrap}}
header b{{flex:1}} input{{font:inherit;padding:4px}} button{{font:inherit;padding:4px 10px}}
canvas{{display:block;max-width:100%;margin:0 auto;background:#222;outline:none;touch-action:none}}
#ended{{display:none;padding:24px;text-align:center}}
</style></head>
<body data-ended="{ended}">
<header><b>{title}</b>
<span id="gate"><input id="password" type="password" autocomplete="current-password"
 placeholder="{password}" aria-label="{password}"><button id="open">{open}</button>
<span id="refused" hidden>{refused}</span></span>
<span id="controls" hidden><span>{until} <span id="until"></span></span>
<input id="text" autocomplete="off" placeholder="{text}" aria-label="{text}">
<button id="send">{send}</button><button id="extend">{extend}</button>
<button id="done">{done}</button></span></header>
<canvas id="screen" tabindex="0" width="1280" height="720" hidden></canvas>
<p id="ended">{ended}</p>
<script src="{script}"></script>
</body></html>
"""


def script() -> str:
    """The page's script, kept beside this module as `live.js`."""
    return files("agent_browser").joinpath("live.js").read_text(encoding="utf-8")


def page(profile: str, script: str) -> str:
    """The Live View page of `profile`, loading its script from `script`."""
    return PAGE.format(
        title=escape(v.PAGE_TITLE.format(profile=profile)),
        ended=escape(v.PAGE_ENDED),
        until=escape(v.PAGE_UNTIL),
        password=escape(v.PAGE_PASSWORD),
        open=escape(v.PAGE_OPEN),
        refused=escape(v.PAGE_REFUSED),
        text=escape(v.PAGE_TEXT),
        send=escape(v.PAGE_SEND),
        extend=escape(v.PAGE_EXTEND),
        done=escape(v.PAGE_DONE),
        script=escape(script),
    )
