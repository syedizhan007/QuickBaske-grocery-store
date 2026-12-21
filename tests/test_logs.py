"""Offline acceptance tests for QuickBasket JSONL logs."""

import json
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

import pytest

from copilot.logs import log_event, summarize_logs


def test_L1a_events_are_appended_as_json_lines(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "copilot.jsonl"
    first = log_event(path, "message_in", text="First\nmessage", chars=13)
    second = log_event(path, "message_out", text="Reply")
    assert [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] == [
        first, second
    ]


def test_L2a_log_has_time_level_event_and_thread(tmp_path: Path) -> None:
    event = log_event(tmp_path / "log.jsonl", "chat_flagged", "WARNING", thread_id="qb-demo")
    assert event["event"] == "chat_flagged"
    assert event["level"] == "WARNING"
    assert event["thread_id"] == "qb-demo"
    datetime.fromisoformat(event["time"])


@pytest.mark.parametrize(
    ("event", "level"),
    [
        ("message_in", "INFO"), ("message_out", "INFO"), ("tool_call", "INFO"),
        ("approval", "INFO"), ("guardrail_blocked", "WARNING"),
        ("prompt_leak_blocked", "WARNING"), ("chat_flagged", "WARNING"), ("error", "ERROR"),
    ],
)
def test_L3a_log_records_each_contract_event(tmp_path: Path, event: str, level: str) -> None:
    path = tmp_path / "log.jsonl"
    log_event(path, event, level, thread_id="chat")
    row = json.loads(path.read_text(encoding="utf-8"))
    assert (row["event"], row["level"], row["thread_id"]) == (event, level, "chat")


def test_L4a_recursively_masks_and_bounds_log_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "log.jsonl"
    key = "fake-quickbasket-test-key"
    monkeypatch.setenv("GOOGLE_API_KEY", key)
    phone = "0300-1234567"
    raw_samples = [phone, "12345-1234567-1", "hello@example.com", "1111-2222-3333-4444", key]
    row = log_event(path, "error", "ERROR", where="test", error={"details": raw_samples})
    assert row["error"]["details"] == ["[PHONE]", "[CNIC]", "[EMAIL]", "[CARD]", "[REDACTED]"]

    message = "x" * 495 + phone + " suffix"
    incoming = log_event(path, "message_in", text=message, chars=len(message))
    outgoing = log_event(path, "message_out", text=phone + "y" * 600)
    blocked = log_event(path, "guardrail_blocked", "WARNING", rule="too_long", text=phone + "z" * 300)
    assert incoming["chars"] == len(message)
    assert len(incoming["text"]) == len(outgoing["text"]) == 500
    assert len(blocked["text"]) == 200
    assert outgoing["text"].startswith("[PHONE]")
    assert blocked["text"].startswith("[PHONE]")
    disk = path.read_text(encoding="utf-8")
    assert all(sample not in disk for sample in raw_samples)
    assert "0300-" not in disk


def test_L7a_summarize_counts_and_missing_file(tmp_path: Path) -> None:
    path = tmp_path / "log.jsonl"
    expected = {
        "messages_in": 1, "messages_out": 1, "tool_calls": 2, "tool_errors": 1,
        "blocked": 2, "refunds_approved": 2, "refunds_rejected": 1, "errors": 1,
    }
    assert summarize_logs(path) == dict.fromkeys(expected, 0)
    log_event(path, "message_in")
    log_event(path, "message_out")
    log_event(path, "tool_call", tool="get_order", ok=True)
    log_event(path, "tool_call", tool="create_ticket", ok=False)
    log_event(path, "guardrail_blocked", "WARNING")
    log_event(path, "prompt_leak_blocked", "WARNING")
    for decision in ("approve", "auto", "reject"):
        log_event(path, "approval", tool="issue_refund", decision=decision)
    log_event(path, "approval", tool="create_ticket", decision="approve")
    log_event(path, "chat_flagged", "WARNING")
    log_event(path, "error", "ERROR")
    assert summarize_logs(path) == expected


def test_L8a_cli_prints_summary_and_selected_recent_events(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from copilot import cli

    path = tmp_path / "log.jsonl"
    monkeypatch.setattr(cli, "LOG_PATH", path)
    monkeypatch.setattr(cli, "get_model", Mock(side_effect=AssertionError("Unexpected model setup")))
    for text in ("first sample", "second sample", "third sample"):
        log_event(path, "message_out", text=text, thread_id="demo")

    cli.main(["logs"])
    assert "messages_out: 3" in capsys.readouterr().out

    cli.main(["logs", "--last", "2"])
    output = capsys.readouterr().out
    assert "message_out" in output and "demo" in output
    assert "first sample" not in output
    assert output.index("second sample") < output.index("third sample")


def test_L6_qdrant_key_never_logged(tmp_path, monkeypatch):
    from copilot.logs import log_event
    monkeypatch.setenv('QDRANT_API_KEY','fake-qdrant-secret')
    p=tmp_path/'redaction.jsonl'
    log_event(p,'error','ERROR',detail='fake-qdrant-secret')
    assert 'fake-qdrant-secret' not in p.read_text()
