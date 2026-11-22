// Teaching files from the Tracks and from Empathy, on the page: the tick on the Review step, and the section of the results where a person checks some of what the AI read and makes the teaching files.
// The masked messages are held by the server beside the run (in memory, up to an hour). This page holds only what the server sent it for the rows on the screen, and nothing of it is stored in the browser.
// The section is a <details> inside the tracks block, after its note: it is never a window and never locks the page. Text nodes only (h() from dom.js). No jargon in any sentence (wording.js).
import { h, mount, nextId, plural } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { api } from './api.js';
import { announce, toast } from './ui.js';
import { tickedTracks, aiTracksOn } from './categories.js';
import { rvIcon } from './review_kit.js';
import { TEACH_TICK, TEACH_CONSENT, TEACH_TITLE, TEACH_LEAD, TEACH_NOT_SURE_NOTE, TEACH_EXPORT, TEACH_FORGET, TEACH_FORGOT, TEACH_NONE, TEACH_MORE, TEACH_ANSWERS, teachAsk,
  TEACH_EMP_TAB, TEACH_EMP_LEAD, TEACH_EMP_NONE, TEACH_EMP_PICK, TEACH_EMP_REPLY, TEACH_EMP_SAMPLE, TEACH_EMP_GROUPS, TEACH_EMP_TAGS, teachAskEmp } from './wording.js';

export const PAGE = 10;                                                    // rows asked for at a time
export const EMP = '+empathy';                                             // the tab of the Empathy group (not a track key: a track is never called this)

/* ---------- the tick on the Review step (off at first, not remembered) ---------- */
// Only with an AI engine and a ticked track, on a server that has the AI Tracks pass.
export const canKeep = () => !!S.engine && S.engine.key !== 'rules' && tickedTracks().length > 0 && aiTracksOn();
export const teachPayload = () => (S.teach === true && canKeep() ? { teach_keep: true } : {});
export function teachTick() {
  if (!canKeep()) return null;
  const id = nextId('teach-keep');
  return h('label', { class: 'check teach-keep', for: id }, h('input', { type: 'checkbox', id, checked: S.teach === true, on: { change: (ev) => { S.teach = ev.target.checked; } } }), h('span', null, TEACH_TICK));
}

/* ---------- pure helpers (no page), so node can test them ---------- */
// The answers a row offers: a mark can be Right, Wrong or Not sure; a message the AI did not mark can be Added or Not sure.
export const answersFor = (row) => (row && row.marked ? ['right', 'wrong', 'not_sure'] : ['add', 'not_sure']);
export const answerWords = (key) => TEACH_ANSWERS[key] || '';
export function answerLabel(key, row, name) { return `${answerWords(key)}: ${teachAsk(name, !!(row && row.marked))}`; }
// What the server says about a track: "12 marks" and how many were checked.
export const marksWords = (t) => (t ? `${plural(Number(t.marks) || 0, 'mark')}, ${Number(t.checked && (t.checked.right + t.checked.wrong + t.checked.add + t.checked.not_sure) || 0)} checked` : '');
export const sectionVisible = (R, live) => !!(R && !live && R.tracks_read && R.tracks_read.by === 'ai' && S.jobId && S.teach === true && canKeep());
// The Empathy group: a row is one message with the tags the AI gave it. A tagged message can be Right, Wrong, Not sure, or have a tag Added that the AI missed; a message with no tag can be Not sure, or Added.
export const answersForEmp = (row) => (row && row.tagged ? ['right', 'wrong', 'add', 'not_sure'] : ['add', 'not_sure']);
export function answerLabelEmp(key, row) { return `${answerWords(key)}: ${teachAskEmp(!!(row && row.tagged))}`; }
export const tagName = (t) => (t && t.name) || TEACH_EMP_TAGS[t && t.key] || String((t && t.key) || '');
export const empWords = (e) => (e ? `${plural(Number(e.marks) || 0, 'tagged message')}, ${Number(e.checked && (e.checked.right + e.checked.wrong + e.checked.add + e.checked.not_sure) || 0)} checked` : '');
// The agreement lines of the Empathy group: one for each group with at least ten checked readings, in the server's words ("You agreed with 8 of 10 readings you checked.").
export function agreeLines(e) {
  const ag = (e && e.agreement) || {}, names = { ...TEACH_EMP_GROUPS, ...((e && e.group_names) || {}) };
  return ['care', 'failure', 'distress'].filter((g) => ag[g] && ag[g].text).map((g) => ({ group: g, name: names[g] || g, text: ag[g].text }));
}
export const errorWords = (e) => String((e && e.message) || 'That did not work. Try again.');

/* ---------- the section ---------- */
let ctl = null;                                                            // one section per run, kept when the results are drawn again
const sentence = (cls, text) => h('p', { class: cls }, text);

function build(jobId) {
  const st = { job: jobId, open: false, loaded: false, status: null, track: null, rows: new Map(), exportResult: null, guide: null, sample: null, busy: false, error: '' };
  const body = h('div', { class: 'teach-body' });
  const root = h('details', { class: 'teach-check no-print', 'data-teach': '' },
    h('summary', null, icon('sparkle'), h('span', null, TEACH_TITLE), h('span', { class: 'muted small' }, ' (optional)')), body);
  st.root = root; st.body = body;
  root.addEventListener('toggle', () => { st.open = root.open; if (root.open && !st.loaded) load(st); });
  return st;
}

async function load(st) {
  st.loaded = true; draw(st, h('p', { class: 'muted', role: 'status' }, 'Loading.'));
  try { st.status = await api.teachStatus(st.job); st.error = ''; } catch (e) { st.status = null; st.error = errorWords(e); }
  if (st.status && st.status.kept && !st.track) st.track = (st.status.tracks[0] || {}).key || (st.status.empathy ? EMP : null);
  if (st.track) await more(st, st.track, true);
  draw(st);
}

async function more(st, track, first = false) {
  const slot = st.rows.get(track) || { rows: [], total: 0, offset: 0, done: false }; st.rows.set(track, slot);
  if (slot.done || (first && slot.rows.length)) return;
  try {
    const r = track === EMP ? await api.teachEmpathyCheck(st.job, slot.offset, PAGE) : await api.teachCheck(st.job, track, slot.offset, PAGE);
    slot.rows.push(...r.rows); slot.total = r.total; slot.offset += PAGE; slot.done = slot.offset >= r.total;
  } catch (e) { st.error = errorWords(e); }
}

function draw(st, only) {
  if (only) { mount(st.body, only); return; }
  const s = st.status;
  if (!s || !s.kept) { mount(st.body, sentence('teach-note', st.error || (s && s.text) || 'Nothing was kept for this run.')); return; }
  const emp = st.track === EMP && s.empathy ? s.empathy : null;
  const name = emp ? TEACH_EMP_TAB : (s.tracks.find((t) => t.key === st.track) || {}).name || '';
  const rows = st.rows.get(st.track) || { rows: [], total: 0, done: true };
  const pick = async (key) => { st.track = key; await more(st, key, true); draw(st); };
  const tabs = h('div', { class: 'teach-tabs', role: 'group', 'aria-label': 'Track to check' },
    s.tracks.map((t) => h('button', { class: 'btn teach-tab', type: 'button', 'aria-pressed': String(t.key === st.track), on: { click: () => pick(t.key) } }, h('span', null, t.name), h('small', { class: 'muted' }, marksWords(t)))),
    s.empathy ? h('button', { class: 'btn teach-tab', type: 'button', 'data-tab': 'empathy', 'aria-pressed': String(st.track === EMP), on: { click: () => pick(EMP) } }, h('span', null, TEACH_EMP_TAB), h('small', { class: 'muted' }, empWords(s.empathy))) : null);
  const cur = s.tracks.find((t) => t.key === st.track);
  const agree = emp ? h('div', { class: 'teach-agrees' }, agreeLines(emp).map((x) => h('p', { class: 'teach-agree', role: 'status', 'data-group': x.group }, icon('check'), h('span', null, h('b', null, `${x.name}: `), x.text))))
    : (cur && cur.agreement ? h('p', { class: 'teach-agree', role: 'status' }, icon('check'), cur.agreement.text) : null);
  mount(st.body,
    sentence('muted small', `${s.teacher_text || ''} ${plural(s.messages, 'message')} kept in memory.`.trim()),
    sentence('muted', TEACH_LEAD), emp ? sentence('muted small', TEACH_EMP_LEAD) : null, sentence('muted small', TEACH_NOT_SURE_NOTE),
    st.error ? h('p', { class: 'teach-note', role: 'alert' }, st.error) : null,
    tabs,
    agree,
    h('ul', { class: 'teach-rows', 'aria-label': `Messages to check for ${name}` }, rows.rows.length ? rows.rows.map((r) => (emp ? empRowView(st, r) : rowView(st, r, name))) : [h('li', { class: 'muted' }, emp ? TEACH_EMP_NONE : TEACH_NONE)]),
    rows.done ? null : h('button', { class: 'btn teach-more', type: 'button', on: { click: async () => { await more(st, st.track); draw(st); } } }, TEACH_MORE),
    exportView(st, s));
}

function rowView(st, r, name) {
  const buttons = answersFor(r).map((k) => {
    const b = h('button', { class: 'btn teach-ans', type: 'button', 'data-answer': k, 'aria-pressed': String(r.answer === k), 'aria-label': answerLabel(k, r, name), on: { click: () => answer(st, r, k) } }, k === 'add' ? icon('plus') : rvIcon(k), answerWords(k));
    return b;
  });
  const li = h('li', { class: 'teach-row', 'data-n': String(r.n), 'data-marked': String(!!r.marked) },
    h('p', { class: 'teach-ask' }, teachAsk(name, r.marked)),
    h('div', { class: 'teach-lines' }, (r.before || []).map((x) => h('p', { class: 'teach-line before' }, h('span', { class: 'who' }, x.who), ' ', x.text)), h('p', { class: 'teach-line this' }, h('span', { class: 'who' }, r.who), ' ', h('b', null, r.text))),
    h('div', { class: 'teach-answers', role: 'group', 'aria-label': 'Your answer' }, buttons),
    r.answer && r.strength ? h('p', { class: 'teach-strength small muted' }, `The AI called this mark ${r.strength}.`) : null);
  return li;
}

async function answer(st, r, k) {
  const next = r.answer === k ? null : k;                                  // a second press takes the answer back
  try {
    const res = await api.teachAnswer({ job_id: st.job, track: st.track, n: r.n, answer: next });
    r.answer = next; r.strength = next ? res.strength : undefined; st.status = { ...st.status, tracks: res.tracks, checked: res.checked }; st.error = '';
    announce(next ? `${answerWords(next)}. ${res.checked} checked.` : 'Answer taken back.');
  } catch (e) { st.error = errorWords(e); }
  const at = st.body.querySelector(`[data-n="${r.n}"] [data-answer="${k}"]`), had = at && document.activeElement === at;
  draw(st);
  if (had) { const again = st.body.querySelector(`[data-n="${r.n}"] [data-answer="${k}"]`); if (again) again.focus({ preventScroll: true }); }
}

// One Empathy row: the masked lines (two before, then the message), the tags the AI gave it as chips with the owner's names, and the answers. Add on a message with no tag opens the ten tags to pick the one that was missed.
function empRowView(st, r) {
  const picking = r.answer === 'add' || !!r.picking, tags = (st.status.empathy.tags || Object.entries(TEACH_EMP_TAGS).map(([key, name]) => ({ key, name })));
  const buttons = answersForEmp(r).map((k) => h('button', { class: 'btn teach-ans', type: 'button', 'data-answer': k, 'aria-pressed': String(r.answer === k), 'aria-label': answerLabelEmp(k, r),
    ...(k === 'add' ? { 'aria-expanded': String(picking) } : {}), on: { click: () => empAnswer(st, r, k) } }, k === 'add' ? icon('plus') : rvIcon(k), answerWords(k)));
  const chips = r.tagged ? h('ul', { class: 'teach-chips', 'aria-label': 'Tags the AI gave this message' }, (r.tags || []).map((t) => h('li', { class: 'teach-chip', 'data-tag': t.key }, tagName(t)))) : null;
  const have = new Set((r.tags || []).map((t) => t.key));                    // a tag the AI gave is not offered again
  const picker = picking ? h('div', { class: 'teach-picker', role: 'group', 'aria-label': TEACH_EMP_PICK }, h('p', { class: 'small' }, TEACH_EMP_PICK),
    h('div', { class: 'teach-picks' }, tags.filter((t) => !have.has(t.key)).map((t) => h('button', { class: 'btn teach-pick', type: 'button', 'data-pick': t.key, 'aria-pressed': String(r.answer === 'add' && r.added === t.key), on: { click: () => empAnswer(st, r, 'add', t.key) } }, tagName(t))))) : null;
  const reply = r.reply ? h('div', { class: 'teach-reply' }, h('p', { class: 'small muted' }, TEACH_EMP_REPLY), h('p', { class: 'teach-line' }, h('span', { class: 'who' }, r.reply.who), ' ', r.reply.text),
    (r.reply.tags || []).length ? h('ul', { class: 'teach-chips', 'aria-label': 'Tags the AI gave the reply' }, r.reply.tags.map((t) => h('li', { class: 'teach-chip', 'data-tag': t.key }, tagName(t)))) : null) : null;
  return h('li', { class: 'teach-row', 'data-n': String(r.n), 'data-marked': String(!!r.tagged), 'data-kind': 'empathy' },
    h('p', { class: 'teach-ask' }, teachAskEmp(r.tagged)),
    h('div', { class: 'teach-lines' }, (r.before || []).map((x) => h('p', { class: 'teach-line before' }, h('span', { class: 'who' }, x.who), ' ', x.text)), h('p', { class: 'teach-line this' }, h('span', { class: 'who' }, r.who), ' ', h('b', null, r.text))),
    chips, reply,
    h('div', { class: 'teach-answers', role: 'group', 'aria-label': 'Your answer' }, buttons), picker);
}

async function empAnswer(st, r, k, tag) {
  const had = document.activeElement, mine = had && st.body.contains(had) ? { a: had.dataset.answer, p: had.dataset.pick } : null;
  if (k === 'add' && !tag) {                                                // the Add button: a second press takes the answer back; the first opens the ten tags
    if (r.answer === 'add') tag = undefined;
    else { r.picking = !r.picking; draw(st); refocus(st, r.n, mine); return; }
  }
  const next = k === 'add' && tag ? (r.answer === 'add' && r.added === tag ? null : 'add') : (r.answer === k ? null : k);       // a second press takes the answer back
  try {
    const res = await api.teachEmpathyAnswer({ job_id: st.job, n: r.n, answer: next, ...(next === 'add' ? { tag } : {}) });
    r.answer = next; r.added = next === 'add' ? tag : undefined; if (next) r.picking = false; st.status = { ...st.status, empathy: res.empathy, checked: res.checked }; st.error = '';
    announce(next ? `${answerWords(next)}. ${res.checked} checked.` : 'Answer taken back.');
  } catch (e) { st.error = errorWords(e); }
  draw(st); refocus(st, r.n, mine);
}

function refocus(st, n, mine) {
  if (!mine) return;
  const at = st.body.querySelector(`[data-n="${n}"] ${mine.p ? `[data-pick="${mine.p}"]` : `[data-answer="${mine.a}"]`}`) || st.body.querySelector(`[data-n="${n}"] [data-answer="${mine.a || 'add'}"]`);
  if (at) at.focus({ preventScroll: true });
}

function exportView(st, s) {
  const id = nextId('teach-ok'), result = st.exportResult;
  const ok = h('input', { type: 'checkbox', id, checked: !!st.consent, on: { change: () => { st.consent = ok.checked; go.disabled = !(ok.checked && s.can_teach) || st.busy; } } });
  const go = h('button', { class: 'btn btn-primary teach-go', type: 'button', disabled: !(st.consent && s.can_teach) || st.busy, on: { click: () => makeFiles(st) } }, icon('download'), TEACH_EXPORT);
  const sample = h('details', { class: 'teach-sample', on: { toggle: (ev) => { if (ev.target.open && !st.sample) loadSample(st); } } }, h('summary', null, 'A sample of what will be written'),
    st.sample ? sampleView(st.sample, st.sampleEmp || []) : h('p', { class: 'muted small' }, 'Open this to see up to three windows.'));
  return h('div', { class: 'teach-export' },
    h('h3', null, 'Make the teaching files'),
    s.refusal ? h('p', { class: 'teach-note', role: 'status' }, s.refusal.text) : null,
    sample,
    h('label', { class: 'check teach-consent', for: id }, ok, h('span', null, s.consent_text || TEACH_CONSENT)),
    h('div', { class: 'teach-actions' }, go, h('button', { class: 'btn', type: 'button', on: { click: () => forget(st) } }, icon('trash'), TEACH_FORGET)),
    result ? resultView(st, result) : null);
}

function sampleView(list, empathy = []) {
  const one = (w) => h('div', { class: 'teach-sample-win' }, h('pre', { class: 'mono' }, w.lines.map((x) => `[${x.n}] ${x.who}: ${x.text}`).join('\n')), h('p', { class: 'small muted' }, 'The answer that goes with it:'), h('pre', { class: 'mono' }, w.answer));
  return h('div', { class: 'teach-samples' }, list.map(one), empathy.length ? h('p', { class: 'small', 'data-sample': 'empathy' }, TEACH_EMP_SAMPLE) : null, empathy.map(one));
}

async function loadSample(st) {
  try { const r = await api.teachSample(st.job); st.sample = r.windows; st.sampleEmp = r.empathy || []; st.error = ''; } catch (e) { st.error = errorWords(e); }
  draw(st);
  const d = st.body.querySelector('.teach-sample'); if (d) d.open = true;
}

// The warning for a small number of windows: one line for each task that has few (when the files hold two tasks), else the one line for all of them.
export const fewLines = (r) => (r && r.few_by_task && Object.keys(r.few_by_task).length ? Object.values(r.few_by_task) : r && r.few ? [r.few] : []);

function resultView(st, r) {
  return h('div', { class: 'teach-result', role: 'status' },
    h('p', null, icon('check'), r.text), ...fewLines(r).map((t) => h('p', { class: 'teach-note' }, t)),
    h('dl', { class: 'small' }, h('div', null, h('dt', null, 'Folder'), h('dd', { class: 'mono' }, r.folder)), h('div', null, h('dt', null, 'Files'), h('dd', { class: 'mono' }, (r.files || []).join(', ')))),
    h('p', { class: 'small muted' }, r.statement || ''),
    h('details', { class: 'teach-guide', on: { toggle: (ev) => { if (ev.target.open && !st.guide) loadGuide(st); } } }, h('summary', null, 'How to teach the local AI'), st.guide ? guideView(st.guide) : h('p', { class: 'muted small' }, 'Loading.')));
}

async function loadGuide(st) {
  try { st.guide = await api.teachGuide(); } catch (e) { st.error = errorWords(e); }
  draw(st);
  const d = st.body.querySelector('.teach-guide'); if (d) d.open = true;
}

function guideView(g) {
  return h('div', { class: 'teach-howto' }, h('p', null, g.intro), h('p', { class: 'teach-note' }, g.not_run),
    h('ol', null, g.steps.map((x) => h('li', null, h('b', null, x.title), h('p', null, x.text), x.command ? h('pre', { class: 'mono' }, x.command) : null))),
    h('ul', { class: 'small' }, g.limits.map((x) => h('li', null, x))));
}

async function makeFiles(st) {
  st.busy = true; draw(st);
  try { st.exportResult = await api.teachExport({ job_id: st.job, consent: true }); st.error = ''; announce('The teaching files were made.'); toast('Teaching files made', true); }
  catch (e) { st.error = errorWords(e); announce(st.error); }
  st.busy = false; draw(st);
}

async function forget(st) {
  try { await api.teachForget(st.job); st.status = { kept: false, text: TEACH_FORGOT }; st.rows.clear(); st.exportResult = null; st.error = ''; announce(TEACH_FORGOT); }
  catch (e) { st.error = errorWords(e); }
  draw(st);
}

// The section for the results page: null when the run did not keep anything (no tick, the word rules, the first look). The same element is returned each time for one run, so it keeps its place when the page is drawn again.
export function teachSection(R, live) {
  if (!sectionVisible(R, live)) return null;
  if (!ctl || ctl.job !== S.jobId) ctl = build(S.jobId);
  return ctl.root;
}
export function resetTeach() { ctl = null; }
