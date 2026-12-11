'use strict';
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
let DATA = { rows: [], count: 0, pending: 0, unsubscribed: 0 };
const WORD = { confirmed: 'Subscribed', pending: 'Waiting for confirmation', unsubscribed: 'Unsubscribed' };
const day = ts => ts ? new Date(ts * 1000).toISOString().slice(0, 10) : '';
function say(text, bad) { const m = $('msg'); m.textContent = text; m.className = 'notice' + (bad ? ' bad' : ''); m.hidden = !text; if (text) m.scrollIntoView({ block: 'nearest' }); }
async function api(path, body) {
  const r = await fetch(path, body === undefined ? { credentials: 'same-origin' } : { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (r.status === 401) { location.href = 'login.html'; throw new Error('signed out'); }
  if (!r.ok) throw new Error(d.error || ('Error ' + r.status));
  return d;
}
const shown = () => { const q = $('subq').value.trim().toLowerCase(), f = $('subf').value; return DATA.rows.filter(r => (f === 'all' || r.status === f) && (!q || r.email.includes(q))); };
const joined = r => r.status === 'unsubscribed' ? 'left ' + day(r.unsub_ts) : r.status === 'confirmed' ? day(r.confirmed_ts) : 'asked ' + day(r.ts);
function draw() {
  const rows = shown(), body = $('subrows'); body.textContent = '';
  $('subcount').textContent = DATA.count ? String(DATA.count) : '';
  $('substats').textContent = DATA.count + ' subscribed, ' + DATA.pending + ' waiting for confirmation, ' + DATA.unsubscribed + ' unsubscribed.';
  for (const r of rows) {
    const tr = el('tr'), st = el('span', 'st ' + (r.status === 'confirmed' ? 'active' : r.status === 'pending' ? 'trial' : ''), WORD[r.status]);
    const rm = el('button', '', 'Remove'); rm.type = 'button'; rm.setAttribute('aria-label', 'Remove ' + r.email);
    rm.addEventListener('click', () => remove(r.email));
    const a = el('td'), b = el('td'), c = el('td', '', joined(r)), d = el('td', 'muted', r.topic || ''), e = el('td');
    a.textContent = r.email; b.append(st); e.append(rm); tr.append(a, b, c, d, e); body.append(tr);
  }
  const none = $('subempty'); none.hidden = rows.length > 0;
  none.textContent = DATA.rows.length ? 'No one matches.' : 'No one has joined yet. People join with Notify me on the Library page.';
}
async function remove(email) {
  if (!confirm('Remove ' + email + ' from the list for good? They can join again.')) return;
  try { await api('api/license/admin/newsletter/remove', { email }); say(email + ' was removed.'); await load(); } catch (e) { say(e.message, true); }
}
const subscribed = () => DATA.rows.filter(r => r.status === 'confirmed').map(r => r.email);
$('subq').addEventListener('input', draw); $('subf').addEventListener('change', draw);
$('subcopy').addEventListener('click', async () => { const l = subscribed(); try { await navigator.clipboard.writeText(l.join(', ')); say(l.length + ' addresses copied.'); } catch (e) { say('Could not copy. Use Download CSV.', true); } });
$('subcsv').addEventListener('click', () => {
  const q = v => '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"';
  const csv = ['email,status,since,asked_about'].concat(DATA.rows.map(r => [r.email, r.status, joined(r), r.topic].map(q).join(','))).join('\n');
  const a = el('a'); a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' })); a.download = 'newsletter-' + new Date().toISOString().slice(0, 10) + '.csv'; document.body.append(a); a.click(); a.remove();
});
async function load() { try { DATA = await api('api/license/admin/newsletter'); draw(); } catch (e) { say(e.message, true); } }
load();
