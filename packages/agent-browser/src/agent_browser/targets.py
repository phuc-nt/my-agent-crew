"""An element named by role and name, as a person reads the page, instead of by the ref of
one outline. A ref lives as long as the outline it came from; a role and a name hold for as
long as the page says the same thing, which is what a recipe needs.

The target is found in what the model was last shown of the tab, never guessed: no element
or more than one fails the step, and `within` and `nth` narrow it down."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from agent_browser.kit import one_line
from agent_browser.recipe_params import PLACE
from agent_browser.snapshot import Line, Node, Shown, same_name
from agent_browser.texts import browser as t
from agent_browser.texts import recipes as r
from agent_browser.tool import ToolError

NAME_CHARS = 80
MOST_NTH = 200


@dataclass(frozen=True)
class Target:
    role: str
    name: str
    within: str = ""
    nth: int = 0  # 1 for the first of several; 0 when one alone is expected

    def as_dict(self) -> dict[str, Any]:
        found: dict[str, Any] = {"role": self.role, "name": self.name}
        if self.within:
            found["within"] = self.within
        if self.nth:
            found["nth"] = self.nth
        return found


def target_of(value: object) -> Target | None:
    """The target the arguments name, None when they name none. A target that is not a role
    and a name is refused."""
    if value is None or value == "" or value == {}:
        return None
    if not isinstance(value, Mapping):
        raise ToolError(r.TARGET_BAD)
    role, name, within = (value.get(key) for key in ("role", "name", "within"))
    nth = value.get("nth", 0)
    if not isinstance(role, str) or not role.strip() or not isinstance(name, str):
        raise ToolError(r.TARGET_BAD)
    if within is not None and not isinstance(within, str):
        raise ToolError(r.TARGET_BAD)
    if isinstance(nth, bool) or not isinstance(nth, int) or not 0 <= nth <= MOST_NTH:
        raise ToolError(r.TARGET_BAD)
    return Target(role.strip(), name, (within or "").strip(), nth)


def recipe_target(value: object, values: Mapping[str, str] | None = None) -> Target | None:
    """A recipe's target, whose `nth` may also be one parameter alone ("{{n}}"): read as 1
    while the recipe is checked, and as the value given when it runs, a count from 1."""
    nth = value.get("nth") if isinstance(value, Mapping) else None
    if not isinstance(nth, str):
        return target_of(value)
    assert isinstance(value, Mapping)
    if not PLACE.fullmatch(nth.strip()):
        raise ToolError(r.TARGET_BAD)
    count = "1" if values is None else PLACE.sub(lambda m: values[m.group(1)], nth.strip())
    if not count.isascii() or not count.isdigit() or not 1 <= int(count) <= MOST_NTH:
        raise ToolError(r.TARGET_NTH.format(value=one_line(count, 20), most=MOST_NTH))
    return target_of({**value, "nth": int(count)})


def _inside(lines: tuple[Line, ...], line: Line, within: str) -> bool:
    """Whether one of the lines this one stands under is named `within`."""
    at = line.parent
    while at >= 0:
        if same_name(lines[at].name, within):
            return True
        at = lines[at].parent
    return False


def matches(lines: tuple[Line, ...], nodes: Mapping[str, Node], target: Target) -> list[Node]:
    """Every element of the outline the target fits, in the order drawn."""
    role = target.role.casefold()
    return [
        nodes[line.ref]
        for line in lines
        if line.ref in nodes
        and line.role.casefold() == role
        and same_name(line.name, target.name)
        and (not target.within or _inside(lines, line, target.within))
    ]


def find(shown: Shown, target: Target) -> Node:
    """The one element the target names on the page as it was shown."""
    found = matches(shown.lines, shown.nodes, target)
    said = {"role": one_line(target.role, 40), "name": one_line(target.name, NAME_CHARS)}
    if target.nth:
        if target.nth > len(found):
            raise ToolError(r.TARGET_MISSING.format(**said))
        return found[target.nth - 1]
    if not found:
        raise ToolError(r.TARGET_MISSING.format(**said))
    if len(found) > 1:
        raise ToolError(r.TARGET_AMBIGUOUS.format(count=len(found), **said))
    return found[0]


def resolved(shown: Shown | None, args: dict[str, Any]) -> tuple[dict[str, Any], Node | None]:
    """The arguments with the ref and name the target stands for, and that element; as given
    and None when they name no target. A target on a tab never shown cannot be found."""
    target = target_of(args.get("target"))
    if target is None:
        return args, None
    if shown is None:
        raise ToolError(t.NO_SNAPSHOT)
    node = find(shown, target)
    return {**args, "ref": node.ref, "name": node.name}, node
