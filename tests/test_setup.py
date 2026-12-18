import json
from pathlib import Path

import pytest
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

from copilot import config
from tests.fakes import FakeChatModel


DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def test_S7a_seed_data_loads() -> None:
    orders = json.loads((DATA_DIR / "orders.json").read_text(encoding="utf-8"))
    products = json.loads((DATA_DIR / "products.json").read_text(encoding="utf-8"))

    assert len(orders) == 25
    assert len(products) == 20


def test_S7b_fake_model_can_call_one_tool() -> None:
    @tool
    def find_status(order_id: str) -> str:
        """Look up an order status by ID."""
        return f"{order_id} is delivered"

    model = FakeChatModel(
        replies=[
            AIMessage(
                content="",
                tool_calls=[{
                    "name": "find_status",
                    "args": {"order_id": "QB-1001"},
                    "id": "call-1",
                }],
            ),
            "Your order was delivered.",
        ]
    )
    agent = create_agent(model, tools=[find_status])

    result = agent.invoke({"messages": [{"role": "user", "content": "Where is QB-1001?"}]})

    assert result["messages"][-1].content == "Your order was delivered."
    assert len(model.received_messages) == 2
    tool_reply = model.received_messages[1][-1]
    assert isinstance(tool_reply, ToolMessage)
    assert tool_reply.content == "QB-1001 is delivered"


def test_S7c_settings_are_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-test-key")
    monkeypatch.setenv("MODEL", "google_genai:test-model")
    monkeypatch.setenv("REQUESTS_PER_MINUTE", "12")
    monkeypatch.setenv("STORE_TODAY", "2026-12-22")
    received = {}

    def capture_model(model: str, **kwargs: object) -> FakeChatModel:
        received.update(model=model, **kwargs)
        return FakeChatModel(replies=["Test reply"])

    monkeypatch.setattr(config, "init_chat_model", capture_model)

    assert config.store_today() == "2026-12-22"
    assert isinstance(config.get_model(), FakeChatModel)
    assert received["model"] == "google_genai:test-model"
    assert received["api_key"] == "fake-test-key"
    assert received["rate_limiter"].requests_per_second == 12 / 60
    assert "temperature" not in received


@pytest.mark.parametrize("missing", ["GOOGLE_API_KEY", "MODEL"])
def test_S4_missing_setting_exits_clearly(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-test-key")
    monkeypatch.setenv("MODEL", "google_genai:test-model")
    monkeypatch.setenv(missing, "")

    with pytest.raises(SystemExit, match=missing):
        config.get_model()
