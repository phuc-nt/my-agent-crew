"""A recipe's `api:` block: what it may say, the map of a site's calls kept without values,
the session box a call without a browser sends and fills, and how an answer is read."""

from __future__ import annotations

import json

import pytest
from agent_browser.api_box import Box
from agent_browser.api_map import SiteMaps, entry_of, template
from agent_browser.json_pick import leaves, pick, shape, told
from agent_browser.recipe import parse
from agent_browser.recipe_params import RecipeError
from agent_browser.recipe_rungs import same

from my_agent_crew import texts_browser_recipes as r
from tests.browser_recipe_site import like_recipe, scroll_recipe

PORT = 8000


def broken(text: str, old: str, new: str) -> str:
    with pytest.raises(RecipeError) as error:
        parse(text.replace(old, new))
    return str(error.value)


def test_a_call_block_is_read_with_its_request_its_answer_and_its_rules():
    api = parse(scroll_recipe(PORT)).api
    assert (api.method, api.effect, api.status, api.keys) == (
        "GET",
        "read",
        200,
        ("quotes[].text",),
    )
    assert api.returns == {"quotes": "quotes[].text"} and api.browserless
    like = parse(like_recipe(PORT)).api
    assert (like.method, like.effect, like.body) == ("POST", "write", {"quote": "Love"})
    assert (like.prime.source, like.prime.name, like.prime.send) == (
        "meta",
        "csrf-token",
        "x-csrf-token",
    )
    assert like.words == ["api", "like", "quote"]


def test_a_call_may_not_say_less_than_it_does_nor_more_than_its_recipe():
    text = scroll_recipe(PORT)
    written = text.replace("hosts:", "effect: write\nhosts:").replace("method: GET", "method: POST")
    said = broken(written, "  returns: {quotes", "  effect: read\n  returns: {quotes")
    assert said == r.API_EFFECT_LOW.format(method="POST", least="write")
    said = broken(text, "method: GET", "method: POST")  # a POST writes, and the recipe reads
    assert said == r.API_EFFECT_HIGH.format(effect="write", recipe="read")
    said = broken(text, "  returns: {quotes", "  effect: write\n  returns: {quotes")
    assert said == r.API_EFFECT_HIGH.format(effect="write", recipe="read")


def test_a_call_goes_to_the_recipes_hosts_with_values_only_where_they_are_encoded():
    text = scroll_recipe(PORT)
    assert broken(text, f"127.0.0.1:{PORT}/api", "elsewhere.example/api") == (
        r.RECIPE_URL_OUTSIDE.format(host="elsewhere.example")
    )
    assert "{{page}}" in broken(text, f"127.0.0.1:{PORT}/api", "{{page}}.example/api")
    assert broken(text, "page={{page}}", "page={{who}}") == r.PARAM_UNKNOWN.format(names="who")
    headers = "{method: GET, headers: {authorization: x},"
    assert broken(text, "{method: GET,", headers) == r.API_HEADERS.format(
        names="accept, content-type, x-requested-with"
    )
    assert broken(text, "returns: {quotes:", "returns: {other:") == r.API_RETURNS.format(
        names="quotes"
    )


def test_a_path_picks_every_value_it_reaches_and_a_shape_holds_no_value():
    data = {"page": 1, "quotes": [{"text": "a", "tags": ["x"]}, {"text": "b"}]}
    assert pick(data, "quotes[].text") == ["a", "b"] and pick(data, "quotes[1].text") == ["b"]
    assert pick(data, "nothing.here") == [] and pick(data, "$") == [data]
    assert leaves(pick(data, "quotes")) == ["a", "x", "b"] and told(["a", "b"]) == "a\nb"
    assert shape(data) == {"page", "quotes", "quotes[].text", "quotes[].tags"}
    assert same({"q": "a\nb"}, {"q": "- a\n- b and more"}) and not same({"q": "c"}, {"q": "a"})


def test_the_map_of_a_sites_calls_keeps_names_and_never_values(tmp_path):
    headers = {"cookie": "sid=SECRET1; who=SECRET2", "x-csrf-token": "SECRET3", "accept": "*/*"}
    sent = json.dumps({"operationName": "Orders", "token": "SECRET4"})
    url = "https://shop.example/api/orders/123456/items?key=SECRET5"
    entry = entry_of("POST", url, 200, headers, sent, {"items": [{"name": "SECRET6"}]})
    maps = SiteMaps(tmp_path)
    maps.add("shop.example", entry)
    written = (tmp_path / "shop.example.json").read_text()
    assert "SECRET" not in written
    assert entry["path"] == "/api/orders/{id}/items" and entry["query"] == ["key"]
    assert entry["cookies"] == ["sid", "who"] and entry["operation"] == "Orders"
    assert entry["sends"] == ["operationName", "token"] and entry["returns"] == [
        "items",
        "items[].name",
    ]
    assert maps.knows("POST", "https://shop.example/api/orders/987654/items")
    assert not maps.knows("GET", "https://shop.example/api/orders/987654/items")
    assert template("/a/0f9e8d7c6b5a49382716/b") == "/a/{id}/b"


def test_the_box_sends_a_hosts_cookies_and_keeps_what_the_site_set(tmp_path):
    box = Box(tmp_path / "box.json")
    box.write(
        [
            {"name": "sid", "value": "1", "domain": ".shop.example", "path": "/"},
            {"name": "other", "value": "2", "domain": "else.example", "path": "/"},
            {"name": "safe", "value": "3", "domain": "shop.example", "path": "/", "secure": True},
        ],
        False,
    )
    assert box.header("http://www.shop.example/x") == "sid=1"
    assert box.header("https://shop.example/x") == "sid=1; safe=3"
    box.took("https://shop.example/x", ["sid=9; Path=/; Domain=shop.example", "gone=; Max-Age=0"])
    assert box.read()["dirty"] and box.header("https://shop.example/x") == "safe=3; sid=9"
    assert (tmp_path / "box.json").stat().st_mode & 0o077 == 0
