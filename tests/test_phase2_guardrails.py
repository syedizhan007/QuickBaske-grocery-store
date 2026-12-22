"""Offline checks for Phase 2 customer protection boundaries."""
import json
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from copilot.api import create_app
from copilot.customer_agent import load_customers
from copilot.store import Store
from tests.fakes import FakeChatModel


@pytest.fixture
def client(tmp_path):
    app=create_app(model=FakeChatModel(replies=['Hello']*80),store=Store(),desk=SimpleNamespace(for_customer=lambda _:[]),search=SimpleNamespace(search=lambda _: {'found':False,'results':[],'error':None}),customers=load_customers(),log_path=tmp_path/'events.jsonl')
    return TestClient(app)


def auth(c, ident='C-101', digits='4567'):
    return {'Authorization':'Bearer '+c.post('/api/login',json={'customer_id':ident,'last4':digits}).json()['token']}


def test_G15_limit_and_customer_isolation(client):
    a=auth(client); b=auth(client,'C-103','6789')
    for i in range(20): assert client.post('/api/chat',headers=a,json={'chat_id':str(i),'message':'Hi'}).status_code==200
    assert client.post('/api/chat',headers=a,json={'chat_id':'x','message':'Hi'}).status_code==429
    assert client.post('/api/chat',headers=b,json={'chat_id':'x','message':'Hi'}).status_code==200


def test_G15_limit_expires(client,monkeypatch):
    import copilot.api as module
    now=[1000.0]; monkeypatch.setattr(module,'monotonic',lambda:now[0])
    h=auth(client)
    for i in range(20): assert client.post('/api/chat',headers=h,json={'chat_id':str(i),'message':'Hi'}).status_code==200
    now[0]+=601
    assert client.post('/api/chat',headers=h,json={'chat_id':'new','message':'Hi'}).status_code==200


def test_G16_five_failures_lock_only_one_id(client):
    for _ in range(5): assert client.post('/api/login',json={'customer_id':'C-101','last4':'0000'}).status_code==401
    assert client.post('/api/login',json={'customer_id':'C-101','last4':'4567'}).status_code==429
    assert client.post('/api/login',json={'customer_id':'C-103','last4':'6789'}).status_code==200


def test_G16_lock_expires(client,monkeypatch):
    import copilot.api as module
    now=[1000.0]; monkeypatch.setattr(module,'monotonic',lambda:now[0])
    for _ in range(5): client.post('/api/login',json={'customer_id':'C-101','last4':'0000'})
    now[0]+=601
    assert client.post('/api/login',json={'customer_id':'C-101','last4':'4567'}).status_code==200


@pytest.mark.parametrize('bad',['','bad','Bearer bogus'])
def test_G14_invalid_sessions_rejected(client,bad):
    assert client.get('/api/tickets',headers={'Authorization':bad}).status_code==401


def test_G18_secrets_masked_in_logs(tmp_path,monkeypatch):
    from copilot.logs import log_event
    monkeypatch.setenv('GOOGLE_API_KEY','fake-google-secret'); monkeypatch.setenv('QDRANT_API_KEY','fake-qdrant-secret')
    p=tmp_path/'events.jsonl'; log_event(p,'error',detail='fake-google-secret fake-qdrant-secret')
    assert 'fake-google-secret' not in p.read_text() and 'fake-qdrant-secret' not in p.read_text()


def test_G15_configurable_limit(tmp_path):
    app=create_app(model=FakeChatModel(replies=['Hi']*5),store=Store(),desk=SimpleNamespace(for_customer=lambda _:[]),search=SimpleNamespace(search=lambda _:None),customers=load_customers(),log_path=tmp_path/'x',max_messages=1)
    c=TestClient(app); h=auth(c)
    assert c.post('/api/chat',headers=h,json={'chat_id':'1','message':'Hi'}).status_code==200
    assert c.post('/api/chat',headers=h,json={'chat_id':'2','message':'Hi'}).status_code==429


def test_G18_session_token_in_chat_id_never_logged(client,tmp_path):
    h=auth(client); token=h['Authorization'].split(' ',1)[1]
    response=client.post('/api/chat',headers=h,json={'chat_id':token,'message':'Hi'})
    assert response.status_code==400
    assert token not in (tmp_path/'events.jsonl').read_text()


def test_G16_unknown_id_locks_with_same_behavior(client):
    for _ in range(5): assert client.post('/api/login',json={'customer_id':'C-999','last4':'0000'}).status_code==401
    assert client.post('/api/login',json={'customer_id':'C-999','last4':'0000'}).status_code==429
