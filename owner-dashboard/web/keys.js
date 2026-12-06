'use strict';
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
let DATA = { requests: [], orgs: [], sources: [] };
function say(text, bad) { const m = $('msg'); m.textContent = text; m.className = 'notice' + (bad ? ' bad' : ''); m.hidden = !text; if (text) m.scrollIntoView({ block: 'nearest' }); }
async function api(path, body) {
  const r = await fetch(path, body === undefined ? { credentials: 'same-origin' } : { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (r.status === 401) { location.href = '/login.html'; throw new Error('signed out'); }
  if (!r.ok) throw new Error(d.error || ('Error ' + r.status));
  return d;
}
const when = ts => ts ? new Date(ts * 1000).toISOString().slice(0, 16).replace('T', ' ') : '';
const fmt = s => (DATA.sources.find(x => x.source === s) || {}).format || 'key';
async function act(fn, ok) { try { await fn(); if (ok) say(ok); await load(); } catch (e) { say(e.message, true); } }
function keyForm(orgId, source, label, after) {
  const f = el('form', 'keyform'); f.noValidate = true;
  const i = el('input'); i.type = 'password'; i.autocomplete = 'off'; i.placeholder = label + ' key (' + fmt(source) + ')'; i.setAttribute('aria-label', label + ' key');
  const b = el('button', 'primary', 'Save key'); b.type = 'submit';
  f.append(i, b);
  f.addEventListener('submit', ev => { ev.preventDefault(); const v = i.value.trim(); if (!v) { say('Paste the key first.', true); return; } act(() => api('/api/keys/admin/set', { org_id: orgId, source, secret: v }).then(() => { i.value = ''; }), label + ' key saved. Everyone in that organisation can use it now.'); });
  return f;
}
function drawRequests() {
  const box = $('reqlist'); box.textContent = '';
  const open = DATA.requests.filter(r => r.status === 'pending' || r.status === 'approved');
  $('reqcount').textContent = open.length ? String(open.length) : '';
  if (!DATA.requests.length) box.append(el('p', 'muted', 'No requests yet.'));
  for (const r of DATA.requests) {
    const row = el('div'), t = el('div', 't');
    t.append(el('b', '', r.label + ' for ' + r.org_name), el('div', 'muted', r.who + ' · ' + when(r.ts) + (r.note ? ' · ' + r.note : '')));
    const st = el('span', 'st ' + (r.status === 'done' ? 'active' : r.status === 'denied' ? 'locked' : 'trial'), { pending: 'new', approved: 'approved: add the key', denied: 'denied', done: 'key added' }[r.status]);
    const a = el('div', 'btns');
    if (r.status === 'pending') { const ok = el('button', 'primary', 'Approve'), no = el('button', '', 'Deny'); ok.type = no.type = 'button'; ok.onclick = () => act(() => api('/api/keys/admin/decide', { id: r.id, action: 'approve' }), 'Approved. Add the key when you have it.'); no.onclick = () => act(() => api('/api/keys/admin/decide', { id: r.id, action: 'deny' }), 'Denied.'); a.append(ok, no); }
    row.append(t, st, a);
    if (r.status === 'approved') row.append(keyForm(r.org_id, r.source, r.label));
    box.append(row);
  }
}
function drawOrgs() {
  const box = $('orglist'); box.textContent = '';
  for (const o of DATA.orgs) {
    const d = el('details'); const s = el('summary', '', o.org_name + '  ·  ' + o.sources.filter(x => x.connected).length + ' of ' + o.sources.length + ' keys');
    d.append(s);
    for (const x of o.sources) {
      const label = (DATA.sources.find(y => y.source === x.source) || {}).label || x.source, row = el('div', 'krow');
      row.append(el('b', '', label), el('span', 'st ' + (x.connected ? 'active' : 'trial'), x.connected ? 'key in place' : 'no key'));
      if (x.connected) { const rm = el('button', '', 'Remove'); rm.type = 'button'; rm.onclick = () => { if (confirm('Remove the ' + label + ' key of ' + o.org_name + '? People there lose ' + label + ' until a new key is added.')) act(() => api('/api/keys/admin/set', { org_id: o.org_id, source: x.source, remove: true }), 'Key removed.'); }; row.append(rm); }
      row.append(keyForm(o.org_id, x.source, label));
      d.append(row);
    }
    box.append(d);
  }
}
async function load() { DATA = await api('/api/keys/admin'); drawRequests(); drawOrgs(); }
load().catch(e => say(e.message, true));
