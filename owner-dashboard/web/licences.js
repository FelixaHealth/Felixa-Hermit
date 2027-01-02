'use strict';
const $ = id => document.getElementById(id);
let PRICES = {}, PRODUCTS = { hermit: { name: 'Felixa Hermit', feature_keys: [], engine_keys: [], default_features: {}, default_engine: 'claude_login' } };
let ORGS = [], CUR = null, SELF = true, DLIM = [null, null, null], DTRIAL = 14, SETUP = null, REQS = [];
const ENGINES = [['claude_login', 'Claude login (inside claude.ai)'], ['engine', 'Hermit engine'], ['engine_claude', 'Hermit engine and Claude login'], ['claude', 'Claude key (cloud reader)'], ['local', 'Reader on the Phantom server'], ['openai_login', 'OpenAI login'], ['ollama', 'Ollama (local models)']];
const PENAME = { claude_login: 'Claude login', openai_login: 'OpenAI login', ollama: 'Ollama (local models)', claude: 'Claude key (cloud reader)', local: 'Ollama (local models)' };   // Phantom words
const engName = (e, p) => String(e).split(',').map(k => (p === 'phantom' ? PENAME[k] : null) || ENAME[k] || k).join(', ');
const ENAME = Object.fromEntries(ENGINES);
const pk = p => PRODUCTS[p] || PRODUCTS.hermit;                       // one product's keys and defaults, as the master sends them
const pname = p => pk(p).name, pshort = p => pname(p).replace('Felixa ', '');
const ageOf = d => { const b = new Date(d + 'T00:00:00'), n = new Date(); return n.getFullYear() - b.getFullYear() - ((n.getMonth() < b.getMonth() || (n.getMonth() === b.getMonth() && n.getDate() < b.getDate())) ? 1 : 0); };
const isPersonal = p => !!(p && p.plan === 'personal');
const profileText = p => !p ? [] : [p.plan === 'personal' ? 'Personal use (Wizard): 14 days free, then CA$6.99 a month' : '', p.dob ? 'Born ' + p.dob + ' (age ' + ageOf(p.dob) + ')' : '', p.goals && p.goals.length ? 'Goals: ' + p.goals.join(', ') : '', p.detail ? 'About the goal: ' + p.detail : '', p.size ? 'Group size: ' + p.size + (p.estimate ? ' (about ' + p.estimate + ')' : '') : '', (p.admins != null || p.devices != null) ? 'Admins: ' + (p.admins ?? '?') + ', devices: ' + (p.devices ?? '?') : '', p.features && p.features.length ? 'Features asked for: ' + p.features.join(', ') : ''].filter(Boolean);

function fillEngines(id, product) { const s = $(id); s.textContent = ''; for (const k of pk(product).engine_keys) if (!(product === 'phantom' && k === 'local')) s.add(new Option(engName(k, product), k)); }
// Felixa Phantom can use several readers at once: tick them like the functions
function drawEngines(product, value, models) {
  const box = $('sd-engines'), on = String(value || '').split(',').map(x => x === 'local' ? 'ollama' : x), oai = (models || []).includes('openai_login');
  box.hidden = false; $('sd-engine-l').hidden = true; box.querySelectorAll('label').forEach(l => l.remove());
  const add = (k, name, checked) => { const l = el('label', 'chk'), i = document.createElement('input'); i.type = 'checkbox'; i.dataset.k = k; i.checked = checked; l.append(i, document.createTextNode(' ' + name)); box.append(l); };
  if (product === 'phantom') { for (const k of pk(product).engine_keys) if (k !== 'local') add(k, engName(k, product), on.includes(k)); return; }
  add('engine', 'Ollama (Hermit engine)', on.includes('engine') || on.includes('engine_claude')); add('claude_login', 'Claude login', on.includes('claude_login') || on.includes('engine_claude')); add('openai_login', 'OpenAI login', oai);
}
const ticked = () => [...$('sd-engines').querySelectorAll('input:checked')].map(i => i.dataset.k);
const readEngine = () => { const t = ticked(); if (SETUP && SETUP.product === 'phantom') return t.join(',') || 'claude'; const a = t.includes('engine'), b = t.includes('claude_login'); return a && b ? 'engine_claude' : a ? 'engine' : b ? 'claude_login' : pk('hermit').default_engine; };
const FLABEL = { analysis: 'New analysis', upload: 'Upload chats and screenshots', live: 'Live (Radar, live sources)', stage: 'Stage chart and Profiles', escalation: 'Escalation (FEM)', toxic: 'Toxic (TEM)',
  deescalation: 'De-escalation (DEM)', patternmap: 'Pattern Map', results: 'Results and Insights', predictive: 'Forecast', tension: 'Tension layer', decipher: 'Deciphier', chat: 'Felixa Chat',
  teach: 'Sharing chats for training', tracks: 'Track graphs', highrisk: 'High Risk', pdf: 'Report', vibe: 'Vibe Check', sentiment: 'Sentiment', heated: 'Heated language', empathy: 'Empathy', badges: 'Badges & Alerts' };
const feats = p => pk(p).feature_keys.map(k => [k, FLABEL[k] || k]);      // the switches of one product
const isOn = (f, k) => f[k] !== false;                                // every switch is on unless it says false
function setCur(sel, v) { v = v || 'USD'; if (![...sel.options].some(o => o.value === v)) sel.add(new Option(v, v)); sel.value = v; }      // USD, CAD or EUR; a currency already set stays listed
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
// a small x and a swipe to the left ask once inside the row, then remove the organization or the person (the menu script draws the row)
const rowx = (row, name, run) => { const go = () => window.FelixaRowX && window.FelixaRowX(row, name, run); if (window.FelixaRowX) go(); else addEventListener('DOMContentLoaded', go); };
const removeRow = (id, name) => async () => { try { await api('api/license/admin/remove-org', { org_id: id, confirm_name: name }); } catch (e) { say(e.message, true); throw e; } window.dispatchEvent(new CustomEvent('felixa-org-removed', { detail: { id } })); say(name + ' was removed.'); await loadAll(); };
async function act(fn, ok) { try { await fn(); if (ok) say(ok); await loadAll(); } catch (e) { say(e.message, true); } }
function left(o) {
  const now = Date.now() / 1000, t = o.state === 'active' ? o.paid_until : o.trial_ends;
  if (o.state === 'setup') return { text: 'waiting', cls: 'soon' };
  if (o.state === 'locked') return { text: o.reason === 'removed' ? 'removed' : o.reason === 'suspended' ? 'paused' : 'ended', cls: 'due' };
  const d = Math.max(0, Math.ceil((t - now) / 86400));
  return { text: d + ' day' + (d === 1 ? '' : 's'), cls: d <= 3 ? 'soon' : '' };
}
const FDESC = { analysis: 'Run a new analysis of a conversation.', upload: 'Add chat exports and screenshots.', live: 'Follow live sources and the Radar.', stage: 'See the stages of a conversation and each participant.', escalation: 'Spot signs of rising tension.', toxic: 'Flag harmful language for review.',
  deescalation: 'Identify replies that help ease tension.', patternmap: 'Explore recurring behaviours across conversations.', results: 'Read the results and insights of each analysis.', predictive: 'Explore how a conversation might develop.', tension: 'Show where tension builds in a conversation.', decipher: 'Prepare chat data and mask personal details.', chat: 'Ask questions about your findings.',
  teach: 'Share chats to help train Felixa.', tracks: 'Follow trends across time.', highrisk: 'Messages flagged for possible serious concerns, such as threats or discriminatory language, for you to review.', pdf: 'A community report summarizing key findings from the conversations reviewed.',
  vibe: 'A snapshot of the overall mood of your community\u2019s conversations.', sentiment: 'A breakdown of messages by positive, neutral and negative tone.', heated: 'Exchanges flagged for increasingly intense or hostile language.', empathy: 'Examples of replies that acknowledge someone\u2019s feelings or offer support.', badges: 'Badges highlighting positive interactions and alerts for exchanges that may need attention.' };
const featStatus = i => { const o = i.closest('label.chk').querySelector('.op'); if (o) o.textContent = i.checked ? 'Included' : 'Add'; };
function drawFeats(boxId, values, product) {
  const box = $(boxId); box.textContent = '';
  for (const [k, label] of feats(product)) {
    const l = el('label', 'chk'), i = document.createElement('input'), t = el('span', 'ot'), b = el('b', '', label), op = el('span', 'op');
    i.type = 'checkbox'; i.dataset.k = k; i.checked = isOn(values, k); t.append(b); if (FDESC[k]) t.append(el('small', '', FDESC[k]));
    l.append(i, t, op); box.append(l); featStatus(i); i.addEventListener('change', () => featStatus(i));
  }
}
const readFeats = boxId => Object.fromEntries([...$(boxId).querySelectorAll('input')].map(i => [i.dataset.k, i.checked]));
const offList = (f, p) => feats(p).filter(([k]) => !isOn(f, k)).map(([, l]) => l);
function featChanges(was, now, p) { const on = [], off = []; for (const [k, l] of feats(p)) { if (isOn(was, k) && !isOn(now, k)) off.push(l); else if (!isOn(was, k) && isOn(now, k)) on.push(l); } return { on, off }; }
function featOrgText(f, p) { const o = offList(f, p); return o.length ? 'off: ' + o.join(', ') : 'all on'; }
document.addEventListener('click', ev => { const b = ev.target.closest && ev.target.closest('button.fall'); if (!b) return; for (const i of $(b.dataset.for).querySelectorAll('input')) { i.checked = b.dataset.v === '1'; featStatus(i); } });
const orgLink = (id) => 'organization.html?org=' + encodeURIComponent(id) + '#access';
function ppTab(p) { document.querySelectorAll('#pptabs button').forEach(b => b.setAttribute('aria-selected', String(b.dataset.p === p))); document.querySelectorAll('.pp-p').forEach(s => { s.hidden = s.dataset.p !== p; }); }
$('pptabs').addEventListener('click', e => { const b = e.target.closest('button'); if (b) ppTab(b.dataset.p); });
function openRemoved() { if (location.hash === '#removed' && !$('removedcard').hidden) { ppTab('history'); $('removedcard').scrollIntoView(); } }      // licences.html#removed opens the list of removed organizations
function renderRemoved() {
  const gone = ORGS.filter(o => o.removed), box = $('remlist'); box.textContent = ''; $('removedcard').hidden = !gone.length; $('remcount').textContent = gone.length || '';
  openRemoved();
  for (const o of gone) {
    const row = el('div'), t = el('div', 't'), b = el('a', 'button', 'Open'), back = el('button', 'primary', 'Restore'); b.href = orgLink(o.org_id); back.type = 'button'; back.title = 'Bring it back';
    back.addEventListener('click', async () => { back.disabled = true; try { await api('api/license/admin/restore-org', { org_id: o.org_id }); say(o.org_name + ' is back.'); setTimeout(() => location.reload(), 700); } catch (e) { say(e.message, true); back.disabled = false; } });
    t.append(el('strong', '', o.org_name), el('div', 'muted', pshort(o.product) + ' \u00b7 removed ' + day(o.removed) + (o.contact_email ? ' \u00b7 ' + o.contact_email : '')));
    row.append(t, back, b); box.append(row);
  }
}
// one card per organization: who, where it stands, how long, and a way in to manage its access
let PFILTER = 'all';
function renderOrgs() {
  const box = $('orgcards'); box.textContent = ''; renderRemoved();
  const list = ORGS.filter(x => !x.removed && x.plan !== 'VIP' && (PFILTER === 'all' || isPersonal(x.profile)));      // Felixa VIP people are listed under Personal use
  if (!list.length) box.append(el('p', 'muted', 'No organizations yet.'));
  for (const o of list) {
    const a = el('a', 'acard' + (isPersonal(o.profile) ? ' personal' : '')), l = left(o); a.href = orgLink(o.org_id);
    const head = el('div', 'row'); head.append(el('h3', '', isPersonal(o.profile) ? o.org_name + ' \u00b7 Personal' : o.org_name), el('span', 'apill ' + o.state, o.state === 'setup' ? 'Waiting for setup' : o.state === 'trial' ? 'Trial' : o.state === 'active' ? 'Active' : (o.reason === 'suspended' ? 'Paused' : 'Locked')));
    a.append(head, el('div', 'sub', pshort(o.product) + ' \u00b7 ' + o.region + (o.contact_email ? ' \u00b7 ' + o.contact_email : '')));
    profileText(o.profile).forEach(x => a.append(el('div', 'sub', x)));
    const end = o.state === 'active' ? o.paid_until : o.trial_ends, days0 = Math.max(0, (end - Date.now() / 1000) / 86400), total = Math.max(days0, o.state === 'active' ? (o.price_period && PLANDAYS2[o.price_period]) || 30 : DTRIAL);       // never fuller than 100%
    if ((o.state === 'trial' || o.state === 'active') && end) {
      const d = Math.max(0, (end - Date.now() / 1000) / 86400), bar = el('div', 'abar'), fill = el('i'); fill.style.width = Math.min(100, Math.round(100 * d / total)) + '%'; bar.append(fill);
      a.append(el('div', 'sub', (o.state === 'active' ? 'Paid until ' : 'Trial ends ') + day(end) + ' \u00b7 ' + l.text + ' left'), bar);
    } else if (o.state === 'locked') a.append(el('div', 'sub ' + l.cls, o.reason ? o.reason.replace('_', ' ') : 'locked'));
    const cap = k => (o.limits[k] == null ? '\u221e' : o.limits[k]);
    a.append(el('div', 'sub', 'Used ' + ['week', 'month', 'year'].map(k => o.used[k] + '/' + cap(k)).join(' \u00b7 ') + ' \u00b7 ' + o.installs + ' device' + (o.installs === 1 ? '' : 's')));
    if (o.removal_requested) a.append(el('span', 'apill', 'Removal requested ' + day(o.removal_requested)));
    a.append(el('span', 'go', 'Manage access \u2192')); box.append(a); if (!o.owner_org) rowx(a, o.org_name, removeRow(o.org_id, o.org_name));
  }
}
const PLANDAYS2 = { month: 30, days60: 60, days90: 90, months6: 182, year: 365, once: 30 };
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
  setCur($('pl-cur'), pl.currency); const tb = $('pricerows'); tb.textContent = '';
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
  $('sd-h').textContent = mode === 'request' ? ref.org_name : org.org_name;
  $('sd-who').textContent = pname(product) + ' · ' + (mode === 'request' ? ref.name + ' · the code goes to ' + ref.email : 'the code goes to ' + (ref.request_email || org.contact_email || 'nobody (no address on file)'));
  sdTab('plan');
  $('sd-engine').value = org ? org.engine : pk(product).default_engine; drawEngines(product, org ? org.engine : pk(product).default_engine, org ? org.engine_models : []);
  $('sd-trial').value = DTRIAL; $('sd-plan').value = 'trial';
  const lim = org ? org.limits : { week: DLIM[0], month: DLIM[1], year: DLIM[2] };
  $('sd-lw').value = lim.week ?? ''; $('sd-lm').value = lim.month ?? ''; $('sd-ly').value = lim.year ?? '';
  $('sd-price').value = org && org.price_cents ? (org.price_cents / 100).toFixed(2) : ''; $('sd-period').value = org ? (org.price_period || '') : ''; setCur($('sd-cur'), org ? org.currency : (priceOf(product).currency || 'USD'));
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
  $('sd-asked-i').hidden = !note.length; $('sd-asked').textContent = note.join(' ');
  const hint = $('sd-hint'), hh = !!(req && req.price_hint_cents != null); $('sd-hint-i').hidden = !hh; hint.textContent = hh ? 'Price list total for what was asked: ' + hintTotal(req) + '. Not filled in: you set the price.' : '';
  if (!$('sd-price').value) setCur($('sd-cur'), priceOf(product).currency || 'USD');
  if (isPersonal((mode === 'request' ? ref : (ref.request || {})).profile) && !(org && org.price_cents)) { $('sd-trial').value = 14; $('sd-price').value = '6.99'; $('sd-period').value = 'month'; setCur($('sd-cur'), 'CAD'); }       // a personal request: 14 days free, then CA$6.99 a month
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
  return { plan: $('sd-plan').value, engine: readEngine(), openai_login: SETUP && SETUP.product !== 'phantom' ? ticked().includes('openai_login') : undefined, features: readFeats('sd-feats'), limits: { week: num($('sd-lw').value), month: num($('sd-lm').value), year: num($('sd-ly').value) },
    trial_days: num($('sd-trial').value) || DTRIAL, price_cents: cents($('sd-price').value) || 0, price_period: $('sd-period').value || null, currency: $('sd-cur').value || 'USD', pay_note: $('sd-note').value };
}
function setupSummary(s, product) {
  const off = offList(s.features, product), cap = v => (v == null ? 'no cap' : v);
  return 'Reader: ' + engName(s.engine, product) + (s.openai_login ? ', OpenAI login' : '') + '\nFunctions: ' + (off.length ? 'all except ' + off.join(', ') : 'all') + '\nAnalyses per 7 / 30 / 365 days: ' + cap(s.limits.week) + ' / ' + cap(s.limits.month) + ' / ' + cap(s.limits.year)
    + '\nPlan: ' + PLANWORD[s.plan] + (s.plan === 'trial' ? ', ' + s.trial_days + ' days from now' : ', access for ' + PLANDAYS[s.plan] + ' days from now') + (s.price_cents ? '\nPrice: ' + money(s.price_cents, s.currency) + ' ' + (PERWORD[s.price_period] || '') : '');
}
$('sd-cancel').addEventListener('click', () => $('setupdlg').close());
function sdTab(p) { document.querySelectorAll('#setupdlg .sd-tabs button').forEach(b => b.setAttribute('aria-selected', String(b.dataset.p === p))); document.querySelectorAll('#setupdlg .sd-p').forEach(s => { s.hidden = s.dataset.p !== p; }); }
document.querySelector('#setupdlg .sd-tabs').addEventListener('click', e => { const b = e.target.closest('button'); if (b) sdTab(b.dataset.p); });
$('setupform').addEventListener('submit', ev => {
  ev.preventDefault(); if (!SETUP) return;
  const later = ev.submitter && ev.submitter.value === 'later', { mode, ref, product } = SETUP, s = readSetup();
  if (s.plan === 'trial' && (!Number.isInteger(s.trial_days) || s.trial_days < 1 || s.trial_days > 3650)) { sdTab('plan'); say('Trial days must be a whole number from 1 to 3650.', true); return; }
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
// a one-tap request from a reminder e-mail: choose how long and give it; the customer gets the answer by e-mail
const RENEW = [['days30', '30 days'], ['days60', '60 days'], ['days90', '90 days'], ['months6', '6 months'], ['year', '1 year'], ['trial', 'Trial again']];
const RENEW_FOR = { month: 'days30', days60: 'days60', days90: 'days90', months6: 'months6', year: 'year' };
function renewal(row, r) {
  const o = ORGS.find(x => x.org_id === r.renew_org) || {}, acts = el('div', 'btns'), pick = el('select', 'pick'); pick.setAttribute('aria-label', 'How long');
  for (const [v, l] of RENEW) pick.add(new Option(l, v));
  pick.value = RENEW_FOR[o.price_period] || 'days30';
  const ok = el('button', 'primary', 'Give access'), no = el('button', 'danger', 'Deny'); ok.type = no.type = 'button';
  ok.addEventListener('click', () => { if (confirm('Give ' + r.org_name + ' access: ' + pick.options[pick.selectedIndex].text + ', added to any time left?\n\nAn e-mail tells ' + r.email + '.'))
    act(async () => { const d = await api('api/license/admin/requests/decide', { request_id: r.id, decision: 'approve', plan: pick.value }); say('Access given until ' + day(d.until) + '. ' + r.email + ' was e-mailed.'); }); });
  no.addEventListener('click', () => { if (confirm('Deny the request of ' + r.name + '?\n\nAn e-mail tells them.')) act(() => api('api/license/admin/requests/decide', { request_id: r.id, decision: 'deny' }), 'Denied.'); });
  acts.append(pick, ok, no); row.append(acts);
}
function renderRequests(list) {
  const box = $('reqlist'), old = $('oldlist'); box.textContent = ''; old.textContent = ''; $('reqcount').textContent = list.filter(r => r.status === 'pending').length || '';
  list = list.filter(r => r.status !== 'reviewing');   // held requests live in "Waiting for setup" below, not twice
  $('a-old').hidden = !list.some(r => r.status !== 'pending'); $('oldcount').textContent = list.filter(r => r.status !== 'pending').length || ''; if (!list.some(r => r.status === 'pending')) box.append(el('p', 'muted', 'Nothing waits for you.'));
  for (const r of list) {
    const row = el('div', isPersonal(r.profile) ? 'personal' : ''), t = el('div', 't'); row.id = 'req-' + r.id;
    const shown = r.status === 'reviewing' ? 'waiting for setup' : r.status;
    t.append(el('strong', '', isPersonal(r.profile) ? r.name + ' · Personal' : r.name + ' · ' + r.org_name), el('div', 'muted', pname(r.product) + ' · ' + r.email + ' · ' + day(r.ts) + ' · ' + shown + (r.note ? ' · ' + r.note : '') + (r.code ? ' · code ' + r.code : '')));
    profileText(r.profile).forEach(x => t.append(el('div', 'muted', x)));
    if (r.options && r.options.length) t.append(el('div', 'muted', 'Asked for: ' + r.options.map(k => optLabel(k, r.product)).join(', ') + hintText(r)));
    row.append(t);
    if (r.status === 'pending' && r.renew_org) { renewal(row, r); box.append(row); continue; }
    if (r.status === 'pending' || r.status === 'reviewing') {
      const no = el('button', 'danger', 'Deny'); no.type = 'button';
      if (r.status === 'pending') {
        const ok = el('button', 'primary blink', 'Approve'); ok.type = 'button'; ok.addEventListener('click', () => openSetup('request', r)); row.append(ok);
      } else {
        const go = el('button', 'primary blink', 'Set up'); go.type = 'button'; go.addEventListener('click', () => { const o = ORGS.find(x => x.org_id === r.org_id); if (o) openSetup('org', { ...o, request_email: r.email, request: r }); }); row.append(go);
      }
      no.addEventListener('click', () => { if (confirm('Deny the request of ' + r.name + '?' + (r.status === 'reviewing' ? '\n\nThe organisation waiting for setup is removed.' : '') + '\n\nAn e-mail tells them.')) act(() => api('api/license/admin/requests/decide', { request_id: r.id, decision: 'deny' }), 'Denied.'); });
      row.append(no);
    }
    (r.status === 'pending' ? box : old).append(row);
  }
}
function renderWaiting(reqs) {
  const wait = ORGS.filter(o => o.setup === 'pending'), box = $('waitlist'); box.textContent = ''; $('waitcard').hidden = !wait.length; $('waitcount').textContent = wait.length || '';
  for (const o of wait) {
    const req = reqs.find(r => r.org_id === o.org_id && r.status === 'reviewing'), to = req ? req.email : o.contact_email;
    const row = el('div'), t = el('div', 't'); t.append(el('strong', '', o.org_name), el('div', 'muted', pname(o.product) + ' · ' + (to || 'no e-mail address') + (req ? ' · asked ' + day(req.ts) : '')));
    if (req && req.options && req.options.length) t.append(el('div', 'muted', 'Asked for: ' + req.options.map(k => optLabel(k, req.product)).join(', ') + hintText(req)));
    const b = el('button', 'primary blink', 'Set up'); b.type = 'button'; b.addEventListener('click', () => openSetup('org', { ...o, request_email: req ? req.email : '', request: req || null }));
    const acts = el('div', 'btns'); acts.append(b);
    if (req) {
      const no = el('button', 'danger', 'Deny'); no.type = 'button';
      no.addEventListener('click', () => { if (confirm('Deny the request of ' + req.name + '?\n\nThe organisation waiting for setup is removed.\n\nAn e-mail tells them.')) act(() => api('api/license/admin/requests/decide', { request_id: req.id, decision: 'deny' }), 'Denied.'); });
      acts.append(no);
    }
    row.append(t, acts); box.append(row);
  }
}
function renderEvents(d) {
  const box = $('evrows'); box.textContent = ''; $('evcount').textContent = d.unread || ''; $('pphist').textContent = d.unread || '';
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
  renderVip(await api('api/license/admin/vip'));
}
// ---- Personal use: Felixa VIP
function renderVip(v) {
  $('vip-state').textContent = v.on_sale ? 'On sale \u00b7 ' + v.price + ' a month' : 'Not on sale yet';
  $('vip-setup').textContent = v.on_sale ? 'Stripe reports each payment to ' + v.webhook + '.' :
    'To sell it: in Stripe make a monthly ' + v.price + ' Payment Link and a webhook to ' + v.webhook + ' (checkout.session.completed, invoice.paid, customer.subscription.deleted). Then set HERMIT_VIP_PAY_URL' +
    (v.has_link ? ' (done)' : '') + ' and HERMIT_STRIPE_WEBHOOK_SECRET' + (v.has_secret ? ' (done)' : '') + ' on Felixa Master in Railway.';
  const box = $('viplist'); box.textContent = '';
  if (!v.people.length) box.append(el('p', 'muted', 'Nobody yet.'));
  for (const p of v.people) {
    const row = el('div', 'vrow'), who = el('a', 'vwho', p.email || p.name), more = el('button', '', '+31'); who.href = orgLink(p.org_id); more.type = 'button'; more.title = 'Add 31 days';
    more.addEventListener('click', () => act(() => api('api/license/admin/vip', { email: p.email, days: 31 }), '31 days added.'));
    row.append(who);
    if (p.addon) row.append(el('span', 'apill', 'Add-on'));
    row.append(el('span', 'apill ' + (p.on ? 'active' : 'locked'), p.on ? 'to ' + new Date(p.until * 1000).toLocaleDateString('en-CA', { day: 'numeric', month: 'short' }) : 'Ended'), el('span', 'muted', p.used + '/' + v.month_limit), more);
    box.append(row);
    if (!p.addon && !(ORGS.find(x => x.org_id === p.org_id) || {}).owner_org) rowx(row, p.name, removeRow(p.org_id, p.name));      // an add-on belongs to an organization that stays
  }
}
$('vipform').addEventListener('submit', e => {
  e.preventDefault(); const email = $('vip-email').value.trim(), days = num($('vip-days').value);
  if (!email) { say('Write the e-mail address.', true); return; }
  act(async () => { await api('api/license/admin/vip', { email, days }); $('vip-email').value = ''; }, 'Added. A new person gets their code by e-mail.');
});
function openFromLink() {
  // A button in a notice e-mail opens this page at ?org=ID (the organisation's detail) or ?req=ID (the access request).
  const q = new URLSearchParams(location.search), org = q.get('org'), req = q.get('req'), setup = q.get('setup');
  const so = setup && ORGS.find(x => x.org_id === setup && x.setup === 'pending');             // the Manage Access folder of an organisation opens the setup dialog here
  if (so) { const rq = (REQS || []).find(r => r.org_id === so.org_id && r.status === 'reviewing'); openSetup('org', { ...so, request_email: rq ? rq.email : '', request: rq || null }); history.replaceState(null, '', location.pathname); return; }
  if (org && ORGS.some(x => x.org_id === org)) { location.replace(orgLink(org)); return; }               // the organization's own folder is the place now
  else if (org) say('This organisation is no longer on the list.', true);
  const ask = req && q.get('approve') && (REQS || []).find(r => String(r.id) === req && r.status === 'pending' && !r.renew_org);       // the Approve icon of Manage Access: this person's plan dialog opens at once
  if (ask) { openSetup('request', ask); history.replaceState(null, '', location.pathname); return; }
  if (req) { $('a-need').hidden = false; const row = document.getElementById('req-' + req); if (row) { row.classList.add('hl'); row.scrollIntoView({ behavior: 'smooth', block: 'center' }); } else say('This request is no longer on the list.', true); }
  if (org || req) history.replaceState(null, '', location.pathname);
}
loadAll().then(openFromLink).catch(e => say(e.message, true));

const HUB_STEPS = [
  { title: 'Plans and prices', text: 'What every new account starts with and what customers see on the request form. Requests, organizations and their plans are in Manage Access.', target: null },
  { title: '1. Settings for new organizations', text: 'The reader and the functions every NEW organization starts with. Organizations that already exist keep their own.', target: '#a-settings' },
  { title: '2. Price list', text: 'The prices shown on the request form. An option with no price reads Included. You set every price.', target: '#a-price' },
  { title: '3. Events', text: 'A short log: new requests, locks, removals. Unread ones carry a number.', target: '#a-events' },
];
$('helpslot').append(AccessHelp.button(HUB_STEPS));

$('pfilt').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; PFILTER = b.dataset.f; [...$('pfilt').children].forEach(x => x.classList.toggle('on', x === b)); renderOrgs(); });
