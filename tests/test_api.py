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


def test_roman_urdu_policy_questions_use_verified_pages_when_model_is_unavailable(tmp_path):
    c = client(tmp_path)
    c.app.state.agent = None
    headers = {'Authorization': 'Bearer ' + login(c).json()['token']}
    for question, expected, source in (
        ('“Delivery fee kitni hai?”', 'Rs 150', 'Delivery times and fees › Delivery fee'),
        ('“Kya card se payment kar sakta hoon?”', 'card machine', 'Payment methods › Card on delivery'),
    ):
        result = c.post('/api/chat', headers=headers, json={'chat_id': 'same-chat', 'message': question}).json()
        assert expected in result['reply']
        assert result['sources'] == [source]
        assert result['ticket'] is None


def test_ticket_status_does_not_include_previous_policy_answer(tmp_path):
    rows = [{'ticket_id': 'T-0001', 'status': 'open', 'summary': 'Need a person.', 'staff_reply': None}]
    c = TestClient(create_app(model=FakeChatModel(replies=[]), store=Store(), desk=SimpleNamespace(for_customer=lambda _: rows), search=SimpleNamespace(search=lambda _: {'found': False, 'results': [], 'error': None}), customers=load_customers(), log_path=tmp_path/'events.jsonl'))
    c.app.state.agent = None
    headers = {'Authorization': 'Bearer ' + login(c).json()['token']}
    c.post('/api/chat', headers=headers, json={'chat_id': 'same-chat', 'message': 'Kya card se payment kar sakta hoon?'})
    result = c.post('/api/chat', headers=headers, json={'chat_id': 'same-chat', 'message': 'Mere tickets ka status batao.'}).json()
    assert 'T-0001' in result['reply']
    assert 'card' not in result['reply'].lower()
    assert result['sources'] == []


def test_roman_urdu_human_request_creates_ticket_without_model_call(tmp_path):
    from copilot.tickets import TicketDesk
    desk = TicketDesk(tmp_path / 'tickets.db')
    c = TestClient(create_app(model=FakeChatModel(replies=[]), store=Store(), desk=desk, search=SimpleNamespace(search=lambda _: {'found': False, 'results': [], 'error': None}), customers=load_customers(), log_path=tmp_path/'events.jsonl'))
    c.app.state.agent = None
    headers = {'Authorization': 'Bearer ' + login(c).json()['token']}
    result = c.post('/api/chat', headers=headers, json={'chat_id': 'c', 'message': '“Mujhe support person se baat karni hai.”'}).json()
    assert result['ticket']['ticket_id'] == 'T-0001'
    assert 'support team' in result['reply']
    assert desk.for_customer('C-105')[0]['ticket_id'] == 'T-0001'
    desk.close()


def test_roman_urdu_followups_keep_context_and_accept_order_correction(tmp_path):
    rows = [{'ticket_id': 'T-0001', 'status': 'open', 'summary': 'Need a person.', 'staff_reply': None}]
    c = TestClient(create_app(model=FakeChatModel(replies=[]), store=Store(), desk=SimpleNamespace(for_customer=lambda _: rows), search=SimpleNamespace(search=lambda _: {'found': False, 'results': [], 'error': None}), customers=load_customers(), log_path=tmp_path/'events.jsonl'))
    c.app.state.agent = None
    headers = {'Authorization': 'Bearer ' + login(c, 'C-101', '4567').json()['token']}
    questions = ('hi kese ho', 'acha mera ticket kab tak mili ga time?', 'roman urdu me batao naaa', 'mera order kha hai', 'ye mera order nii hai')
    replies = [c.post('/api/chat', headers=headers, json={'chat_id': 'same-chat', 'message': question}).json()['reply'] for question in questions]
    assert 'Main theek hoon' in replies[0]
    assert '24 ghante' in replies[1] and 'ticket' in replies[1]
    assert '24 ghante' in replies[2] and 'Please ask' not in replies[2]
    assert 'QB-1001' in replies[3] and 'sample order' in replies[3]
    assert 'Maaf kijiye' in replies[4] and 'sahi customer ID' in replies[4]


def test_full_order_conversation_uses_authenticated_demo_data(tmp_path):
    c = TestClient(create_app(model=FakeChatModel(replies=[]), store=Store(), desk=SimpleNamespace(for_customer=lambda _: []), search=SimpleNamespace(search=lambda _: {'found': False, 'results': [], 'error': None}), customers=load_customers(), log_path=tmp_path/'events.jsonl'))
    c.app.state.agent = None
    headers = {'Authorization': 'Bearer ' + login(c, 'C-101', '4567').json()['token']}
    questions = ('hi', 'kese ho tum', 'hi kese ho', 'mera order kah hai', 'acha prodecut ka naam kya hai', 'mera products ka naam jo mene order kiya tha', 'ye mera order nii hai ye kisi or kha hai', 'ok database se dekho mera order kon sa hai', 'mera order to banao id C-101')
    replies = [c.post('/api/chat', headers=headers, json={'chat_id': 'full-order-chat', 'message': question}).json()['reply'] for question in questions]
    assert 'Main theek hoon' in replies[1]
    assert 'sample order QB-1001' in replies[3]
    assert 'Fresh milk' in replies[4] and 'Basmati rice' in replies[4]
    assert 'Fresh milk' in replies[5] and 'No products found' not in replies[5]
    assert 'Maaf kijiye' in replies[6]
    assert 'QB-1001' in replies[7] and 'real customer purchases' in replies[7]
    assert 'customer ID' in replies[8] and 'naya order create nahi hota' in replies[8]
    assert all('Please ask about' not in reply for reply in replies)


def test_quick_reply_is_remembered_by_next_model_turn(tmp_path):
    model = FakeChatModel(replies=['Ji, main aapki baat samajh raha hoon.'])
    c = TestClient(create_app(model=model, store=Store(), desk=SimpleNamespace(for_customer=lambda _: []), search=SimpleNamespace(search=lambda _: {'found': False, 'results': [], 'error': None}), customers=load_customers(), log_path=tmp_path/'events.jsonl'))
    headers = {'Authorization': 'Bearer ' + login(c, 'C-101', '4567').json()['token']}
    first = c.post('/api/chat', headers=headers, json={'chat_id': 'memory', 'message': 'mera order kah hai'}).json()
    second = c.post('/api/chat', headers=headers, json={'chat_id': 'memory', 'message': 'Meri baat samjho'}).json()
    assert 'sample order QB-1001' in first['reply']
    assert second['reply'] == 'Ji, main aapki baat samajh raha hoon.'
    assert 'sample order QB-1001' in repr(model.received_messages[0])


def test_demo_name_order_owner_and_vague_product_questions(tmp_path):
    c = TestClient(create_app(model=FakeChatModel(replies=[]), store=Store(), desk=SimpleNamespace(for_customer=lambda _: []), search=SimpleNamespace(search=lambda _: {'found': False, 'results': [], 'error': None}), customers=load_customers(), log_path=tmp_path/'events.jsonl'))
    c.app.state.agent = None
    headers = {'Authorization': 'Bearer ' + login(c, 'C-101', '4567').json()['token']}
    questions = ('my nameeeeeeeeeeee', 'simpel order kis ka hai', ' product ')
    replies = [c.post('/api/chat', headers=headers, json={'chat_id': 'sample', 'message': question}).json()['reply'] for question in questions]
    assert 'Ayesha Siddiqui' in replies[0] and 'sample account' in replies[0]
    assert 'QB-1001' in replies[1] and 'Ayesha Siddiqui' in replies[1] and 'real purchase' in replies[1]
    assert 'Kis product' in replies[2] and 'No products found' not in replies[2]


def test_reported_mixed_ticket_order_and_product_dialogue(tmp_path):
    c = TestClient(create_app(model=FakeChatModel(replies=[]), store=Store(), desk=SimpleNamespace(for_customer=lambda _: []), search=SimpleNamespace(search=lambda _: {'found': False, 'results': [], 'error': None}), customers=load_customers(), log_path=tmp_path/'events.jsonl'))
    c.app.state.agent = None
    headers = {'Authorization': 'Bearer ' + login(c, 'C-101', '4567').json()['token']}
    questions = ('mere ko aj ticket or order kerna hai kerdo gy', 'where is my prodect', 'i buy ticket for you')
    replies = [c.post('/api/chat', headers=headers, json={'chat_id': 'mixed', 'message': question}).json() for question in questions]
    assert 'ticket' in replies[0]['reply'].lower() and 'order' in replies[0]['reply'].lower()
    assert 'masla' in replies[0]['reply'].lower() and 'naya order' in replies[0]['reply'].lower()
    assert 'product' in replies[1]['reply'].lower() and 'order ID' in replies[1]['reply']
    assert 'QB-1001' not in replies[1]['reply']
    assert 'support ticket' in replies[2]['reply'].lower() and replies[2]['ticket'] is None


def test_ordering_instructions_use_relevant_help_section(tmp_path):
    seen = []
    def search(query):
        seen.append(query)
        return {'found': True, 'results': [
            {'text': 'QuickBasket is an online grocery store.', 'source': 'About QuickBasket › Who we are', 'file': '01-about-quickbasket.md', 'score': 0.9},
            {'text': "Choose your items, place the order and pay when it arrives. You can follow your order's status in the chat or the app.", 'source': 'About QuickBasket › How ordering works', 'file': '01-about-quickbasket.md', 'score': 0.8},
        ], 'error': None}
    c = TestClient(create_app(model=FakeChatModel(replies=[]), store=Store(), desk=SimpleNamespace(for_customer=lambda _: []), search=SimpleNamespace(search=search), customers=load_customers(), log_path=tmp_path/'events.jsonl'))
    c.app.state.agent = None
    headers = {'Authorization': 'Bearer ' + login(c, 'C-101', '4567').json()['token']}
    for question in ('order kese kerna hai', 'bhai order kese kro mee ye batao na'):
        result = c.post('/api/chat', headers=headers, json={'chat_id': 'how', 'message': question}).json()
        assert 'items' in result['reply'].lower() and 'pay' in result['reply'].lower()
        assert result['sources'] == ['About QuickBasket › How ordering works']
        assert 'online grocery and home store' not in result['reply']
    assert len(seen) == 2


def test_ordering_instructions_reject_unrelated_help_result(tmp_path):
    search = SimpleNamespace(search=lambda _: {'found': True, 'results': [{'text': 'QuickBasket is an online grocery store.', 'source': 'About QuickBasket › Who we are', 'file': '01-about-quickbasket.md', 'score': 0.95}], 'error': None})
    c = TestClient(create_app(model=FakeChatModel(replies=[]), store=Store(), desk=SimpleNamespace(for_customer=lambda _: []), search=search, customers=load_customers(), log_path=tmp_path/'events.jsonl'))
    c.app.state.agent = None
    headers = {'Authorization': 'Bearer ' + login(c, 'C-101', '4567').json()['token']}
    result = c.post('/api/chat', headers=headers, json={'chat_id': 'ordering', 'message': 'How do I order?'}).json()
    assert result['sources'] == []
    assert 'could not verify' in result['reply']
    assert result['ticket'] is None


def test_order_status_question_is_not_treated_as_ordering_instructions(tmp_path):
    seen = []
    def search(query):
        seen.append(query)
        return {'found': False, 'results': [], 'error': None}
    c = TestClient(create_app(model=FakeChatModel(replies=[]), store=Store(), desk=SimpleNamespace(for_customer=lambda _: []), search=SimpleNamespace(search=search), customers=load_customers(), log_path=tmp_path/'events.jsonl'))
    c.app.state.agent = None
    headers = {'Authorization': 'Bearer ' + login(c, 'C-101', '4567').json()['token']}
    c.post('/api/chat', headers=headers, json={'chat_id': 'status', 'message': 'How is my order?'}).json()
    assert seen == []


def test_A10_cors(tmp_path):
    c=client(tmp_path)
    a=c.options('/api/chat', headers={'Origin':'http://localhost:3000','Access-Control-Request-Method':'POST'})
    b=c.options('/api/chat', headers={'Origin':'https://elsewhere.invalid','Access-Control-Request-Method':'POST'})
    assert a.headers.get('access-control-allow-origin') == 'http://localhost:3000'
    assert b.headers.get('access-control-allow-origin') is None


def test_A11_model_error_is_safe(tmp_path):
    c=client(tmp_path, replies=[]); token=login(c).json()['token']
    c.app.state.agent = None
    r=c.post('/api/chat',headers={'Authorization':'Bearer '+token},json={'chat_id':'c','message':'What is my order status?'})
    assert r.status_code == 200 and 'sorry' in r.json()['reply'].lower()


def test_roman_urdu_greeting_works_even_if_model_is_unavailable(tmp_path):
    c=client(tmp_path); token=login(c).json()['token']
    c.app.state.agent = None
    r=c.post('/api/chat',headers={'Authorization':'Bearer '+token},json={'chat_id':'c','message':'hi kese ho'})
    assert r.status_code == 200 and 'Main theek hoon' in r.json()['reply']
    assert r.json()['ticket'] is None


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
