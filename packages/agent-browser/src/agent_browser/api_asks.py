"""Why a recipe's call stops for a person before a run, beside what its steps say: a word
of the ask list in the call's path, its operation or its body's keys, whatever the call is
labelled; and a call that writes, before it was ever trusted, shown whole as it will go."""

from __future__ import annotations

from agent_browser.api_request import request_of
from agent_browser.kit import Kit, one_line
from agent_browser.recipe import Recipe
from agent_browser.recipe_rungs import api_state
from agent_browser.recipe_store import RecipeBook
from agent_browser.texts import recipes as r


def api_reasons(
    kit: Kit, book: RecipeBook, scope: str, recipe: Recipe, values: dict[str, str]
) -> list[str]:
    api = recipe.api
    if api is None:
        return []
    said, seen = [], set()
    for part in api.words:
        word = kit.ask.find(part)
        if word and word.casefold() not in seen:
            seen.add(word.casefold())
            said.append(r.ASK_API_WORD.format(name=recipe.name, word=word, part=one_line(part, 80)))
    if api.effect != "read" and api_state(book, scope, recipe)["status"] != "verified":
        request = request_of(api, values)
        said.append(
            r.ASK_API_FIRST.format(
                name=recipe.name,
                method=request.method,
                url=one_line(request.url, 200),
                body=one_line(request.body or "—", 300),
            )
        )
    return said
