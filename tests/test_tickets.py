"""Offline acceptance tests for Phase 2 ticket and refund rules."""
import concurrent.futures
import pytest
from copilot.store import Store
from copilot.tickets import TicketDesk, detect_handover, approve_refund_ticket, reject_refund_ticket, request_customer_refund


@pytest.fixture
def desk(tmp_path):
    d=TicketDesk(tmp_path/'tickets.db')
    yield d
    d.close()


def test_T1_T2_restart_and_redaction(tmp_path):
    path=tmp_path/'store.db'; d=TicketDesk(path)
    result=d.create('C-101','asked_for_human','Need help',order_id='QB-1001',chat_summary='Call 0300-1234567')
    d.close(); d=TicketDesk(path); row=d.get(result['ticket_id'])
    assert row['customer_id']=='C-101' and row['order_id']=='QB-1001'
    assert '0300-1234567' not in row['chat_summary'] and '[PHONE]' in row['chat_summary']
    assert {'created_at','updated_at','staff_reply','internal_note','category','priority','reason','status'} <= row.keys()
    d.close()


@pytest.mark.parametrize('text,expected', [('The kettle smoked and shocked me','safety'),('lawyer and police','legal'),('AGENT   SE BAAT','asked_for_human'),('Can I speak to a real person?','asked_for_human'),('hello',None),('social media and smoke','safety')])
def test_T4_T5_handover(text,expected):
    assert detect_handover(text)==expected


def test_T3_transitions(desk):
    ident=desk.create('C-101','asked_for_human','Help')['ticket_id']
    assert desk.set_status(ident,'in_progress')['ok']
    assert not desk.set_status(ident,'open')['ok']
    assert desk.set_status(ident,'resolved')['ok'] and desk.set_status(ident,'closed')['ok']
    assert not desk.set_status(ident,'in_progress')['ok']


def test_T7_dedup_and_isolation(desk):
    a=desk.create('C-101','asked_for_human','Help',order_id='QB-1001')
    b=desk.create('C-101','legal','Another issue',order_id='QB-1001')
    c=desk.create('C-103','asked_for_human','Help',order_id='QB-1001')
    assert a['ticket_id']==b['ticket_id'] and b['existing'] and c['ticket_id']!=a['ticket_id']
    assert 'Another issue' in desk.get(a['ticket_id'])['internal_note']


def test_T10_customer_ticket_fields(desk):
    a=desk.create('C-101','asked_for_human','Help')['ticket_id']
    desk.create('C-103','asked_for_human','Other')
    desk.add_note(a,'private note'); desk.reply(a,'We are checking')
    rows=desk.for_customer('C-101')
    assert len(rows)==1 and set(rows[0])=={'ticket_id','status','summary','order_id','staff_reply'}
    assert rows[0]['staff_reply']=='We are checking' and 'private note' not in repr(rows)


def test_T11_urgency_and_staff_status(desk):
    d1=desk.create('C-101','asked_for_human','First')
    d2=desk.create('C-103','safety','Urgent')
    assert [x['ticket_id'] for x in desk.open_tickets()]==[d2['ticket_id'],d1['ticket_id']]
    assert desk.reply(d1['ticket_id'],'We will check')['ok']
    assert desk.get(d1['ticket_id'])['status']=='waiting_on_customer'


def test_T8_small_refund_survives_restart(tmp_path):
    path=tmp_path/'db.sqlite'; desk=TicketDesk(path); store=Store(db_path=path)
    result=request_customer_refund(store,desk,'C-101','QB-1001','F-102','expired')
    assert result['result']=='paid' and result['amount']==520
    desk.close(); store2=Store(db_path=path); desk=TicketDesk(path)
    again=request_customer_refund(store2,desk,'C-101','QB-1001','F-102','expired')
    assert again['result']=='refused' and len(store2.list_refunds())==1
    desk.close()


def test_T8_large_refund_needs_review(tmp_path):
    path=tmp_path/'db.sqlite'; desk=TicketDesk(path); store=Store(db_path=path)
    result=request_customer_refund(store,desk,'C-103','QB-1003','E-401','not_working')
    assert result['result']=='ticket' and result['amount']==6500 and store.list_refunds()==[]
    ticket=desk.get(result['ticket_id']); assert ticket['reason']=='refund_review' and ticket['priority']=='high'
    desk.close()


def test_T11_approve_refund_rechecks_and_resolves(tmp_path):
    path=tmp_path/'db.sqlite'; desk=TicketDesk(path); store=Store(db_path=path)
    t=request_customer_refund(store,desk,'C-103','QB-1003','E-401','not_working')
    result=approve_refund_ticket(desk,store,t['ticket_id'])
    assert result['ok'] and result['amount']==6500 and desk.get(t['ticket_id'])['status']=='resolved'
    assert not approve_refund_ticket(desk,store,t['ticket_id'])['ok']
    desk.close()


def test_T11_reject_requires_reason(tmp_path):
    path=tmp_path/'db.sqlite'; desk=TicketDesk(path); store=Store(db_path=path)
    t=request_customer_refund(store,desk,'C-103','QB-1003','E-401','not_working')
    assert not reject_refund_ticket(desk,t['ticket_id'],'')['ok']
    assert reject_refund_ticket(desk,t['ticket_id'],'Needs more evidence')['ok']
    assert store.list_refunds()==[] and desk.get(t['ticket_id'])['status']=='resolved'
    desk.close()


def test_T8_concurrent_duplicate_refunds(tmp_path):
    path=tmp_path/'db.sqlite'; desk=TicketDesk(path); first=Store(db_path=path); second=Store(db_path=path)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        outputs=list(pool.map(lambda s:request_customer_refund(s,desk,'C-101','QB-1001','F-102','expired'),[first,second]))
    assert sum(r['result']=='paid' for r in outputs)==1
    assert len(Store(db_path=path).list_refunds())==1
    desk.close()


def test_T8_non_owner_is_refused(tmp_path):
    desk=TicketDesk(tmp_path/'db.sqlite'); store=Store(db_path=tmp_path/'db.sqlite')
    result=request_customer_refund(store,desk,'C-105','QB-1001','F-102','expired')
    assert result['result']=='refused' and store.list_refunds()==[]
    desk.close()
