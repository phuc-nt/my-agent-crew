"""A recipe's call made without its steps: from a page of the site in the profile's browser
(rung 2), or with no browser at all from the profile's session box (rung 3).

Either way the call goes only to the recipe's hosts, through a proxy that refuses private
addresses and counts what leaves, and follows no redirect: a call sent elsewhere, or answered
with something other than what the recipe expects, is a failed call, and the run goes down a
rung."""

from __future__ import annotations

import re
from typing import Any

import httpx

from agent_browser.api_box import Box, given_to, kept_from
from agent_browser.api_request import MOST_ANSWER, ApiFailed, Request, answered, request_of
from agent_browser.fence import first_line
from agent_browser.kit import Kit, from_browser
from agent_browser.navigate import _go
from agent_browser.network import check_url
from agent_browser.policy import host_allowed, host_of
from agent_browser.proxy import FilteringProxy
from agent_browser.recipe import Recipe
from agent_browser.recipe_params import fill_url
from agent_browser.recipe_run import LABEL, LOAD_SECONDS, RUN_SECONDS, _lock
from agent_browser.texts import recipes as r
from agent_browser.tool import ToolError

CALL_SECONDS = 30.0
FETCH = """async ({url, method, body, headers}) => {
  const init = {method, headers, credentials: "same-origin", redirect: "manual"};
  if (body !== null) init.body = body;
  const answer = await fetch(url, init);
  const text = await answer.text();
  return {status: answer.status, type: answer.type, text: text.slice(0, MOST)};
}""".replace("MOST", str(MOST_ANSWER))
PRIME = """async ({url, source, name}) => {
  const meta = (doc) => doc.querySelector(`meta[name="${CSS.escape(name)}"]`)?.content ?? null;
  if (!url) return source === "meta" ? meta(document) : null;
  const answer = await fetch(url, {credentials: "same-origin", redirect: "manual"});
  if (source === "header") return answer.headers.get(name);
  if (source === "json") {
    try { const d = await answer.json(); return d?.[name] == null ? null : String(d[name]); }
    catch { return null; }
  }
  return meta(new DOMParser().parseFromString(await answer.text(), "text/html"));
}"""
META = "<meta[^>]*name=[\"']{}[\"'][^>]*content=[\"']([^\"']*)[\"']"


def _first_page(recipe: Recipe, values: dict[str, str]) -> str:
    api = recipe.api
    assert api is not None
    pages = [s.spec for s in recipe.steps if s.kind == "navigate"]
    if not (api.page or pages):
        raise ApiFailed(r.API_NO_PAGE)
    return fill_url(api.page or pages[0], values)


async def in_browser(kit: Kit, recipe: Recipe, values: dict[str, str], box: Box | None):
    """Rung 2: the call made by a page of the site, with the browser's own session."""
    api, lock = recipe.api, _lock(kit)
    assert api is not None
    if lock.locked():
        raise ToolError(r.RECIPE_BUSY)
    async with lock, kit.tab(LABEL, seconds=RUN_SECONDS, make=True) as (session, tab):
        if box is not None:
            await given_to(box, session)
        url = await check_url(_first_page(recipe, values), kit.pool.resolver, kit.pool.allow)
        tab.shown = None
        await _go(session, tab, url, LOAD_SECONDS, session.proxy.refused_total, kit.limit)
        if not host_allowed(host_of(tab.page.url), recipe.hosts):
            raise ApiFailed(r.STEP_LEFT_HOSTS.format(host=host_of(tab.page.url)))
        request = request_of(api, values)
        try:
            if api.prime is not None:
                prime = api.prime
                token = await tab.page.evaluate(
                    PRIME, {"url": prime.url, "source": prime.source, "name": prime.name}
                )
                if not token:
                    raise ApiFailed(r.API_PRIME.format(name=prime.name))
                request.headers[prime.send] = token
            got = await tab.page.evaluate(FETCH, request.__dict__)
        except Exception as exc:
            if not from_browser(exc):
                raise
            raise ApiFailed(first_line(exc)) from exc
        if got["type"] == "opaqueredirect":
            raise ApiFailed(r.API_REDIRECT)
        found = answered(recipe, got["status"], got["text"])
        if box is not None:
            await kept_from(box, session, recipe.hosts)
    return found


async def _sent(client: httpx.AsyncClient, kit: Kit, recipe: Recipe, box: Box, request: Request):
    if not host_allowed(host_of(request.url), recipe.hosts):
        raise ApiFailed(r.STEP_LEFT_HOSTS.format(host=host_of(request.url)))
    url = await check_url(request.url, kit.pool.resolver, kit.pool.allow)
    headers = dict(request.headers)
    if box.header(url):
        headers["cookie"] = box.header(url)
    try:
        answer = await client.request(request.method, url, content=request.body, headers=headers)
    except httpx.HTTPError as exc:
        raise ApiFailed(str(exc)[:200] or type(exc).__name__) from exc
    box.took(url, answer.headers.get_list("set-cookie"))
    if answer.is_redirect or answer.status_code in (401, 403):
        raise ApiFailed(r.API_SIGNED_OUT.format(status=answer.status_code))
    return answer


def _token(prime: Any, answer: httpx.Response) -> str:
    if prime.source == "header":
        return answer.headers.get(prime.name, "")
    if prime.source == "json":
        try:
            value = answer.json().get(prime.name)
        except (ValueError, AttributeError):
            return ""
        return "" if value is None else str(value)
    found = re.search(META.format(re.escape(prime.name)), answer.text, re.I)
    return found.group(1) if found else ""


async def without_browser(kit: Kit, recipe: Recipe, values: dict[str, str], box: Box):
    """Rung 3: the call made with no browser, from the box, while the browser is down."""
    api, lock = recipe.api, _lock(kit)
    assert api is not None
    pool = kit.pool
    if lock.locked() or pool.running(kit.agent_id) is not None or not box.filled:
        raise ApiFailed(r.API_BROWSER_UP)
    if kit.agent_id in pool.reserved:
        raise ApiFailed(r.API_BROWSER_UP)
    proxy = FilteringProxy(pool.resolver, pool.allow, pool.egress)
    await proxy.start()
    way = proxy.launch_option
    through = way["server"].replace("://", f"://{way['username']}:{way['password']}@")
    try:
        async with (
            lock,
            httpx.AsyncClient(
                proxy=through, trust_env=False, follow_redirects=False, timeout=CALL_SECONDS
            ) as client,
        ):
            request = request_of(api, values)
            if api.prime is not None:
                page = api.prime.url or _first_page(recipe, values)
                primed = await _sent(client, kit, recipe, box, Request("GET", page, None))
                token = _token(api.prime, primed)
                if not token:
                    raise ApiFailed(r.API_PRIME.format(name=api.prime.name))
                request.headers[api.prime.send] = token
            answer = await _sent(client, kit, recipe, box, request)
    finally:
        await proxy.stop()
    return answered(recipe, answer.status_code, answer.text[:MOST_ANSWER])
