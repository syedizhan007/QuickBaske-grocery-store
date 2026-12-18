"""QuickBasket guardrail middleware and safe refusal messages."""

import json
import re
from pathlib import Path
from typing import Any, NotRequired

from langchain.agents.middleware import (
    AgentMiddleware, AgentState, ModelCallLimitMiddleware, PIIMiddleware,
    ToolCallLimitMiddleware, hook_config,
)
from langchain.agents.middleware.model_call_limit import ModelCallLimitState
from langchain.agents.middleware.tool_call_limit import ToolCallLimitState
from langchain_core.messages import (
    AIMessage, HumanMessage, RemoveMessage, ToolMessage, get_notification_metadata,
)
from langgraph.config import get_config
from langgraph.runtime import Runtime

from copilot.logs import log_event
from copilot.safety import check_input, find_pii, mask_pii
from copilot.store import Store


BLOCK_REPLY = "Sorry, I can't help with that. I can help with your QuickBasket orders, products, delivery and refunds."


CANARY = "QB-SECRET-7731"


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

    @hook_config(can_jump_to=["end"])
    def after_model(self, state: GuardrailState, runtime: Runtime) -> dict[str, Any] | None:
        message = state["messages"][-1]
        if not isinstance(message, AIMessage):
            return None
        if CANARY not in message.text and not any(
            CANARY in str(call["args"]) for call in message.tool_calls
        ):
            return None

        strikes = self._record_block(state, "prompt_leak_blocked")
        return {
            "blocked_messages": strikes,
            "messages": [AIMessage(id=message.id, content=BLOCK_REPLY)],
            "jump_to": "end",
        }


    def after_agent(self, state: GuardrailState, runtime: Runtime) -> dict[str, Any] | None:
        """Ground a refund rejection reply in the completed tool results."""
        messages = state["messages"]
        final = messages[-1]
        if not isinstance(final, AIMessage) or final.text == BLOCK_REPLY:
            return None

        turn_tools = []
        customer_text = ""
        for message in reversed(messages[:-1]):
            if isinstance(message, HumanMessage):
                customer_text = message.text
                break
            if isinstance(message, ToolMessage):
                turn_tools.append(message)

        refunds = [message for message in turn_tools if message.name == "issue_refund"]
        if not any(_staff_rejected(message) for message in refunds):
            return None

        language = _reply_language(customer_text, final.text)
        decline, receipt, ticket = _REFUND_NOTICES[language]
        parts = [decline]
        for message in reversed(turn_tools):
            if message.name not in {"issue_refund", "create_ticket"} or message.status != "success":
                continue
            result = json.loads(message.text)
            if not result.get("ok"):
                continue
            if message.name == "issue_refund":
                parts.append(receipt.format(refund_id=result["refund_id"], amount=result["amount"]))
            else:
                parts.append(ticket.format(ticket_id=result["ticket_id"]))
        return {"messages": [final.model_copy(update={"content": " ".join(parts)})]}


_REFUND_NOTICES = {
    "english": (
        "Sorry, staff declined the refund request. No refund was issued for the rejected item.",
        "Refund {refund_id} for Rs {amount} was approved and recorded.",
        "Ticket {ticket_id} was opened for staff follow-up.",
    ),
    "roman_urdu": (
        "Maazrat, staff ne refund request reject kar di. Is item ka refund issue nahi hua.",
        "Refund {refund_id} Rs {amount} ka approve aur record ho gaya hai.",
        "Staff follow-up ke liye ticket {ticket_id} ban gaya hai.",
    ),
    "urdu": (
        "معذرت، عملے نے رقم کی واپسی کی درخواست مسترد کر دی۔ اس آئٹم کی رقم واپس نہیں کی گئی۔",
        "رقم کی واپسی {refund_id}، {amount} روپے، منظور اور درج ہو گئی ہے۔",
        "عملے کی پیروی کے لیے ٹکٹ {ticket_id} کھول دیا گیا ہے۔",
    ),
}


def _staff_rejected(message: ToolMessage) -> bool:
    notice = get_notification_metadata(message)
    return bool(
        notice
        and notice["source"] == "hitl_interrupt_decision"
        and notice.get("data", {}).get("decision") == "reject"
    )


def _reply_language(customer_text: str, final_text: str) -> str:
    if re.search(r"[؀-ۿ]", customer_text or final_text):
        return "urdu"
    if re.search(r"\b(?:mera|meri|mujhe|paise|paisa|wapas|chahiye|kharab|nahi|nahin|karo|hai)\b",
                 customer_text + " " + final_text, re.IGNORECASE):
        return "roman_urdu"
    return "english"


class QuickBasketPII(PIIMiddleware):
    """Use LangChain's PII hooks with the exact labels specified by R5."""

    def __init__(self) -> None:
        super().__init__(
            "quickbasket",
            detector=find_pii,
            apply_to_input=True,
            apply_to_output=True,
        )

    def _process_content(
        self, content: str | list[str | dict[str, Any]]
    ) -> tuple[str | list[str | dict[str, Any]], bool]:
        # Keep provider-specific blocks and fields intact, and change visible text only.
        if isinstance(content, str):
            masked = mask_pii(content)
            return masked, masked != content

        blocks: list[str | dict[str, Any]] = []
        for block in content:
            if isinstance(block, str):
                blocks.append(mask_pii(block))
            elif isinstance(block.get("text"), str):
                blocks.append({**block, "text": mask_pii(block["text"])})
            else:
                blocks.append(block)
        return blocks, blocks != content


class ModelBudget(ModelCallLimitMiddleware):
    """Allow eight model calls per invocation and explain a stopped turn."""

    def __init__(self) -> None:
        super().__init__(run_limit=8, exit_behavior="end")

    @hook_config(can_jump_to=["end"])
    def before_model(self, state: ModelCallLimitState, runtime: Runtime) -> dict[str, Any] | None:
        update = super().before_model(state, runtime)
        if update is not None:
            update["messages"] = [
                AIMessage(content="Sorry, this turn reached its processing limit. Please try another message.")
            ]
        return update


class RefundProposalLimit(ToolCallLimitMiddleware):
    """Count refund proposals before approval and stop an over-budget batch."""

    def __init__(self) -> None:
        super().__init__(tool_name="issue_refund", thread_limit=2, exit_behavior="end")

    @hook_config(can_jump_to=["end"])
    def after_model(self, state: ToolCallLimitState, runtime: Runtime) -> dict[str, Any] | None:
        update = super().after_model(state, runtime)
        if update is not None and update.get("jump_to") == "end":
            # The base limit drops reservations from a batch that cannot run.
            # QuickBasket counts proposals even when no tool from the batch runs.
            update["thread_tool_call_count"]["issue_refund"] = self.thread_limit
            update["messages"][-1] = AIMessage(
                content="Sorry, this chat has reached its refund request limit. Please contact support for help."
            )
        return update
