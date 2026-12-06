"""What the browser needs from the harness it runs in, each with a default that serves when
it runs on its own (the MCP server, the tests).

- `Owner`: whose tabs a call sees: a conversation id, or None for the one owner a job has.
- `Egress`: told of every host the browser opens a connection to.
- `Vision`: reads a picture, for the screenshot tool; None where there is no such model.
- `Inside`: a path the model gave, made a file under the workspace or refused.
- `Places`: the folders the browser keeps its profiles, recipes and site maps in.
- `Events`: told what the browser did, for a harness's own record of runs.

Approval (`gate.py`) and words (`texts`) are the other two ways a harness shapes it."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from agent_browser.texts import common as c
from agent_browser.tool import ToolError

Owner = Callable[[], "str | None"]
Inside = Callable[[Path, str], Path]


def no_owner() -> str | None:
    return None


class Egress(Protocol):
    def count(self, host: object) -> None: ...


class NoEgress:
    def count(self, host: object) -> None:
        return None


class VisionError(Exception):
    """The model that reads pictures failed; its words may repeat what it was sent."""


class Vision(Protocol):
    async def describe(self, url: str, question: str) -> tuple[str, float | None]:
        """What the model says of the picture at the data `url`, and what it charged."""
        ...


def inside_workspace(root: Path, relative: str) -> Path:
    """A path under `root`, checked on the lexical path so `..` cannot walk out. A link a
    person placed inside the workspace is followed like any other entry; an absolute path
    is fine when it lands inside."""
    base = root.resolve()
    lexical = Path(os.path.normpath(base / Path(relative).expanduser()))
    inside = lexical if lexical.is_relative_to(base) else lexical.resolve()
    if not inside.is_relative_to(base):
        raise ToolError(c.WORKSPACE_ESCAPE)
    return inside


class Places(Protocol):
    @property
    def profiles(self) -> Path: ...
    @property
    def recipes(self) -> Path: ...
    @property
    def maps(self) -> Path: ...


@dataclass(frozen=True)
class HomePlaces:
    """Everything under one folder, `~/.agent-browser` unless told otherwise. The profiles
    folder holds sign-ins: keep it out of reach of every file tool of the harness."""

    root: Path

    @classmethod
    def default(cls) -> HomePlaces:
        return cls(Path(os.environ.get("AGENT_BROWSER_HOME", "~/.agent-browser")).expanduser())

    @property
    def profiles(self) -> Path:
        return self.root / "profiles"

    @property
    def recipes(self) -> Path:
        return self.root / "recipes"

    @property
    def maps(self) -> Path:
        return self.root / "maps"


class Events(Protocol):
    def emit(self, kind: str, **fields: Any) -> None: ...


class NoEvents:
    def emit(self, kind: str, **fields: Any) -> None:
        return None


@dataclass(frozen=True)
class JsonLinesEvents:
    """One JSON object a line, appended: what happened, when, and its fields."""

    path: Path

    def emit(self, kind: str, **fields: Any) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"at": time.time(), "kind": kind, **fields}, default=str)
        with self.path.open("a", encoding="utf-8") as out:
            out.write(line + "\n")
