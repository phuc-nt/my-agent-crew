"""A recipe: a named task the browser does again without a model. Its parameters, the
hosts it may open, its steps, and what each step must find afterwards (`expect`).

    name: quote-search
    description: The quotes of one tag
    hosts: [quotes.example]
    effect: read                # read | write | send | delete; a step that acts is a write
    params:
      tag: {type: string, pattern: "^[a-z-]{1,30}$"}
    steps:
      - intent: open the tag
        navigate: "https://quotes.example/tag/{{tag}}/"
        expect: {role: heading, name: "Viewing tag: {{tag}}"}
      - act: {kind: fill, target: {role: textbox, name: Search}, text: "{{tag}}"}
      - read: {query: "by", as: quotes}
    returns: quotes

Elements are found by role and name, never by ref, CSS or XPath. There is no step that runs
script, no loop and no branch: a task that needs logic is a script that calls recipes."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import yaml

from agent_browser import act as a
from agent_browser.policy import host_allowed, host_of
from agent_browser.recipe_api import Api, api_of
from agent_browser.recipe_expect import Expect, expect_of
from agent_browser.recipe_params import Param, RecipeError, check_url, param_of, placed
from agent_browser.targets import recipe_target
from agent_browser.texts import recipes as r
from agent_browser.tool import ToolError

STEPS = ("navigate", "act", "read", "extract", "wait", "assert")
EFFECTS = ("read", "write", "send", "delete")
KEYS = {"name", "description", "profile", "hosts", "params", "steps", "effect", "returns"}
KEYS |= {"heal", "api"}
MOST_STEPS = 40
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,59}")
ACT_KINDS = tuple(kind for kind in a.KINDS if kind != "upload")


@dataclass(frozen=True)
class Step:
    kind: str
    spec: Any  # the address, the action, what is read, or the condition waited for
    intent: str = ""
    expect: Expect | None = None


@dataclass(frozen=True)
class Recipe:
    name: str
    hosts: tuple[str, ...]
    steps: tuple[Step, ...]
    params: dict[str, Param] = field(default_factory=dict)
    effect: str = "read"
    description: str = ""
    profile: str = ""
    returns: str = ""
    heal: bool = False
    api: Api | None = None
    text: str = ""  # the file as written

    @property
    def acts(self) -> bool:
        return any(step.kind == "act" for step in self.steps)


def rank(effect: str) -> int:
    return EFFECTS.index(effect)


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def _act(spec: Any) -> dict[str, Any]:
    if not isinstance(spec, dict) or spec.get("kind") not in ACT_KINDS:
        raise RecipeError(r.STEP_ACT_BAD.format(kinds=", ".join(ACT_KINDS)))
    try:
        if recipe_target(spec.get("target")) is None:
            raise RecipeError(r.STEP_ACT_TARGET)
        need = a.NEEDS.get(spec["kind"])
        if need and not isinstance(spec.get(need), str):
            raise RecipeError(r.STEP_ACT_NEEDS.format(kind=spec["kind"], what=need))
        if need == "key" and (placed(spec["key"]) or not a.key_of(spec["key"])):
            raise RecipeError(r.STEP_ACT_NEEDS.format(kind=spec["kind"], what=need))
    except ToolError as exc:
        raise RecipeError(str(exc)) from exc
    return spec


def _named(spec: Any, kind: str) -> dict[str, Any]:
    ok = isinstance(spec, dict) and isinstance(spec.get("as", ""), str)
    if not ok or (kind == "read" and not isinstance(spec.get("query"), str)):
        raise RecipeError(r.STEP_READ_BAD)
    if kind == "extract" and spec.get("target") is not None:
        try:
            recipe_target(spec["target"])
        except ToolError as exc:
            raise RecipeError(str(exc)) from exc
    return spec


def step_of(raw: Any, hosts: tuple[str, ...], at: int) -> Step:
    kinds = [kind for kind in STEPS if isinstance(raw, dict) and kind in raw]
    extra = set(raw) - {*STEPS, "intent", "expect"} if isinstance(raw, dict) else set()
    if len(kinds) != 1 or extra:
        raise RecipeError(r.STEP_BAD.format(step=at, kinds=", ".join(STEPS)))
    kind, spec = kinds[0], raw[kinds[0]]
    if kind == "navigate":
        if not isinstance(spec, str):
            raise RecipeError(r.STEP_BAD.format(step=at, kinds=", ".join(STEPS)))
        check_url(spec)
        if not host_allowed(host_of(spec), hosts):
            raise RecipeError(r.RECIPE_URL_OUTSIDE.format(host=host_of(spec)))
    elif kind == "act":
        spec = _act(spec)
    elif kind in ("read", "extract"):
        spec = _named(spec, kind)
    else:
        spec = expect_of(spec)
    intent = raw.get("intent", "")
    expect = expect_of(raw["expect"]) if raw.get("expect") is not None else None
    return Step(kind, spec, intent if isinstance(intent, str) else "", expect)


def parse(text: str, *, shared: bool = False) -> Recipe:
    """The recipe a file holds, or why it cannot be run. A shared recipe names no profile:
    it runs on a fresh one, signed in nowhere."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise RecipeError(r.RECIPE_YAML.format(error=str(exc).splitlines()[0][:120])) from exc
    if not isinstance(data, dict) or set(data) - KEYS:
        raise RecipeError(r.RECIPE_KEYS.format(keys=", ".join(sorted(KEYS))))
    name, hosts, steps = data.get("name"), data.get("hosts"), data.get("steps")
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise RecipeError(r.RECIPE_NAME)
    if not isinstance(hosts, list) or not hosts or not all(isinstance(h, str) for h in hosts):
        raise RecipeError(r.RECIPE_HOSTS)
    if not isinstance(steps, list) or not 1 <= len(steps) <= MOST_STEPS:
        raise RecipeError(r.RECIPE_STEPS.format(most=MOST_STEPS))
    raw = data.get("params") or {}
    params = {k: param_of(str(k), v) for k, v in raw.items()} if isinstance(raw, dict) else None
    if params is None:
        raise RecipeError(r.RECIPE_PARAM_BAD.format(name="params"))
    made = tuple(step_of(s, tuple(hosts), n) for n, s in enumerate(steps, 1))
    unknown = sorted(placed("\n".join(_strings([steps, data.get("api")]))) - set(params))
    if unknown:
        raise RecipeError(r.PARAM_UNKNOWN.format(names=", ".join(unknown)))
    last = made[-1]
    if last.expect is None and last.kind not in ("assert", "wait", "read"):
        raise RecipeError(r.RECIPE_NO_EXPECT)
    effect = data.get("effect") or ("write" if any(s.kind == "act" for s in made) else "read")
    if effect not in EFFECTS:
        raise RecipeError(r.RECIPE_EFFECT.format(effects=", ".join(EFFECTS)))
    if any(s.kind == "act" for s in made) and effect == "read":
        raise RecipeError(r.RECIPE_EFFECT_LOW)
    profile, returns = data.get("profile") or "", data.get("returns") or ""
    if not isinstance(profile, str) or (shared and profile):
        raise RecipeError(r.RECIPE_SHARED_PROFILE)
    named = {s.spec.get("as") for s in made if s.kind in ("read", "extract")}
    if not isinstance(returns, str) or (returns and returns not in named):
        raise RecipeError(r.RECIPE_RETURNS)
    raw_api = data.get("api")
    api = None if raw_api is None else api_of(raw_api, tuple(hosts), named, effect)
    description = data.get("description") or ""
    return Recipe(
        name,
        tuple(hosts),
        made,
        params,
        effect,
        str(description),
        profile,
        returns,
        bool(data.get("heal")),
        api,
        text,
    )
