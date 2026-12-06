"""What a step must find once it is done: an element by role and name, a piece of text, or
an address that fits a pattern, waited for a while. A step that does not find it fails, and
that is how a recipe knows the site changed."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from agent_browser.recipe_params import PLACE, RecipeError, fill
from agent_browser.texts import recipes as r

SECONDS, MOST_SECONDS = 10.0, 60.0


@dataclass(frozen=True)
class Expect:
    role: str = ""
    name: str = ""
    text: str = ""
    url: str = ""  # a regular expression the address is searched with
    seconds: float = SECONDS

    def filled(self, values: dict[str, str]) -> Expect:
        """The condition with the run's values in it; in a pattern, as plain text."""
        url = PLACE.sub(lambda m: re.escape(values[m.group(1)]), self.url)
        name, text = fill(self.name, values), fill(self.text, values)
        return Expect(self.role, name, text, url, self.seconds)


def expect_of(spec: Any) -> Expect:
    if not isinstance(spec, dict) or set(spec) - {"role", "name", "text", "url", "seconds"}:
        raise RecipeError(r.EXPECT_BAD)
    said = {k: spec.get(k, "") for k in ("role", "name", "text", "url")}
    if not all(isinstance(v, str) for v in said.values()):
        raise RecipeError(r.EXPECT_BAD)
    ways = [bool(said["role"]), bool(said["text"]), bool(said["url"])]
    if sum(ways) != 1 or (said["name"] and not said["role"]):
        raise RecipeError(r.EXPECT_BAD)
    seconds = spec.get("seconds", SECONDS)
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        raise RecipeError(r.EXPECT_BAD)
    if not 0 <= seconds <= MOST_SECONDS:
        raise RecipeError(r.EXPECT_BAD)
    try:
        re.compile(PLACE.sub("x", said["url"]))
    except re.error as exc:
        raise RecipeError(r.EXPECT_BAD) from exc
    return Expect(said["role"], said["name"], said["text"], said["url"], float(seconds))
