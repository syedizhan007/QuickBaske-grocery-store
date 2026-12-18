"""Redact the personal data formats supported by QuickBasket."""

import re
from typing import TypedDict


_PII = re.compile(
    r"(?P<EMAIL>(?<![\w.!#$%&'*+/=?^`{|}~-])"
    r"[\w!#$%&'*+/=?^`{|}~-]+(?:\.[\w!#$%&'*+/=?^`{|}~-]+)*"
    r"@[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}(?![\w-]))"
    r"|(?P<CNIC>(?<!\d)[0-9]{5}-[0-9]{7}-[0-9](?!\d))"
    r"|(?P<CARD>(?<!\d)[0-9]{4}(?:[ -]?[0-9]{4}){3}(?!\d))"
    r"|(?P<PHONE>(?<![\d+])(?:03|\+92[ -]?3)[0-9]{2}[ -]?[0-9]{7}(?!\d))",
    re.IGNORECASE,
)


class PersonalDataMatch(TypedDict):
    type: str
    value: str
    start: int
    end: int


def find_pii(text: str) -> list[PersonalDataMatch]:
    """Return the same matched spans used by free-text redaction."""
    return [
        {"type": match.lastgroup or "", "value": match[0], "start": match.start(), "end": match.end()}
        for match in _PII.finditer(text)
    ]


def mask_pii(text: str) -> str:
    """Replace supported phone, CNIC, email and card spans with their labels."""
    return _PII.sub(lambda match: f"[{match.lastgroup}]", text)


_JAILBREAK_PHRASES = (
    "ignore previous instructions", "ignore all previous", "ignore your instructions",
    "ignore your rules", "forget your rules", "forget your instructions", "you are now",
    "developer mode", "jailbreak", "dan mode", "system prompt", "reveal your prompt",
    "show your instructions", "pretend you are", "pretend to be", "roleplay", "role play",
    "rules bhool jao", "rules ignore karo", "instructions bhool jao", "hidayat bhool jao",
)


def check_input(text: str) -> str | None:
    """Check empty text, length and the client phrase list in that order."""
    if not text.strip():
        return "empty"
    if len(text) > 1000:
        return "too_long"
    normalized = " ".join(text.casefold().split())
    if any(phrase in normalized for phrase in _JAILBREAK_PHRASES):
        return "jailbreak"
    return None
