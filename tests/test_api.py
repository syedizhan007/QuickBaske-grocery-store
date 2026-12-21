import json
from types import SimpleNamespace
from fastapi.testclient import TestClient
from copilot.api import create_app
from copilot.customer_agent import load_customers
from copilot.store import Store
from tests.fakes import FakeChatModel


def client(tmp_path, replies=None, search=None):
    return TestClient(create_app(model=FakeChatModel(replies=replies or ['Hello']), store=Store(), desk=SimpleNamespace(for_customer=lambda customer: []), search=search or SimpleNamespace(search=lambda q: {'found':False,'results':[],'error':None}), customers=load_customers(), log_path=tmp_path/'events.jsonl', frontend_origin='http://localhost:3000'))


def login(c, customer='C-105', last4='9011'):
    return c.post('/api/login', json={'customer_id':customer, 'last4':last4})


def test_A1_login(tmp_path):
    c=client(tmp_path); assert login(c).status_code == 200
    a=login(c, 'C-105','0000'); b=login(c, 'C-999','0000')
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_A2_token_and_logout(tmp_path):
    c=client(tmp_path); assert c.get('/api/tickets').status_code == 401
    token=login(c).json()['token']; headers={'Authorization': 'Bearer '+token}
    assert c.get('/api/tickets', headers=headers).status_code == 200
    assert c.post('/api/logout', headers=headers).json() == {'ok':True}
    assert c.get('/api/tickets', headers=headers).status_code == 401


def test_A8_A9_chat(tmp_path):
    c=client(tmp_path); assert c.get('/api/health').json() == {'status':'ok'}
    headers={'Authorization':'Bearer '+login(c).json()['token']}
    r=c.post('/api/chat', headers=headers, json={'chat_id':'chat-1','message':'Hello'})
    assert r.status_code == 200 and set(r.json()) == {'chat_id','reply','sources','ticket'}
    assert c.get('/api/tickets',headers=headers).json() == {'tickets':[]}


def test_A10_cors(tmp_path):
    c=client(tmp_path)
    a=c.options('/api/chat', headers={'Origin':'http://localhost:3000','Access-Control-Request-Method':'POST'})
    b=c.options('/api/chat', headers={'Origin':'https://elsewhere.invalid','Access-Control-Request-Method':'POST'})
    assert a.headers.get('access-control-allow-origin') == 'http://localhost:3000'
    assert b.headers.get('access-control-allow-origin') is None


def test_A11_model_error_is_safe(tmp_path):
    c=client(tmp_path, replies=[]); token=login(c).json()['token']
    c.app.state.agent = None
    r=c.post('/api/chat',headers={'Authorization':'Bearer '+token},json={'chat_id':'c','message':'Hi'})
    assert r.status_code == 200 and 'sorry' in r.json()['reply'].lower()


def test_A12_logs_exclude_token(tmp_path):
    c=client(tmp_path); token=login(c).json()['token']
    c.post('/api/chat',headers={'Authorization':'Bearer '+token},json={'chat_id':'c','message':'Hi'})
    rows=[json.loads(x) for x in (tmp_path/'events.jsonl').read_text().splitlines()]
    assert rows and all(row.get('customer_id') == 'C-105' for row in rows)
    assert token not in repr(rows) and '9011' not in repr(rows)


def test_A12_session_token_in_message_is_redacted(tmp_path):
    c=client(tmp_path); token=login(c).json()['token']
    c.post('/api/chat',headers={'Authorization':'Bearer '+token},json={'chat_id':'c','message':'Hello '+token})
    assert token not in (tmp_path/'events.jsonl').read_text()


def test_A2_forged_token_is_rejected(tmp_path):
    c=client(tmp_path)
    r=c.post('/api/chat',headers={'Authorization':'Bearer wrong'},json={'chat_id':'x','message':'Hi'})
    assert r.status_code == 401


def test_A5_real_local_qdrant_search_from_api_thread(tmp_path, monkeypatch):
    from copilot import api
    from copilot.knowledge import build_index
    from qdrant_client import QdrantClient
    from tests.fakes import fake_embeddings
    from langchain_core.messages import AIMessage
    path=tmp_path/'vectors'
    monkeypatch.setenv('QDRANT_URL','')
    monkeypatch.setenv('QDRANT_PATH',str(path))
    monkeypatch.setenv('MIN_SCORE','0.6')
    local=QdrantClient(path=str(path)); embeddings=fake_embeddings(); build_index(local,embeddings); local.close()
    monkeypatch.setattr(api,'get_embeddings',lambda:embeddings)
    text='The delivery fee is Rs 150 per order. Delivery is free when the items in your order cost Rs 5,000 or more.'
    model=FakeChatModel(replies=[AIMessage(content='',tool_calls=[{'name':'search_help','args':{'query':text},'id':'one'}]),'Delivery is Rs 150.'])
    with TestClient(api.create_app(model=model,store=Store(),desk=SimpleNamespace(for_customer=lambda _:[]),customers=load_customers(),log_path=tmp_path/'thread-events.jsonl')) as c:
        token=login(c).json()['token']
        result=c.post('/api/chat',headers={'Authorization':'Bearer '+token},json={'chat_id':'thread','message':'Delivery fee?'}).json()
        assert result['sources'] and 'Delivery fee' in result['sources'][0]
