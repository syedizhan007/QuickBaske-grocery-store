"""Structured customer ticket triage with deterministic safety overrides."""

import re
from typing import Literal
from pydantic import BaseModel
from copilot.logs import redact_text
from copilot.store import normalize_order_id
from copilot.tickets import detect_handover


class TicketTriage(BaseModel):
    category: Literal['order_status','refund','delivery_problem','product_question','complaint','other']
    priority: Literal['low','normal','high','urgent']
    language: Literal['english','urdu','roman_urdu','mixed']
    order_id: str | None = None
    summary: str
    needs_human: bool


def apply_priority_rules(triage, text):
    reason=detect_handover(text)
    priority=triage.priority
    if reason=='safety': priority='urgent'
    elif reason=='legal' and priority not in ('high','urgent'): priority='high'
    order=normalize_order_id(triage.order_id) if triage.order_id else None
    if not order:
        match=re.search(r'(?<![\w-])#?QB(?:-|\s+)?\d{4}(?![\w-])',text,re.IGNORECASE)
        order=normalize_order_id(match.group()) if match else None
    summary=redact_text(' '.join(triage.summary.split()))[:120]
    return triage.model_copy(update={'priority':priority,'order_id':order,'summary':summary,'needs_human':triage.needs_human or reason in ('safety','legal')})


def triage_message(text, model):
    result=model.with_structured_output(TicketTriage).invoke(text)
    if not isinstance(result, TicketTriage): result=TicketTriage.model_validate(result)
    return apply_priority_rules(result,text)
