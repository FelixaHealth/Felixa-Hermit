'use strict';
const $ = id => document.getElementById(id);
let PRICES = {}, PRODUCTS = { hermit: { name: 'Felixa Hermit', feature_keys: [], engine_keys: [], default_features: {}, default_engine: 'claude_login' } };
let ORGS = [], CUR = null, SELF = true, DLIM = [null, null, null], DTRIAL = 14, SETUP = null, REQS = [];
const ENGINES = [['claude_login', 'Claude login (inside claude.ai)'], ['engine', 'Hermit engine'], ['engine_claude', 'Hermit engine and Claude login'], ['claude', 'Claude key (cloud reader)'], ['local', 'Reader on the Phantom server']];
const ENAME = Object.fromEntries(ENGINES);
const pk = p => PRODUCTS[p] || PRODUCTS.hermit;                       // one product's keys and defaults, as the master sends them
const pname = p => pk(p).name, pshort = p => pname(p).replace('Felixa ', '');
function fillEngines(id, product) { const s = $(id); s.textContent = ''; for (const k of pk(product).engine_keys) s.add(new Option(ENAME[k] || k, k)); }
const FLABEL = { analysis: 'New analysis', upload: 'Upload chats and screenshots', live: 'Live (Radar, live sources)', stage: 'Stage chart and Profiles', escalation: 'Escalation (FEM)', toxic: 'Toxic (TEM)',
  deescalation: 'De-escalation (DEM)', patternmap: 'Pattern Map', results: 'Results and Insights', predictive: 'Predictive forecast', tension: 'Tension layer', decipher: 'Deciphier', chat: 'Felixa Chat',
  teach: 'Sharing chats for training', tracks: 'Track graphs', highrisk: 'High Risk', pdf: 'PDF reports' };
const feats = p => pk(p).feature_keys.map(k => [k, FLABEL[k] || k]);      // the switches of one product
const isOn = (f, k) => f[k] !== false;                                // every switch is on unless it says false
const priceOf = p => PRICES[p] || { currency: 'USD', items: [] };
const PERWORD = { month: 'per month', year: 'per year', once: 'one time', days60: 'every 60 days', days90: 'every 90 days', months6: 'every 6 months' };
const PLANWORD = { trial: 'Trial', days30: 'Billing every 30 days', days60: 'Billing every 60 days', days90: 'Billing every 90 days', months6: 'Billing every 6 months', year: 'Billing every year', once: 'One time use (1 analysis, valid 30 days)' };
const PLANDAYS = { days30: 30, days60: 60, days90: 90, months6: 182, year: 365, once: 30 }, PLANPER = { days30: 'month', days60: 'days60', days90: 'days90', months6: 'months6', year: 'year', once: 'once' };
const optLabel = (k, p) => (priceOf(p).items.find(i => i.key === k) || {}).label || FLABEL[k] || k;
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
  if (o.state === 'setup') return { text: 'waiting', cls: 'soon' };
  if (o.state === 'locked') return { text: o.reason === 'removed' ? 'removed' : o.reason === 'suspended' ? 'paused' : 'ended', cls: 'due' };
  const d = Math.max(0, Math.ceil((t - now) / 86400));
  return { text: d + ' day' + (d === 1 ? '' : 's'), cls: d <= 3 ? 'soon' : '' };
}
function drawFeats(boxId, values, product) {
  const box = $(boxId); box.textContent = '';
  for (const [k, label] of feats(product)) {
    const l = el('label', 'chk'), i = document.createElement('input'); i.type = 'checkbox'; i.dataset.k = k; i.checked = isOn(values, k);
    l.append(i, document.createTextNode(' ' + label)); box.append(l);
  }
}
const readFeats = boxId => Object.fromEntries([...$(boxId).querySelectorAll('input')].map(i => [i.dataset.k, i.checked]));
const offList = (f, p) => feats(p).filter(([k]) => !isOn(f, k)).map(([, l]) => l);
function featChanges(was, now, p) { const on = [], off = []; for (const [k, l] of feats(p)) { if (isOn(was, k) && !isOn(now, k)) off.push(l); else if (!isOn(was, k) && isOn(now, k)) on.push(l); } return { on, off }; }
function featOrgText(f, p) { const o = offList(f, p); return o.length ? 'off: ' + o.join(', ') : 'all on'; }
document.addEventListener('click', ev => { const b = ev.target.closest && ev.target.closest('button.fall'); if (!b) return; for (const i of $(b.dataset.for).querySelectorAll('input')) i.checked = b.dataset.v === '1'; });
function renderRemoved() {
  const gone = ORGS.filter(o => o.removed), box = $('remlist'); box.textContent = ''; $('removedcard').hidden = !gone.length; $('remcount').textContent = gone.length || '';
  for (const o of gone) {
    const row = el('div'), t = el('div', 't'), b = el('button', '', 'Open'); b.type = 'button'; b.addEventListener('click', () => openOrg(o.org_id));
    t.append(el('strong', '', o.org_name), el('div', 'muted', pshort(o.product) + ' · removed ' + day(o.removed) + (o.contact_email ? ' · ' + o.contact_email : '')));
    row.append(t, b); box.append(row);
  }
}
function renderOrgs() {
  const tb = $('orgrows'); tb.textContent = ''; renderRemoved();
  for (const o of ORGS.filter(x => !x.removed)) {
    const tr = el('tr'), l = left(o);
    tr.append(el('td', '', o.org_name + ' (' + o.region + ')'), el('td', 'prod', pshort(o.product)));
    const st = el('td'); st.append(el('span', 'st ' + o.state, o.state + (o.reason ? ': ' + o.reason.replace('_', ' ') : '')));
    if (o.removal_requested) st.append(el('span', 'st asked', 'Removal requested ' + day(o.removal_requested)));
    tr.append(st);
    tr.append(el('td', l.cls, l.text));
    const cap = k => (o.limits[k] == null ? '∞' : o.limits[k]);
    tr.append(el('td', '', ['week', 'month', 'year'].map(k => o.used[k] + '/' + cap(k)).join('  ')));
    tr.append(el('td', offList(o.features, o.product).length ? 'off' : 'allon', featOrgText(o.features, o.product)));
    tr.append(el('td', '', ENAME[o.engine] || o.engine || ''));
    tr.append(el('td', o.balance_cents > 0 ? 'due' : '', money(o.balance_cents, o.currency)));
    tr.append(el('td', o.next_charge && o.next_charge < Date.now() / 1000 && o.balance_cents > 0 ? 'due' : '', o.next_charge ? day(o.next_charge) : ''));
    tr.append(el('td', '', String(o.installs)));
    const a = el('td'), b = el('button', '', 'Open'); b.type = 'button'; b.addEventListener('click', () => openOrg(o.org_id)); a.append(b); tr.append(a);
    tb.append(tr);
  }
}
async function openOrg(id) {
  CUR = id; const o = ORGS.find(x => x.org_id === id); if (!o) return;
  $('detail').hidden = false; $('h-det').textContent = o.org_name + ' · ' + pname(o.product) + (o.contact_email ? ' · ' + o.contact_email : '');
  $('f-trial').value = day(o.trial_ends); $('f-paid').value = day(o.paid_until);
  $('f-lw').value = o.limits.week ?? ''; $('f-lm').value = o.limits.month ?? ''; $('f-ly').value = o.limits.year ?? '';
  $('f-price').value = o.price_cents ? (o.price_cents / 100).toFixed(2) : ''; $('f-period').value = o.price_period || ''; $('f-cur').value = o.currency;
  const rem = !!o.removed;                                                          // a removed organisation can be looked at, not changed
  for (const id of ['editform', 'featform', 'ledgerform', 'mkcode', 'rmzone']) $(id).hidden = rem;
  $('rm-info').textContent = o.removal_requested ? 'The organisation asked for removal on ' + day(o.removal_requested) + (o.removal_note ? ': "' + o.removal_note + '"' : '.') + ' Only you can remove it. It locks for good: every device shows "This organisation was removed.", the activation codes are deleted and it moves to Removed organisations. The ledger, the audit log and the usage counts are kept.'
    : 'Only you can remove an organisation. It locks for good: every device shows "This organisation was removed.", the activation codes are deleted and it moves to Removed organisations. The ledger, the audit log and the usage counts are kept.';
  $('f-next').value = day(o.next_charge); $('f-note').value = o.pay_note; $('f-susp').checked = o.suspended; fillEngines('f-engine', o.product); $('f-engine').value = o.engine || pk(o.product).default_engine; $('codeout').hidden = true; drawFeats('feats', o.features, o.product);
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
    price_period: $('f-period').value || null, engine: $('f-engine').value, currency: $('f-cur').value || 'USD', next_charge: endOfDay($('f-next').value), pay_note: $('f-note').value };
  if (!confirm('Save these changes for ' + o.org_name + '?' + (body.engine !== o.engine ? '\n\nReader: ' + (ENAME[body.engine] || body.engine) + '. The app follows it at its next licence check.' : '') + (body.suspended && !o.suspended ? '\n\nThis locks the licence now.' : ''))) return;
  act(() => api('api/license/admin/set', body), 'Saved.');
});
$('featform').addEventListener('submit', ev => {
  ev.preventDefault(); const o = ORGS.find(x => x.org_id === CUR); if (!o) return;
  const now = readFeats('feats'), ch = featChanges(o.features, now, o.product);
  if (!ch.on.length && !ch.off.length) { say('No option changed.'); return; }
  const lines = [];
  if (ch.off.length) lines.push('Switched off: ' + ch.off.join(', ') + '.\nPeople of ' + o.org_name + ' lose these at their next licence check, also while the app is open.');
  if (ch.on.length) lines.push('Switched on: ' + ch.on.join(', ') + '.');
  if (!confirm('Save the options for ' + o.org_name + '?\n\n' + lines.join('\n\n'))) return;
  const body = {}; for (const [k] of feats(o.product)) if (now[k] !== (o.features[k] !== false)) body[k] = now[k];
  act(() => api('api/license/admin/set', { org_id: CUR, features: body }), 'Options saved.');
});
$('deffeatform').addEventListener('submit', ev => {
  ev.preventDefault(); const prod = $('prod-def').value, DEFF = pk(prod).default_features || {}, now = readFeats('deffeats'), ch = featChanges(DEFF, now, prod);
  if (!ch.on.length && !ch.off.length) { say('No option changed.'); return; }
  if (!confirm('Save the default for new ' + pname(prod) + ' organisations?\n\n' + (ch.off.length ? 'Off: ' + ch.off.join(', ') + '.\n' : '') + (ch.on.length ? 'On: ' + ch.on.join(', ') + '.\n' : '') + '\nOrganisations that already exist are not changed.')) return;
  const body = {}; for (const [k] of feats(prod)) if (now[k] !== (DEFF[k] !== false)) body[k] = now[k];
  act(() => api('api/license/admin/settings', { product: prod, default_features: body }), 'Default saved.');
});
$('defengform').addEventListener('submit', ev => {
  ev.preventDefault(); const prod = $('prod-def').value, v = $('deng').value;
  if (v === pk(prod).default_engine) { say('The reader is unchanged.'); return; }
  if (!confirm('New ' + pname(prod) + ' organisations will start with the reader "' + (ENAME[v] || v) + '".\n\nOrganisations that already exist are not changed.')) return;
  act(() => api('api/license/admin/settings', { product: prod, default_engine: v }), 'Reader saved.');
});
$('plus7').addEventListener('click', () => { const o = ORGS.find(x => x.org_id === CUR); if (o && confirm('Extend the trial of ' + o.org_name + ' by 7 days?')) act(() => api('api/license/admin/set', { org_id: CUR, extend_trial_days: 7 }), 'Trial extended.'); });
$('rmorg').addEventListener('click', () => {
  const o = ORGS.find(x => x.org_id === CUR); if (!o || o.removed) return;
  const typed = prompt('Remove ' + o.org_name + '?\n\nIt locks for good: every device of the organisation shows "This organisation was removed.", the activation codes are deleted and it moves to Removed organisations. The ledger, the audit log and the usage counts are kept. Nothing is deleted from the database.\n\nType the organisation name to confirm:\n' + o.org_name);
  if (typed == null) return;
  if (typed.trim() !== o.org_name) { say('The name did not match. Nothing was removed.', true); return; }
  act(async () => { await api('api/license/admin/remove-org', { org_id: o.org_id, confirm_name: typed.trim() }); $('detail').hidden = true; CUR = null; }, o.org_name + ' was removed.');
});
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
function hintTotal(r) { return money(r.price_hint_cents, r.price_hint_currency) + (r.price_hint_period ? ' ' + PERWORD[r.price_hint_period] : ', ' + (r.price_hint_note || 'mixed periods')); }
function hintText(r) { return r.price_hint_cents == null ? '' : ' (price list total ' + hintTotal(r) + ')'; }
// ---- the price list: shown to everyone on the request form, every price set here
function renderPriceList() {
  const prod = $('pl-prod').value || 'hermit', pl = priceOf(prod);
  $('pl-cur').value = pl.currency; const tb = $('pricerows'); tb.textContent = '';
  for (const it of pl.items) {
    const tr = el('tr'), opt = el('td', 'opt'), off = el('td'), pr = el('td'), per = el('td'), fixed = it.key === 'analysis';
    opt.append(el('strong', '', it.label), el('div', 'muted', it.description)); tr.dataset.k = it.key;
    const ck = document.createElement('input'); ck.type = 'checkbox'; ck.checked = it.offered; ck.disabled = fixed; ck.setAttribute('aria-label', it.label + ': offered on the form'); ck.className = 'pl-off'; off.append(ck);
    if (fixed) { pr.append(el('span', 'muted', 'Part of every plan')); }
    else {
      const pi = document.createElement('input'); pi.type = 'number'; pi.min = '0'; pi.step = '0.01'; pi.className = 'pl-price'; pi.placeholder = 'Included'; pi.value = it.price_cents ? (it.price_cents / 100).toFixed(2) : ''; pi.setAttribute('aria-label', it.label + ': price'); pr.append(pi);
      const se = document.createElement('select'); se.className = 'pl-per'; se.setAttribute('aria-label', it.label + ': charged per');
      for (const [v, l] of [['', '-'], ['month', 'per month'], ['year', 'per year'], ['once', 'one time']]) se.add(new Option(l, v));
      se.value = it.period || ''; per.append(se);
    }
    tr.append(opt, off, pr, per); tb.append(tr);
  }
}
$('priceform').addEventListener('submit', ev => {
  ev.preventDefault();
  const prod = $('pl-prod').value || 'hermit', cur = $('pl-cur').value.trim().toUpperCase(), items = {}, priced = [], hidden = [];
  if (!/^[A-Z]{3}$/.test(cur)) { say('The currency is 3 letters, for example USD.', true); return; }
  for (const tr of $('pricerows').querySelectorAll('tr')) {
    const k = tr.dataset.k, label = optLabel(k, prod); if (k === 'analysis') continue;
    const offered = tr.querySelector('.pl-off').checked, c = cents(tr.querySelector('.pl-price').value), period = tr.querySelector('.pl-per').value || null;
    if (c != null && (!Number.isInteger(c) || c < 0)) { say(label + ': the price must be 0 or more.', true); return; }
    if (c && !period) { say(label + ': choose per month, per year or one time for the price.', true); return; }
    items[k] = { offered, price_cents: c || null, period: c ? period : null };
    if (c) priced.push(label + ' ' + money(c, cur) + ' ' + PERWORD[period]); if (!offered) hidden.push(label);
  }
  if (!confirm('Publish the ' + pname(prod) + ' price list?\n\nIt is shown to everyone on its request form.\n\nPriced: ' + (priced.join('; ') || 'nothing (every option reads Included)') + (hidden.length ? '\nNot offered: ' + hidden.join(', ') : ''))) return;
  act(() => api('api/license/admin/options', { product: prod, currency: cur, items }), 'Price list saved.');
});
// ---- the setup dialog: reader, functions, caps and fees, chosen before any code is released
function openSetup(mode, ref) {
  // mode 'request': ref is a request row (the organisation is made on approval); mode 'org': ref is an organisation row waiting for setup
  const org = mode === 'org' ? ref : null, product = (mode === 'request' ? ref.product : org.product) || 'hermit', dlg = $('setupdlg'), DEFF = pk(product).default_features || {};
  fillEngines('sd-engine', product);
  SETUP = { mode, ref, product };
  $('sd-h').textContent = 'Set up access · ' + pname(product);
  $('sd-who').textContent = mode === 'request' ? ref.name + ' · ' + ref.org_name + ' · the code goes to ' + ref.email : org.org_name + ' · the code goes to ' + (ref.request_email || org.contact_email || 'nobody (no address on file)');
  $('sd-engine').value = org ? org.engine : pk(product).default_engine;
  $('sd-trial').value = DTRIAL; $('sd-plan').value = 'trial';
  const lim = org ? org.limits : { week: DLIM[0], month: DLIM[1], year: DLIM[2] };
  $('sd-lw').value = lim.week ?? ''; $('sd-lm').value = lim.month ?? ''; $('sd-ly').value = lim.year ?? '';
  $('sd-price').value = org && org.price_cents ? (org.price_cents / 100).toFixed(2) : ''; $('sd-period').value = org ? (org.price_period || '') : ''; $('sd-cur').value = org ? org.currency : (priceOf(product).currency || 'USD');
  $('sd-note').value = org ? org.pay_note : '';
  // what the person asked for on the request form: those functions start ticked (plus New analysis); the owner stays the authority and can tick anything
  // a product row on the form (Felixa Phantom on the Hermit form) is not a switch: it has its own request page and licence
  const req = mode === 'request' ? ref : (ref.request || null), asked = (req && req.options) || [], fn = asked.filter(k => pk(product).feature_keys.includes(k)), prodRow = asked.filter(k => !pk(product).feature_keys.includes(k));
  let fv = org ? org.features : DEFF;
  if (fn.length) fv = Object.fromEntries(feats(product).map(([k]) => [k, k === 'analysis' || fn.includes(k) || (k === 'teach' && DEFF.teach !== false)]));
  drawFeats('sd-feats', fv, product);
  const note = [];
  if (fn.length) note.push('Asked for: ' + fn.map(k => optLabel(k, product)).join(', ') + '. Ticked below; change anything you like.');
  for (const k of prodRow) note.push('Also asked for ' + optLabel(k, product) + ': it has its own request page and licence.');
  $('sd-asked').hidden = !note.length; $('sd-asked').textContent = note.join(' ');
  const hint = $('sd-hint'), hh = !!(req && req.price_hint_cents != null); hint.hidden = !hh; hint.textContent = hh ? 'Price list total for what was asked: ' + hintTotal(req) + '. Not filled in: you set the price.' : '';
  if (!$('sd-price').value) $('sd-cur').value = priceOf(product).currency || 'USD';
  $('sd-later').hidden = mode !== 'request'; planChanged();
  if (!dlg.open) dlg.showModal();
}
function planChanged() {
  // a billing plan or one time use grants its first period at approval and has no trial; its billing period is set by the plan
  const p = $('sd-plan').value, trial = p === 'trial'; $('sd-trial-l').hidden = !trial; $('sd-period').disabled = !trial; if (!trial) $('sd-period').value = PLANPER[p];
  for (const id of ['sd-lw', 'sd-lm', 'sd-ly']) { $(id).disabled = p === 'once'; if (p === 'once') $(id).value = 1; }
}
$('sd-plan').addEventListener('change', planChanged);
function readSetup() {
  return { plan: $('sd-plan').value, engine: $('sd-engine').value, features: readFeats('sd-feats'), limits: { week: num($('sd-lw').value), month: num($('sd-lm').value), year: num($('sd-ly').value) },
    trial_days: num($('sd-trial').value) || DTRIAL, price_cents: cents($('sd-price').value) || 0, price_period: $('sd-period').value || null, currency: $('sd-cur').value || 'USD', pay_note: $('sd-note').value };
}
function setupSummary(s, product) {
  const off = offList(s.features, product), cap = v => (v == null ? 'no cap' : v);
  return 'Reader: ' + (ENAME[s.engine] || s.engine) + '\nFunctions: ' + (off.length ? 'all except ' + off.join(', ') : 'all') + '\nAnalyses per 7 / 30 / 365 days: ' + cap(s.limits.week) + ' / ' + cap(s.limits.month) + ' / ' + cap(s.limits.year)
    + '\nPlan: ' + PLANWORD[s.plan] + (s.plan === 'trial' ? ', ' + s.trial_days + ' days from now' : ', access for ' + PLANDAYS[s.plan] + ' days from now') + (s.price_cents ? '\nPrice: ' + money(s.price_cents, s.currency) + ' ' + (PERWORD[s.price_period] || '') : '');
}
$('sd-cancel').addEventListener('click', () => $('setupdlg').close());
$('setupform').addEventListener('submit', ev => {
  ev.preventDefault(); if (!SETUP) return;
  const later = ev.submitter && ev.submitter.value === 'later', { mode, ref, product } = SETUP, s = readSetup();
  if (s.plan === 'trial' && (!Number.isInteger(s.trial_days) || s.trial_days < 1 || s.trial_days > 3650)) { say('Trial days must be a whole number from 1 to 3650.', true); return; }
  if (mode === 'request') {
    const who = ref.name + ' <' + ref.email + '>';
    if (later) {
      if (!confirm('Approve ' + ref.name + ' for ' + ref.org_name + ' and set it up later?\n\nThe organisation is made, but no trial starts, no code is made and nothing is e-mailed until you finish the setup.')) return;
      $('setupdlg').close();
      act(() => api('api/license/admin/requests/decide', { request_id: ref.id, decision: 'approve', hold: true }), 'Approved. Waiting for setup: nothing was sent.');
    } else {
      if (!confirm('Send the code to ' + who + ' now?\n\n' + setupSummary(s, product))) return;
      $('setupdlg').close();
      act(async () => { const d = await api('api/license/admin/requests/decide', { request_id: ref.id, decision: 'approve', setup: s }); say('Approved. The code was e-mailed to ' + ref.email + '. Code: ' + d.code); });
    }
  } else {
    const to = ref.request_email || ref.contact_email;
    if (!confirm((to ? 'Send the code to ' + to + ' now?' : 'There is no e-mail address for this organisation. The code is shown to you instead.\n\nRelease the access now?') + '\n\n' + setupSummary(s, product))) return;
    $('setupdlg').close();
    act(async () => { const d = await api('api/license/admin/setup/confirm', { org_id: ref.org_id, setup: s }); say(d.code_sent ? 'Set up. The code was e-mailed to ' + to + '.' : 'Set up. No address on file: give this code to the customer: ' + d.code); });
  }
});
function renderRequests(list) {
  const box = $('reqlist'); box.textContent = ''; $('reqcount').textContent = list.filter(r => r.status === 'pending').length || '';
  list = list.filter(r => r.status !== 'reviewing');   // held requests live in "Waiting for setup" below, not twice
  if (!list.length) box.append(el('p', 'muted', 'No requests yet.'));
  for (const r of list) {
    const row = el('div'), t = el('div', 't'); row.id = 'req-' + r.id;
    const shown = r.status === 'reviewing' ? 'waiting for setup' : r.status;
    t.append(el('strong', '', r.name + ' · ' + r.org_name), el('div', 'muted', pname(r.product) + ' · ' + r.email + ' · ' + day(r.ts) + ' · ' + shown + (r.note ? ' · ' + r.note : '') + (r.code ? ' · code ' + r.code : '')));
    if (r.options && r.options.length) t.append(el('div', 'muted', 'Asked for: ' + r.options.map(k => optLabel(k, r.product)).join(', ') + hintText(r)));
    row.append(t);
    if (r.status === 'pending' || r.status === 'reviewing') {
      const no = el('button', 'danger', 'Deny'); no.type = 'button';
      if (r.status === 'pending') {
        const ok = el('button', 'primary', 'Approve'); ok.type = 'button'; ok.addEventListener('click', () => openSetup('request', r)); row.append(ok);
      } else {
        const go = el('button', 'primary', 'Set up'); go.type = 'button'; go.addEventListener('click', () => { const o = ORGS.find(x => x.org_id === r.org_id); if (o) openSetup('org', { ...o, request_email: r.email, request: r }); }); row.append(go);
      }
      no.addEventListener('click', () => { if (confirm('Deny the request of ' + r.name + '?' + (r.status === 'reviewing' ? '\n\nThe organisation waiting for setup is removed.' : '') + '\n\nNothing is e-mailed.')) act(() => api('api/license/admin/requests/decide', { request_id: r.id, decision: 'deny' }), 'Denied.'); });
      row.append(no);
    }
    box.append(row);
  }
}
function renderWaiting(reqs) {
  const wait = ORGS.filter(o => o.setup === 'pending'), box = $('waitlist'); box.textContent = ''; $('waitcard').hidden = !wait.length; $('waitcount').textContent = wait.length || '';
  for (const o of wait) {
    const req = reqs.find(r => r.org_id === o.org_id && r.status === 'reviewing'), to = req ? req.email : o.contact_email;
    const row = el('div'), t = el('div', 't'); t.append(el('strong', '', o.org_name), el('div', 'muted', pname(o.product) + ' · ' + (to || 'no e-mail address') + (req ? ' · asked ' + day(req.ts) : '')));
    if (req && req.options && req.options.length) t.append(el('div', 'muted', 'Asked for: ' + req.options.map(k => optLabel(k, req.product)).join(', ') + hintText(req)));
    const b = el('button', 'primary', 'Set up'); b.type = 'button'; b.addEventListener('click', () => openSetup('org', { ...o, request_email: req ? req.email : '', request: req || null }));
    const acts = el('div', 'btns'); acts.append(b);
    if (req) {
      const no = el('button', 'danger', 'Deny'); no.type = 'button';
      no.addEventListener('click', () => { if (confirm('Deny the request of ' + req.name + '?\n\nThe organisation waiting for setup is removed.\n\nNothing is e-mailed.')) act(() => api('api/license/admin/requests/decide', { request_id: req.id, decision: 'deny' }), 'Denied.'); });
      acts.append(no);
    }
    row.append(t, acts); box.append(row);
  }
}
function renderEvents(d) {
  const box = $('evrows'); box.textContent = ''; $('evcount').textContent = d.unread || '';
  if (!d.events.length) box.append(el('p', 'muted', 'Nothing yet.'));
  for (const e of d.events.slice(0, 50)) {
    const row = el('div'), t = el('div', 't' + (e.read ? '' : ' unread'), day(e.ts) + ' · ' + e.kind + ' · ' + e.text);
    if (e.kind === 'removal' && /asks to be removed/.test(e.text)) t.append(el('span', 'st asked', 'Removal requested'));
    row.append(t); box.append(row);
  }
}
$('readall').addEventListener('click', () => act(() => api('api/license/admin/events/read', {})));
function fillProducts(id) { const s = $(id), keep = s.value; s.textContent = ''; for (const k of Object.keys(PRODUCTS)) s.add(new Option(pname(k), k)); if (keep && PRODUCTS[keep]) s.value = keep; }
function drawDefaults() { const prod = $('prod-def').value || 'hermit', P = pk(prod); drawFeats('deffeats', P.default_features || {}, prod); fillEngines('deng', prod); $('deng').value = P.default_engine; }
$('prod-def').addEventListener('change', drawDefaults);
$('pl-prod').addEventListener('change', renderPriceList);
async function loadAll() {
  const [o, r, e] = await Promise.all([api('api/license/admin/overview'), api('api/license/admin/requests'), api('api/license/admin/events')]);
  PRODUCTS = o.products || PRODUCTS;
  const keys = Object.keys(PRODUCTS), lists = await Promise.all(keys.map(k => api('api/license/admin/options?product=' + encodeURIComponent(k))));
  PRICES = Object.fromEntries(keys.map((k, i) => [k, lists[i]]));
  fillProducts('prod-def'); fillProducts('pl-prod'); renderPriceList();
  ORGS = o.orgs; SELF = o.self_signup; $('selfsignup').checked = SELF;
  DLIM = o.default_limits || [null, null, null]; DTRIAL = o.trial_days || 14; drawDefaults();
  REQS = r.requests; renderOrgs(); renderRequests(r.requests); renderWaiting(r.requests); renderEvents(e);
  if (CUR && ORGS.some(x => x.org_id === CUR) && !$('detail').hidden) { const keep = CUR; await openOrg(keep); }
}
function openFromLink() {
  // A button in a notice e-mail opens this page at ?org=ID (the organisation's detail) or ?req=ID (the access request).
  const q = new URLSearchParams(location.search), org = q.get('org'), req = q.get('req'), setup = q.get('setup');
  const so = setup && ORGS.find(x => x.org_id === setup && x.setup === 'pending');             // the Manage Access folder of an organisation opens the setup dialog here
  if (so) { const rq = (REQS || []).find(r => r.org_id === so.org_id && r.status === 'reviewing'); openSetup('org', { ...so, request_email: rq ? rq.email : '', request: rq || null }); history.replaceState(null, '', location.pathname); return; }
  if (org && ORGS.some(x => x.org_id === org)) { openOrg(org).then(() => $('detail').scrollIntoView({ behavior: 'smooth' })); }
  else if (org) say('This organisation is no longer on the list.', true);
  if (req) { const row = document.getElementById('req-' + req); if (row) { row.classList.add('hl'); row.scrollIntoView({ behavior: 'smooth', block: 'center' }); } else say('This request is no longer on the list.', true); }
  if (org || req) history.replaceState(null, '', location.pathname);
}
loadAll().then(openFromLink).catch(e => say(e.message, true));
