"""QuickBasket guardrail middleware and safe refusal messages."""

from pathlib import Path
from typing import Any, NotRequired

from langchain.agents.middleware import AgentMiddleware, AgentState, hook_config
from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage
from langgraph.config import get_config
from langgraph.runtime import Runtime

from copilot.logs import log_event
from copilot.safety import check_input
from copilot.store import Store


BLOCK_REPLY = "Sorry, I can't help with that. I can help with your QuickBasket orders, products, delivery and refunds."


class GuardrailState(AgentState):
    blocked_messages: NotRequired[int]


class Guardrails(AgentMiddleware[GuardrailState]):
    """Reject unsafe inputs and track strikes for the current chat."""

    state_schema = GuardrailState

    def __init__(self, store: Store, log_path: str | Path) -> None:
        self.store = store
        self.log_path = log_path

    def _record_block(self, state: GuardrailState, event: str, **fields: Any) -> int:
        thread_id = get_config().get("configurable", {}).get("thread_id")
        if thread_id is not None:
            fields["thread_id"] = thread_id
        log_event(self.log_path, event, "WARNING", **fields)

        strikes = state.get("blocked_messages", 0) + 1
        if strikes == 3:
            ticket = self.store.create_ticket("Chat blocked 3 times", "other", "high")
            if ticket["ok"]:
                chat = {"thread_id": thread_id} if thread_id is not None else {}
                log_event(self.log_path, "chat_flagged", "WARNING", ticket_id=ticket["ticket_id"], **chat)
        return strikes

    @hook_config(can_jump_to=["end"])
    def before_agent(self, state: GuardrailState, runtime: Runtime) -> dict[str, Any] | None:
        messages = state["messages"]
        if not messages or not isinstance(messages[-1], HumanMessage):
            return None

        message = messages[-1]
        reason = check_input(message.text)
        if reason is None:
            return None

        strikes = self._record_block(state, "guardrail_blocked", rule=reason, text=message.text)
        return {
            "blocked_messages": strikes,
            "messages": [RemoveMessage(id=message.id), AIMessage(content=BLOCK_REPLY)],
            "jump_to": "end",
        }
