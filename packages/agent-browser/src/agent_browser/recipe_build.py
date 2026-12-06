"""A recipe written from what an agent just did in the browser (the trail), never from what
the model remembers of it. The values that change between runs are named by the agent with
the value they had this time; each place that value stands becomes its parameter."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote, quote_plus, urlsplit, urlunsplit

import yaml

from agent_browser.policy import host_of
from agent_browser.recipe_params import RecipeError
from agent_browser.texts import recipes as r
from agent_browser.trail import Done


def _swap(text: str, literals: list[tuple[str, str]], used: set[str], url: bool = False) -> str:
    for name, value in literals:
        forms = [value, quote(value, safe=""), quote_plus(value)] if url else [value]
        for form in dict.fromkeys(forms):
            if form and form in text:
                text, _ = text.replace(form, "{{" + name + "}}"), used.add(name)
    return text


def _url(url: str, literals: list[tuple[str, str]], used: set[str]) -> str:
    parts = urlsplit(url)
    path, query, fragment = (_swap(x, literals, used, True) for x in parts[2:])
    return urlunsplit((parts.scheme, parts.netloc, path, query, fragment))


def _target(target: dict[str, str], literals, used) -> dict[str, str]:
    return {"role": target["role"], "name": _swap(target["name"], literals, used)}


def steps_from(done: list[Done], literals: list[tuple[str, str]], used: set[str]) -> list[dict]:
    """The steps of a recipe, one for each thing done, with the values made parameters."""
    steps: list[dict[str, Any]] = []
    for n, did in enumerate(done, 1):
        f = did.fields
        if did.kind == "navigate":
            steps.append({"navigate": _url(f["url"], literals, used)})
        elif did.kind == "act":
            act: dict[str, Any] = {
                "kind": f["kind"],
                "target": _target(f["target"], literals, used),
            }
            for key in ("text", "value"):
                if f.get(key):
                    act[key] = _swap(f[key], literals, used)
            if f.get("key"):
                act["key"] = f["key"]
            steps.append({"act": act})
        elif did.kind == "read":
            if f.get("wait"):
                steps.append({"wait": {"text": _swap(f["wait"], literals, used)}})
            if f.get("query"):
                steps.append(
                    {"read": {"query": _swap(f["query"], literals, used), "as": f"read{n}"}}
                )
        elif did.kind == "extract":
            extract: dict[str, Any] = {"as": f"text{n}"}
            if f.get("target"):
                extract["target"] = _target(f["target"], literals, used)
            steps.append({"extract": extract})
    return steps


def written(name: str, done: list[Done], args: dict[str, Any]) -> str:
    """The YAML of a recipe made from the trail and what the agent said of it."""
    if not done:
        raise RecipeError(r.NOTHING_DONE)
    raw = args.get("params") or {}
    if not isinstance(raw, dict) or not all(isinstance(v, dict) for v in raw.values()):
        raise RecipeError(r.RECIPE_PARAM_BAD.format(name="params"))
    literals = sorted(
        ((str(p), str(v.get("value", ""))) for p, v in raw.items()), key=lambda x: -len(x[1])
    )
    used: set[str] = set()
    steps = steps_from(done, literals, used)
    for p, value in literals:
        if p not in used or not value:
            raise RecipeError(r.PARAM_NOT_IN_RUN.format(name=p[:40]))
    if args.get("expect") and steps:
        steps[-1]["expect"] = args["expect"]
    params = {
        p: {k: v[k] for k in ("type", "pattern", "default") if k in v} for p, v in raw.items()
    }
    hosts = list(dict.fromkeys(host_of(d.fields["url"]) for d in done if d.kind == "navigate"))
    data: dict[str, Any] = {"name": name, "description": str(args.get("description") or "")}
    data |= {"hosts": hosts, "params": params, "steps": steps}
    for key in ("effect", "returns"):
        if args.get(key):
            data[key] = args[key]
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100)


def literal_values(args: dict[str, Any]) -> dict[str, Any]:
    """The values the trail had, to try the recipe with right away."""
    raw = args.get("params") or {}
    return {p: v.get("value") for p, v in raw.items() if isinstance(v, dict) and "value" in v}
