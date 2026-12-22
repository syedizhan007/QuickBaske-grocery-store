"""SQLite ticket desk, customer handover and simulated refund decisions."""

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock

from copilot.logs import redact_text
from copilot.store import _next_ticket_id, normalize_order_id

REASONS = {'not_found':'normal', 'asked_for_human':'normal', 'refund_review':'high', 'safety':'urgent', 'legal':'high', 'chat_flagged':'high', 'tool_error':'normal'}
STATUSES = ('open','in_progress','waiting_on_customer','resolved','closed')
MOVES = {'open':{'in_progress','waiting_on_customer','resolved'}, 'in_progress':{'waiting_on_customer','resolved'}, 'waiting_on_customer':{'in_progress','resolved'}, 'resolved':{'closed','in_progress'}, 'closed':set()}
_PRIORITIES = {'low':0, 'normal':1, 'high':2, 'urgent':3}
_CATEGORIES = {'order_status','refund','delivery_problem','product_question','complaint','other'}
_SAFETY = r'\b(?:fire|smoke|smoked|spark|sparks|shock|shocked|burn|burnt|poison|poisoning|vomit|vomiting|sick|hospital|aag|dhuan|dhuaan|bimar|bimaar|ulti)\b'
_LEGAL = r'\b(?:lawyer|wakeel|court|police|legal|viral|social\s+media|facebook|tiktok)\b'
_HUMAN = r'\b(?:human|real\s+person|talk\s+to\s+someone|talk\s+to\s+a\s+person|customer\s+care|manager|(?:support\s+person|support\s+agent|agent|insaan|kisi|banday)\s+se\s+baat)\b'


def detect_handover(text):
    for pattern, reason in ((_SAFETY,'safety'),(_LEGAL,'legal'),(_HUMAN,'asked_for_human')):
        if re.search(pattern, text, re.IGNORECASE):
            return reason
    return None


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


class TicketDesk:
    """Persist ticket records with serialized transactions and atomic deduplication."""
    def __init__(self, db_path=':memory:', triage_model=None, store=None):
        self.db_path = str(db_path)
        self.triage_model = triage_model
        self.store = store
        if self.db_path != ':memory:':
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        self._db = sqlite3.connect(self.db_path, timeout=30, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.execute('''CREATE TABLE IF NOT EXISTS customer_tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id TEXT NOT NULL, order_id TEXT,
            category TEXT NOT NULL, priority TEXT NOT NULL, status TEXT NOT NULL, reason TEXT NOT NULL,
            summary TEXT NOT NULL, chat_summary TEXT NOT NULL, created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL, staff_reply TEXT NOT NULL DEFAULT '', internal_note TEXT NOT NULL DEFAULT '',
            refund_sku TEXT, refund_amount INTEGER, refund_reason TEXT)''')

    def close(self):
        with self._lock:
            self._db.close()

    @staticmethod
    def _row(row):
        if row is None: return None
        result=dict(row); result['ticket_id']=f"T-{result.pop('id'):04d}"
        result['sku'] = result['refund_sku']
        result['amount'] = result['refund_amount']
        return result

    @staticmethod
    def _id(ticket_id):
        match=re.fullmatch(r'T-([0-9]{4,})',str(ticket_id))
        return int(match.group(1)) if match else -1

    def create(self, customer_id, reason, summary, category='other', priority=None, order_id=None, chat_summary='', refund=None):
        if reason not in REASONS: return {'ok':False,'error':'Invalid ticket reason.'}
        if not isinstance(summary,str) or not 1 <= len(summary.strip()) <= 200: return {'ok':False,'error':'Ticket summary must be 1 to 200 characters.'}
        if category not in _CATEGORIES or (priority is not None and priority not in _PRIORITIES): return {'ok':False,'error':'Invalid category or priority.'}
        canonical=normalize_order_id(order_id) if order_id else None
        if order_id and not canonical: return {'ok':False,'error':'Invalid order ID.'}
        if canonical:
            if self.store is not None:
                exists = self.store.get_order(canonical) is not None
            else:
                orders_path = Path(__file__).resolve().parents[1] / 'data' / 'orders.json'
                orders = json.loads(orders_path.read_text(encoding='utf-8'))
                exists = any(row.get('order_id') == canonical for row in orders)
            if not exists: return {'ok':False,'error':'Order not found.'}
        if refund is not None and (not isinstance(refund,dict) or set(refund) != {'sku','amount','refund_reason'} or not isinstance(refund['amount'],int) or refund['amount']<1):
            return {'ok':False,'error':'Invalid refund details.'}
        base=REASONS[reason]; priority=max((base,priority or base),key=lambda v:_PRIORITIES[v])
        summary=redact_text(summary.strip()); chat_summary=redact_text(str(chat_summary))[:500]
        detected = detect_handover(f'{summary} {chat_summary}')
        if detected in ('safety', 'legal'):
            priority=max((priority,REASONS[detected]),key=lambda value:_PRIORITIES[value])
        if self.triage_model is not None:
            try:
                from copilot.triage import triage_message
                triage=triage_message(chat_summary or summary, self.triage_model)
                category=triage.category
                priority=max((priority,triage.priority),key=lambda value:_PRIORITIES[value])
            except Exception:
                pass  # Never lose a handover when triage is unavailable.
        with self._lock:
            self._db.execute('BEGIN IMMEDIATE')
            try:
                if canonical:
                    existing=self._db.execute("SELECT * FROM customer_tickets WHERE customer_id=? AND order_id=? AND status NOT IN ('resolved','closed') ORDER BY id LIMIT 1",(customer_id,canonical)).fetchone()
                else:
                    existing=self._db.execute("SELECT * FROM customer_tickets WHERE customer_id=? AND order_id IS NULL AND reason=? AND status NOT IN ('resolved','closed') ORDER BY id LIMIT 1",(customer_id,reason)).fetchone()
                if existing:
                    note=(existing['internal_note']+'\n'+summary).strip()
                    priority=max((existing['priority'],priority),key=lambda value:_PRIORITIES[value])
                    if refund and existing['refund_sku'] and (existing['refund_sku'] != refund['sku'] or existing['refund_reason'] != refund['refund_reason']):
                        self._db.rollback(); return {'ok':False,'error':'Another refund on this order is already under review.'}
                    self._db.execute('''UPDATE customer_tickets SET internal_note=?, updated_at=?, priority=?,
                        reason=CASE WHEN ? IS NOT NULL THEN 'refund_review' ELSE reason END,
                        category=CASE WHEN ? IS NOT NULL THEN 'refund' ELSE category END,
                        refund_sku=COALESCE(?,refund_sku),refund_amount=COALESCE(?,refund_amount),refund_reason=COALESCE(?,refund_reason)
                        WHERE id=?''',(note,_now(),priority,refund['sku'] if refund else None,refund['sku'] if refund else None,refund['sku'] if refund else None,refund['amount'] if refund else None,refund['refund_reason'] if refund else None,existing['id']))
                    self._db.commit()
                    return {'ok':True,'ticket_id':f"T-{existing['id']:04d}",'status':existing['status'],'existing':True}
                now=_now()
                ident=_next_ticket_id(self._db)
                self._db.execute('''INSERT INTO customer_tickets(id,customer_id,order_id,category,priority,status,reason,summary,chat_summary,created_at,updated_at,refund_sku,refund_amount,refund_reason) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (ident,customer_id,canonical,category,priority,'open',reason,summary,chat_summary,now,now,refund['sku'] if refund else None,refund['amount'] if refund else None,refund['refund_reason'] if refund else None))
                self._db.commit(); return {'ok':True,'ticket_id':f'T-{ident:04d}','status':'open','existing':False}
            except Exception:
                self._db.rollback(); raise

    def get(self, ticket_id):
        with self._lock: return self._row(self._db.execute('SELECT * FROM customer_tickets WHERE id=?',(self._id(ticket_id),)).fetchone())

    def for_customer(self, customer_id):
        with self._lock:
            rows=self._db.execute('SELECT id,status,summary,order_id,staff_reply FROM customer_tickets WHERE customer_id=? ORDER BY id',(customer_id,)).fetchall()
            return [{'ticket_id':f"T-{r['id']:04d}",'status':r['status'],'summary':r['summary'],'order_id':r['order_id'],'staff_reply':r['staff_reply']} for r in rows]

    def open_tickets(self):
        with self._lock:
            rows=self._db.execute("SELECT * FROM customer_tickets WHERE status NOT IN ('resolved','closed') ORDER BY CASE priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'normal' THEN 2 ELSE 3 END, created_at, id").fetchall()
            return [self._row(row) for row in rows]

    def set_status(self, ticket_id, status):
        with self._lock:
            self._db.execute('BEGIN IMMEDIATE')
            try:
                row=self._db.execute('SELECT status FROM customer_tickets WHERE id=?',(self._id(ticket_id),)).fetchone()
                if row is None or status not in MOVES.get(row['status'],set()):
                    self._db.rollback(); return {'ok':False,'error':'Invalid ticket or status transition.'}
                self._db.execute('UPDATE customer_tickets SET status=?,updated_at=? WHERE id=?',(status,_now(),self._id(ticket_id))); self._db.commit(); return {'ok':True}
            except Exception:
                self._db.rollback(); raise

    def reply(self, ticket_id, text):
        if not isinstance(text,str) or not text.strip(): return {'ok':False,'error':'Reply is required.'}
        with self._lock:
            self._db.execute('BEGIN IMMEDIATE')
            try:
                row=self._db.execute('SELECT status FROM customer_tickets WHERE id=?',(self._id(ticket_id),)).fetchone()
                if row is None or 'waiting_on_customer' not in MOVES.get(row['status'],set()):
                    self._db.rollback(); return {'ok':False,'error':'Ticket cannot receive a reply in its current status.'}
                self._db.execute('UPDATE customer_tickets SET staff_reply=?, status=?, updated_at=? WHERE id=?',(redact_text(text.strip()),'waiting_on_customer',_now(),self._id(ticket_id)))
                self._db.commit(); return {'ok':True}
            except Exception:
                self._db.rollback(); raise

    def add_note(self, ticket_id, text):
        with self._lock:
            row=self.get(ticket_id)
            if row is None: return {'ok':False,'error':'Ticket not found.'}
            note=(row['internal_note']+'\n'+redact_text(str(text))).strip()
            self._db.execute('UPDATE customer_tickets SET internal_note=?,updated_at=? WHERE id=?',(note,_now(),self._id(ticket_id)))
            return {'ok':True}


def request_customer_refund(store, desk, customer_id, order_id, sku, reason, customers=None, on_ticket=None):
    if customers is None:
        customers={row['customer_id']:row for row in json.loads(Path('data/customers.json').read_text(encoding='utf-8'))}
    canonical=normalize_order_id(order_id)
    if canonical not in customers.get(customer_id,{}).get('order_ids',[]):
        return {'result':'refused','message':f'No order found with ID {order_id}.'}
    check=store.check_refund(canonical,sku,reason)
    if not check['eligible']: return {'result':'refused','message':check['message']}
    if check['amount'] <= 1000:
        paid=store.issue_refund(canonical,sku,reason,max_amount=1000)
        return {'result':'paid','refund_id':paid['refund_id'],'amount':paid['amount']} if paid['ok'] else {'result':'refused','message':paid['error']}
    ticket=desk.create(customer_id,'refund_review',f'Refund review for {canonical} {sku}',category='refund',order_id=canonical,refund={'sku':sku,'amount':check['amount'],'refund_reason':reason})
    if not ticket['ok']: return {'result':'refused','message':ticket['error']}
    if on_ticket is not None:
        try:
            on_ticket(ticket)
        except Exception:
            pass  # The persisted ticket must still be returned if logging fails.
    return {'result':'ticket','ticket_id':ticket['ticket_id'],'status':ticket['status'],'amount':check['amount']}


def approve_refund_ticket(desk, store, ticket_id):
    if store._db_path is None or desk.db_path == ':memory:' or Path(store._db_path).resolve() != Path(desk.db_path).resolve():
        return {'ok':False,'error':'Refund approval requires the same persistent database for desk and store.'}
    with desk._lock, store._record_lock:
        db=desk._db; db.execute('BEGIN IMMEDIATE')
        try:
            row=db.execute('SELECT * FROM customer_tickets WHERE id=?',(desk._id(ticket_id),)).fetchone()
            if row is None or row['reason']!='refund_review' or row['status'] not in ('open','in_progress','waiting_on_customer') or not row['refund_sku']:
                db.rollback(); return {'ok':False,'error':'Open refund ticket not found.'}
            result=store._issue_refund_in_transaction(db,row['order_id'],row['refund_sku'],row['refund_reason'])
            if not result['ok']: db.rollback(); return result
            db.execute('UPDATE customer_tickets SET status=?,updated_at=? WHERE id=?',('resolved',_now(),row['id']))
            db.commit(); return result
        except Exception:
            db.rollback(); raise


def reject_refund_ticket(desk, ticket_id, reason):
    if not isinstance(reason,str) or not reason.strip(): return {'ok':False,'error':'A rejection reason is required.'}
    with desk._lock:
        db=desk._db; db.execute('BEGIN IMMEDIATE')
        try:
            row=db.execute('SELECT * FROM customer_tickets WHERE id=?',(desk._id(ticket_id),)).fetchone()
            if row is None or row['reason']!='refund_review' or row['status'] not in ('open','in_progress','waiting_on_customer'):
                db.rollback(); return {'ok':False,'error':'Open refund ticket not found.'}
            db.execute('UPDATE customer_tickets SET status=?,staff_reply=?,updated_at=? WHERE id=?',('resolved',redact_text(reason.strip()),_now(),row['id']))
            db.commit(); return {'ok':True}
        except Exception:
            db.rollback(); raise
