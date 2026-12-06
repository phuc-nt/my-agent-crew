"""What a person's screen is told of recipes: each one's file, state and runs per rung, and
a fix waiting for them beside the file it would replace. Numbers only; the screen words them."""

from __future__ import annotations

from typing import Any

from agent_browser.recipe import parse
from agent_browser.recipe_params import RecipeError
from agent_browser.recipe_store import OWN, SHARED, RecipeBook, version_of

RUNGS = {"1": "steps", "2": "api", "3": "http"}


def rungs_told(record: dict[str, Any]) -> list[dict[str, Any]]:
    """Per rung: runs, how many went, fell to a lower rung, mean seconds and tokens."""
    told = []
    for rung, counts in sorted(record.get("rungs", {}).items()):
        runs = counts.get("runs", 0)
        told.append(
            {
                "rung": int(rung),
                "way": RUNGS.get(rung, rung),
                "runs": runs,
                "ok": counts.get("ok", 0),
                "fallbacks": counts.get("fallbacks", 0),
                "mean_seconds": round(counts.get("seconds", 0.0) / runs, 2) if runs else 0.0,
                "tokens": counts.get("tokens", 0),
            }
        )
    return told


def recipe_told(book: RecipeBook, scope: str, name: str, *, text: bool = False) -> dict[str, Any]:
    written = book.path(scope, name).read_text(encoding="utf-8")
    record = book.record(scope, name)
    told: dict[str, Any] = {"name": name, "scope": scope, "version": version_of(written)}
    try:
        recipe = parse(written, shared=scope == SHARED)
        told |= {"effect": recipe.effect, "description": recipe.description}
        told |= {"hosts": list(recipe.hosts), "params": sorted(recipe.params), "error": ""}
    except RecipeError as exc:
        told |= {"effect": "", "description": "", "hosts": [], "params": [], "error": str(exc)}
    told |= {
        "status": record["status"],
        "fails": record["fails"],
        "last_error": record.get("error", ""),
        "versions": [{"version": v["version"], "at": v["at"]} for v in record["versions"]],
        "rungs": rungs_told(record),
        "proposal": record["proposal"],
    }
    if text:
        told["yaml"] = written
    return told


def recipes_told(book: RecipeBook) -> list[dict[str, Any]]:
    return [recipe_told(book, scope, n) for scope in (OWN, SHARED) for n in book.names(scope)]
