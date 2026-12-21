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
