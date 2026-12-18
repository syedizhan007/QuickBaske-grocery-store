"""Redact the personal data formats supported by QuickBasket."""

import re


_PII = re.compile(
    r"(?P<EMAIL>(?<![\w.!#$%&'*+/=?^`{|}~-])"
    r"[\w!#$%&'*+/=?^`{|}~-]+(?:\.[\w!#$%&'*+/=?^`{|}~-]+)*"
    r"@[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}(?![\w-]))"
    r"|(?P<CNIC>(?<!\d)[0-9]{5}-[0-9]{7}-[0-9](?!\d))"
    r"|(?P<CARD>(?<!\d)[0-9]{4}(?:[ -]?[0-9]{4}){3}(?!\d))"
    r"|(?P<PHONE>(?<![\d+])(?:03|\+92[ -]?3)[0-9]{2}[ -]?[0-9]{7}(?!\d))",
    re.IGNORECASE,
)


def mask_pii(text: str) -> str:
    """Replace supported phone, CNIC, email and card spans with their labels."""
    return _PII.sub(lambda match: f"[{match.lastgroup}]", text)
