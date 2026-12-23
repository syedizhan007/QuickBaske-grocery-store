"""FastAPI endpoints for the customer support assistant."""

import os
import secrets
import re
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from threading import Lock
from time import monotonic
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from copilot.config import get_embeddings, get_model, get_vector_client
from copilot.customer_agent import _social_reply, build_customer_agent, chat_once, check_login, load_customers, remember_verified_turn
from copilot.knowledge import HelpSearch
from copilot.logs import log_event
from copilot.store import Store
from copilot.store import normalize_order_id
from copilot.tickets import TicketDesk, detect_handover
from copilot.logs import redact_text


class LoginRequest(BaseModel):
    customer_id: str
    last4: str


class ChatRequest(BaseModel):
    chat_id: str
    message: str


_HELP_ROOT = Path(__file__).resolve().parents[1] / 'data' / 'help'


def _help_section(filename: str, heading: str) -> str | None:
    """Read a known, checked-in policy section for a common question."""
    try:
        content = (_HELP_ROOT / filename).read_text(encoding='utf-8')
    except OSError:
        return None
    match = re.search(rf'^## {re.escape(heading)}\s*\n(.*?)(?=^## |\Z)', content, re.MULTILINE | re.DOTALL)
    return match.group(1).strip() if match else None


def _is_roman_urdu(message: str) -> bool:
    return bool(re.search(r'\b(?:mera|meri|mujhe|aap|batao|btao|kese|kaise|kha|kahan|nahi|nahin|nii|acha|kab|tak|milega|mili|kitni|sakta|sakti)\b', message, re.IGNORECASE))


def _ticket_status_reply(rows: list[dict], roman: bool) -> str:
    if not rows:
        return 'Aap ka abhi koi ticket nahi hai.' if roman else 'You have no tickets yet.'
    if roman:
        return '\n'.join(f"Aap ka ticket {row['ticket_id']} {row['status'].replace('_', ' ')} hai. Masla: {str(row.get('summary') or '').rstrip(' .')}. " + (f"Team ka jawab: {row['staff_reply']}" if row.get('staff_reply') else 'Team ke jawab ka intezar hai.') for row in rows)
    return '\n'.join(f"Your ticket {row['ticket_id']} is {row['status'].replace('_', ' ')}. Request: {str(row.get('summary') or '').rstrip(' .')}. " + (f"Staff reply: {row['staff_reply']}" if row.get('staff_reply') else 'Waiting for a staff reply.') for row in rows)


def _ticket_eta_reply(rows: list[dict], roman: bool) -> str:
    open_rows = [row for row in rows if row['status'] not in {'resolved', 'closed'}]
    if not open_rows:
        return 'Aap ka koi open ticket nahi hai.' if roman else 'You have no open tickets.'
    if roman:
        return f"Aap ke {len(open_rows)} open ticket{'s' if len(open_rows) != 1 else ''} hain. Hamari team har ticket par 24 ghante ke andar jawab deti hai. Kisi khaas ticket ka status chahiye to us ka number bata dein."
    return f"You have {len(open_rows)} open ticket{'s' if len(open_rows) != 1 else ''}. Our team replies to each ticket within 24 hours. Share a ticket number if you want its status."


def _sample_order_reply(customer_id: str, customers: dict, store) -> tuple[str, str | None]:
    order_ids = customers.get(customer_id, {}).get('order_ids', [])
    if not order_ids:
        return 'Is demo account ke saath koi sample order linked nahi hai. Apna order ID bata dein.', None
    if len(order_ids) > 1:
        return 'Is demo account ke sample orders: ' + ', '.join(order_ids) + '. Kis order ka status chahiye?', None
    order_id = order_ids[0]
    order = store.get_order(order_id)
    if not order:
        return 'Order ki maloomat abhi nahi mil rahi. Apna order ID bata dein.', None
    return f"Is demo account ka sample order {order_id} {order['status'].replace('_', ' ')} mark hai. Live location available nahi hai. Agar yeh aapka order nahi, sahi customer ID se login karein.", order_id


def _order_items_reply(customer_id: str, customers: dict, store, order_id: str | None) -> str:
    owned = customers.get(customer_id, {}).get('order_ids', [])
    if order_id not in owned:
        return 'Kis order ki products pooch rahe hain? Apna order ID bata dein.'
    order = store.get_order(order_id)
    if not order:
        return 'Is order ki products abhi nahi mil rahi hain.'
    items = ', '.join(f"{item['qty']} × {item['name']}" for item in order['items'])
    return f"Is demo account ke sample order {order_id} mein yeh products hain: {items}."


def _order_list_reply(customer_id: str, customers: dict, store) -> str:
    order_ids = customers.get(customer_id, {}).get('order_ids', [])
    rows = [store.get_order(order_id) for order_id in order_ids]
    details = ', '.join(f"{row['order_id']} ({row['status'].replace('_', ' ')})" for row in rows if row)
    if not details:
        return f'Demo account {customer_id} se koi sample order linked nahi hai.'
    return f"Demo account {customer_id} se yeh sample order linked hai: {details}. Yeh real customer purchases ka database nahi hai. Agar yeh aapka order nahi, sahi customer ID se login karein."


def _quick_customer_reply(message: str, customer_id: str, desk, context: dict | None = None, customers: dict | None = None, store=None, search=None) -> tuple[dict, str] | None:
    """Keep common account and policy answers independent of model tool choices."""
    if context is None:
        context = {}
    question = message.strip(' \t\r\n"“”‘’')
    if len(question) > 100:
        return None
    roman = context.get('language') == 'roman' or _is_roman_urdu(question)
    has_order = bool(re.search(r'\border\b', question, re.IGNORECASE))
    has_ticket = bool(re.search(r'\btickets?\b', question, re.IGNORECASE))
    if has_order and has_ticket and re.search(r'\b(?:karna|kerna|kardo|kerdo|create|make|want|chahiye|buy)\b', question, re.IGNORECASE):
        return {'reply': 'Support ticket ke liye apna masla bata dein; phir team ko bhej sakte hain. Is support chat se naya order place nahi hota. Order dene ka tareeqa chahiye to bata dein.', 'sources': [], 'ticket': None}, 'mixed_request'
    if has_ticket and re.search(r'\b(?:buy|purchase)\b', question, re.IGNORECASE):
        return {'reply': 'Kya aap support ticket kholna chahte hain? Agar haan, apna masla bata dein.', 'sources': [], 'ticket': None}, 'ticket_clarification'
    if re.search(r'\b(?:where|kahan|kah|kha)\b', question, re.IGNORECASE) and re.search(r'\b(?:my|mera|meri)\b', question, re.IGNORECASE) and re.search(r'\b(?:product|prodect|prodecut|item)\b', question, re.IGNORECASE) and not re.search(r'\bQB[- ]?\d{4}\b', question, re.IGNORECASE):
        return {'reply': 'Kaunsa product ya order ID? Is demo mein kisi product ki live location nahi milti. Order ID dein to us ka verified status check kar sakta hoon.', 'sources': [], 'ticket': None}, 'product_location_clarification'
    asking_how_to_order = bool(re.search(r'\b(?:how\s+(?:do|can)\s+i\s+(?:place\s+an?\s+)?order|how\s+to\s+(?:place\s+an?\s+)?order|order\s+(?:kaise|kese|kaisay)\s+(?:karna|kerna|kro|karo|karun|kru|karein)|(?:kaise|kese|kaisay)\s+order\s+(?:karna|kerna|kro|karo|karun|kru|karein))\b', question, re.IGNORECASE))
    if asking_how_to_order:
        source = 'About QuickBasket › How ordering works'
        try:
            found = search.search('Choose your items, place the order and pay when it arrives') if search is not None else {'found': False}
        except Exception:
            found = {'found': False, 'error': 'Help center unavailable.'}
        row = next((row for row in found.get('results', []) if row.get('source') == source and row.get('file') == '01-about-quickbasket.md'), None) if found.get('found') else None
        if row and all(text in row.get('text', '').casefold() for text in ('choose your items', 'place the order', 'pay when it arrives')):
            reply = ('QuickBasket website ya app par items chunein, order place karein, aur delivery par payment karein. Order ka status chat ya app mein dekh sakte hain. Is demo support chat se naya order place nahi hota.' if roman else "Choose your items on the QuickBasket website or app, place the order, and pay when it arrives. You can follow its status in the chat or app. This demo support chat cannot place a new order.")
            return {'reply': f'{reply}\n\nFrom: {source}', 'sources': [source], 'ticket': None}, 'ordering_help'
        return {'reply': 'Maaf kijiye, ordering instructions abhi help center se verify nahi ho sakin. Support ticket chahiye to apna masla bata dein.' if roman else 'Sorry, I could not verify the ordering instructions from the help center. Tell me the issue if you need a support ticket.', 'sources': [], 'ticket': None}, 'help_unavailable'
    if re.search(r'\b(?:roman\s+urdu|urdu)\b', question, re.IGNORECASE) and re.search(r'\b(?:batao|btao|bolo|reply|answer|mein|me)\b', question, re.IGNORECASE):
        kind = context.get('last_kind')
        if kind == 'ticket_eta':
            return {'reply': _ticket_eta_reply(desk.for_customer(customer_id), True), 'sources': [], 'ticket': None}, kind
        if kind == 'ticket_status':
            return {'reply': _ticket_status_reply(desk.for_customer(customer_id), True), 'sources': [], 'ticket': None}, kind
        if kind == 'order' and customers is not None and store is not None:
            reply, _ = _sample_order_reply(customer_id, customers, store)
            return {'reply': reply, 'sources': [], 'ticket': None}, kind
        return {'reply': 'Ji, main Roman Urdu mein jawab doon ga. Apna sawal bata dein.', 'sources': [], 'ticket': None}, 'language'
    if customers is not None and re.search(r'\b(?:order|purchase)\b', question, re.IGNORECASE) and re.search(r'\b(?:banao|bana\s+do|create|place)\b', question, re.IGNORECASE):
        return {'reply': f'{customer_id} aap ka demo customer ID hai; order ID QB-1001 jaisi hoti hai. Is support chat se naya order create nahi hota.', 'sources': [], 'ticket': None}, 'order_creation'
    if re.search(r'\b(?:ye|yeh|wo|woh|this|that)\b', question, re.IGNORECASE) and re.search(r'\b(?:mera|my)\b', question, re.IGNORECASE) and re.search(r'\border\b', question, re.IGNORECASE) and re.search(r'\b(?:nahi|nahin|nii|not)\b', question, re.IGNORECASE):
        context['order_disputed'] = True
        return {'reply': 'Maaf kijiye, maine is demo account se linked sample order dikhaya tha. Agar yeh aapka order nahi hai, sahi customer ID se login karein ya apna order ID bata dein. Is demo mein real purchases nahi hain.', 'sources': [], 'ticket': None}, 'order_correction'
    if customers is not None and re.search(r'\b(?:my|mera|meri)\b', question, re.IGNORECASE) and re.search(r'\bname+\b|\bnaam\b', question, re.IGNORECASE) and not re.search(r'\b(?:product|item|order)\b', question, re.IGNORECASE):
        name = customers.get(customer_id, {}).get('name')
        if name:
            return {'reply': f'Is demo login {customer_id} par naam {name} saved hai. Yeh sample account ka naam hai, aap ki real identity verify nahi karta.', 'sources': [], 'ticket': None}, 'account_name'
    if customers is not None and re.search(r'\border\b', question, re.IGNORECASE) and re.search(r'\b(?:kis\s+ka|kiska|whose|owner)\b', question, re.IGNORECASE):
        name = customers.get(customer_id, {}).get('name', 'unknown')
        return {'reply': f'Is demo login {customer_id} ka sample order {", ".join(customers.get(customer_id, {}).get("order_ids", [])) or "koi nahi"} {name} naam ke sample account se linked hai. Yeh real purchase ya aap ki identity ka saboot nahi hai.', 'sources': [], 'ticket': None}, 'order_owner'
    if re.fullmatch(r'products?', question, re.IGNORECASE):
        return {'reply': 'Kis product ke baare mein pooch rahe hain? Product ka naam batayein, ya poochhein “mere sample order mein kya items hain?”', 'sources': [], 'ticket': None}, 'product_clarification'
    if re.search(r'\btickets?\b', question, re.IGNORECASE) and re.search(r'\b(?:kab|time|kitni\s+der|how\s+long|when)\b', question, re.IGNORECASE):
        return {'reply': _ticket_eta_reply(desk.for_customer(customer_id), roman), 'sources': [], 'ticket': None}, 'ticket_eta'
    if re.search(r'\btickets?\b', question, re.IGNORECASE) and re.search(r'\b(?:status|where|kahan|batao|dikhao|show)\b', question, re.IGNORECASE):
        return {'reply': _ticket_status_reply(desk.for_customer(customer_id), roman), 'sources': [], 'ticket': None}, 'ticket_status'
    if customers is not None and store is not None:
        item_words = re.search(r'\b(?:products?|prodecut|items?|cheez(?:ain|en)?)\b', question, re.IGNORECASE)
        item_details = re.search(r'\b(?:naam|name|kya|what|mene|maine|ordered|order\s+kiya)\b', question, re.IGNORECASE)
        if item_words and item_details and (context.get('last_order_id') or re.search(r'\b(?:mera|meri|mene|maine|my)\b', question, re.IGNORECASE) and re.search(r'\border\b', question, re.IGNORECASE)):
            order_id = context.get('last_order_id')
            if not order_id:
                owned = customers.get(customer_id, {}).get('order_ids', [])
                order_id = owned[0] if len(owned) == 1 else None
            return {'reply': _order_items_reply(customer_id, customers, store, order_id), 'sources': [], 'ticket': None}, 'order_items'
        if re.search(r'\border\b', question, re.IGNORECASE) and re.search(r'\b(?:database|record|kon\s+sa|kaun\s+sa|which|list|dikhao|dekho)\b', question, re.IGNORECASE) and re.search(r'\b(?:mera|meri|my)\b', question, re.IGNORECASE):
            return {'reply': _order_list_reply(customer_id, customers, store), 'sources': [], 'ticket': None}, 'order_list'
    if customers is not None and store is not None and roman and re.search(r'\b(?:mera|meri)\b', question, re.IGNORECASE) and re.search(r'\border\b', question, re.IGNORECASE) and re.search(r'\b(?:kah|kha|kahan|status)\b', question, re.IGNORECASE) and not re.search(r'\bQB[- ]?\d{4}\b', question, re.IGNORECASE):
        reply, order_id = _sample_order_reply(customer_id, customers, store)
        context['last_order_id'] = order_id
        return {'reply': reply, 'sources': [], 'ticket': None}, 'order'
    policy = None
    if re.search(r'\bdelivery\b', question, re.IGNORECASE) and re.search(r'\b(?:fee|charges?|kitni|cost)\b', question, re.IGNORECASE):
        policy = ('03-delivery-times-and-fees.md', 'Delivery fee', 'Delivery times and fees › Delivery fee')
    elif re.search(r'\bcard\b', question, re.IGNORECASE) and re.search(r'\b(?:payment|pay|sakta|sakti|accept|karte|kar)\b', question, re.IGNORECASE):
        policy = ('06-payment-methods.md', 'Card on delivery', 'Payment methods › Card on delivery')
    if policy:
        excerpt = _help_section(policy[0], policy[1])
        if excerpt:
            return {'reply': f'{excerpt}\n\nFrom: {policy[2]}', 'sources': [policy[2]], 'ticket': None}, 'policy'
    return None


class _UnavailableDesk:
    def for_customer(self, customer_id):
        return []


class _LockedSearch:
    """Serialize access to the local Qdrant client across API worker threads."""
    def __init__(self, search):
        self.search_impl = search
        self.lock = Lock()

    def search(self, query):
        with self.lock:
            return self.search_impl.search(query)


def create_app(model=None, store=None, desk=None, search=None, customers=None, log_path='logs/copilot.jsonl', frontend_origin=None, max_messages=None):
    load_dotenv()
    @asynccontextmanager
    async def lifespan(app):
        yield
        if hasattr(app.state, 'vector_client'):
            app.state.vector_client.close()
        if getattr(app.state, 'owns_desk', False):
            app.state.desk.close()

    app = FastAPI(title='QuickBasket Customer Assistant', lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=[frontend_origin or os.getenv('FRONTEND_ORIGIN', 'http://localhost:3000')], allow_methods=['GET', 'POST'], allow_headers=['Authorization', 'Content-Type'])
    app.state.sessions = {}
    app.state.security_lock = Lock()
    app.state.chat_windows = defaultdict(deque)
    app.state.chat_context = {}
    app.state.login_failures = defaultdict(deque)
    app.state.login_locks = {}
    app.state.max_messages = max_messages if max_messages is not None else int(os.getenv('MAX_MESSAGES_PER_10_MIN', '20'))
    if app.state.max_messages < 1:
        raise ValueError('MAX_MESSAGES_PER_10_MIN must be positive.')
    app.state.customers = customers if customers is not None else load_customers()
    db_path = os.getenv('DB_PATH', 'db/quickbasket.db')
    app.state.store = store if store is not None else Store(db_path=db_path)
    model_obj = model if model is not None else get_model()
    app.state.owns_desk = desk is None
    app.state.desk = desk if desk is not None else TicketDesk(db_path, triage_model=model_obj, store=app.state.store)
    if search is None:
        client = get_vector_client(force_disable_check_same_thread=True)
        search = _LockedSearch(HelpSearch(client, get_embeddings(), collection=os.getenv('QDRANT_COLLECTION', 'quickbasket_help'), min_score=float(os.getenv('MIN_SCORE', '0.6'))))
        app.state.vector_client = client
    app.state.agent = build_customer_agent(model_obj, app.state.store, app.state.desk, search, app.state.customers, log_path=log_path)
    app.state.search = search

    def authenticate(authorization: str | None = Header(default=None)):
        prefix = 'Bearer '
        token = authorization[len(prefix):] if authorization and authorization.startswith(prefix) else ''
        customer_id = app.state.sessions.get(token)
        if not customer_id:
            raise HTTPException(status_code=401, detail='Invalid or missing session.')
        return customer_id

    @app.get('/api/health')
    def health():
        return {'status': 'ok'}

    @app.post('/api/login')
    def login(body: LoginRequest):
        now = monotonic()
        with app.state.security_lock:
            until = app.state.login_locks.get(body.customer_id, 0)
            if until > now:
                raise HTTPException(status_code=429, detail='Too many attempts. Please try again later.')
            app.state.login_locks.pop(body.customer_id, None)
            failures = app.state.login_failures[body.customer_id]
            while failures and failures[0] <= now - 600:
                failures.popleft()
            valid = check_login(app.state.customers, body.customer_id, body.last4)
            if valid:
                failures.clear()
            else:
                failures.append(now)
                if len(failures) >= 5:
                    app.state.login_locks[body.customer_id] = now + 600
                    failures.clear()
        log_event(log_path, 'login', 'INFO' if valid else 'WARNING', customer_id=body.customer_id, ok=valid)
        if not valid:
            raise HTTPException(status_code=401, detail='Wrong customer ID or digits.')
        token = secrets.token_urlsafe(32)
        with app.state.security_lock:
            app.state.sessions[token] = body.customer_id
        return {'token': token, 'customer_id': body.customer_id, 'name': app.state.customers[body.customer_id]['name']}

    @app.post('/api/logout')
    def logout(authorization: str = Header(), customer_id: str = Depends(authenticate)):
        with app.state.security_lock:
            app.state.sessions.pop(authorization[7:], None)
        return {'ok': True}

    @app.post('/api/chat')
    def chat(body: ChatRequest, customer_id: str = Depends(authenticate)):
        now = monotonic()
        with app.state.security_lock:
            if any(token in body.chat_id for token in app.state.sessions):
                raise HTTPException(status_code=400, detail='Invalid chat ID.')
            window = app.state.chat_windows[customer_id]
            while window and window[0] <= now - 600:
                window.popleft()
            if len(window) >= app.state.max_messages:
                log_event(log_path, 'rate_limited', 'WARNING', customer_id=customer_id)
                raise HTTPException(status_code=429, detail='Too many messages. Please try again later.')
            window.append(now)
            conversation = app.state.chat_context.setdefault((customer_id, body.chat_id), {})
        handover = None
        try:
            message = body.message
            with app.state.security_lock:
                active_tokens = list(app.state.sessions)
            for token in active_tokens:
                message = message.replace(token, '[SESSION]')
            if _is_roman_urdu(message) or re.search(r'\broman\s+urdu\b', message, re.IGNORECASE):
                conversation['language'] = 'roman'
            social = _social_reply(message)
            matched = ({'reply': social, 'sources': [], 'ticket': None}, 'social') if social else _quick_customer_reply(message, customer_id, app.state.desk, conversation, app.state.customers, app.state.store, app.state.search)
            quick, kind = matched if matched is not None else (None, None)
            if quick is not None:
                if app.state.agent is not None:
                    remember_verified_turn(app.state.agent, customer_id, body.chat_id, message, quick['reply'])
                log_event(log_path, 'message_in', customer_id=customer_id, thread_id=f'{customer_id}:{body.chat_id}', text=message)
                log_event(log_path, 'message_out', customer_id=customer_id, thread_id=f'{customer_id}:{body.chat_id}', text=quick['reply'])
                conversation['last_kind'] = kind
                return {'chat_id': body.chat_id, **quick}
            reason = detect_handover(message)
            if reason and callable(getattr(app.state.desk, 'create', None)):
                match = re.search(r'(?<![\w-])#?QB(?:-|\s+)?\d{4}(?![\w-])', message, re.IGNORECASE)
                order_id = normalize_order_id(match.group()) if match else None
                if order_id not in app.state.customers.get(customer_id, {}).get('order_ids', []):
                    order_id = None
                handover = app.state.desk.create(customer_id=customer_id, reason=reason, summary=redact_text(message.strip())[:120], order_id=order_id, chat_summary=message)
                if handover.get('ok'):
                    record = app.state.desk.get(handover['ticket_id']) if callable(getattr(app.state.desk, 'get', None)) else None
                    if not handover.get('existing'):
                        log_event(log_path, 'ticket_created', customer_id=customer_id, ticket_id=handover['ticket_id'], reason=reason, priority=record['priority'] if record else 'normal')
                    else:
                        log_event(log_path, 'ticket_updated', customer_id=customer_id, ticket_id=handover['ticket_id'], status=handover['status'])
                    log_event(log_path, 'escalated', customer_id=customer_id, ticket_id=handover['ticket_id'], reason=reason)
            if reason == 'asked_for_human' and handover and handover.get('ok'):
                reply = f"I have sent your request to our support team. Ticket {handover['ticket_id']} is {handover['status']}. Our team replies within 24 hours."
                log_event(log_path, 'message_in', customer_id=customer_id, thread_id=f'{customer_id}:{body.chat_id}', text=message)
                log_event(log_path, 'message_out', customer_id=customer_id, thread_id=f'{customer_id}:{body.chat_id}', text=reply)
                conversation['last_kind'] = 'ticket_eta'
                return {'chat_id': body.chat_id, 'reply': reply, 'sources': [], 'ticket': {'ticket_id': handover['ticket_id'], 'status': handover['status']}}
            if handover and handover.get('ok'):
                existing_ticket = {'ticket_id': handover['ticket_id'], 'status': handover['status']}
                result = chat_once(app.state.agent, customer_id, body.chat_id, message, precreated_ticket=existing_ticket)
            else:
                result = chat_once(app.state.agent, customer_id, body.chat_id, message)
            if handover and handover.get('ok'):
                result['ticket'] = {'ticket_id': handover['ticket_id'], 'status': handover['status']}
                if handover['ticket_id'] not in result['reply']:
                    result['reply'] += f"\n\nTicket {handover['ticket_id']} is {handover['status']}. Our team replies within 24 hours."
            if re.search(r'\border\b', message, re.IGNORECASE):
                conversation['last_kind'] = 'order'
            elif result.get('ticket'):
                conversation['last_kind'] = 'ticket_eta'
        except Exception:
            log_event(log_path, 'error', 'ERROR', customer_id=customer_id, where='chat', error='Customer chat could not complete.')
            result = {'reply': 'Sorry, I could not complete that request. Please contact support to request a ticket.', 'sources': [], 'ticket': None}
            if not handover and callable(getattr(app.state.desk, 'create', None)):
                try:
                    handover = app.state.desk.create(customer_id=customer_id, reason='tool_error', summary='Customer chat could not complete.')
                    if handover.get('ok'):
                        if not handover.get('existing'):
                            log_event(log_path, 'ticket_created', customer_id=customer_id, ticket_id=handover['ticket_id'], reason='tool_error', priority='normal')
                        log_event(log_path, 'escalated', customer_id=customer_id, ticket_id=handover['ticket_id'], reason='tool_error')
                except Exception:
                    handover = None
            if handover and handover.get('ok'):
                result['ticket'] = {'ticket_id': handover['ticket_id'], 'status': handover['status']}
                result['reply'] = f"Sorry, the chat could not complete. Ticket {handover['ticket_id']} is {handover['status']}. Our team replies within 24 hours."
        return {'chat_id': body.chat_id, **result}

    @app.get('/api/tickets')
    def tickets(customer_id: str = Depends(authenticate)):
        return {'tickets': app.state.desk.for_customer(customer_id)}

    return app
