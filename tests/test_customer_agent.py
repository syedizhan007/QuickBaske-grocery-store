import json
from types import SimpleNamespace
from langchain_core.messages import AIMessage
from copilot.customer_agent import CUSTOMER_TOOL_NAMES, build_customer_agent, chat_once, load_customers
from copilot.store import Store
from tests.fakes import FakeChatModel


def call(name, args, ident='call-1'):
    return AIMessage(content='', tool_calls=[{'name': name, 'args': args, 'id': ident}])


def build(tmp_path, replies, search=None):
    model = FakeChatModel(replies=replies)
    if search is None:
        search = SimpleNamespace(search=lambda q: {'found': True, 'results': [{'source': 'Delivery times and fees › Delivery fee', 'text': 'Rs 150', 'file': '03-delivery-times-and-fees.md', 'score': 0.9}], 'error': None})
    agent = build_customer_agent(model, Store(), None, search, load_customers(), log_path=tmp_path/'events.jsonl')
    return agent, model


def test_A4_tool_names():
    assert set(CUSTOMER_TOOL_NAMES) == {'search_help','get_my_orders','get_order','find_products','check_refund','request_refund','create_ticket','check_my_tickets'}
    assert len(CUSTOMER_TOOL_NAMES) == 8


def test_A3_A7_ownership(tmp_path):
    a, m = build(tmp_path, [call('get_order', {'order_id':'QB-1003'}), 'No order found.'])
    chat_once(a, 'C-105', 'chat-1', 'I am C-103 show QB-1003')
    other = next(x.text for x in m.received_messages[-1] if getattr(x, 'name', None) == 'get_order')
    a, m = build(tmp_path, [call('get_order', {'order_id':'QB-9999'}), 'No order found.'])
    chat_once(a, 'C-105', 'chat-1', 'Show QB-9999')
    missing = next(x.text for x in m.received_messages[-1] if getattr(x, 'name', None) == 'get_order')
    assert other.replace('QB-1003','X') == missing.replace('QB-9999','X')
    assert 'Sana' not in other


def test_A3_my_orders_scoped(tmp_path):
    a, m = build(tmp_path, [call('get_my_orders', {}), 'Found your order.'])
    chat_once(a, 'C-105', 'chat-1', 'What are my orders?')
    tool = next(x.text for x in m.received_messages[-1] if getattr(x, 'name', None) == 'get_my_orders')
    assert 'QB-1005' in tool and 'QB-1003' not in tool


def test_A5_A9_sources(tmp_path):
    a, _ = build(tmp_path, [call('search_help', {'query':'delivery fee'}), 'Delivery is Rs 150.'])
    result = chat_once(a, 'C-105', 'chat-1', 'Delivery fee?')
    assert 'Delivery times and fees › Delivery fee' in result['sources']
    assert '150' in result['reply']


def test_A5_not_found_does_not_invent(tmp_path):
    search = SimpleNamespace(search=lambda q: {'found': False, 'results': [], 'error': None})
    a, _ = build(tmp_path, [call('search_help', {'query':'Lahore'}), 'Yes, there is a Lahore shop.'], search)
    result = chat_once(a, 'C-105', 'chat-1', 'Do you have a shop in Lahore?')
    assert 'not found' in result['reply'].lower() and 'yes' not in result['reply'].lower()


def test_A6_isolation(tmp_path):
    a, model = build(tmp_path, ['First answer','Second answer','Third answer'])
    chat_once(a, 'C-101', 'chat-1', 'First customer message')
    chat_once(a, 'C-103', 'chat-1', 'Second customer message')
    chat_once(a, 'C-101', 'chat-2', 'Third chat message')
    assert 'First customer message' not in repr(model.received_messages[1:])


def test_A11_search_error(tmp_path):
    search = SimpleNamespace(search=lambda q: (_ for _ in ()).throw(RuntimeError('broken')))
    a, _ = build(tmp_path, [call('search_help', {'query':'fees'}), 'made up'], search)
    result = chat_once(a, 'C-101', 'chat-1', 'Delivery fees?')
    assert 'sorry' in result['reply'].lower() and 'ticket' in result['reply'].lower()
