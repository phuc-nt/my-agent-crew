"""Remote calls on an agent's browser, run as turns of the engine: each call is written into
a conversation of its own caller and session as a call the agent made, and settled by the
same gate as the agent's own. One that asks waits on an approval card; nothing is let
through for coming from outside, and the conversation is never left allowing a tool for good.

The run's source names the caller (`remote:<caller>`), so activity shows who called."""

from __future__ import annotations

import secrets
from typing import TYPE_CHECKING, Any

from agent_browser.remote import AWAITING, DENIED, DONE, EXPIRED, RUNNING, exposed, listed

from my_agent_crew import texts_browser_web as words
from my_agent_crew.activity.tracked import tracked
from my_agent_crew.agent.events import ApprovalRequiredEvent
from my_agent_crew.agent.loop import AgentDeps, run_turn
from my_agent_crew.agent.turn_context import REMOTE
from my_agent_crew.llm.types import Message, ToolCall
from my_agent_crew.store.approvals import DENIED as REFUSED
from my_agent_crew.store.approvals import EXPIRED as LAPSED
from my_agent_crew.store.approvals import PENDING
from my_agent_crew.store.models import AWAITING_APPROVAL

if TYPE_CHECKING:
    from my_agent_crew.server.runtime import Runtime


PREFIX = "remote_"


def channel_of(caller: str, session: str) -> str:
    return f"{REMOTE}:{caller}:{session}"


class RemoteCalls:
    def __init__(self, rt: Runtime) -> None:
        self.rt = rt

    def _deps(self, agent_id: str) -> AgentDeps | None:
        try:
            deps = self.rt.deps_for(agent_id)
        except KeyError:
            return None
        return deps if deps.agent.settings.browser.reads else None

    def tools(self, agent_id: str) -> list[dict[str, Any]] | None:
        deps = self._deps(agent_id)
        return None if deps is None else listed(_tools(deps))

    async def call(
        self, agent_id: str, tool: str, arguments: dict[str, Any], *, caller: str, session: str
    ) -> tuple[int, dict[str, Any]]:
        deps = self._deps(agent_id)
        if deps is None or tool not in exposed(_tools(deps)):
            return 404, {"error": "NoSuchTool"}
        conv_id = self._conversation(deps, agent_id, caller, session)
        if deps.store.get(conv_id).status == AWAITING_APPROVAL or self.rt.hub.busy.busy(conv_id):
            return 409, {"error": "Busy", "message": "an earlier call is still open"}
        deps.store.update(conv_id, auto_approve=())  # an "always" given before counts not
        call = ToolCall(
            id=f"{PREFIX}{conv_id}_{secrets.token_hex(6)}", name=tool, arguments=arguments
        )
        note = words.REMOTE_NOTE.format(caller=caller, tool=tool)
        deps.store.append(conv_id, Message(role="user", content=note))
        deps.store.append(conv_id, Message(role="assistant", tool_calls=(call,)))
        source, title = f"{REMOTE}:{caller}", words.REMOTE_TITLE.format(caller=caller)
        turn = run_turn(deps, conv_id, None, source=source)
        async for event in tracked(self.rt.hub, turn, agent_id, source, title, conv_id):
            if isinstance(event, ApprovalRequiredEvent):
                return 202, {"status": AWAITING, "call_id": call.id, "ask": event.reason}
        return 200, {"status": DONE, "output": _output(deps, conv_id, call.id) or ""}

    def status(self, agent_id: str, call_id: str) -> dict[str, Any] | None:
        deps = self._deps(agent_id)
        conv_id = None if deps is None else _find(deps, agent_id, call_id)
        if deps is None or conv_id is None:
            return None
        output = _output(deps, conv_id, call_id)
        approval = deps.store.approvals.find_for_call(conv_id, call_id)
        if approval is not None and approval.status == PENDING:
            return {"status": AWAITING}
        if approval is not None and approval.status in (REFUSED, LAPSED):
            return {"status": DENIED if approval.status == REFUSED else EXPIRED}
        if output is None:
            return {"status": RUNNING}
        return {"status": DONE, "output": output}

    def _conversation(self, deps: AgentDeps, agent_id: str, caller: str, session: str) -> str:
        channel = channel_of(caller, session)
        found = deps.store.latest_for_channel(agent_id, channel)
        if found is not None:
            return found.id
        return deps.store.create(
            title=words.REMOTE_TITLE.format(caller=caller),
            autonomous=False,
            cost_cap_usd=deps.settings.cost_cap_usd,
            agent_id=agent_id,
            channel=channel,
        ).id


def _output(deps: AgentDeps, conv_id: str, call_id: str) -> str | None:
    for stored in deps.store.history(conv_id):
        if stored.message.role == "tool" and stored.message.tool_call_id == call_id:
            return stored.message.content
    return None


def _tools(deps: AgentDeps) -> list[Any]:
    return [deps.tools.get(name) for name in deps.tools.names()]


def _find(deps: AgentDeps, agent_id: str, call_id: str) -> str | None:
    """The conversation a call was written in, named by its id: a remote one of this
    agent's, or none. Read from the id, so an answer outlives a restart."""
    conv_id = call_id.removeprefix(PREFIX).split("_")[0]
    if not call_id.startswith(PREFIX) or not conv_id:
        return None
    try:
        conv = deps.store.get(conv_id)
    except KeyError:
        return None
    mine = conv.agent_id == agent_id and (conv.channel or "").startswith(f"{REMOTE}:")
    return conv_id if mine else None
