"""Write redacted QuickBasket JSON Lines and summarize recorded activity."""

import json
import os
import re
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

from copilot.safety import mask_pii


_WRITE_LOCK = Lock()
_GOOGLE_KEY = re.compile(r"AIza[0-9A-Za-z_-]{35}")


def redact_text(text: str) -> str:
    """Mask personal data and Google API keys in free text."""
    for name in ("GOOGLE_API_KEY", "QDRANT_API_KEY"):
        key = os.getenv(name, "").strip()
        if key:
            text = text.replace(key, "[REDACTED]")
    return mask_pii(_GOOGLE_KEY.sub("[REDACTED]", text))


def _redact(value: Any) -> Any:
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {redact_text(str(key)): _redact(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact(item) for item in value]
    return value


def log_event(path: str | Path, event: str, level: str = "INFO", **fields: Any) -> dict[str, Any]:
    """Append one masked event and return the same JSON-compatible record."""
    record = _redact(fields)
    record.update(
        time=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        level=redact_text(level),
        event=redact_text(event),
    )
    if isinstance(record.get("text"), str):
        if event in {"message_in", "message_out"}:
            record["text"] = record["text"][:500]
        elif event == "guardrail_blocked":
            record["text"] = record["text"][:200]

    destination = Path(path)
    line = json.dumps(record, ensure_ascii=False) + "\n"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with _WRITE_LOCK, destination.open("a", encoding="utf-8") as output:
        output.write(line)
    return record


def read_log_events(path: str | Path) -> Iterator[dict[str, Any]]:
    """Read complete JSON objects in file order, skipping unreadable lines."""
    try:
        source = Path(path).open(encoding="utf-8")
    except FileNotFoundError:
        return

    with source:
        for line in source:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict):
                yield event


def summarize_logs(path: str | Path) -> dict[str, int]:
    """Count the exact log events in the QuickBasket contract."""
    counts = {
        "messages_in": 0,
        "messages_out": 0,
        "tool_calls": 0,
        "tool_errors": 0,
        "blocked": 0,
        "refunds_approved": 0,
        "refunds_rejected": 0,
        "errors": 0,
    }
    for row in read_log_events(path):
        event = row.get("event")
        if row.get("level") == "ERROR":
            counts["errors"] += 1

        match event:
            case "message_in":
                counts["messages_in"] += 1
            case "message_out":
                counts["messages_out"] += 1
            case "tool_call":
                counts["tool_calls"] += 1
                if row.get("ok") is False:
                    counts["tool_errors"] += 1
            case "guardrail_blocked" | "prompt_leak_blocked":
                counts["blocked"] += 1
            case "approval" if row.get("tool") == "issue_refund":
                if row.get("decision") in ("approve", "auto"):
                    counts["refunds_approved"] += 1
                elif row.get("decision") == "reject":
                    counts["refunds_rejected"] += 1
    return counts
