"""FastAPI endpoints for the customer support assistant."""

import os
import secrets
from contextlib import asynccontextmanager
from threading import Lock

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from copilot.config import get_embeddings, get_model, get_vector_client
from copilot.customer_agent import build_customer_agent, chat_once, check_login, load_customers
from copilot.knowledge import HelpSearch
from copilot.logs import log_event
from copilot.store import Store


class LoginRequest(BaseModel):
    customer_id: str
    last4: str


class ChatRequest(BaseModel):
    chat_id: str
    message: str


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

    app = FastAPI(title='QuickBasket Customer Assistant', lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=[frontend_origin or os.getenv('FRONTEND_ORIGIN', 'http://localhost:3000')], allow_methods=['GET', 'POST'], allow_headers=['Authorization', 'Content-Type'])
    app.state.sessions = {}
    app.state.customers = customers if customers is not None else load_customers()
    app.state.store = store if store is not None else Store()
    app.state.desk = desk if desk is not None else _UnavailableDesk()
    if search is None:
        client = get_vector_client(force_disable_check_same_thread=True)
        search = _LockedSearch(HelpSearch(client, get_embeddings(), collection=os.getenv('QDRANT_COLLECTION', 'quickbasket_help'), min_score=float(os.getenv('MIN_SCORE', '0.6'))))
        app.state.vector_client = client
    app.state.agent = build_customer_agent(model if model is not None else get_model(), app.state.store, app.state.desk, search, app.state.customers, log_path=log_path)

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
        valid = check_login(app.state.customers, body.customer_id, body.last4)
        log_event(log_path, 'login', 'INFO' if valid else 'WARNING', customer_id=body.customer_id, ok=valid)
        if not valid:
            raise HTTPException(status_code=401, detail='Wrong customer ID or digits.')
        token = secrets.token_urlsafe(32)
        app.state.sessions[token] = body.customer_id
        return {'token': token, 'customer_id': body.customer_id, 'name': app.state.customers[body.customer_id]['name']}

    @app.post('/api/logout')
    def logout(authorization: str = Header(), customer_id: str = Depends(authenticate)):
        app.state.sessions.pop(authorization[7:], None)
        return {'ok': True}

    @app.post('/api/chat')
    def chat(body: ChatRequest, customer_id: str = Depends(authenticate)):
        try:
            message = body.message
            for token in app.state.sessions:
                message = message.replace(token, '[SESSION]')
            result = chat_once(app.state.agent, customer_id, body.chat_id, message)
        except Exception:
            log_event(log_path, 'error', 'ERROR', customer_id=customer_id, where='chat', error='Customer chat could not complete.')
            result = {'reply': 'Sorry, I could not complete that request. Please contact support to request a ticket.', 'sources': [], 'ticket': None}
        return {'chat_id': body.chat_id, **result}

    @app.get('/api/tickets')
    def tickets(customer_id: str = Depends(authenticate)):
        return {'tickets': app.state.desk.for_customer(customer_id)}

    return app
