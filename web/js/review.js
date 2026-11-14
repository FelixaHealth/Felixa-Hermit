// Review: say if a flag, a hint or a pattern is right. Two ways in:
//   1. A "Review this" control at the foot of every card (compact, opens inline).
//   2. Review mode: a focused queue, one item at a time, with the engine's strength hidden until you have answered.
// A review is one of four words and 1 to 3 reasons from a closed list. There is no free text, so nothing a person types can reach the store
// (the one small field is the name on the reviews, and it is not part of a review). The page never sends chat text: it sends the run, the item and the answer,
// and the server finds the item in the results it holds. Reviews are kept on this computer only if the person ticks the box.
import { h, mount, nextId, plural, bdi } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { api } from './api.js';
import { announce } from './ui.js';
import { patternWhere } from './wording.js';
import { closeChat } from './chat.js';
import * as core from './review_core.js';
import { RV, TYPE_LABEL, MAX_REASONS } from './review_core.js';
import { rvIcon, lockPage, layerNav, typingIn, dialogOpen, toastAction, toastQuiet, hideToast, getReviewer, setReviewer, keepReviewerName } from './review_kit.js';
import { empathyClose } from './empathy_hook.js';

const LETTERS = 'ABCDEF';
const ctxCache = new Map();         // the messages the server gave for an item: run and item -> { ctx, msgs } or null
const st = {
  scope: freshScope(null),     // the answers given for this run: typeKey -> { verdict, reasons, id, saved, agreement }
  drafts: new Map(),           // typeKey -> { verdict, reasons } not saved yet (so a redraw does not lose them)
  open: new Set(),             // inline panels that are open
  tick: false,                 // the consent tick, shared by every panel on the page
  declined: false,             // an answer was saved without the tick: ask again only in the queue bar
  blind: true,                 // hide the engine's strength and confidence until the person has answered (review mode)
  order: 'chat',               // the start is the order of the chat: it cannot hint at what the engine thinks. "Strongest first" is under More options
  controls: new Set(),         // inline controls on the page (to redraw them when an answer changes)
  subs: new Set(),             // other things that need to know (the Review button)
  queue: null,
  lastMap: null,
  teaching: false,
  noContext: false,            // the server has no route for the messages before a quote (an older server)
  form: { flag: 0, pattern: 0, hint: 0 },   // which name for an item the server accepted last (see sendReview)
};
function freshScope(jobId) { ctxCache.clear(); return { jobId, entries: new Map(), loaded: false, gone: false }; }
const tkOf = (it) => core.typeKey(it.type, it.key);
// Which items the queue holds. By default all of them. A page that hides some (the sensitivity meter) can say which ones show, with setReviewFilter((type, item) => true or false).
let keepFn = null;
const queueOf = (R, order) => core.buildQueue(R, order || st.order, keepFn);
export function setReviewFilter(fn) { keepFn = typeof fn === 'function' ? fn : null; if (st.queue) reorder(st.queue); notify(); }
const entryOf = (tk) => st.scope.entries.get(tk) || null;
const verdictWord = (v) => core.verdictInfo(RV.vocab, v)?.label || core.VERDICT_LABEL[v] || v;
const needsConsent = () => !RV.status?.consent_given && !st.declined;
const unsavedCount = () => [...st.scope.entries.values()].filter((e) => !e.saved).length;
const rootEl = () => document.getElementById('review-root');

// A message for screen readers. Inside a full-screen layer the layer's own region is used, so the words are never lost behind it.
function say(text) {
  const live = st.queue?.parts?.live || (st.teaching ? document.getElementById('rv-admin-live') : null);
  if (live) { live.textContent = ''; setTimeout(() => { live.textContent = text; }, 30); } else announce(text);
}

/* ---------- this run, and the answers already given ---------- */
// A new run starts a new set of answers. A run that was stopped is gone from the server, so new answers stay on this page.
function syncScope() {
  const id = S.jobId || null;
  if (id && id !== st.scope.jobId) { st.scope = freshScope(id); st.drafts.clear(); st.open.clear(); loadSession(); }
  else if (!id && st.scope.jobId) st.scope.gone = true;
  const map = S.change && S.change.idMap;
  if (map && map !== st.lastMap) {                                   // the AI finished and some pattern numbers changed: the answers follow the pattern
    st.lastMap = map;
    for (const [from, to] of Object.entries(map)) {
      const a = core.typeKey('pattern', from), b = core.typeKey('pattern', to);
      if (a !== b && st.scope.entries.has(a) && !st.scope.entries.has(b)) { st.scope.entries.set(b, st.scope.entries.get(a)); st.scope.entries.delete(a); }
    }
  }
}
async function loadSession() {
  const sc = st.scope;
  if (!sc.jobId || sc.loaded) return;
  sc.loaded = true;
  try {
    const res = await api.reviewSession(sc.jobId);
    if (st.scope !== sc) return;
    for (const it of Array.isArray(res && res.items) ? res.items : []) {
      if (!it || !core.TYPES.includes(it.item_type) || !core.VERDICTS.includes(it.verdict) || (it.item_key == null && it.item_ref == null)) continue;
      // the server names the item by its reference (item_ref) and by its general key (item_key): find the item on this page by either
      const taken = (r) => sc.entries.has(core.typeKey(it.item_type, r));
      const ref = core.sessionTarget(S.result, it.item_type, it.item_ref != null ? it.item_ref : it.item_key, taken) ?? (it.item_key != null ? core.sessionTarget(S.result, it.item_type, it.item_key, taken) : null);
      if (ref === null || ref === undefined) continue;
      const tk = core.typeKey(it.item_type, ref);
      if (sc.entries.has(tk)) continue;
      const local = core.engineInfo(it.item_type, core.findItem(S.result, it.item_type, ref));
      sc.entries.set(tk, { verdict: it.verdict, reasons: (Array.isArray(it.reasons) ? it.reasons : []).map(String), id: it.id != null ? it.id : null, saved: true, agreement: core.mergeAgreement(it.agreement, local) });
    }
    notify();
  } catch { /* the page still works without them */ }
}
// The name on the reviews is remembered in this browser only when the person keeps their reviews (the tick, or reviews already kept). Never before.
function syncName() { keepReviewerName(!!(st.tick || (RV.status && RV.status.consent_given))); }
function notify(tk) {
  syncName();
  for (const c of [...st.controls]) { if (!c.el.isConnected) st.controls.delete(c); else if (!tk || c.tk === tk) c.draw(); }
  for (const f of [...st.subs]) f();
}
async function refreshStatus() {
  try { RV.status = { ...RV.status, ...core.normaliseStatus(await api.reviewStatus()), enabled: true }; } catch { /* keep what we know */ }
}

/* ---------- saving an answer ---------- */
// The server names an item by its reference. If it says it cannot find the item, the other names for the same item are tried, and the one that works is used first next time.
const itemMissing = (e) => !!e && ((e.status === 404 && !/job/i.test(String(e.code))) || (e.status === 422 && /item|key/i.test(String(e.code))));
async function sendReview(body, type, key) {
  const names = core.keyCandidates(S.result, type, core.findItem(S.result, type, key));
  if (!names.includes(String(key))) names.unshift(String(key));
  const start = Math.min(st.form[type] || 0, names.length - 1);
  let last = null;
  for (const name of [...names.slice(start), ...names.slice(0, start)]) {
    try {
      const res = await api.review({ ...body, item_key: name });
      st.form[type] = names.indexOf(name);
      return res;
    } catch (e) { last = e; if (!itemMissing(e)) throw e; }
  }
  throw last;
}
// Sends the run, the item and the answer. Never any text. A run that is gone, or no run at all, keeps the answer on this page only.
async function submit(type, key, verdict, reasons) {
  syncScope();
  const tk = core.typeKey(type, key), prev = entryOf(tk);
  const local = core.engineInfo(type, core.findItem(S.result, type, key));
  let res = null;
  if (st.scope.jobId && !st.scope.gone) {
    const keep = !RV.status?.consent_given && st.tick;
    const body = { job_id: st.scope.jobId, item_type: type, item_key: String(key), verdict, reasons: [...reasons], reviewer: getReviewer(), ...(keep ? { consent_keep: true } : {}) };
    try { res = await sendReview(body, type, key); }
    catch (e) { if (e && e.status === 404 && /job/i.test(String(e.code))) st.scope.gone = true; else throw e; }
    if (res) {
      if (keep && res.saved) RV.status = { ...RV.status, consent_given: true };
      if (!RV.status?.consent_given && !st.tick) st.declined = true;
    }
  }
  const entry = { verdict, reasons: [...reasons], id: res && res.id != null ? res.id : (prev ? prev.id : null), saved: !!(res && res.saved), agreement: core.mergeAgreement(res && res.agreement, local, core.agreesLocally(verdict, reasons)) };
  st.scope.entries.set(tk, entry);
  if (entry.saved && !(prev && prev.saved)) RV.status = { ...RV.status, count: (RV.status?.count || 0) + 1 };
  return { entry, prev };
}
function keptWords(e) {
  if (e.saved) return 'Kept on this computer.';
  return st.scope.gone ? 'Not kept, because this run is gone.' : 'On this page only. It is not kept.';
}
// Said and shown after a save: what the engine said, whether you agree, and an Undo that stays for a few seconds.
function afterSave(type, key, out) {
  const e = out.entry, tk = core.typeKey(type, key);
  const said = core.engineSaid(type, e.agreement.level, e.agreement.conf), agree = core.agreementWords(e.agreement.agrees);
  say(`Saved. You said ${verdictWord(e.verdict)}. ${said} ${agree} Undo stays for a few seconds.`);
  toastAction(e.saved ? 'Saved. Kept on this computer.' : 'Saved on this page only.', 'Undo', () => undoSave(type, key, out));
  refreshStatus();
  notify(tk);
}
async function undoSave(type, key, out) {
  const tk = core.typeKey(type, key), cur = entryOf(tk);
  if (!cur) return;
  try {
    if (out.prev) await submit(type, key, out.prev.verdict, out.prev.reasons);
    else {
      if (cur.id != null && cur.saved && st.scope.jobId && !st.scope.gone) await api.reviewDelete(cur.id).catch((e) => { if (!e || e.status !== 404) throw e; });
      st.scope.entries.delete(tk);
    }
  } catch (e) { toastQuiet(core.reviewErrorText(e)); return; }
  st.drafts.delete(tk);
  say(out.prev ? `Undone. Your first answer is back: ${verdictWord(out.prev.verdict)}.` : 'Undone. This item is not reviewed.');
  refreshStatus();
  notify(tk);
  // the Undo button is gone now, so focus goes back to the item: the answer panel in the queue, the control on the card
  if (st.queue) { drawQueue(false); st.queue.panel?.focusFirst(); }
  else [...document.querySelectorAll('[data-rv]')].find((n) => n.dataset.rv === tk)?.querySelector('button')?.focus({ preventScroll: true });
}
// The person did not tick the box at first, and now wants the answers kept: send the ones that are only on this page.
async function keepAll() {
  const list = [...st.scope.entries].filter(([, e]) => !e.saved);
  if (!st.tick || !list.length || !st.scope.jobId || st.scope.gone) return;
  let kept = 0, first = true;
  try {
    for (const [tk, e] of list) {
      const [type, key] = core.splitKey(tk);
      const res = await sendReview({ job_id: st.scope.jobId, item_type: type, item_key: key, verdict: e.verdict, reasons: [...e.reasons], reviewer: getReviewer(), ...(first ? { consent_keep: true } : {}) }, type, key);
      if (first) { if (!res.saved) break; RV.status = { ...RV.status, consent_given: true }; first = false; }
      if (res.saved) { st.scope.entries.set(tk, { ...e, id: res.id ?? e.id, saved: true, agreement: core.mergeAgreement(res.agreement, e.agreement && { level: e.agreement.level, conf: e.agreement.conf }) }); kept++; }
    }
  } catch (e) { toastQuiet(core.reviewErrorText(e)); }
  await refreshStatus();
  st.declined = false;
  say(kept ? `${plural(kept, 'review')} kept on this computer.` : 'Nothing was kept.');
  toastQuiet(kept ? `${plural(kept, 'review')} kept on this computer.` : 'Nothing was kept.');
  notify();
  if (st.queue) drawQueue(false);
}

/* ---------- the verdict panel (inline, and inside the queue) ---------- */
// The one tick for "keep my reviews" is the same on every panel of the page.
function syncTick() {
  syncName();
  document.querySelectorAll('.rv-consent input[type="checkbox"]').forEach((b) => { b.checked = st.tick; });
  document.querySelectorAll('.rv-keep [data-keepbtn]').forEach((b) => { b.disabled = !st.tick; });
}
const byKey = (root, k) => [...root.querySelectorAll('[data-fkey]')].find((n) => n.dataset.fkey === k) || null;
function consentBlock(force) {
  if (!force && !needsConsent()) return null;
  const cid = nextId('rvc'), nid = nextId('rvn');
  const box = h('input', { type: 'checkbox', id: cid, checked: st.tick, on: { change: () => { st.tick = box.checked; syncTick(); } } });
  const nameIn = h('input', { class: 'input rv-name', id: nid, type: 'text', maxlength: String(core.NAME_MAX), value: getReviewer(), autocomplete: 'off', spellcheck: 'false',
    on: { input: () => setReviewer(nameIn.value), change: () => { nameIn.value = setReviewer(nameIn.value); } } });
  return h('div', { class: 'rv-consent' },
    h('label', { class: 'check', for: cid }, box, h('span', null, RV.status?.consent_text || core.CONSENT_TEXT)),
    h('div', { class: 'field rv-name-field' }, h('label', { for: nid }, 'Name on my reviews'), nameIn));
}

// variant: 'inline' (Save and Cancel inside) or 'queue' (the footer of the queue saves)
function createPanel({ type, key, name, variant, afterDone, onCancel, onChange }) {
  const tk = core.typeKey(type, key), uid = nextId('rvp'), V = RV.vocab.verdicts;
  const entry = entryOf(tk);
  const draft = st.drafts.get(tk) || { verdict: entry ? entry.verdict : null, reasons: entry ? [...entry.reasons] : [] };
  st.drafts.set(tk, draft);
  let busy = false;

  const note = h('p', { class: 'rv-note small', role: 'status' });
  const radios = V.map((v, i) => {
    const input = h('input', { type: 'radio', name: `${uid}-v`, value: v.key, 'data-fkey': `rv:${tk}:v:${v.key}`, on: { change: () => { if (input.checked) pick(v.key); } } });
    const lab = h('label', { class: 'rv-v', 'data-v': v.key }, input,
      h('span', { class: 'rv-vb' }, rvIcon(v.key, 'rv-vi'), h('span', { class: 'rv-vt' }, v.label), h('kbd', { class: 'rv-key', 'aria-hidden': 'true' }, String(i + 1)), h('span', { class: 'rv-tick', 'aria-hidden': 'true' }, icon('check'))));
    return { input, lab, key: v.key };
  });
  const group = h('div', { class: 'rv-verdicts', role: 'radiogroup', 'aria-labelledby': `${uid}-q` }, radios.map((r) => r.lab));
  const chipsHost = h('div', { class: 'rv-chips', role: 'group', 'aria-labelledby': `${uid}-w` });
  const why = h('div', { class: 'rv-why', hidden: true }, h('p', { class: 'rv-label', id: `${uid}-w` }, `Why? Pick 1 to ${MAX_REASONS}.`), chipsHost);
  const saveBtn = h('button', { class: 'btn btn-primary btn-sm', type: 'button', on: { click: () => { save(); } } }, icon('check'), entry ? 'Save my change' : 'Save my view');
  const cancelBtn = h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => onCancel && onCancel() } }, 'Cancel');
  const actions = variant === 'inline' ? h('div', { class: 'rv-actions' }, saveBtn, cancelBtn) : null;
  const el = h('div', { class: `rv-panel rv-${variant}` }, h('p', { class: 'rv-label', id: `${uid}-q` }, 'Is this right?'), group, why, consentBlock(false), actions, note);

  const problem = () => core.reasonProblem(RV.vocab, draft.verdict, draft.reasons);
  function syncRadios() { radios.forEach((r) => { r.input.checked = r.key === draft.verdict; }); }
  function syncChips() {
    const full = draft.reasons.length >= MAX_REASONS;
    chipsHost.querySelectorAll('.rv-chip').forEach((b) => { const on = draft.reasons.includes(b.dataset.code); b.setAttribute('aria-pressed', String(on)); b.disabled = !on && full; });
  }
  function drawChips() {
    const v = V.find((x) => x.key === draft.verdict);
    why.hidden = !v || !v.reasons.length;
    if (v) why.dataset.v = v.key; else delete why.dataset.v;                                 // the chips take the colour of the answer
    if (!v) { mount(chipsHost); return; }
    mount(chipsHost, v.reasons.map((r, i) => h('button', { class: 'rv-chip', type: 'button', 'aria-pressed': 'false', 'data-code': r.code, 'data-fkey': `rv:${tk}:r:${r.code}`, on: { click: () => toggle(r.code) } },
      h('span', { class: 'rv-chip-ic', 'aria-hidden': 'true' }, icon('check')), variant === 'queue' ? h('kbd', { class: 'rv-key', 'aria-hidden': 'true' }, LETTERS[i]) : null, h('span', null, r.label))));
    syncChips();
  }
  function syncSave() {
    const p = draft.verdict ? problem() : '';
    if (!busy) note.textContent = p;
    saveBtn.disabled = busy || !draft.verdict || !!problem();
  }
  function pick(vk, o = {}) {
    if (!V.some((v) => v.key === vk) || busy) return;
    if (draft.verdict !== vk) { draft.verdict = vk; draft.reasons = []; }
    syncRadios(); drawChips(); syncSave();
    if (o.focus) radios.find((r) => r.key === vk).input.focus({ preventScroll: true });
    onChange && onChange();
  }
  function toggle(code) {
    if (busy) return;
    const at = draft.reasons.indexOf(code);
    if (at >= 0) draft.reasons.splice(at, 1); else if (draft.reasons.length < MAX_REASONS) draft.reasons.push(code);
    syncChips(); syncSave();
    onChange && onChange();
  }
  const toggleAt = (i) => { const r = V.find((x) => x.key === draft.verdict)?.reasons[i]; if (r) toggle(r.code); };
  async function save() {
    if (busy) return null;
    const p = problem();
    if (p) { note.textContent = p; return null; }
    busy = true; saveBtn.disabled = true; note.textContent = 'Saving…';
    let out = null;
    try { out = await submit(type, key, draft.verdict, draft.reasons); }
    catch (e) { busy = false; syncSave(); note.textContent = core.reviewErrorText(e); return null; }
    busy = false;
    st.drafts.delete(tk);
    note.textContent = '';
    afterSave(type, key, out);
    afterDone && afterDone(out);
    return out;
  }
  syncRadios(); drawChips(); syncSave();
  return {
    el, tk, pick, toggleAt, save,
    focusFirst() { (radios.find((r) => r.input.checked) || radios[0]).input.focus({ preventScroll: true }); },
    valid: () => !!draft.verdict && !problem(),
    dirty() { const e = entryOf(tk); return !e || e.verdict !== draft.verdict || e.reasons.length !== draft.reasons.length || e.reasons.some((c) => !draft.reasons.includes(c)); },
    get busy() { return busy; },
  };
}

/* ---------- the answer, as words ---------- */
function revealLine(type, e, fresh) {
  const said = core.engineSaid(type, e.agreement.level, e.agreement.conf), agree = core.agreementWords(e.agreement.agrees);
  return h('p', { class: `rv-reveal${fresh ? ' fresh' : ''}`, 'data-agree': String(e.agreement.agrees) },
    h('span', null, said), agree ? h('b', { class: 'rv-agree' }, ` ${agree}`) : null);
}
function answerBadge(e) {
  return h('span', { class: 'rv-badge', 'data-v': e.verdict }, rvIcon(e.verdict), h('span', null, `Your view: ${verdictWord(e.verdict)}`));
}

/* ---------- the control at the foot of a card ---------- */
const ctlOf = new WeakMap();
export function reviewControl(type, key, name, where = '') {
  if (!RV.enabled || !RV.vocab || key == null || key === '') return null;
  syncScope();
  if (st.controls.size > 400) for (const c of [...st.controls]) if (!c.el.isConnected) st.controls.delete(c);
  const tk = core.typeKey(type, key);
  const el = h('div', { class: 'rv no-print', 'data-rv': tk, 'data-rvtype': type });
  const label = `this ${TYPE_LABEL[type].toLowerCase()}: ${name}${where ? `, ${where}` : ''}`;          // with the messages and the people: two flags can have the same title (audit wave 4, PG-06)
  const ctl = { tk, el, panel: null, draw };
  ctlOf.set(el, ctl);
  st.controls.add(ctl);

  function openPanel(o = {}) {
    st.open.add(tk);
    if (o.fresh) st.drafts.delete(tk);
    draw();
    if (o.focus !== false) ctl.panel.focusFirst();
  }
  function closePanel(focusKey) {
    st.open.delete(tk); st.drafts.delete(tk);
    draw();
    byKey(el, `rv:${tk}:${focusKey}`)?.focus({ preventScroll: true });
  }
  function draw() {
    const e = entryOf(tk);
    if (st.open.has(tk)) {
      ctl.panel = createPanel({ type, key, name, variant: 'inline', onCancel: () => closePanel(e ? 'change' : 'open'), afterDone: () => closePanel('change') });
      mount(el, h('div', { class: 'rv-open', role: 'group', 'aria-label': `Your review of ${label}` }, ctl.panel.el));
      return;
    }
    ctl.panel = null;
    if (!e) {
      mount(el, h('div', { class: 'rv-bar' },
        h('button', { class: 'btn btn-sm rv-open-btn', type: 'button', 'aria-expanded': 'false', 'aria-keyshortcuts': '1 2 3 4', 'aria-label': `Review ${label}`, title: 'Click the card, then press 1 to 4 to answer with the keyboard.', 'data-fkey': `rv:${tk}:open`, on: { click: () => openPanel({ fresh: true }) } }, rvIcon('clipboard'), 'Review this'),
        h('span', { class: 'rv-ask muted small' }, 'Is this right? Say what you think.')));
      return;
    }
    mount(el, h('div', { class: 'rv-done', 'data-v': e.verdict },
      h('div', { class: 'rv-done-top' }, answerBadge(e),
        h('span', { class: 'rv-reasons small' }, core.reasonsText(RV.vocab, e.verdict, e.reasons)),
        h('button', { class: 'link-btn rv-change', type: 'button', 'aria-label': `Change my review of ${label}`, 'data-fkey': `rv:${tk}:change`, on: { click: () => openPanel({ fresh: true }) } }, 'Change')),
      revealLine(type, e, false),
      h('p', { class: 'rv-kept small muted' }, keptWords(e))));
  }
  draw();
  return el;
}
// The pattern cards are built in patterns.js. This adds the control to each of them once they exist (the card knows its pattern by the number in its id).
export function decoratePatterns(section) {
  if (!RV.enabled || !section) return section;
  section.querySelectorAll('article.pt-card').forEach((card) => {
    const id = String(card.id || '').replace(/^pattern-/, '');
    const p = core.findItem(S.result, 'pattern', id);
    const c = p ? reviewControl('pattern', core.patternRef(p), p.name || 'pattern', patternWhere(p)) : null;
    if (c) card.append(c);
  });
  return section;
}
// With a card focused (or something inside it), the keys 1 to 4 give the answer.
function onDocKey(e) {
  if (!RV.enabled || st.queue || st.teaching || e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
  const n = e.key.length === 1 ? Number(e.key) : 0;
  if (!(n >= 1 && n <= 4) || dialogOpen()) return;
  const t = e.target;
  if (!(t instanceof Element) || typingIn(t)) return;
  const card = t.closest('article');
  const host = t.closest('[data-rv]') || (card && card.querySelector(':scope > [data-rv]'));
  const ctl = host && ctlOf.get(host);
  if (!ctl) return;
  e.preventDefault();
  if (!st.open.has(ctl.tk)) { st.open.add(ctl.tk); st.drafts.delete(ctl.tk); ctl.draw(); }
  const v = RV.vocab.verdicts[n - 1];
  ctl.panel.pick(v.key, { focus: true });
}

/* ---------- the Review button in the results header ---------- */
export function reviewButton() {
  if (!RV.enabled || !RV.vocab || !S.result) return null;
  syncScope();
  const btn = h('button', { class: 'btn rv-start no-print', type: 'button', 'data-rv-open': '', 'data-fkey': 'rv:queue', title: 'Go through the flags, patterns and hints one by one and say if they are right', on: { click: (e) => openQueue(e.currentTarget) } });
  function draw() {
    const list = queueOf(S.result), done = list.filter((it) => entryOf(tkOf(it))).length;
    mount(btn, rvIcon('clipboard'), h('span', null, 'Review'), list.length ? h('span', { class: 'rv-count', 'aria-hidden': 'true' }, `${done}/${list.length}`) : null);
    btn.setAttribute('aria-label', list.length ? `Review, ${done} of ${list.length} done` : 'Review, nothing to review yet');
    btn.disabled = !list.length;
  }
  draw();
  const sub = () => { if (btn.isConnected) draw(); else st.subs.delete(sub); };
  st.subs.add(sub);
  return btn;
}

/* ---------- Review mode: the queue ---------- */
function openQueue(opener) {
  if (!RV.enabled || !RV.vocab || !S.result || st.queue) return;
  if (S.chat && S.chat.open) closeChat(false);
  hideToast();
  syncScope();
  const list = queueOf(S.result);
  if (!list.length) { toastQuiet('There is nothing to review yet.'); return; }
  const q = { opener, R: S.result, list, idx: 0, screen: 'item', skipped: new Set(), index: core.messageIndex(S.result), panel: null, parts: {} };
  q.idx = core.firstUnreviewed(list, (tk) => !!entryOf(tk));
  st.queue = q;
  empathyClose();                                                       // a window beside the page would lie behind the layer
  buildShell(q);
  lockPage(true, () => closeQueue());
  mount(rootEl(), q.root);
  document.addEventListener('keydown', onQueueKey);
  drawQueue(true);
}
function closeQueue(o = {}) {
  const q = st.queue;
  if (!q) return;
  document.removeEventListener('keydown', onQueueKey);
  st.queue = null;
  lockPage(false);
  mount(rootEl());
  const done = q.list.filter((it) => entryOf(tkOf(it))).length;
  notify();
  if (!o.quiet) {
    (q.opener && q.opener.isConnected ? q.opener : document.querySelector('[data-rv-open]'))?.focus({ preventScroll: true });
    announce(`Review closed. ${done} of ${q.list.length} items reviewed.`);
  }
}
function buildShell(q) {
  const p = q.parts;
  p.live = h('div', { class: 'sr-only', role: 'status', 'aria-live': 'polite' });
  p.count = h('span', { class: 'rvq-count', 'aria-hidden': 'true' });
  p.sub = h('span', { class: 'rvq-sub', 'aria-hidden': 'true' });
  p.fill = h('div');
  p.bar = h('div', { class: 'bar slim rvq-bar', role: 'progressbar', 'aria-label': 'Items reviewed', 'aria-valuemin': '0', 'aria-valuemax': '1', 'aria-valuenow': '0' }, p.fill);
  p.keep = h('div', { class: 'rvq-keepwrap' });
  p.main = h('div', { class: 'rvq-main', id: 'rvq-main' });
  p.foot = h('div', { class: 'rvq-foot' });
  const blindId = nextId('rvb'), orderId = nextId('rvo');
  const blind = h('input', { type: 'checkbox', id: blindId, checked: st.blind, on: { change: () => { st.blind = blind.checked; say(st.blind ? "The engine's strength and confidence are hidden until you answer." : "The engine's strength and confidence are shown."); drawQueue(false); } } });
  const order = h('select', { class: 'input', id: orderId, on: { change: () => { st.order = order.value; reorder(q); } } },
    core.ORDERS.map((o) => h('option', { value: o.key, selected: st.order === o.key }, o.label)));
  p.orderNote = h('p', { class: 'small muted rvq-ordernote' });
  const opts = h('details', { class: 'rvq-opts' },
    h('summary', null, icon('chevron'), 'More options'),
    h('div', { class: 'rvq-opts-in' },
      h('div', { class: 'field' }, h('label', { for: orderId }, 'Order'), order),
      p.orderNote,
      h('p', { class: 'small muted' }, 'The quotes come from your own chat on this computer. The grey messages are the ones just before a quote.')));
  const switchRow = h('label', { class: 'check rvq-blind', for: blindId }, blind, h('span', null, "Hide the engine's strength and confidence until I have given my view"));
  const tid = nextId('rvq-t');
  q.root = h('div', { class: 'rv-overlay', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': tid },
    h('div', { class: 'rvq' },
      h('header', { class: 'rvq-head' },
        h('div', { class: 'rvq-row' },
          h('h2', { id: tid }, 'Review'),
          h('p', { class: 'rvq-pos' }, p.count, p.sub),
          h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => showSummary(q) } }, icon('check'), 'Done')),
        layerNav((o) => closeQueue(o)), p.bar, switchRow, opts, p.live),
      h('div', { class: 'rvq-scroll', tabindex: '-1' }, p.keep, p.main),
      p.foot));
}
function reorder(q) {
  const cur = q.list[q.idx] && tkOf(q.list[q.idx]);
  q.list = queueOf(q.R);
  const at = cur ? q.list.findIndex((it) => tkOf(it) === cur) : -1;
  q.idx = at >= 0 ? at : 0;
  drawQueue(false);
}
// The AI finished while the queue was open: the page behind has the new results, so the queue follows them.
function ensureFresh(q) {
  if (!S.result || S.result === q.R) return;
  syncScope();
  const cur = q.list[q.idx] && tkOf(q.list[q.idx]);
  q.R = S.result; q.index = core.messageIndex(q.R);
  q.list = queueOf(q.R);
  const at = cur ? q.list.findIndex((it) => tkOf(it) === cur) : -1;
  q.idx = Math.max(0, Math.min(at >= 0 ? at : q.idx, q.list.length - 1));
  say('The AI finished, so the list was updated.');
}
// The "N reviewed" words and the bar at the top of the queue. Also drawn right after an answer is saved, so that they never lag one item behind.
function drawProgress(q) {
  const p = q.parts, total = q.list.length, done = q.list.filter((it) => entryOf(tkOf(it))).length;
  p.sub.textContent = ` · ${done} reviewed`;
  p.fill.style.setProperty('width', `${total ? Math.round((done / total) * 100) : 0}%`);
  p.bar.setAttribute('aria-valuemax', String(total)); p.bar.setAttribute('aria-valuenow', String(done)); p.bar.setAttribute('aria-valuetext', `${done} of ${total} items reviewed`);
}
function drawQueue(focus) {
  const q = st.queue;
  if (!q) return;
  ensureFresh(q);
  if (!q.list.length) { closeQueue(); return; }
  const p = q.parts, total = q.list.length;
  p.count.textContent = q.screen === 'item' ? `Item ${q.idx + 1} of ${total}` : 'Review summary';
  drawProgress(q);
  p.orderNote.textContent = st.blind && st.order === 'strongest' ? 'Strongest first can hint at what the engine thinks. Pick "In the order of the chat" to avoid that.' : '';
  mount(p.keep, keepBar());
  mount(p.main, q.screen === 'item' ? itemView(q) : summaryView(q));
  drawFooter(q);
  if (focus) {
    const head = p.main.querySelector('[data-rvq-head]');
    head?.focus({ preventScroll: false });
    p.main.parentElement.scrollTop = 0;
    if (q.screen === 'item') { const it = q.list[q.idx]; say(`Item ${q.idx + 1} of ${total}. ${TYPE_LABEL[it.type]}: ${it.name}.`); } else say(core.summaryText(core.tally(q.list.map((it) => entryOf(tkOf(it))).filter(Boolean))));
  }
}
function keepBar() {
  if (RV.status?.consent_given || !st.declined || !unsavedCount() || !st.scope.jobId || st.scope.gone) return null;
  const go = h('button', { class: 'btn btn-sm btn-primary', type: 'button', 'data-keepbtn': '', disabled: !st.tick, on: { click: () => keepAll() } }, 'Keep my reviews');
  return h('details', { class: 'rv-keep' },
    h('summary', null, icon('chevron'), h('span', null, h('b', null, 'Your answers are only on this page.'), ' Keep them on this computer?')),
    h('div', { class: 'rv-keep-in' }, h('p', { class: 'small' }, 'Keep them if you want Felixa to learn from them.'), consentBlock(true), go));
}

// The messages just before a quote, from the server when it has the chat (GET /api/review/context). Else the page uses the messages its own results hold.
const keyFor = (type, key) => { const names = core.keyCandidates(S.result, type, core.findItem(S.result, type, key)); return names[Math.min(st.form[type] || 0, names.length - 1)] || String(key); };
async function loadContext(q, it, host, local) {
  const sc = st.scope;
  if (!sc.jobId || sc.gone || st.noContext) return;
  const ck = `${sc.jobId}|${tkOf(it)}`;
  let got;
  if (ctxCache.has(ck)) got = ctxCache.get(ck);
  else {
    try { got = core.fromContext(await api.reviewContext(sc.jobId, it.type, keyFor(it.type, it.key)), local); ctxCache.set(ck, got); }
    catch (e) {
      got = null;
      if (e && e.status === 404 && /job/i.test(String(e.code))) sc.gone = true;
      else if (e && (e.code === 'http_404' || e.status === 405)) st.noContext = true;         // an older server has no such route
      if (e && e.status !== 0) ctxCache.set(ck, null);
    }
  }
  const now = st.queue === q ? q.list[q.idx] : null;
  if (!got || !now || tkOf(now) !== tkOf(it) || !host.isConnected) return;
  mount(host, quoteList(got.msgs.length ? got.msgs : local, got.ctx));
}
function quoteList(msgs, ctx) {
  const row = (m, c) => h('div', { class: `rvq-q${c ? ' ctx' : ''}${m.kind === 'withheld' || m.kind === 'pasted' ? ' withheld' : ''}` },
    h('span', { class: 'n' }, m.n != null ? `#${m.n}` : ''),
    h('div', { class: 'rvq-qm' }, m.who ? h('b', null, bdi(m.who)) : null, c ? h('span', { class: 'sr-only' }, ' (just before)') : null, h('p', null, c ? core.cutText(m.text, 200) : core.cutText(m.text || m.note || '', 400)),
      !c && m.note && m.text ? h('p', { class: 'small muted' }, m.note) : null));
  return h('div', { class: 'rvq-quotes', role: 'group', 'aria-label': 'The messages' },
    ctx.length ? h('div', { class: 'rvq-ctx', role: 'group', 'aria-label': 'The messages just before' }, ctx.map((m) => row(m, true))) : null,
    msgs.length ? msgs.map((m) => row(m, false)) : h('p', { class: 'muted' }, 'This item has no quotes to show.'));
}
function itemView(q) {
  const it = q.list[q.idx], tk = tkOf(it), item = it.item;
  const msgs = core.itemMessages(it.type, item), ctx = core.contextBefore(msgs, q.index, 2);
  const quotesHost = h('div', null, quoteList(msgs, ctx));
  loadContext(q, it, quotesHost, msgs);
  q.panel = createPanel({ type: it.type, key: it.key, name: it.name, variant: 'queue', afterDone: () => { q.fresh = tk; refreshEngine(q); drawProgress(q); drawFooter(q); q.engineHost.scrollIntoView({ block: 'nearest', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); }, onChange: () => drawFooter(q) });
  const engineHost = h('div', { class: 'rvq-engine' });
  q.engineHost = engineHost;
  refreshEngine(q);
  const who = core.itemPeopleParts(it.type, item).map((p) => (typeof p === 'string' ? p : bdi(p.name)));          // the words of the page, and each name in its own island (dom.js bdi)
  const lines = [];
  if (it.type === 'flag') {
    lines.push(h('div', null, h('p', { class: 'sub-h' }, 'What we noticed'), h('p', null, item.what_we_noticed || '')));
    if (item.behaviour?.shows) lines.push(h('div', null, h('p', { class: 'sub-h' }, 'What this flag looks like'), h('p', { class: 'muted' }, item.behaviour.shows)));
  } else if (it.type === 'pattern') {
    if (item.definition) lines.push(h('div', null, h('p', { class: 'sub-h' }, 'What this pattern is'), h('p', null, item.definition)));
  } else {
    lines.push(h('div', null, h('p', { class: 'sub-h' }, 'What we noticed'), h('p', null, item.what_we_noticed || '')));
  }
  const ce = it.type === 'pattern' ? (Array.isArray(item.counter_evidence) ? item.counter_evidence : []) : [];
  const other = it.type === 'hint' && item.counter_evidence ? h('div', { class: 'rvq-other' }, h('p', { class: 'sub-h' }, 'Also in these messages'), h('p', { class: 'muted' }, item.counter_evidence)) : null;
  const other2 = ce.length ? h('div', { class: 'rvq-other' }, h('p', { class: 'sub-h' }, 'Messages pointing the other way'), h('ul', null, ce.slice(0, 3).map((c) => h('li', null, `#${c.n} `, bdi(c.who), `: ${core.cutText(c.excerpt, 120)}`)))) : null;
  return h('article', { class: 'rvq-card', 'aria-labelledby': `rvq-h-${tk}` },
    h('div', { class: 'rvq-left' },
    h('div', { class: 'rvq-tophead' }, h('span', { class: 'tag' }, TYPE_LABEL[it.type]), q.skipped.has(tk) && !entryOf(tk) ? h('span', { class: 'tag' }, 'Skipped before') : null,
      item.in_context === false ? h('span', { class: 'tag' }, 'Outside the context you picked') : null, item.in_focus === false ? h('span', { class: 'tag' }, 'Outside your questions') : null),
    h('h3', { class: 'rvq-title', id: `rvq-h-${tk}`, tabindex: '-1', 'data-rvq-head': '' }, it.name),
    who.length ? h('p', { class: 'muted' }, who) : null,
    h('div', { class: 'rvq-facts' }, lines),
    h('div', null, h('p', { class: 'sub-h' }, 'The messages'), quotesHost),
    other, other2),
    h('aside', { class: 'rvq-right', 'aria-label': 'Your answer' }, engineHost, q.panel.el));
}
// Before the answer the strength and confidence are hidden (when the person asked for that). After it, they show, with whether you agree.
function refreshEngine(q) {
  const it = q.list[q.idx];
  if (!it || !q.engineHost) return;
  const tk = tkOf(it), e = entryOf(tk), info = core.engineInfo(it.type, it.item);
  if (e) mount(q.engineHost, h('div', { class: 'rvq-reveal-box' }, icon('eye'), revealLine(it.type, e, q.fresh === tk)));
  else if (st.blind) mount(q.engineHost, h('div', { class: 'rvq-reveal-box hidden' }, icon('eyeoff'), h('p', null, "The engine's strength and confidence are hidden until you answer.")));
  else mount(q.engineHost, h('div', { class: 'rvq-reveal-box' }, icon('eye'), h('p', null, core.engineSaid(it.type, info.level, info.conf))));
}
function summaryView(q) {
  const entries = q.list.map((it) => entryOf(tkOf(it))).filter(Boolean), t = core.tally(entries), left = q.list.length - entries.length;
  const sc = st.scope;
  const where = !t.total ? null : unsavedCount() ? (sc.gone ? 'Your answers are only on this page, because this run is gone.' : 'Some answers are only on this page. They are not kept.') : 'Your answers are kept on this computer. You can delete them any time.';
  return h('section', { class: 'rvq-sum', 'aria-labelledby': 'rvq-sum-h' },
    h('h3', { class: 'rvq-title', id: 'rvq-sum-h', tabindex: '-1', 'data-rvq-head': '' }, left ? 'Your review so far' : 'All items reviewed'),
    h('p', { class: 'rvq-sum-line' }, core.summaryText(t)),
    t.total ? summaryBar(t) : null,
    core.agreeSummary(t) ? h('p', null, core.agreeSummary(t)) : null,
    left ? h('p', { class: 'muted' }, `${plural(left, 'item')} not reviewed yet.`) : null,
    where ? h('p', { class: 'small muted' }, where) : null,
    h('div', { class: 'rvq-sum-actions' },
      h('button', { class: 'btn btn-primary', type: 'button', 'data-fkey': 'rvq:back', on: { click: () => closeQueue() } }, icon('arrow-left'), 'Back to results'),
      left ? h('button', { class: 'btn', type: 'button', on: { click: () => { q.screen = 'item'; q.idx = core.firstUnreviewed(q.list, (tk) => !!entryOf(tk)); drawQueue(true); } } }, icon('arrow-right'), 'Keep reviewing') : null,
      h('button', { class: 'btn', type: 'button', on: { click: () => { const o = q.opener; closeQueue({ quiet: true }); openTeaching(o); } } }, rvIcon('graph'), 'Review and teaching')));
}
function summaryBar(t) {
  const parts = core.VERDICTS.map((k) => ({ k, n: t[k] })).filter((x) => x.n);
  return h('div', { class: 'rvq-sumbar', role: 'img', 'aria-label': core.summaryText(t) },
    parts.map((x) => h('span', { class: 'rvq-sumseg', 'data-v': x.k, style: { flex: String(x.n) } }, rvIcon(x.k), h('b', null, String(x.n)), h('span', null, verdictWord(x.k)))));
}
function showSummary(q) { q.screen = 'summary'; drawQueue(true); }
function go(q, i) {
  q.fresh = null;
  if (i >= q.list.length) { showSummary(q); return; }
  q.screen = 'item'; q.idx = Math.max(0, i);
  drawQueue(true);
}
function drawFooter(q) {
  const f = q.parts.foot;
  if (q.screen !== 'item') { mount(f); f.hidden = true; return; }
  f.hidden = false;
  const it = q.list[q.idx], tk = tkOf(it), e = entryOf(tk), last = q.idx === q.list.length - 1;
  const dirty = q.panel.dirty(), valid = q.panel.valid(), busy = q.panel.busy;
  const back = h('button', { class: 'btn', type: 'button', disabled: q.idx === 0, 'data-fkey': 'rvq:back-item', on: { click: () => go(q, q.idx - 1) } }, icon('arrow-left'), 'Back');
  const skip = !e ? h('button', { class: 'btn', type: 'button', 'data-fkey': 'rvq:skip', on: { click: () => { q.skipped.add(tk); go(q, q.idx + 1); } } }, 'Skip') : null;
  const primary = !e || dirty
    ? h('button', { class: 'btn btn-primary', type: 'button', disabled: !valid || busy, 'data-fkey': 'rvq:save', on: { click: () => saveHere(q) } }, icon('check'), e ? 'Save my change' : 'Save my view')
    : h('button', { class: 'btn btn-primary', type: 'button', 'data-fkey': 'rvq:next', on: { click: () => go(q, q.idx + 1) } }, last ? 'Finish' : 'Next item', icon('arrow-right'));
  mount(f, back, skip, h('span', { class: 'rvq-keys small muted' }, 'Keys: 1 to 4 answer, A to F reasons, S save, arrows go on or back, Esc closes.'), primary);
}
async function saveHere(q) {
  const out = await q.panel.save();
  if (out) byKey(q.parts.foot, 'rvq:next')?.focus({ preventScroll: true });
}
function onQueueKey(e) {
  const q = st.queue;
  if (!q) return;
  if (e.key === 'Escape') { if (dialogOpen()) return; e.preventDefault(); closeQueue(); return; }
  if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || dialogOpen()) return;
  const t = e.target;
  if (typingIn(t) || q.screen !== 'item') return;
  const k = e.key, onRadio = t instanceof Element && t.matches('input[type="radio"]'), onButton = t instanceof Element && t.closest('button, summary, a, select');
  const it = q.list[q.idx], tk = tkOf(it), e0 = entryOf(tk);
  if (k.length === 1 && k >= '1' && k <= '4') { e.preventDefault(); q.panel.pick(RV.vocab.verdicts[Number(k) - 1].key); return; }
  if (k.length === 1 && /^[a-fA-F]$/.test(k)) { e.preventDefault(); q.panel.toggleAt(LETTERS.indexOf(k.toUpperCase())); return; }
  if (k === 's' || k === 'S') { e.preventDefault(); if (q.panel.valid() && (!e0 || q.panel.dirty())) saveHere(q); return; }
  if ((k === 'ArrowRight' || k === 'n' || k === 'N') && !onRadio) { e.preventDefault(); if (!e0) q.skipped.add(tk); go(q, q.idx + 1); return; }
  if ((k === 'ArrowLeft' || k === 'p' || k === 'P') && !onRadio) { e.preventDefault(); go(q, q.idx - 1); return; }
  if (k === 'Enter' && !onButton && !onRadio) { e.preventDefault(); if (!e0 || q.panel.dirty()) { if (q.panel.valid()) saveHere(q); } else go(q, q.idx + 1); }
}

/* ---------- Review and teaching (the page with the numbers) ---------- */
async function openTeaching(opener) {
  if (!RV.enabled || st.teaching) return;
  if (S.chat && S.chat.open) closeChat(false);
  hideToast();
  st.teaching = true;
  try {
    const m = await import('./review_admin.js');
    m.openTeaching({
      opener, root: rootEl(),
      onClose: () => { st.teaching = false; notify(); },
      onDeleted: () => { st.scope.entries.clear(); st.drafts.clear(); st.open.clear(); st.declined = false; st.tick = false; syncTick(); refreshStatus().then(() => notify()); },      // the file and its consent are gone: the box must be ticked again, never pre-ticked
      onDeletedOne: (id) => { for (const [tk, e] of [...st.scope.entries]) if (e.id === id) st.scope.entries.delete(tk); refreshStatus().then(() => notify()); },
    });
  } catch { st.teaching = false; toastQuiet('That page could not open. Please try again.'); }
}

/* ---------- start ---------- */
function paintHeader() {
  const btn = document.getElementById('btn-teach');
  if (!btn) return;
  btn.hidden = !RV.enabled;
  if (RV.enabled && !btn.dataset.wired) {
    btn.dataset.wired = '1';
    btn.firstElementChild?.replaceWith(rvIcon('clipboard'));
    btn.addEventListener('click', () => openTeaching(btn));
  }
}
function onReset() {
  closeQueue({ quiet: true });
  st.scope = freshScope(null); st.drafts.clear(); st.open.clear(); st.tick = false; st.declined = false; st.lastMap = null;
  hideToast();
  notify();
}
let started = false;
// Asks the server if review is on, and for the closed lists of words. If it is not on (an older server), nothing about review shows.
export async function initReview({ onReady } = {}) {
  if (started) return;
  started = true;
  if (!rootEl()) document.body.append(h('div', { id: 'review-root' }));
  try {
    const [status, vocab] = await Promise.all([api.reviewStatus(), api.reviewVocab().catch(() => null)]);
    const v = core.normaliseVocab(vocab) || core.normaliseVocab(core.DEFAULT_VOCAB);        // the server's lists when it gives them; the server still checks every answer
    RV.status = core.normaliseStatus(status);
    RV.vocab = v;
    RV.enabled = !!(RV.status.enabled && v);
    if (RV.enabled) syncName();
  } catch { RV.enabled = false; }
  paintHeader();
  document.addEventListener('keydown', onDocKey);
  document.addEventListener('ptb:reset', onReset);
  if (RV.enabled && onReady) onReady();
}
