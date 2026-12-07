'use strict';
const $ = id => document.getElementById(id);
let ORGS = [], CUR = null, SELF = true, DEFF = {};
const FEATS = [['analysis', 'New analysis'], ['upload', 'Upload chats and screenshots'], ['live', 'Live (Radar, live sources)'], ['stage', 'Stage chart and Profiles'], ['escalation', 'Escalation (FEM)'],
  ['toxic', 'Toxic (TEM)'], ['deescalation', 'De-escalation (DEM)'], ['patternmap', 'Pattern Map'], ['results', 'Results and Insights'], ['predictive', 'Predictive forecast'],
  ['tension', 'Tension layer'], ['decipher', 'Deciphier'], ['chat', 'Felixa Chat'], ['teach', 'Sharing chats for training']];
const FLABEL = Object.fromEntries(FEATS);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const day = s => s ? new Date(s * 1000).toISOString().slice(0, 10) : '';
const endOfDay = v => v ? Math.floor(Date.parse(v + 'T23:59:59Z') / 1000) : null;
const money = (c, cur) => (c / 100).toFixed(2) + ' ' + (cur || '');
const cents = v => v === '' ? null : Math.round(parseFloat(v) * 100);
const num = v => v === '' ? null : parseInt(v, 10);
function say(text, bad) { const m = $('msg'); m.textContent = text; m.className = 'notice' + (bad ? ' bad' : ''); m.hidden = !text; if (text) m.scrollIntoView({ block: 'nearest' }); }
async function api(path, body) {
  const r = await fetch(path, body === undefined ? { credentials: 'same-origin' } : { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (r.status === 401) { location.href = 'login.html'; throw new Error('signed out'); }
  if (!r.ok) throw new Error(d.error || ('Error ' + r.status));
  return d;
}
async function act(fn, ok) { try { await fn(); if (ok) say(ok); await loadAll(); } catch (e) { say(e.message, true); } }
function left(o) {
  const now = Date.now() / 1000, t = o.state === 'active' ? o.paid_until : o.trial_ends;
  if (o.state === 'locked') return { text: o.reason === 'suspended' ? 'paused' : 'ended', cls: 'due' };
  const d = Math.max(0, Math.ceil((t - now) / 86400));
  return { text: d + ' day' + (d === 1 ? '' : 's'), cls: d <= 3 ? 'soon' : '' };
}
function drawFeats(boxId, values) {
  const box = $(boxId); box.textContent = '';
  for (const [k, label] of FEATS) {
    const l = el('label', 'chk'), i = document.createElement('input'); i.type = 'checkbox'; i.dataset.k = k; i.checked = values[k] !== false;
    l.append(i, document.createTextNode(' ' + label)); box.append(l);
  }
}
const readFeats = boxId => Object.fromEntries([...$(boxId).querySelectorAll('input')].map(i => [i.dataset.k, i.checked]));
const offList = f => FEATS.filter(([k]) => f[k] === false).map(([, l]) => l);
function featChanges(was, now) { const on = [], off = []; for (const [k, l] of FEATS) { if (was[k] !== false && now[k] === false) off.push(l); else if (was[k] === false && now[k] !== false) on.push(l); } return { on, off }; }
function featOrgText(f) { const o = offList(f); return o.length ? 'off: ' + o.join(', ') : 'all on'; }
document.addEventListener('click', ev => { const b = ev.target.closest && ev.target.closest('button.fall'); if (!b) return; for (const i of $(b.dataset.for).querySelectorAll('input')) i.checked = b.dataset.v === '1'; });
function renderOrgs() {
  const tb = $('orgrows'); tb.textContent = '';
  for (const o of ORGS) {
    const tr = el('tr'), l = left(o);
    tr.append(el('td', '', o.org_name + ' (' + o.region + ')'));
    const st = el('td'); st.append(el('span', 'st ' + o.state, o.state + (o.reason ? ': ' + o.reason.replace('_', ' ') : ''))); tr.append(st);
    tr.append(el('td', l.cls, l.text));
    const cap = k => (o.limits[k] == null ? '∞' : o.limits[k]);
    tr.append(el('td', '', ['week', 'month', 'year'].map(k => o.used[k] + '/' + cap(k)).join('  ')));
    tr.append(el('td', offList(o.features).length ? 'off' : 'allon', featOrgText(o.features)));
    tr.append(el('td', o.balance_cents > 0 ? 'due' : '', money(o.balance_cents, o.currency)));
    tr.append(el('td', o.next_charge && o.next_charge < Date.now() / 1000 && o.balance_cents > 0 ? 'due' : '', o.next_charge ? day(o.next_charge) : ''));
    tr.append(el('td', '', String(o.installs)));
    const a = el('td'), b = el('button', '', 'Open'); b.type = 'button'; b.addEventListener('click', () => openOrg(o.org_id)); a.append(b); tr.append(a);
    tb.append(tr);
  }
}
async function openOrg(id) {
  CUR = id; const o = ORGS.find(x => x.org_id === id); if (!o) return;
  $('detail').hidden = false; $('h-det').textContent = o.org_name + (o.contact_email ? ' · ' + o.contact_email : '');
  $('f-trial').value = day(o.trial_ends); $('f-paid').value = day(o.paid_until);
  $('f-lw').value = o.limits.week ?? ''; $('f-lm').value = o.limits.month ?? ''; $('f-ly').value = o.limits.year ?? '';
  $('f-price').value = o.price_cents ? (o.price_cents / 100).toFixed(2) : ''; $('f-period').value = o.price_period || ''; $('f-cur').value = o.currency;
  $('f-next').value = day(o.next_charge); $('f-note').value = o.pay_note; $('f-susp').checked = o.suspended; $('codeout').hidden = true; drawFeats('feats', o.features);
  try {
    const [l, d] = await Promise.all([api('api/license/admin/ledger?org_id=' + encodeURIComponent(id)), api('api/license/admin/installs?org_id=' + encodeURIComponent(id))]);
    const lb = $('ledgerrows'); lb.textContent = '';
    for (const e of l.entries) { const tr = el('tr'); tr.append(el('td', '', day(e.ts)), el('td', '', e.kind), el('td', '', money(e.kind === 'payment' ? -e.amount_cents : e.amount_cents, l.currency)), el('td', '', e.label), el('td', '', e.actor)); lb.append(tr); }
    const dv = $('devrows'); dv.textContent = '';
    for (const i of d.installs) {
      const row = el('div'), t = el('div', 't', 'Device ' + i.token_prefix + ' · added ' + day(i.created) + (i.last_seen ? ' · seen ' + day(i.last_seen) : '') + (i.revoked ? ' · revoked' : ''));
      row.append(t);
      if (!i.revoked) { const b = el('button', 'danger', 'Revoke'); b.type = 'button'; b.addEventListener('click', () => { if (confirm('Revoke this device? It loses access at its next check.')) act(() => api('api/license/admin/revoke-install', { org_id: id, token_prefix: i.token_prefix }), 'Device revoked.'); }); row.append(b); }
      dv.append(row);
    }
  } catch (e) { say(e.message, true); }
  $('detail').scrollIntoView({ block: 'start' });
}
$('editform').addEventListener('submit', ev => {
  ev.preventDefault(); const o = ORGS.find(x => x.org_id === CUR); if (!o) return;
  const body = { org_id: CUR, trial_ends: endOfDay($('f-trial').value), paid_until: endOfDay($('f-paid').value), suspended: $('f-susp').checked,
    limits: { week: num($('f-lw').value), month: num($('f-lm').value), year: num($('f-ly').value) }, price_cents: cents($('f-price').value) || 0,
    price_period: $('f-period').value || null, currency: $('f-cur').value || 'USD', next_charge: endOfDay($('f-next').value), pay_note: $('f-note').value };
  if (!confirm('Save these changes for ' + o.org_name + '?' + (body.suspended && !o.suspended ? '\n\nThis locks the licence now.' : ''))) return;
  act(() => api('api/license/admin/set', body), 'Saved.');
});
$('featform').addEventListener('submit', ev => {
  ev.preventDefault(); const o = ORGS.find(x => x.org_id === CUR); if (!o) return;
  const now = readFeats('feats'), ch = featChanges(o.features, now);
  if (!ch.on.length && !ch.off.length) { say('No option changed.'); return; }
  const lines = [];
  if (ch.off.length) lines.push('Switched off: ' + ch.off.join(', ') + '.\nPeople of ' + o.org_name + ' lose these at their next licence check, also while the app is open.');
  if (ch.on.length) lines.push('Switched on: ' + ch.on.join(', ') + '.');
  if (!confirm('Save the options for ' + o.org_name + '?\n\n' + lines.join('\n\n'))) return;
  const body = {}; for (const [k] of FEATS) if (now[k] !== (o.features[k] !== false)) body[k] = now[k];
  act(() => api('api/license/admin/set', { org_id: CUR, features: body }), 'Options saved.');
});
$('deffeatform').addEventListener('submit', ev => {
  ev.preventDefault(); const now = readFeats('deffeats'), ch = featChanges(DEFF, now);
  if (!ch.on.length && !ch.off.length) { say('No option changed.'); return; }
  if (!confirm('Save the default for new organisations?\n\n' + (ch.off.length ? 'Off: ' + ch.off.join(', ') + '.\n' : '') + (ch.on.length ? 'On: ' + ch.on.join(', ') + '.\n' : '') + '\nOrganisations that already exist are not changed.')) return;
  const body = {}; for (const [k] of FEATS) if (now[k] !== (DEFF[k] !== false)) body[k] = now[k];
  act(() => api('api/license/admin/settings', { default_features: body }), 'Default saved.');
});
$('plus7').addEventListener('click', () => { const o = ORGS.find(x => x.org_id === CUR); if (o && confirm('Extend the trial of ' + o.org_name + ' by 7 days?')) act(() => api('api/license/admin/set', { org_id: CUR, extend_trial_days: 7 }), 'Trial extended.'); });
$('closedet').addEventListener('click', () => { $('detail').hidden = true; CUR = null; });
$('ledgerform').addEventListener('submit', ev => {
  ev.preventDefault(); const o = ORGS.find(x => x.org_id === CUR); if (!o) return;
  const kind = $('l-kind').value, amt = cents($('l-amt').value), label = $('l-label').value.trim();
  if (!amt || amt < 1 || !label) { say('Give an amount above 0 and a label.', true); return; }
  const days = num($('l-days').value), body = { org_id: CUR, kind, amount_cents: amt, label };
  if (days && kind === 'payment') body.extend_paid_days = days;
  if ($('l-next').value) body.set_next_charge = endOfDay($('l-next').value);
  if (!confirm('Record ' + kind + ' of ' + money(amt, o.currency) + ' for ' + o.org_name + '?' + (body.extend_paid_days ? '\n\nPaid time is extended by ' + days + ' days.' : '') + '\n\nThe ledger cannot be edited afterwards.')) return;
  act(async () => { await api('api/license/admin/ledger', body); $('l-amt').value = $('l-label').value = $('l-days').value = $('l-next').value = ''; await openOrg(CUR); }, 'Recorded.');
});
$('mkcode').addEventListener('click', () => {
  const o = ORGS.find(x => x.org_id === CUR); if (!o || !confirm('Make an activation code for ' + o.org_name + '? It works up to 5 times for 14 days.')) return;
  act(async () => { const d = await api('api/license/admin/code', { org_id: CUR }); const c = $('codeout'); c.textContent = d.code; c.hidden = false; }, 'Code made. Send it to the customer.');
});
$('selfsignup').addEventListener('change', ev => {
  const on = ev.target.checked;
  if (!confirm(on ? 'Let customers set up organisations from the app?' : 'Stop customers setting up organisations from the app? Only you can then create them.')) { ev.target.checked = !on; return; }
  act(() => api('api/license/admin/settings', { self_signup: on }), 'Saved.');
});
function renderRequests(list) {
  const box = $('reqlist'); box.textContent = ''; $('reqcount').textContent = list.filter(r => r.status === 'pending').length || '';
  if (!list.length) box.append(el('p', 'muted', 'No requests yet.'));
  for (const r of list) {
    const row = el('div'), t = el('div', 't'); row.id = 'req-' + r.id;
    t.append(el('strong', '', r.name + ' · ' + r.org_name + (r.app === 'phantom' ? ' · Phantom' : '')), el('div', 'muted', r.email + ' · ' + day(r.ts) + ' · ' + r.status + (r.note ? ' · ' + r.note : '') + (r.code ? ' · code ' + r.code : '')));
    row.append(t);
    if (r.status === 'pending') {
      const ok = el('button', 'primary', 'Approve'), no = el('button', 'danger', 'Deny'); ok.type = no.type = 'button';
      ok.addEventListener('click', () => { if (confirm('Approve ' + r.name + ' for ' + r.org_name + '? A new organisation with a trial is made and the code is e-mailed to ' + r.email + '.')) act(async () => { const d = await api('api/license/admin/requests/decide', { request_id: r.id, decision: 'approve' }); say('Approved. Code: ' + d.code); }); });
      no.addEventListener('click', () => { if (confirm('Deny the request of ' + r.name + '?')) act(() => api('api/license/admin/requests/decide', { request_id: r.id, decision: 'deny' }), 'Denied.'); });
      row.append(ok, no);
    }
    box.append(row);
  }
}
function renderEvents(d) {
  const box = $('evrows'); box.textContent = ''; $('evcount').textContent = d.unread || '';
  if (!d.events.length) box.append(el('p', 'muted', 'Nothing yet.'));
  for (const e of d.events.slice(0, 50)) { const row = el('div'); row.append(el('div', 't' + (e.read ? '' : ' unread'), day(e.ts) + ' · ' + e.kind + ' · ' + e.text)); box.append(row); }
}
$('readall').addEventListener('click', () => act(() => api('api/license/admin/events/read', {})));
async function loadAll() {
  const [o, r, e] = await Promise.all([api('api/license/admin/overview'), api('api/license/admin/requests'), api('api/license/admin/events')]);
  ORGS = o.orgs; SELF = o.self_signup; $('selfsignup').checked = SELF; DEFF = o.default_features || {}; drawFeats('deffeats', DEFF); renderOrgs(); renderRequests(r.requests); renderEvents(e);
  if (CUR && ORGS.some(x => x.org_id === CUR) && !$('detail').hidden) { const keep = CUR; await openOrg(keep); }
}
function openFromLink() {
  // A button in a notice e-mail opens this page at ?org=ID (the organisation's detail) or ?req=ID (the access request).
  const q = new URLSearchParams(location.search), org = q.get('org'), req = q.get('req');
  if (org && ORGS.some(x => x.org_id === org)) { openOrg(org).then(() => $('detail').scrollIntoView({ behavior: 'smooth' })); }
  else if (org) say('This organisation is no longer on the list.', true);
  if (req) { const row = document.getElementById('req-' + req); if (row) { row.classList.add('hl'); row.scrollIntoView({ behavior: 'smooth', block: 'center' }); } else say('This request is no longer on the list.', true); }
  if (org || req) history.replaceState(null, '', location.pathname);
}
loadAll().then(openFromLink).catch(e => say(e.message, true));
