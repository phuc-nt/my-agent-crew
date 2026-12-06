"""The call an `api:` block describes, with a run's values in it, and what the recipe
returns read off its answer."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from agent_browser.json_pick import pick, told
from agent_browser.recipe import Recipe
from agent_browser.recipe_api import Api
from agent_browser.recipe_params import fill, fill_url
from agent_browser.recipe_run import MOST_VALUE
from agent_browser.texts import recipes as r

MOST_ANSWER = 2_000_000


class ApiFailed(Exception):
    """A call that did not give what the recipe expects; the run goes down a rung."""


@dataclass
class Request:
    method: str
    url: str
    body: str | None
    headers: dict[str, str] = field(default_factory=dict)


def _filled(value: Any, values: dict[str, str]) -> Any:
    if isinstance(value, str):
        return fill(value, values)
    if isinstance(value, dict):
        return {k: _filled(v, values) for k, v in value.items()}
    if isinstance(value, list):
        return [_filled(v, values) for v in value]
    return value


def request_of(api: Api, values: dict[str, str]) -> Request:
    """The call with the run's values in it: encoded in the address, plain in the body."""
    headers = {"accept": "application/json", **api.headers}
    body = None
    if api.body is not None:
        body = json.dumps(_filled(api.body, values), ensure_ascii=False)
        headers.setdefault("content-type", "application/json")
    return Request(api.method, fill_url(api.url, values), body, headers)


def answered(recipe: Recipe, status: int, text: str) -> dict[str, str]:
    """What the recipe returns, read off the answer, or why the answer will not do."""
    api = recipe.api
    assert api is not None
    if status != api.status:
        raise ApiFailed(r.API_STATUS.format(status=status, wanted=api.status))
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ApiFailed(r.API_NOT_JSON) from exc
    found = {}
    for path in api.keys:
        if not pick(data, path):
            raise ApiFailed(r.API_MISSING.format(path=path))
    for name, path in api.returns.items():
        picked = pick(data, path)
        if not picked:
            raise ApiFailed(r.API_MISSING.format(path=path))
        found[name] = told(picked)[:MOST_VALUE]
    return found
