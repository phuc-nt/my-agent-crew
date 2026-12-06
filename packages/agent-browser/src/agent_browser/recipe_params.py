"""A recipe's parameters: what each one may be, and the places a value may go.

A value goes into text typed into a field, into the path, query or fragment of an address,
each part encoded, and into the name of an element or a text looked for. Never into the
host of an address, the kind of an action or the key it presses: a parameter changes what
is looked up, never where the browser goes or what it does."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, urlsplit, urlunsplit

from agent_browser.texts import recipes as r

PLACE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]{0,39})\s*\}\}")
TYPES = ("string", "integer")
VALUE_CHARS = 200


class RecipeError(ValueError):
    """A recipe, or the values it was given, that cannot be run: the words say why."""


@dataclass(frozen=True)
class Param:
    name: str
    type: str = "string"
    pattern: str = ""
    default: str | None = None

    def check(self, value: object) -> str:
        """The value as it is put into the steps, or why it is refused."""
        if self.type == "integer":
            if isinstance(value, bool) or not isinstance(value, (int, str)):
                raise RecipeError(r.PARAM_WRONG.format(name=self.name))
            text = str(value).strip()
            if not re.fullmatch(r"-?\d{1,15}", text):
                raise RecipeError(r.PARAM_WRONG.format(name=self.name))
            return text
        if not isinstance(value, str) or len(value) > VALUE_CHARS:
            raise RecipeError(r.PARAM_WRONG.format(name=self.name))
        if not re.fullmatch(self.pattern, value):
            raise RecipeError(r.PARAM_PATTERN.format(name=self.name))
        return value


def param_of(name: str, spec: object) -> Param:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,39}", name) or not isinstance(spec, dict):
        raise RecipeError(r.RECIPE_PARAM_BAD.format(name=name[:40]))
    kind, pattern, default = (
        spec.get("type", "string"),
        spec.get("pattern", ""),
        spec.get("default"),
    )
    if kind not in TYPES or not isinstance(pattern, str):
        raise RecipeError(r.RECIPE_PARAM_BAD.format(name=name))
    if kind == "string":
        if not pattern:
            raise RecipeError(r.RECIPE_PARAM_PATTERN.format(name=name))
        try:
            re.compile(pattern)
        except re.error as exc:
            raise RecipeError(r.RECIPE_PARAM_PATTERN.format(name=name)) from exc
    param = Param(name, kind, pattern, None if default is None else str(default))
    if param.default is not None:
        param.check(param.default if kind == "string" else int(param.default))
    return param


def values_for(params: dict[str, Param], given: dict[str, Any]) -> dict[str, str]:
    """Every parameter's value: the one given, checked, else its default."""
    unknown = sorted(set(given) - set(params))
    if unknown:
        raise RecipeError(r.PARAM_UNKNOWN.format(names=", ".join(n[:40] for n in unknown)))
    values = {}
    for name, param in params.items():
        if name in given:
            values[name] = param.check(given[name])
        elif param.default is not None:
            values[name] = param.default
        else:
            raise RecipeError(r.PARAM_MISSING.format(name=name))
    return values


def placed(text: str) -> set[str]:
    return set(PLACE.findall(text))


def fill(text: str, values: dict[str, str], encode: bool = False) -> str:
    return PLACE.sub(
        lambda m: quote(values[m.group(1)], safe="") if encode else values[m.group(1)], text
    )


def check_url(template: str) -> None:
    """An address a recipe may open: http or https, with no parameter in its host."""
    parts = urlsplit(template)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise RecipeError(r.RECIPE_URL_BAD.format(url=template[:120]))
    if placed(parts.scheme + parts.netloc):
        raise RecipeError(r.RECIPE_URL_HOST.format(url=template[:120]))


def fill_url(template: str, values: dict[str, str]) -> str:
    """The address with each value encoded where it stands: in the path, the query or the
    fragment, and never in the host."""
    parts = urlsplit(template)
    path, query, fragment = (
        fill(x, values, True) for x in (parts.path, parts.query, parts.fragment)
    )
    return urlunsplit((parts.scheme, parts.netloc, path, query, fragment))
