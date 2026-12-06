"""A recipe file is read and checked before anything runs: its steps, its parameters and
where a value may stand. A value never goes into a host, and a recipe that acts is never
declared one that only reads."""

from __future__ import annotations

import pytest
from agent_browser.recipe import parse
from agent_browser.recipe_params import Param, RecipeError, fill_url, values_for

from my_agent_crew import texts_browser_recipes as r
from tests.browser_recipe_site import search_recipe, tag_recipe


def test_a_recipe_reads_with_its_steps_params_and_effect():
    recipe = parse(tag_recipe(8000))
    assert recipe.name == "quotes-by-tag" and recipe.hosts == ("127.0.0.1",)
    assert [s.kind for s in recipe.steps] == ["navigate", "read"]
    assert recipe.effect == "read" and recipe.returns == "quotes" and not recipe.acts
    acting = parse(search_recipe(8000))
    assert acting.effect == "write" and acting.acts


@pytest.mark.parametrize(
    ("change", "word"),
    [
        (("127.0.0.1:{port}/tag", "{{tag}}.example:1/tag"), "RECIPE_URL_HOST"),
        (
            ('navigate: "http://127.0.0.1', 'navigate: "http://elsewhere.example'),
            "RECIPE_URL_OUTSIDE",
        ),
        (("returns: quotes", "returns: other"), "RECIPE_RETURNS"),
        (
            ("read: {query: Quotes, as: quotes}", 'read: {query: "{{who}}", as: quotes}'),
            "PARAM_UNKNOWN",
        ),
        (('pattern: "[a-z]{1,20}"', "type: string"), "RECIPE_PARAM_PATTERN"),
        (("name: quotes-by-tag", "name: Quotes By Tag"), "RECIPE_NAME"),
        (("hosts: [127.0.0.1]", "hosts: []"), "RECIPE_HOSTS"),
        (("returns: quotes", "returns: quotes\nscript: x"), "RECIPE_KEYS"),
    ],
)
def test_a_recipe_that_cannot_run_is_refused_saying_why(change, word):
    text = tag_recipe(8000).replace(change[0].replace("{port}", "8000"), change[1])
    with pytest.raises(RecipeError) as error:
        parse(text)
    head = getattr(r, word).split("{")[0]
    assert str(error.value).startswith(head)


def test_a_recipe_that_acts_is_not_a_read():
    with pytest.raises(RecipeError, match="effect"):
        parse(search_recipe(8000).replace("hosts:", "effect: read\nhosts:"))


def test_the_last_step_says_what_shows_it_worked():
    text = search_recipe(8000).replace("  - read: {query: Quotes, as: found}\nreturns: found\n", "")
    text = text.replace('    expect: {role: heading, name: "Results for {{q}}"}\n', "")
    with pytest.raises(RecipeError) as error:
        parse(text)
    assert str(error.value) == r.RECIPE_NO_EXPECT


def test_a_shared_recipe_names_no_profile():
    with pytest.raises(RecipeError) as error:
        parse(tag_recipe(8000) + "profile: shop\n", shared=True)
    assert str(error.value) == r.RECIPE_SHARED_PROFILE


def test_a_value_is_encoded_where_it_stands_and_never_moves_the_host():
    url = fill_url("http://127.0.0.1:1/tag/{{t}}/?q={{t}}#{{t}}", {"t": "a b/../@x?"})
    assert url.startswith("http://127.0.0.1:1/tag/a%20b%2F..%2F%40x%3F/?q=")


def test_values_are_checked_against_their_pattern_and_type():
    params = {"tag": Param("tag", "string", "[a-z]{1,5}"), "page": Param("page", "integer")}
    assert values_for(params, {"tag": "love", "page": 2}) == {"tag": "love", "page": "2"}
    for given in ({"tag": "../x", "page": 1}, {"tag": "love", "page": "1;x"}, {"tag": "love"}):
        with pytest.raises(RecipeError):
            values_for(params, given)
    with pytest.raises(RecipeError) as error:
        values_for(params, {"tag": "a", "page": 1, "other": 1})
    assert str(error.value) == r.PARAM_UNKNOWN.format(names="other")
