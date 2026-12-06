"""The recipe routes: an agent's recipes listed with how each one runs, a file a person
writes kept untried, going back a version, taking a proposed fix, and the crew's shared
recipes exported and imported by file, an import shown before it is kept. A recipe that
broke, and a fix waiting, are notices in the inbox."""

from __future__ import annotations

import pytest
from agent_browser.recipe import parse
from agent_browser.recipe_store import version_of
from fastapi.testclient import TestClient

from my_agent_crew import texts_browser_recipes as r
from my_agent_crew.browser.recipes import NoticeEvents, book_for
from my_agent_crew.config_browser import browser_root
from my_agent_crew.server import create_app
from tests.browser_recipe_site import scroll_recipe, search_recipe, tag_recipe

TAG = tag_recipe(8000).strip()


@pytest.fixture
def api(deps_factory):
    deps = deps_factory()
    app = create_app(deps, schedule=False)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        yield client, app.state.runtime, deps.agent


def book_of(runtime, agent):
    return book_for(browser_root(runtime.settings.home), agent.id)


def test_a_file_a_person_writes_is_kept_untried_and_listed_with_its_runs(api):
    client, runtime, agent = api
    res = client.put(f"/api/agents/{agent.id}/recipes/quotes-by-tag", json={"yaml": TAG})
    assert res.status_code == 200 and res.json()["status"] == "unverified"
    own = runtime.settings.home / "agents" / agent.id / "recipes" / "quotes-by-tag.yaml"
    assert own.read_text() == TAG
    book_of(runtime, agent).ran("own", parse(TAG), 1, True, seconds=1.5)
    [told] = client.get(f"/api/agents/{agent.id}/recipes").json()["recipes"]
    assert (told["name"], told["effect"], told["status"], told["params"]) == (
        "quotes-by-tag",
        "read",
        "ok",
        ["tag"],
    )
    assert told["rungs"] == [
        {
            "rung": 1,
            "way": "steps",
            "runs": 1,
            "ok": 1,
            "fallbacks": 0,
            "mean_seconds": 1.5,
            "tokens": 0,
        }
    ]
    assert told["api"] is None  # no call of its own
    assert client.get(f"/api/agents/{agent.id}/recipes/quotes-by-tag").json()["yaml"] == TAG


def test_a_recipe_with_a_call_tells_where_the_call_stands(api):
    client, _runtime, agent = api
    told = client.put(
        f"/api/agents/{agent.id}/recipes/scroll-quotes", json={"yaml": scroll_recipe(8000)}
    ).json()
    assert told["api"] == {"page": "candidate", "browserless": "candidate"}


def test_a_file_that_cannot_run_or_names_another_is_refused(api):
    client, _runtime, agent = api
    bad = client.put(f"/api/agents/{agent.id}/recipes/x", json={"yaml": "name: x\nhosts: []"})
    assert bad.status_code == 422 and bad.json()["detail"] == r.RECIPE_HOSTS
    other = client.put(f"/api/agents/{agent.id}/recipes/other", json={"yaml": TAG})
    assert other.status_code == 422
    assert client.get(f"/api/agents/{agent.id}/recipes/nope").status_code == 404
    assert client.get("/api/agents/nobody/recipes").status_code == 404


def test_a_person_goes_back_a_version_and_takes_a_proposed_fix(api):
    client, runtime, agent = api
    base = f"/api/agents/{agent.id}/recipes/quote-search"
    first, second = search_recipe(8000).strip(), search_recipe(8000, "Find").strip()
    client.put(base, json={"yaml": first})
    client.put(base, json={"yaml": second})
    assert client.post(f"{base}/rollback").json()["yaml"] == first
    assert client.post(f"{base}/rollback").status_code == 409
    book = book_of(runtime, agent)
    version = book.propose("own", parse(second), "renamed")
    assert client.post(f"{base}/accept", json={"version": "0" * 12}).status_code == 409
    taken = client.post(f"{base}/accept", json={"version": version}).json()
    assert taken["yaml"] == second and taken["status"] == "unverified"


def test_a_shared_recipe_is_shown_before_it_is_imported_and_exported_as_kept(api):
    client, runtime, _agent = api
    shown = client.post("/api/recipes/import", json={"yaml": TAG}).json()
    assert not shown["kept"] and shown["version"] == version_of(TAG)
    assert "navigate http://127.0.0.1:8000/tag/{{tag}}/" in shown["steps"]
    assert client.get("/api/recipes").json()["recipes"] == []
    kept = client.post("/api/recipes/import", json={"yaml": TAG, "version": shown["version"]})
    assert kept.json()["kept"]
    assert (runtime.settings.home / "recipes" / "quotes-by-tag.yaml").read_text() == TAG
    assert client.get("/api/recipes/quotes-by-tag/export").text == TAG
    with_profile = client.post("/api/recipes/import", json={"yaml": TAG + "\nprofile: shop"})
    assert with_profile.status_code == 422


def test_a_broken_recipe_and_a_fix_waiting_are_notices(api):
    _client, runtime, agent = api
    heard = NoticeEvents(runtime.hub)
    heard.emit("recipe_broken", agent=agent.id, name="quotes-by-tag", error="gone")
    heard.emit("recipe_proposal", agent=agent.id, name="quotes-by-tag", version="v1", why="new")
    heard.emit("recipe_fixed", agent=agent.id, name="quotes-by-tag")
    titles = [run.title for run in runtime.hub.recent()]
    assert sorted(titles) == sorted(
        [
            r.NOTICE_BROKEN_TITLE.format(name="quotes-by-tag"),
            r.NOTICE_PROPOSAL_TITLE.format(name="quotes-by-tag"),
        ]
    )
