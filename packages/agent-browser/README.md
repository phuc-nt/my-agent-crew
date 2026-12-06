# agent-browser

A guarded browser for language-model agents. Each agent gets its own Chromium profile,
started on its first call and stopped when idle. Pages come back as an outline with element
refs inside a data fence. Every connection the browser makes goes through a local filtering
proxy that refuses private, loopback and link-local addresses.

The package does not depend on any agent framework. A harness plugs in through small ports
and uses the tools as plain data: name, JSON schema, async runner, and the rules for when a
person must approve a call.

## Tools

| Tool | Mode | What it does |
| --- | --- | --- |
| `browser_navigate` | read | Opens a page in a tab and reports what it shows |
| `browser_snapshot` | read | Outlines the page with refs the action tool can name |
| `browser_text` | read | The page's readable text, in parts |
| `browser_tabs` | read | Lists or closes the caller's tabs |
| `browser_screenshot` | read | Saves a picture to the workspace; describes it when vision is wired in |
| `browser_pdf` | read | Saves the page as a PDF in the workspace |
| `browser_act` | act | Clicks, types, selects, presses a key or uploads a workspace file |
| `browser_download` | act | Clicks something and keeps the file it sends, quarantined |

Some calls stop for a person:

- Opening a host outside the agent's list.
- Acting on an element whose name contains an ask word (pay, delete, send, ...).
- Uploading a file.

Password fields and private addresses are refused outright, and no setting turns that off.

## Use from Python

```python
from pathlib import Path

from agent_browser.gate import DenyGate, call
from agent_browser.pool import BrowserPool
from agent_browser.settings import BrowserSettings
from agent_browser.tools import build_browser_tools

settings = BrowserSettings(enabled=True, mode="read", hosts=("example.org",))
pool = BrowserPool(Path("~/.agent-browser/profiles").expanduser(), settings)
tools = {t.name: t for t in build_browser_tools(pool, "agent", settings, Path("work"), 40_000)}
print(await call(tools["browser_navigate"], {"url": "https://example.org/"}, DenyGate()))
await pool.stop_all()
```

A harness with its own approvals reads `requires_approval`, `ask_when` and `allow_when` from
each `Tool` and skips `gate.call`.

## Ports

Each port has a default that works with no harness at all.

| Port | Where | Default |
| --- | --- | --- |
| `Owner` | `build_browser_tools(owner=...)`: returns the conversation whose tabs a call sees | one shared owner |
| `Inside` | `build_browser_tools(inside=...)`: holds a model's path to the workspace | `ports.inside_workspace` |
| `Vision` | `build_browser_tools(vision=...)`: `async describe(url, question)` for screenshots | none |
| `Egress` | `BrowserPool(egress=...)`: `count(host)` for every connection | none |
| `Resolver` | `BrowserPool(resolver=...)`: host to addresses | `socket.getaddrinfo` |
| `Places` | where profiles, recipes and maps live | `HomePlaces` under `$AGENT_BROWSER_HOME` or `~/.agent-browser` |
| `Events` | `emit(kind, **fields)` | `NoEvents`; `JsonLinesEvents(path)` |
| `Gate` | `needs_ask` and `decide` around a call | `DenyGate` refuses whatever would ask |

Words are English by default. `agent_browser.texts.use(browser=..., common=..., fence=...,
files=..., tools=...)` replaces whole groups, for example to translate them. A source that
lacks any word is refused.

## MCP server

```bash
pip install 'agent-browser[mcp]'
playwright install chromium
agent-browser mcp --host example.org --host docs.example.org
```

The server exposes the six read tools over stdio. It has no person to ask, so it opens pages
only on the hosts given with `--host`, and every other call that would ask is refused.
Profiles and the workspace live under `$AGENT_BROWSER_HOME` (default `~/.agent-browser`).
Profiles hold sign-ins, so keep that folder private.
