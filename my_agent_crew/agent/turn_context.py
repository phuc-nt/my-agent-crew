"""Where the turn being run came from, readable by a tool deep inside it.

A tool decides whether it may write straight to the person's memory or must propose the
write instead, and that depends on whether the person is there to see it. Passing the
source down through every tool signature would touch code that does not care, so it
travels in a context variable that `run_turn` sets for the turn.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # the store imports nothing from the agent package
    from my_agent_crew.store import Store
    from my_agent_crew.store.models import Conversation

CHAT, TELEGRAM, JOB, WEB = "chat", "telegram", "job", "web"
# A message posted to the inbound API by a platform that relays a person's chat.
API = "api"
# One call on an agent's browser from outside (`server/browser_remote.py`): the rest of the
# source names the caller. Nobody is asked to read an answer, so no model is called.
REMOTE = "remote"
# A turn another agent asked for; the rest of the source names the parent conversation.
DELEGATE = "delegate"
PRESENT_SOURCES = (CHAT, TELEGRAM, API)
# Where a canvas a turn writes gets back to a person: it opens beside the web chat, a
# Telegram chat is sent it as a file and told what the turn wrote, and a job's is found from
# its report on the web.
# Nothing carries one back through the inbound API, so a turn from there writes none.
CANVAS_WRITE_SOURCES = (CHAT, TELEGRAM, JOB)
# Of those, the ones whose reader is away from the web chat, not in front of the canvas.
CANVAS_AWAY_SOURCES = (TELEGRAM, JOB)

_turn_source: ContextVar[str] = ContextVar("turn_source", default=CHAT)
_turn_conversation_id: ContextVar[str] = ContextVar("turn_conversation_id", default="")
_turn_depth: ContextVar[int] = ContextVar("turn_depth", default=0)
_tool_call_id: ContextVar[str] = ContextVar("tool_call_id", default="")
# Versions written per canvas this turn. A dict changed in place, not a value set again:
# a batched call runs in a copy of the context, and its writes still belong to the turn.
_canvas_writes: ContextVar[dict[str, int] | None] = ContextVar("canvas_writes", default=None)


def set_turn_source(source: str) -> None:
    _turn_source.set(normalize_source(source))


def turn_source() -> str:
    return _turn_source.get()


def set_turn_conversation(conv_id: str, depth: int = 0) -> None:
    """Which conversation this turn belongs to and how far it is from the person. A tool
    that opens a conversation of its own needs both, and neither belongs in its arguments."""
    _turn_conversation_id.set(conv_id)
    _turn_depth.set(depth)
    _canvas_writes.set({})


def turn_conversation_id() -> str:
    return _turn_conversation_id.get()


def turn_depth() -> int:
    return _turn_depth.get()


def set_tool_call_id(call_id: str) -> None:
    """The id of the call being carried out right now. A tool with a side effect outside
    the store — opening a conversation, say — uses it to recognise its own earlier attempt
    after an interruption, instead of doing the thing twice. It is deliberately not a tool
    argument: the model must not be able to name it."""
    _tool_call_id.set(call_id)


def tool_call_id() -> str:
    return _tool_call_id.get()


@contextmanager
def calling_as(call_id: str) -> Iterator[None]:
    """One call carried out under an id of its own, inside the call that asked for it: a
    script's `delegate`, which finds the conversation it opened by that id. Put back when it
    is over, so whatever else the outer call does still reads its own id."""
    outer = _tool_call_id.set(call_id)
    try:
        yield
    finally:
        _tool_call_id.reset(outer)


@contextmanager
def reading_as(conv_id: str) -> Iterator[None]:
    """A request read back outside the turn that made it, as a page reload does: why it
    stopped is worked out again from the call, and a tool whose reason depends on the
    conversation (the page a browser tab shows) reads the same one the turn did."""
    outer = _turn_conversation_id.set(conv_id)
    try:
        yield
    finally:
        _turn_conversation_id.reset(outer)


@contextmanager
def job_context(call_id: str) -> Iterator[None]:
    """What a schedule's script goes by while it runs: a job's work, with no conversation
    of its own, under a call id of its own. A script is no turn, and its tools read where
    they are called from all the same. Jobs run one after another in one task, where the
    turn of the job before left its own conversation and call id behind: a script must
    read none of that, and what was there is put back when it is over."""
    source, conversation = _turn_source.set(JOB), _turn_conversation_id.set("")
    depth, call = _turn_depth.set(0), _tool_call_id.set(call_id)
    canvases = _canvas_writes.set({})
    try:
        yield
    finally:
        _canvas_writes.reset(canvases)
        _tool_call_id.reset(call)
        _turn_depth.reset(depth)
        _turn_conversation_id.reset(conversation)
        _turn_source.reset(source)


def normalize_source(source: str) -> str:
    """Run sources name what they came from (`job:coach/brief`, `delegate:<conv>`,
    `remote:<caller>`); the rest of the code only cares which kind it was."""
    for prefix in (JOB, DELEGATE, REMOTE):
        if source.startswith(f"{prefix}:"):
            return prefix
    return source


def conversation_source(store: Store, conv_id: str) -> str:
    """Where this conversation's work came from, so a turn resumed after an approval is
    judged the same way as the turn that asked for it."""
    run = store.runs.latest_for_conversation(conv_id)
    return normalize_source(run.source) if run is not None else CHAT


def person_is_present() -> bool:
    """True when someone is at the other end to notice what the agent remembers."""
    return turn_source() in PRESENT_SOURCES


def _canvas_source(conv: Conversation) -> str:
    """The channel a turn's canvas rules go by. A delegated child's own turn names its
    parent, not a channel, so it goes by the turn its chain began from; a chain with no
    recorded root has none."""
    return conv.root_source if turn_source() == DELEGATE else turn_source()


def may_write_canvas(conv: Conversation) -> bool:
    """A child writes only when the turn its chain began from could; a chain with no
    recorded root never does."""
    return _canvas_source(conv) in CANVAS_WRITE_SOURCES


def canvas_reader_is_away(conv: Conversation) -> bool:
    """Whether what this turn writes is read away from the web chat, where no canvas opens
    beside the answer."""
    return _canvas_source(conv) in CANVAS_AWAY_SOURCES


def canvas_writes(artifact_id: str) -> int:
    return (_canvas_writes.get() or {}).get(artifact_id, 0)


def note_canvas_write(artifact_id: str) -> None:
    writes = _canvas_writes.get()
    if writes is None:  # outside a turn: nothing to count against
        writes = {}
        _canvas_writes.set(writes)
    writes[artifact_id] = writes.get(artifact_id, 0) + 1
