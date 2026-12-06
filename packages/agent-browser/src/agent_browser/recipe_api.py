"""A recipe's `api:` block: the one call behind what its steps do, made again without them.

    api:
      page: "https://quotes.example/scroll"   # where the call is made from; the first step's
      request:                                # address when left out
        method: GET
        url: "https://quotes.example/api/quotes?tag={{tag}}"
        body: {query: "{{tag}}"}              # JSON; values may hold parameters, keys not
        headers: {accept: application/json}   # only accept, content-type, x-requested-with
      effect: read                            # never lower than the method's: GET reads
      prime: {url: "https://quotes.example/", meta: csrf-token, send: x-csrf-token}
      expect: {status: 200, json: ["quotes[].text"]}
      returns: {quotes: "quotes[].text"}      # the recipe's own names, read off the answer
      browserless: off                        # never without the browser

No cookie, token or header value of the site's is written here: the call goes out with the
profile's own session. Whether it is trusted is the browser's to say (`recipe_rungs.py`)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from agent_browser.json_pick import PATH
from agent_browser.policy import host_allowed, host_of
from agent_browser.recipe_params import RecipeError, check_url, placed
from agent_browser.texts import recipes as r

METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
HEADERS = ("accept", "content-type", "x-requested-with")
KEYS = {"page", "request", "effect", "prime", "expect", "returns", "browserless", "status"}
SOURCES = ("meta", "json", "header")
EFFECTS = ("read", "write", "send", "delete")


@dataclass(frozen=True)
class Prime:
    """A GET made first for a token the call must carry: from a meta tag, a JSON key or a
    header of the answer, sent on as the header `send`."""

    url: str
    source: str
    name: str
    send: str


@dataclass(frozen=True)
class Api:
    method: str
    url: str
    returns: dict[str, str]
    effect: str = "read"
    page: str = ""
    body: Any = None
    headers: dict[str, str] = field(default_factory=dict)
    prime: Prime | None = None
    status: int = 200
    keys: tuple[str, ...] = ()  # the paths the answer must hold
    browserless: bool = True

    @property
    def words(self) -> list[str]:
        """What the call is called by: its path's parts, its operation and its body's keys."""
        found = [part for part in path_of(self.url).split("/") if part]
        if isinstance(self.body, dict):
            found += [str(k) for k in self.body]
            if isinstance(self.body.get("operationName"), str):
                found.append(self.body["operationName"])
        return found


def path_of(url: str) -> str:
    rest = url.split("://", 1)[-1]
    return "/" + rest.split("/", 1)[1].split("?")[0] if "/" in rest else "/"


def _bad(what: str) -> RecipeError:
    return RecipeError(r.API_BAD.format(what=what))


def _url(value: Any, hosts: tuple[str, ...], what: str) -> str:
    if not isinstance(value, str):
        raise _bad(what)
    check_url(value)
    if not host_allowed(host_of(value), hosts):
        raise RecipeError(r.RECIPE_URL_OUTSIDE.format(host=host_of(value)))
    return value


def _body_keys(body: Any) -> None:
    if isinstance(body, dict):
        for key, value in body.items():
            if not isinstance(key, str) or placed(key):
                raise _bad("request.body")
            _body_keys(value)
    elif isinstance(body, list):
        for value in body:
            _body_keys(value)


def _prime(raw: Any, hosts: tuple[str, ...]) -> Prime | None:
    if raw is None:
        return None
    sources = [s for s in SOURCES if isinstance(raw, dict) and isinstance(raw.get(s), str)]
    if len(sources) != 1 or not isinstance(raw.get("send"), str) or placed(str(raw)):
        raise _bad("prime")
    url = _url(raw.get("url", ""), hosts, "prime.url") if raw.get("url") else ""
    return Prime(url, sources[0], raw[sources[0]], raw["send"].lower())


def _paths(raw: Any, what: str) -> list[str]:
    values = list(raw.values()) if isinstance(raw, dict) else raw
    if not isinstance(values, list) or not all(isinstance(p, str) for p in values):
        raise _bad(what)
    if not all(PATH.fullmatch(p) for p in values):
        raise _bad(what)
    return values


def api_of(raw: Any, hosts: tuple[str, ...], named: set[str], effect: str) -> Api:
    """The block as the recipe may use it, or why not: `named` are the names its steps read
    into, `effect` the recipe's own, which the call's may not go above."""
    if not isinstance(raw, dict) or set(raw) - KEYS or not isinstance(raw.get("request"), dict):
        raise _bad("api")
    request = raw["request"]
    method = str(request.get("method", "GET")).upper()
    if method not in METHODS or set(request) - {"method", "url", "body", "headers"}:
        raise _bad("request")
    url = _url(request.get("url"), hosts, "request.url")
    _body_keys(request.get("body"))
    headers = request.get("headers") or {}
    ok = isinstance(headers, dict) and all(str(k).lower() in HEADERS for k in headers)
    if not ok or placed(str(headers)):
        raise RecipeError(r.API_HEADERS.format(names=", ".join(HEADERS)))
    least = "read" if method == "GET" else "write"
    said = raw.get("effect") or least
    if said not in EFFECTS or EFFECTS.index(said) < EFFECTS.index(least):
        raise RecipeError(r.API_EFFECT_LOW.format(method=method, least=least))
    if EFFECTS.index(said) > EFFECTS.index(effect):
        raise RecipeError(r.API_EFFECT_HIGH.format(effect=said, recipe=effect))
    returns = raw.get("returns")
    _paths(returns, "returns")
    if not returns or not set(returns) <= named:
        raise RecipeError(r.API_RETURNS.format(names=", ".join(sorted(named)) or "—"))
    expect = raw.get("expect") or {}
    if not isinstance(expect, dict) or not isinstance(expect.get("status", 200), int):
        raise _bad("expect")
    page = _url(raw["page"], hosts, "page") if raw.get("page") else ""
    return Api(
        method,
        url,
        dict(returns),
        said,
        page,
        request.get("body"),
        {str(k).lower(): str(v) for k, v in headers.items()},
        _prime(raw.get("prime"), hosts),
        expect.get("status", 200),
        tuple(_paths(expect.get("json") or [], "expect.json")),
        raw.get("browserless") not in (False, "off"),
    )
