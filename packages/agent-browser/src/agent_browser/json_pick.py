"""A JSON answer read by path, and its shape without its values.

A path is `$` for the whole answer, or keys joined by dots where `[]` takes every item of a
list and `[2]` one of them: `quotes[].text`, `data.order.id`."""

from __future__ import annotations

import json
import re
from typing import Any

PATH = re.compile(r"\$|[A-Za-z_][\w-]*(\[\d*\])?(\.[A-Za-z_][\w-]*(\[\d*\])?)*")
MOST_KEYS, DEEPEST = 200, 5


def pick(data: Any, path: str) -> list[Any]:
    """Every value the path reaches; none when the answer has nothing there."""
    if path == "$":
        return [data]
    found = [data]
    for part in path.split("."):
        key, _, index = part.partition("[")
        reached: list[Any] = []
        for item in found:
            if not isinstance(item, dict) or key not in item:
                continue
            value = item[key]
            if index == "]":
                reached += value if isinstance(value, list) else []
            elif index:
                at = int(index[:-1])
                reached += [value[at]] if isinstance(value, list) and at < len(value) else []
            else:
                reached.append(value)
        found = reached
    return found


def leaves(values: list[Any]) -> list[str]:
    """The plain values under what was picked, as text: what a page would show of them."""
    out: list[str] = []
    for value in values:
        if isinstance(value, dict):
            out += leaves(list(value.values()))
        elif isinstance(value, list):
            out += leaves(value)
        elif isinstance(value, bool) or value is None:
            continue
        else:
            out.append(str(value))
    return out


def told(values: list[Any]) -> str:
    """What was picked, as the answer gives it back: one line each for plain values."""
    if all(isinstance(v, str | int | float) and not isinstance(v, bool) for v in values):
        return "\n".join(str(v) for v in values)
    return json.dumps(values if len(values) != 1 else values[0], ensure_ascii=False, indent=1)


def shape(data: Any, prefix: str = "", depth: int = 0) -> set[str]:
    """The paths an answer holds, with no value: `quotes[].text`, `page`."""
    if depth >= DEEPEST:
        return set()
    found: set[str] = set()
    if isinstance(data, dict):
        for key, value in list(data.items())[:MOST_KEYS]:
            path = f"{prefix}.{key}" if prefix else str(key)
            found.add(path)
            found |= shape(value, path, depth + 1)
    elif isinstance(data, list):
        for item in data[:3]:
            found |= shape(item, f"{prefix}[]", depth + 1)
    return set(sorted(found)[:MOST_KEYS])
