"use client";
import { useRef, useState } from 'react';
import { ShoppingBasket, MessageSquare, Ticket, Plus, LogOut, ArrowUp, ShieldCheck, CircleAlert, Sparkles } from 'lucide-react';

const freshChat = () => globalThis.crypto?.randomUUID?.() || `chat-${Date.now()}-${Math.random().toString(36).slice(2)}`;

export default function Workspace() {
  const [customerId, setCustomerId] = useState('');
  const [digits, setDigits] = useState('');
  const [session, setSession] = useState(null);
  const [chatId, setChatId] = useState(freshChat);
  const [messages, setMessages] = useState([]);
  const [tickets, setTickets] = useState([]);
  const [draft, setDraft] = useState('');
  const [view, setView] = useState('chat');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const active = useRef(false);

  async function request(path, options = {}, token = session?.token) {
    const response = await fetch(`/api/${path}`, { ...options, headers: { ...(options.body ? { 'Content-Type':'application/json' } : {}), ...(token ? { Authorization:`Bearer ${token}` } : {}) } });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      if (response.status === 401 && token) { setSession(null); setMessages([]); setTickets([]); }
      throw new Error(body.detail || 'Unable to reach support. Please try again.');
    }
    return body;
  }
  async function login(event) {
    event.preventDefault(); if (active.current) return;
    active.current=true; setBusy(true); setError('');
    try { const data = await request('login', { method:'POST', body:JSON.stringify({customer_id:customerId.trim().toUpperCase(), last4:digits}) }, null); setSession(data); setDigits(''); setChatId(freshChat()); setMessages([]); setView('chat'); }
    catch (e) { setError(e.message); } finally { active.current=false; setBusy(false); }
  }
  async function send(text) {
    if (!text.trim() || active.current) return;
    active.current=true; setBusy(true); setError(''); setView('chat');
    setMessages(old => [...old, {role:'user',text}]); setDraft('');
    try { const data = await request('chat', {method:'POST',body:JSON.stringify({chat_id:chatId,message:text})}); setMessages(old => [...old,{role:'assistant',text:data.reply,sources:data.sources || [],ticket:data.ticket}]); }
    catch (e) { setError(e.message); } finally { active.current=false; setBusy(false); }
  }
  async function showTickets() {
    setView('tickets'); setError('');
    try { const data=await request('tickets'); setTickets(data.tickets || []); } catch(e) { setError(e.message); }
  }
  async function logout() {
    try { await request('logout',{method:'POST'}); } catch (_) {} finally { setSession(null); setMessages([]); setTickets([]); setDigits(''); setDraft(''); setError(''); setView('chat'); }
  }
  function newChat() { setChatId(freshChat()); setMessages([]); setDraft(''); setError(''); setView('chat'); }

  if (!session) return <main className="auth-shell"><section className="panel auth-card"><div className="brand auth-brand"><span className="brand-mark"><ShoppingBasket size={22}/></span><div><strong>QuickBasket</strong><small>Customer support</small></div></div><h1>Welcome back</h1><p>Sign in to chat about your orders and get help.</p>{error && <div className="error-banner" role="alert"><CircleAlert size={17}/>{error}</div>}<form onSubmit={login} className="auth-form"><label htmlFor="customer-id">Customer ID</label><input id="customer-id" value={customerId} onChange={e=>setCustomerId(e.target.value)} placeholder="C-101" required/><label htmlFor="digits">Last 4 phone digits</label><input id="digits" value={digits} onChange={e=>setDigits(e.target.value.replace(/\D/g,'').slice(0,4))} inputMode="numeric" autoComplete="off" required minLength={4} maxLength={4} placeholder="••••"/><button className="primary" disabled={busy} type="submit">{busy ? 'Signing in…' : 'Sign in'}</button></form><p className="demo-note">Demo: C-101 and 4567 use sample data.</p></section></main>;

  return <div className="shell"><aside className="sidebar" aria-label="Workspace navigation"><div className="brand"><span className="brand-mark"><ShoppingBasket size={22}/></span><div><strong>QuickBasket</strong><small>Customer support</small></div></div><nav><p className="nav-caption">YOUR ACCOUNT</p><button className={'nav-link '+(view==='chat'?'selected':'')} onClick={()=>setView('chat')}><MessageSquare size={18}/>Support chat</button><button className={'nav-link '+(view==='tickets'?'selected':'')} onClick={showTickets}><Ticket size={18}/>My tickets</button></nav><div className="sidebar-footer"><div className="demo-label"><span className="online-dot"/><div><strong>{session.name}</strong><small>Sample account</small></div></div><button className="reset" onClick={logout} disabled={busy}><LogOut size={15}/>Log out</button></div></aside><main className="main"><header className="topbar"><div className="breadcrumbs">QuickBasket / <strong>{view==='chat'?'Support chat':'My tickets'}</strong></div><span className="session-tag"><span className="online-dot"/> Sample data</span></header><div className="content"><section className="page-title"><div><h1>{view==='chat'?'How can we help?':'My tickets'}</h1><p>{view==='chat'?'Ask about your orders, products or store policies.':'See updates from the support team.'}</p></div><button className="primary new-chat" onClick={newChat} disabled={busy}><Plus size={17}/>New chat</button></section>{error && <div className="error-banner" role="alert"><CircleAlert size={17}/>{error}</div>}{view==='tickets' ? <section className="panel records-panel"><div className="panel-heading"><Ticket size={18}/><h2>My tickets</h2></div>{tickets.length===0 ? <p className="empty-copy">No tickets yet.</p> : tickets.map(t=><div className="record-row" key={t.ticket_id}><div><strong>{t.ticket_id}</strong><p>{t.summary}</p><small>{t.staff_reply || 'Waiting for a staff reply.'}</small></div><span className="badge">{t.status.replaceAll('_',' ')}</span></div>)}</section> : <div className="desk customer-desk"><section className="panel chat-panel"><div className="panel-heading chat-heading"><span className="title-icon"><MessageSquare size={18}/></span><div><h2>Conversation</h2><p>QuickBasket support</p></div><span className="secure"><ShieldCheck size={15}/> Sample data</span></div><div className="conversation" aria-live="polite">{messages.length===0 && <div className="welcome"><div className="welcome-mark"><Sparkles size={25}/></div><h2>How can I help?</h2><p>Ask about your order, delivery, products or a refund.</p></div>}{messages.map((m,i)=><div className={'message '+m.role} key={i}><span className="chat-avatar">{m.role==='assistant'?<Sparkles size={15}/>: 'You'}</span><div><small>{m.role==='assistant'?'QuickBasket Copilot':'You'}</small><p>{m.text}</p>{m.sources?.length>0 && <div className="message-sources"><strong>Sources</strong>{m.sources.map(s=><small key={s}>{s}</small>)}</div>}{m.ticket && <small className="ticket-tag">Ticket {m.ticket.ticket_id} · {m.ticket.status.replaceAll('_',' ')}</small>}</div></div>)}{busy && <p className="chat-notice"><span className="loading-dot"/> Typing…</p>}</div><form className="composer" onSubmit={e=>{e.preventDefault();send(draft)}}><div className="composer-field"><textarea aria-label="Customer message" rows={1} maxLength={1000} value={draft} onChange={e=>setDraft(e.target.value)} placeholder="Type your message…" disabled={busy} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();send(draft)}}}/><button type="submit" className="primary send" aria-label="Send message" disabled={busy||!draft.trim()}><ArrowUp size={20}/></button></div><div className="composer-note"><ShieldCheck size={13}/> Sample orders and simulated refunds.</div></form></section><aside className="desk-side"><section className="panel help-panel"><div className="panel-heading"><span className="title-icon"><MessageSquare size={18}/></span><h2>Need a person?</h2></div><p>We can send your request to our support team.</p><button className="secondary" disabled={busy} onClick={()=>send('I want to talk to a real person.')}>Talk to a person</button></section></aside></div>}</div></main></div>;
}
