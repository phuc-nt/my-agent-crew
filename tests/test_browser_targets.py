"""An element named by role and name instead of a ref: found in what the model was shown,
never guessed, still stopping for a person on the same words, and told back by what it was."""

from __future__ import annotations

import pytest
import pytest_asyncio
from agent_browser import trail
from agent_browser.navigate import build_navigate
from agent_browser.policy import AskWords
from agent_browser.snapshot import Shown, read
from agent_browser.targets import Target, find, target_of
from agent_browser.tools_act import build_act

from my_agent_crew import texts_browser as t
from my_agent_crew import texts_browser_recipes as r
from my_agent_crew.browser.tools import owner
from my_agent_crew.tools.registry import ToolError
from tests.browser_tools import talking, world

ASYNC = pytest.mark.asyncio(loop_scope="module")

PAGE = (
    "<title>Sách</title>"
    "<input aria-label='Tìm sách' id=q>"
    "<section aria-label='Mới'><button onclick=\"log('mới')\">Xem</button></section>"
    "<section aria-label='Cũ'><button onclick=\"log('cũ')\">Xem</button></section>"
    "<button onclick=\"log('mua')\">Mua ngay</button>"
    "<p id=log></p><script>function log(x){document.getElementById('log').textContent+=x}"
    "</script>"
)
OUTLINE = """- main [ref=e1]:
  - region "Mới" [ref=e2]:
    - button "Xem" [ref=e3]
  - region "Cũ" [ref=e4]:
    - button "Xem" [ref=e5]
  - button "Mua" [ref=e6]
"""


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def w(tmp_path_factory):
    async with world(tmp_path_factory.mktemp("targets"), {"/": PAGE}) as made:
        yield made


def shown() -> Shown:
    snapshot = read(OUTLINE, AskWords(()))
    return Shown("http://x/", snapshot.nodes, {}, snapshot.lines)


def test_a_target_is_found_by_role_name_within_and_nth():
    assert find(shown(), Target("button", "Mua")).ref == "e6"
    assert find(shown(), Target("BUTTON", " mua ")).ref == "e6"
    assert find(shown(), Target("button", "Xem", within="Cũ")).ref == "e5"
    assert find(shown(), Target("button", "Xem", nth=1)).ref == "e3"


@pytest.mark.parametrize(
    ("target", "word", "count"),
    [
        (Target("button", "Xem"), "TARGET_AMBIGUOUS", 2),
        (Target("link", "Mua"), "TARGET_MISSING", 0),
        (Target("button", "Xem", nth=3), "TARGET_MISSING", 0),
        (Target("button", "Xem", within="Khác"), "TARGET_MISSING", 0),
    ],
)
def test_no_element_or_several_fail_clearly(target, word, count):
    with pytest.raises(ToolError) as error:
        find(shown(), target)
    said = {"role": target.role, "name": target.name}
    expected = (
        getattr(r, word).format(count=count, **said) if count else getattr(r, word).format(**said)
    )
    assert str(error.value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "button",
        {"role": "button"},
        {"role": "", "name": "x"},
        {"role": "b", "name": "x", "nth": -1},
        {"role": "b", "name": "x", "nth": True},
    ],
)
def test_a_target_that_is_not_a_role_and_a_name_is_refused(value):
    with pytest.raises(ToolError, match="target"):
        target_of(value)


@ASYNC
@talking("targets-1")
async def test_an_action_by_target_acts_on_that_element_and_says_what_it_was(w):
    await build_navigate(w.kit()).run({"url": w.site.url("/")})
    act = build_act(w.kit())
    args = {"kind": "click", "target": {"role": "button", "name": "Xem", "within": "Cũ"}}
    assert act.ask_when(args) is None
    answer = await act.run(args)
    assert r.TARGET_RESOLVED.format(role="button", name="Xem") in answer
    tab = w.tab("targets-1")
    assert await tab.page.inner_text("#log") == "cũ"
    done = trail.trail(w.pool, "coach", owner() or "job")
    assert done[-1].kind == "act"
    assert done[-1].fields["target"] == {"role": "button", "name": "Xem"}


@ASYNC
@talking("targets-2")
async def test_a_target_still_stops_for_a_person_on_its_words(w):
    await build_navigate(w.kit()).run({"url": w.site.url("/")})
    act = build_act(w.kit())
    reason = act.ask_when({"kind": "click", "target": {"role": "button", "name": "Mua ngay"}})
    assert reason is not None and "mua" in reason.casefold()
    assert reason == t.ASK_WORD.format(kind="click", name="Mua ngay", host="127.0.0.1", word="mua")


@ASYNC
@talking("targets-3")
async def test_an_ambiguous_target_does_nothing(w):
    await build_navigate(w.kit()).run({"url": w.site.url("/")})
    act = build_act(w.kit())
    args = {"kind": "click", "target": {"role": "button", "name": "Xem"}}
    assert act.ask_when(args) is None
    with pytest.raises(ToolError) as error:
        await act.run(args)
    assert str(error.value) == r.TARGET_AMBIGUOUS.format(count=2, role="button", name="Xem")
    assert await w.tab("targets-3").page.inner_text("#log") == ""
