"""Where recipes are kept, and what is known of each beside its file: how often it ran on
each rung and how it went, whether it is broken, its last versions, and a fix waiting for a
person. The file is the recipe; the record next to it is the browser's own, kept where the
agent's file tools do not reach.

A version is a hash of the file's content: no git is needed where the home has none."""

from __future__ import annotations

import hashlib
import json
import math
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent_browser.recipe import NAME, Recipe, parse
from agent_browser.recipe_params import RecipeError
from agent_browser.texts import recipes as r

KEPT_VERSIONS = 5
BROKEN_AFTER = 2
REST_HOURS = 6  # how long a broken recipe is refused before it is tried again
OWN, SHARED = "own", "shared"


def version_of(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temp.write_text(text, encoding="utf-8")
    temp.replace(path)


@dataclass(frozen=True)
class RecipeBook:
    own: Path  # this agent's recipes
    state: Path  # what is known of them
    shared: Path | None = None  # the crew's, run on a fresh profile
    shared_state: Path | None = None

    def folder(self, scope: str) -> Path | None:
        return self.own if scope == OWN else self.shared

    def _record_path(self, scope: str, name: str) -> Path:
        base = self.state if scope == OWN else (self.shared_state or self.state / ".shared")
        return base / f"{name}.json"

    def path(self, scope: str, name: str) -> Path:
        folder = self.folder(scope)
        if folder is None or not NAME.fullmatch(name):
            raise RecipeError(r.RECIPE_UNKNOWN.format(name=name[:60]))
        return folder / f"{name}.yaml"

    def find(self, name: str) -> tuple[Recipe, str]:
        """The recipe of that name and where it is kept: the agent's own first."""
        for scope in (OWN, SHARED):
            try:
                path = self.path(scope, name)
                text = path.read_text(encoding="utf-8")
            except (RecipeError, OSError):
                continue
            recipe = parse(text, shared=scope == SHARED)
            if recipe.name != name:
                raise RecipeError(r.RECIPE_NAME_FILE.format(name=name))
            return recipe, scope
        raise RecipeError(r.RECIPE_UNKNOWN.format(name=name[:60]))

    def names(self, scope: str) -> list[str]:
        folder = self.folder(scope)
        if folder is None or not folder.is_dir():
            return []
        return sorted(p.stem for p in folder.glob("*.yaml") if NAME.fullmatch(p.stem))

    def record(self, scope: str, name: str) -> dict[str, Any]:
        try:
            found = json.loads(self._record_path(scope, name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            found = {}
        found.setdefault("status", "new")
        found.setdefault("fails", 0)
        found.setdefault("versions", [])
        found.setdefault("rungs", {})
        found.setdefault("proposal", None)
        return found

    def status(self, scope: str, recipe: Recipe) -> str:
        """The recipe's state, "new" for a file changed since the browser last kept or ran
        it: written by hand or by a file tool, it has not been looked at."""
        record = self.record(scope, recipe.name)
        return record["status"] if record.get("version") == version_of(recipe.text) else "new"

    def rests(self, scope: str, recipe: Recipe) -> int:
        """The hours, rounded up, a broken recipe is still refused; 0 for one that may run.
        A site is often back by itself, and only a run can tell."""
        if self.status(scope, recipe) != "broken":
            return 0
        since = time.time() - self.record(scope, recipe.name).get("last_broken", 0.0)
        return max(0, math.ceil(REST_HOURS - since / 3600))

    def keep(self, scope: str, name: str, record: dict[str, Any]) -> None:
        _write(self._record_path(scope, name), json.dumps(record, indent=1, sort_keys=True))

    def save(self, scope: str, recipe: Recipe, status: str = "ok") -> str:
        """Write the recipe's file and keep its version; the version it now has."""
        version = version_of(recipe.text)
        _write(self.path(scope, recipe.name), recipe.text)
        record = self.record(scope, recipe.name)
        kept = [v for v in record["versions"] if v["version"] != version]
        kept.append({"version": version, "text": recipe.text, "at": time.time()})
        record.update(versions=kept[-KEPT_VERSIONS:], status=status, fails=0, proposal=None)
        record["version"] = version
        self.keep(scope, recipe.name, record)
        return version

    def ran(self, scope: str, recipe: Recipe, rung: int, ok: bool, **how: Any) -> dict[str, Any]:
        """Count one run on a rung: its time and tokens, whether it fell to a lower rung, and
        how it went. Two failures in a row leave the recipe broken; a page the site did not
        give (`unloaded`) is no failure of the recipe."""
        record = self.record(scope, recipe.name)
        counts = record["rungs"].setdefault(str(rung), {})
        for key in ("runs", "ok", "fallbacks"):
            counts.setdefault(key, 0)
        counts["runs"] += 1
        counts["ok"] += int(ok)
        counts["fallbacks"] += int(bool(how.get("fell")))
        counts["seconds"] = round(counts.get("seconds", 0.0) + how.get("seconds", 0.0), 3)
        counts["tokens"] = counts.get("tokens", 0) + int(how.get("tokens", 0))
        if record.get("version") != (version := version_of(recipe.text)):
            # A file changed by hand: its failures are counted afresh.
            record["fails"] = 0
            if record["status"] == "broken":
                record["status"] = "new"
        record["version"] = version
        if how.get("fell") or how.get("beside") or how.get("unloaded"):
            pass  # a lower rung answers, a higher one was only compared, or no page came
        elif ok:
            record.update(fails=0, last_ok=time.time())
            if record["status"] in ("new", "unverified", "broken"):
                record["status"] = "ok"
        else:
            record.update(fails=record["fails"] + 1, last_broken=time.time())
            record["error"] = str(how.get("error", ""))[:300]
            if record["fails"] >= BROKEN_AFTER:
                record["status"] = "broken"
        self.keep(scope, recipe.name, record)
        return record

    def rollback(self, scope: str, name: str) -> str:
        """Put the file back to the version before the one it holds."""
        record = self.record(scope, name)
        now = version_of(self.path(scope, name).read_text(encoding="utf-8"))
        kept = [v["version"] for v in record["versions"]]
        at = kept.index(now) if now in kept else len(kept)
        if at == 0:
            raise RecipeError(r.RECIPE_NO_OLDER.format(name=name))
        back = record["versions"][at - 1]
        _write(self.path(scope, name), back["text"])
        record.update(status="ok", fails=0, version=back["version"])
        self.keep(scope, name, record)
        return back["version"]

    def propose(self, scope: str, recipe: Recipe, why: str) -> str:
        record = self.record(scope, recipe.name)
        version = version_of(recipe.text)
        record["proposal"] = {"version": version, "text": recipe.text, "why": why[:300]}
        record["proposal"]["at"] = time.time()
        self.keep(scope, recipe.name, record)
        return version

    def accept(self, scope: str, name: str, version: str) -> str:
        """Make the fix waiting for a person the recipe, when it is the one they read."""
        proposal = self.record(scope, name).get("proposal")
        if not proposal or proposal["version"] != version:
            raise RecipeError(r.RECIPE_NO_PROPOSAL.format(name=name))
        return self.save(scope, parse(proposal["text"], shared=scope == SHARED), "unverified")
