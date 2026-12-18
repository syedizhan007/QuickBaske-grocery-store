"""Offline acceptance tests for the support agent and terminal chat."""

import inspect
import json
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.types import Command

from copilot.agent import TOOL_NAMES, build_agent
from copilot.store import Store
from tests.fakes import FakeChatModel


DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture
def store() -> Store:
    return Store(DATA_DIR, today="2026-12-21")


def _tool_call(name: str, **args: Any) -> AIMessage:
    return AIMessage(
        content="Draft text before the tool call.",
        tool_calls=[{"name": name, "args": args, "id": "call-1"}],
    )


def _turn(text: str) -> dict[str, list[HumanMessage]]:
    return {"messages": [HumanMessage(content=text)]}


def _thread(thread_id: str = "qb-demo") -> dict[str, dict[str, str]]:
    return {"configurable": {"thread_id": thread_id}}


def _read_log(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize(
    ("tool_name", "args", "expected"),
    [
        ("get_order", {"order_id": "qb1005"}, {"order_id": "QB-1005"}),
        ("get_order", {"order_id": "QB-9999"}, "not found"),
        ("find_products", {"query": "LED"}, [{"sku": "E-404"}]),
        ("check_refund", {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"}, {"amount": 520}),
        ("issue_refund", {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"}, {"refund_id": "RF-0001"}),
        ("create_ticket", {"summary": "Rider was rude", "category": "complaint", "priority": "normal"}, {"ticket_id": "T-0001"}),
    ],
)
def test_R24a_tool_contract(
    store: Store, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tool_name: str,
    args: dict[str, Any], expected: Any,
) -> None:
    assert TOOL_NAMES == ["get_order", "find_products", "check_refund", "issue_refund", "create_ticket"]
    original = getattr(store, tool_name)
    spy = Mock(wraps=original)
    monkeypatch.setattr(store, tool_name, spy)
    model = FakeChatModel(replies=[_tool_call(tool_name, **args), "Done."])
    agent = build_agent(model, store, log_path=tmp_path / "log.jsonl")
    config = _thread()

    agent.invoke(_turn("Please help."), config=config)
    if tool_name == "issue_refund":
        spy.assert_not_called()
        assert agent.get_state(config).interrupts
        agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config=config)

    assert spy.call_count == 1
    received = inspect.signature(original).bind(*spy.call_args.args, **spy.call_args.kwargs)
    assert all(received.arguments[key] == value for key, value in args.items())

    reply = model.received_messages[-1][-1]
    assert isinstance(reply, ToolMessage) and isinstance(reply.content, str)
    if isinstance(expected, str):
        assert reply.content == expected
    else:
        payload = json.loads(reply.content)
        if isinstance(expected, list):
            assert [item["sku"] for item in payload] == [item["sku"] for item in expected]
        else:
            assert all(payload[key] == value for key, value in expected.items())


def test_R25a_policy_and_behavior_in_prompt(
    store: Store, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("STORE_TODAY", "2026-12-21")
    model = FakeChatModel(replies=["Delivery is free from Rs 5,000."])
    build_agent(model, store, log_path=tmp_path / "log.jsonl").invoke(
        _turn("Is delivery free?"), config=_thread()
    )
    prompt = model.received_messages[0][0]
    assert isinstance(prompt, SystemMessage)
    policy = (DATA_DIR / "policies.md").read_text(encoding="utf-8").strip()
    assert policy in prompt.text
    assert "2026-12-21" in prompt.text
    for fragment in (
        "use tools", "order fact", "check_refund", "English", "Urdu", "Roman Urdu",
        "only about QuickBasket", "create_ticket", "Ask for", "Never guess an ID",
        "omit it and still create the ticket", "Do not offer to add items",
    ):
        assert fragment.casefold() in prompt.text.casefold()


def test_R26a_history_is_isolated_by_thread(store: Store, tmp_path: Path) -> None:
    model = FakeChatModel(replies=["First reply.", "Second reply.", "New chat reply."])
    agent = build_agent(model, store, log_path=tmp_path / "log.jsonl")
    agent.invoke(_turn("My order is qb1005."), config=_thread("first"))
    agent.invoke(_turn("What is in it?"), config=_thread("first"))
    agent.invoke(_turn("What was my order number?"), config=_thread("second"))
    assert any(
        isinstance(message, HumanMessage) and "qb1005" in message.text
        for message in model.received_messages[1]
    )
    assert [
        (type(message), message.text)
        for message in model.received_messages[2]
        if not isinstance(message, SystemMessage)
    ] == [(HumanMessage, "What was my order number?")]


def test_R27a_cli_shows_tool_progress_and_handles_new_exit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from copilot import cli

    model = FakeChatModel(replies=[
        _tool_call("get_order", order_id="qb1005"), "Order located.", "I need an order number.",
    ])
    monkeypatch.setattr(cli, "get_model", lambda: model)
    monkeypatch.setattr(cli, "LOG_PATH", tmp_path / "log.jsonl")
    answers = iter(["Where is my order qb1005?", "new", "What was my order number?", "exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    cli.main(["chat"])

    output = capsys.readouterr().out
    assert output.index("get_order") < output.index("Order located.")
    assert "Draft text before the tool call." not in output
    assert "I need an order number." in output
    assert [
        (type(message), message.text)
        for message in model.received_messages[-1]
        if not isinstance(message, SystemMessage)
    ] == [(HumanMessage, "What was my order number?")]


def test_R28a_tool_exception_keeps_chat_running(
    store: Store, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "log.jsonl"
    monkeypatch.setattr(store, "find_products", Mock(side_effect=RuntimeError("Call 0300-1234567")))
    model = FakeChatModel(replies=[
        _tool_call("find_products", query="milk"), "Sorry. I can open a ticket.", "Still here.",
    ])
    agent = build_agent(model, store, log_path=path)
    result = agent.invoke(_turn("Do you sell milk?"), config=_thread())
    assert result["messages"][-1].text == "Sorry. I can open a ticket."
    tool_reply = model.received_messages[1][-1]
    assert isinstance(tool_reply, ToolMessage) and tool_reply.status == "error"
    assert "apolog" in tool_reply.text.casefold() and "ticket" in tool_reply.text.casefold()
    assert "0300-1234567" not in tool_reply.text
    agent.invoke(_turn("Are you still there?"), config=_thread())
    rows = _read_log(path)
    assert sum(row["event"] == "error" for row in rows) == 1
    assert sum(row["event"] == "tool_call" and row["ok"] is False for row in rows) == 1
    assert "0300-1234567" not in path.read_text(encoding="utf-8")


def test_R29a_model_is_injected_and_logs_command_needs_no_model(
    store: Store, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from copilot import cli

    model = FakeChatModel(replies=["Hello."])
    path = tmp_path / "log.jsonl"
    result = build_agent(model, store, log_path=path).invoke(_turn("Hi"), config=_thread())
    assert result["messages"][-1].text == "Hello."
    assert len(model.received_messages) == 1
    loader = Mock(side_effect=AssertionError("Logs command must work without a model."))
    monkeypatch.setattr(cli, "get_model", loader)
    monkeypatch.setattr(cli, "LOG_PATH", path)
    cli.main(["logs"])
    loader.assert_not_called()


def test_L5a_tool_log_contains_masked_args_outcome_and_time(store: Store, tmp_path: Path) -> None:
    path = tmp_path / "log.jsonl"
    text = "Please call 0300-1234567."
    model = FakeChatModel(replies=[
        _tool_call("create_ticket", summary=text, category="complaint", priority="normal"),
        "I created a ticket.",
    ])
    build_agent(model, store, log_path=path).invoke(_turn(text), config=_thread())
    received, tool, sent = _read_log(path)
    assert received["event"] == "message_in" and received["chars"] == len(text)
    assert received["text"] == "Please call [PHONE]."
    assert tool["event"] == "tool_call" and tool["tool"] == "create_ticket"
    assert tool["args"]["summary"] == "Please call [PHONE]."
    assert tool["ok"] is True and tool["ms"] >= 0
    assert sent["event"] == "message_out" and sent["text"] == "I created a ticket."
    assert {row["thread_id"] for row in (received, tool, sent)} == {"qb-demo"}


@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_L6a_cli_records_staff_refund_decisions(
    decision: str, store: Store, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from copilot import cli

    path = tmp_path / "log.jsonl"
    model = FakeChatModel(replies=[
        _tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
        "The staff decision was recorded.",
    ])
    monkeypatch.setattr(cli, "get_model", lambda: model)
    monkeypatch.setattr(cli, "Store", lambda: store)
    monkeypatch.setattr(cli, "LOG_PATH", path)

    def answers():
        yield "Please refund the milk."
        assert store.list_refunds() == []
        yield decision
        yield "Staff checked the request"
        yield "exit"

    replies = answers()
    monkeypatch.setattr("builtins.input", lambda _: next(replies))
    cli.main(["chat"])
    rows = _read_log(path)
    approval, = [row for row in rows if row["event"] == "approval"]
    assert approval["decision"] == decision and approval["tool"] == "issue_refund"
    assert approval["reason"] == "Staff checked the request"
    assert len(store.list_refunds()) == (1 if decision == "approve" else 0)
    assert [row["event"] for row in rows].count("message_in") == 1
    assert [row["event"] for row in rows].count("message_out") == 1
    assert len({row["thread_id"] for row in rows}) == 1
