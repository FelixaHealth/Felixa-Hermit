// Review and teaching: the page with the numbers. How often the reviewer and the engine agree, item by item, why the engine was wrong, where it is weakest,
// what the review file keeps, and how to teach a local AI with the reviews. There is no login: "admin" here means the person using this computer.
// Everything comes from the local review file through /api/review/*. Nothing on this page is sent anywhere else.
// It opens as a full-screen layer, like the review queue (the page behind cannot be reached, Esc closes, focus goes back to the button that opened it).
import { h, mount, nextId, plural } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { api } from './api.js';
import { confirmDialog } from './ui.js';
import * as core from './review_core.js';
import { RV, VERDICTS, VERDICT_LABEL } from './review_core.js';
import { rvIcon, lockPage, layerNav, dialogOpen, toastQuiet, getReviewer, setReviewer, nameIsKept } from './review_kit.js';
import { empathyClose } from './empathy_hook.js';
import { exchangesSection, focusExchange } from './review_exchanges.js';
import { labelsSection, focusLabels } from './review_labels.js';

const SHOWN = 10;                         // items listed before "Show all"
const KEPT_PAGE = 20;                     // kept reviews listed at a time
const POLL_MS = 1500;
const A = {
  open: false, ctx: null, root: null, parts: {}, filter: { engine: '', version: '' }, stats: null, status: null, guide: null, howOpen: false,
  exp: null, expBusy: false, ev: null, evBusy: false, aiTick: false, showAll: false, token: 0, timer: null, damaged: false,
  kept: { open: false, loaded: false, busy: false, total: 0, reviews: [], error: '' },
};

function say(text) {
  const l = document.getElementById('rv-admin-live');
  if (l) { l.textContent = ''; setTimeout(() => { l.textContent = text; }, 30); }
}
// "Evaluate against my reviews" can send the held-back masked quotes to the cloud engine the person picked, but only after a tick (drawTeach). So "stays on this computer" and "nothing is sent" carry that one exception when such an
// engine is picked, and say it plainly. With word rules or Ollama there is nothing to add: nothing leaves the computer.
const cloudEngine = () => !!S.engine && S.engine.key !== 'rules' && S.engine.key !== 'ollama';
const STAYS = () => (cloudEngine() ? 'Everything on this page stays on this computer, unless you tick the box under Evaluate.' : 'Everything on this page stays on this computer.');
const NOT_SENT = () => (cloudEngine() ? 'Nothing is sent anywhere by Felixa, unless you tick the box under Evaluate.' : 'Nothing is sent anywhere by Felixa.');
const verdictWord = (k) => core.verdictInfo(RV.vocab, k)?.label || VERDICT_LABEL[k] || k;
const cap = (t) => (t ? t.charAt(0).toUpperCase() + t.slice(1) : t);
// The server's own plain sentence when it sent one, else ours.
const serverText = (e, fallback) => { const m = e && e.data && typeof e.data.message === 'string' ? e.data.message : ''; return m && m.length <= 300 ? m : fallback; };

/* ---------- open and close ---------- */
export function openTeaching(ctx) {
  if (A.open) return;
  Object.assign(A, { open: true, ctx: ctx || {}, exp: null, ev: null, expBusy: false, evBusy: false, showAll: false, aiTick: false, howOpen: false, damaged: false, kept: { open: false, loaded: false, busy: false, total: 0, reviews: [], error: '' } });
  build();
  empathyClose();                                                       // a window beside the page would lie behind the layer
  lockPage(true, () => closeTeaching());
  mount(A.ctx.root || document.getElementById('review-root'), A.root);
  document.addEventListener('keydown', onKey);
  A.parts.title.focus({ preventScroll: true });
  mount(A.parts.exch, S.result ? exchangesSection(S.result) : null);
  mount(A.parts.labels, S.result ? labelsSection(S.result) : null);
  if (!focusLabels(A.parts.labels)) focusExchange(A.parts.exch);
  say('Review and teaching opened.');
  load();
}
function closeTeaching() {
  if (!A.open) return;
  A.open = false; A.token++;
  clearTimeout(A.timer);
  document.removeEventListener('keydown', onKey);
  lockPage(false);
  mount(A.ctx.root || document.getElementById('review-root'));
  const from = S.reviewFrom && S.reviewFrom.isConnected && S.reviewFrom.getClientRects().length ? S.reviewFrom : null; S.reviewFrom = null;            // the button on a page that asked for one item (the Disagreement tab)
  const o = A.ctx.opener;
  const back = from || (o && o.isConnected ? o : document.getElementById('btn-teach'));
  (back && back.getClientRects().length ? back : document.getElementById('btn-settings'))?.focus({ preventScroll: true });          // the button now lives in the Settings menu, which is closed: the focus goes to the gear

  A.ctx.onClose && A.ctx.onClose();
}
function onKey(e) {
  if (e.key === 'Escape' && !dialogOpen() && !e.defaultPrevented) { e.preventDefault(); closeTeaching(); }
}

/* ---------- the shell ---------- */
function build() {
  const p = A.parts = {};
  const tid = nextId('rva-t');
  p.title = h('h2', { id: tid, tabindex: '-1' }, 'Review and teaching');
  p.live = h('div', { id: 'rv-admin-live', class: 'sr-only', role: 'status', 'aria-live': 'polite' });
  p.where = h('p', { class: 'small muted rva-where' });
  for (const k of ['msg', 'exch', 'labels', 'summary', 'filters', 'items', 'reasons', 'weakest', 'teach', 'kept', 'keep']) p[k] = h('div', { class: 'rva-part', 'data-part': k });
  A.root = h('div', { class: 'rv-overlay', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': tid },
    h('div', { class: 'rvq rva' },
      h('header', { class: 'rvq-head rva-head' },
        h('div', { class: 'rvq-row' }, p.title, h('span', { class: 'rva-spacer' }), h('button', { class: 'btn btn-sm', type: 'button', 'data-fkey': 'rva:close', on: { click: closeTeaching } }, icon('x'), 'Close')), layerNav(() => closeTeaching()), p.live),
      h('div', { class: 'rvq-scroll rva-scroll', tabindex: '-1' }, h('div', { class: 'rva-body' },
        h('div', { class: 'rva-intro' }, h('p', { class: 'small muted' }, `No login here. "Admin" means the person using this computer. ${STAYS()}`), p.where),
        p.msg, p.exch, p.labels, p.summary, p.filters, p.items, p.reasons, p.weakest, p.teach, p.kept, p.keep))));
}

/* ---------- loading the numbers ---------- */
async function load() {
  const token = ++A.token, p = A.parts;
  mount(p.msg, h('p', { class: 'rva-loading muted', role: 'status' }, h('span', { class: 'spinner-inline', 'aria-hidden': 'true' }), 'Loading your reviews…'));
  try {
    const [status, raw, guide] = await Promise.all([api.reviewStatus().catch(() => null), api.reviewStats(A.filter), A.guide ? Promise.resolve(null) : api.reviewGuide().catch(() => null)]);
    if (token !== A.token || !A.open) return;
    if (status) RV.status = { ...RV.status, ...core.normaliseStatus(status), enabled: true };
    A.status = RV.status;
    if (!A.guide) A.guide = core.normaliseGuide(guide) || core.FALLBACK_GUIDE;
    A.stats = core.normaliseStats(raw);
    A.damaged = false;
    mount(p.msg);
    draw();
    say(A.stats.total ? `${plural(A.stats.total, 'review')} loaded.` : 'No reviews are kept yet.');
  } catch (e) {
    if (token !== A.token || !A.open) return;
    mount(p.msg, h('div', { class: 'callout error', role: 'alert' }, icon('alert'), h('div', null,
      h('h3', null, 'We could not load your reviews'),
      h('p', null, serverText(e, core.reviewErrorText(e))),
      h('div', { class: 'actions' }, h('button', { class: 'btn btn-sm', type: 'button', on: { click: load } }, icon('refresh'), 'Try again')))));
    if (e && e.code === 'review_file_unreadable') {                             // the page says "You can remove it with Delete all my reviews": so that button has to be here, whatever else did not load
      A.damaged = true; A.status = A.status || RV.status;
      mount(p.where, icon('alert'), ` ${A.status && A.status.problem ? A.status.problem : 'The review file could not be used.'}`);
      drawKeep({ total: 0 });
    }
  }
}

function draw() {
  const p = A.parts, s = A.stats, st = A.status || {};
  const place = st.path || core.folderText(st.folder);
  mount(p.where, st.problem ? [icon('alert'), ` ${st.problem}`]
    : st.storage_text ? [icon('lock'), ` ${st.storage_text}`]
      : place ? [icon('lock'), ' Your reviews are kept in one file on this computer: ', h('span', { class: 'mono' }, place), '. The file is not sent anywhere.'] : null);
  drawSummary(s); drawFilters(s); drawItems(s); drawReasons(s); drawWeakest(s); drawTeach(s); drawKept(s); drawKeep(s);
}

const section = (id, title, ...kids) => h('section', { class: 'rva-card', 'aria-labelledby': id }, h('h3', { id }, title), ...kids);
const tile = (k, v, sub, node) => h('div', { class: 'stat rva-tile' }, h('div', { class: 'k' }, node || null, k), h('div', { class: 'v' }, v), sub ? h('div', { class: 'sub' }, sub) : null);

/* ---------- 1. the totals ---------- */
function drawSummary(s) {
  const p = A.parts, id = nextId('rva-h'), filtered = !!(A.filter.engine || A.filter.version);
  if (!s.total && !filtered) {
    mount(p.summary, section(id, 'No reviews are kept yet',
      h('p', { class: 'muted' }, 'Open your results and press Review. Say if a flag, a hint or a pattern is right. Tick the box to keep your answers on this computer. They show up here.'),
      A.status && !A.status.consent_given ? h('p', { class: 'small muted' }, 'You have not chosen to keep reviews yet.') : null,
      h('div', { class: 'rva-actions' }, h('button', { class: 'btn btn-primary', type: 'button', on: { click: closeTeaching } }, icon('arrow-left'), 'Back to the results'))));
    return;
  }
  const big = [
    tile('Reviews', s.total.toLocaleString(), s.counts.not_sure ? `${s.decided.toLocaleString()} with an answer, ${s.counts.not_sure.toLocaleString()} not sure` : 'all with an answer'),
    tile('You and the engine agree', core.pctText(s.rate), s.rate === null ? 'Not enough answers yet' : 'of the time'),
  ];
  const four = VERDICTS.map((k) => tile(verdictWord(k), String(s.counts[k]), null, h('span', { class: 'rva-tile-ic', 'data-v': k }, rvIcon(k))));
  mount(p.summary, section(id, 'How often you and the engine agree',
    !s.total ? h('p', { class: 'muted' }, 'No reviews match this engine and version. Pick "All engines" and "All versions" to see everything.') : null,
    h('div', { class: 'rva-tiles two' }, big), h('div', { class: 'rva-tiles four' }, four),
    s.caution ? h('p', { class: 'rva-caution', role: 'note' }, icon('alert'), h('span', null, cap(s.caution), '.')) : null,
    h('p', { class: 'small muted' }, s.how)));
}

/* ---------- 2. the filter ---------- */
function drawFilters(s) {
  const p = A.parts, f = p.filters;
  if (!s.engines.length && !s.versions.length) { mount(f); return; }
  let eng = f.querySelector('select[data-f="engine"]'), ver = f.querySelector('select[data-f="version"]');
  if (!eng) {
    const ei = nextId('rva-e'), vi = nextId('rva-v');
    eng = h('select', { class: 'input', id: ei, 'data-f': 'engine', on: { change: () => { A.filter.engine = eng.value; A.exp = null; A.ev = null; load(); } } });
    ver = h('select', { class: 'input', id: vi, 'data-f': 'version', on: { change: () => { A.filter.version = ver.value; A.exp = null; A.ev = null; load(); } } });
    mount(f, h('div', { class: 'rva-filterbox', role: 'group', 'aria-label': 'Show only some reviews' },
      h('div', { class: 'field' }, h('label', { for: ei }, 'Engine'), eng), h('div', { class: 'field' }, h('label', { for: vi }, 'Version'), ver),
      h('p', { class: 'small muted' }, 'Pick one engine or version to see how it did on its own.')));
  }
  mount(eng, h('option', { value: '' }, 'All engines'), s.engines.map((e) => h('option', { value: e.key }, `${e.label} (${e.n})`)));
  mount(ver, h('option', { value: '' }, 'All versions'), s.versions.map((v) => h('option', { value: v.key }, `${v.label} (${v.n})`)));
  eng.value = A.filter.engine; ver.value = A.filter.version;
}

/* ---------- 3. the bars: one per flag, pattern or hint kind ---------- */
function legend() {
  return h('ul', { class: 'rva-legend', 'aria-label': 'What the colours and shapes mean' }, VERDICTS.map((k) => h('li', { 'data-v': k }, rvIcon(k), verdictWord(k))));
}
function itemRow(x) {
  const shares = core.rowShares(x), c = core.rowCounts(x);
  const bar = h('div', { class: 'rva-bar', 'aria-hidden': 'true' }, shares.filter((q) => q.n).map((q) => h('span', { class: 'rva-seg', 'data-v': q.key, style: { flex: String(q.n) } }, q.pct >= 14 ? h('b', null, String(q.n)) : null)));
  const agree = x.rate === null ? 'Not enough answers to say how often you agree.' : `You and the engine agree ${core.pctText(x.rate)} of the time.`;
  return h('li', { class: 'rva-row' },
    h('div', { class: 'rva-row-top' }, h('b', null, x.name), h('span', { class: 'tag' }, core.TYPE_LABEL[x.type] || x.type), h('span', { class: 'small muted rva-n' }, plural(c.n, 'review'))),
    bar,
    h('p', { class: 'small rva-text' }, `${core.rowText(x)}. ${agree}`),
    x.caution ? h('p', { class: 'small rva-caution-line' }, icon('alert'), cap(x.caution), '.') : null);
}
function drawItems(s) {
  const p = A.parts;
  if (!s.items.length) { mount(p.items); return; }
  const id = nextId('rva-h'), list = A.showAll ? s.items : s.items.slice(0, SHOWN), more = s.items.length - list.length;
  const toggle = (all) => () => { A.showAll = all; drawItems(A.stats); document.querySelector('[data-fkey="rva:more"]')?.focus({ preventScroll: true }); };
  mount(p.items, section(id, 'Item by item',
    h('p', { class: 'muted small' }, 'Each bar shows how your answers split for one kind of flag, pattern or hint. The numbers under it say the same in words.'),
    legend(),
    h('ul', { class: 'rva-list' }, list.map(itemRow)),
    more > 0 ? h('button', { class: 'btn btn-sm', type: 'button', 'data-fkey': 'rva:more', on: { click: toggle(true) } }, `Show all ${s.items.length}`)
      : (A.showAll && s.items.length > SHOWN ? h('button', { class: 'btn btn-sm', type: 'button', 'data-fkey': 'rva:more', on: { click: toggle(false) } }, `Show the first ${SHOWN}`) : null)));
}

/* ---------- 4. why the engine was wrong ---------- */
function reasonList(list, intro) {
  const max = Math.max(1, ...list.map((r) => r.n));
  return h('div', { class: 'rva-why' }, h('p', { class: 'small muted' }, intro),
    h('ul', { class: 'rva-reasons' }, list.slice(0, 6).map((r) => h('li', null,
      h('span', { class: 'rva-r-label' }, r.label), h('span', { class: 'rva-r-bar', 'aria-hidden': 'true' }, h('i', { style: { width: `${Math.max(6, Math.round((r.n / max) * 100))}%` } })), h('span', { class: 'rva-r-n small' }, plural(r.n, 'time'))))));
}
function drawReasons(s) {
  const p = A.parts;
  if (!s.total) { mount(p.reasons); return; }
  const id = nextId('rva-h');
  mount(p.reasons, section(id, 'Why the engine was wrong',
    s.wrongReasons.length ? reasonList(s.wrongReasons, 'The reasons you gave most often when you said Wrong.') : h('p', { class: 'muted' }, s.counts.wrong ? 'You said Wrong, but gave no reasons.' : 'You have not said Wrong yet.'),
    s.partlyReasons.length ? reasonList(s.partlyReasons, 'The reasons you gave most often when you said Partly right.') : null));
}

/* ---------- 5. where the engine is weakest ---------- */
function drawWeakest(s) {
  const p = A.parts;
  if (!s.total) { mount(p.weakest); return; }
  const id = nextId('rva-h');
  mount(p.weakest, section(id, 'Where the engine is weakest',
    h('p', { class: 'muted small' }, `Only items with at least ${core.WEAK_MIN} answers count here. Not sure answers are left out.`),
    s.weakest.length ? h('ol', { class: 'rva-weak' }, s.weakest.map((w) => h('li', null, h('span', null, w.text), w.caution ? h('span', { class: 'rva-caution-line small' }, icon('alert'), cap(w.caution), '.') : null)))
      : h('p', { class: 'muted' }, 'Nothing to show yet. An item needs at least 5 answers that are not Not sure.')));
}

/* ---------- 6. teaching the local AI ---------- */
async function copy(text, what) {
  try { await navigator.clipboard.writeText(text); toastQuiet(`${cap(what)} copied.`); say(`${cap(what)} copied.`); }
  catch { toastQuiet('Select the text and press Ctrl or Cmd and C.'); }
}
const code = (text, what, wrap) => h('div', { class: `rva-code${wrap ? ' wrap' : ''}` }, h('pre', { tabindex: '0' }, h('code', null, text)),
  h('button', { class: 'btn btn-sm', type: 'button', 'aria-label': `Copy ${what}`, on: { click: () => copy(text, what) } }, rvIcon('copy'), 'Copy'));

// The plain steps, as the server gives them (or the copy in review_core.js).
function guideView(g) {
  return h('details', { class: 'evidence rva-how', open: A.howOpen, 'data-key': 'rva-how', on: { toggle: (e) => { A.howOpen = e.target.open; } } },
    h('summary', null, icon('chevron'), g.title),
    h('div', { class: 'rva-how-in' },
      g.intro ? h('p', null, g.intro) : null,
      g.words.length ? h('dl', { class: 'rva-words' }, g.words.map((w) => h('div', null, h('dt', null, w.term), h('dd', null, w.text)))) : null,
      h('ol', { class: 'rva-steps' }, g.steps.map((x) => h('li', null, h('b', null, `${x.title}. `), x.text, x.command ? code(x.command, 'the command') : null))),
      g.limits.length ? h('ul', { class: 'rva-limits small muted' }, g.limits.map((t) => h('li', null, t))) : null));
}

const filterQuery = () => ({ engine: A.filter.engine, version: A.filter.version });
function setExportBusy(b) {
  A.expBusy = b;
  const btn = A.parts.exportBtn;
  if (btn) { btn.disabled = b; btn.lastChild.textContent = b ? 'Making the files…' : 'Make the teaching files'; }
}
async function makeFiles() {
  if (A.expBusy) return;
  A.exp = null; setExportBusy(true); drawExport();
  say('Making the teaching files.');
  try {
    A.exp = { ok: true, ...core.normaliseExport(await api.reviewExport(filterQuery())) };
    A.howOpen = true;
    say(`Teaching files are ready. ${A.exp.train} examples to teach with, ${A.exp.heldout} held back.`);
  } catch (e) {
    const few = core.tooFewFrom(e);
    A.exp = few ? { ok: false, few, text: serverText(e, core.tooFewText(few.have, few.need)) } : { ok: false, text: serverText(e, core.reviewErrorText(e)) };
    say(A.exp.text);
  }
  setExportBusy(false);
  if (A.open) drawExport();
}
function drawExport() {
  const x = A.exp, host = A.parts.exportHost;
  if (!host) return;
  if (!x) { mount(host); return; }
  if (!x.ok) {
    mount(host, h('div', { class: `callout ${x.few ? 'warn' : 'error'}`, role: x.few ? 'status' : 'alert' }, icon('alert'), h('div', null, h('h4', null, x.few ? 'Not yet' : 'The files were not made'), h('p', null, x.text),
      x.few ? h('p', { class: 'small muted' }, 'Keep reviewing. Every answer that is not Not sure counts.') : null)));
    return;
  }
  const how = A.parts.teach && A.parts.teach.querySelector('.rva-how');
  if (how) how.open = true;                                                   // the steps are what comes next
  mount(host, h('div', { class: 'callout rva-done', role: 'status' }, icon('check'), h('div', null,
    h('h4', null, 'The teaching files are ready'),
    h('p', null, `${plural(x.train, 'example')} to teach with, and ${plural(x.heldout, 'example')} held back to test. The held-back ones are never used for teaching.`),
    x.folder ? h('div', { class: 'rva-folder' }, h('span', { class: 'small muted' }, 'They are in this folder on your computer:'), code(x.folder, 'the folder path', true)) : null,
    x.files.length ? h('p', { class: 'small' }, 'Files: ', x.files.map((f, i) => [i ? ', ' : '', h('span', { class: 'mono' }, f)])) : null,
    x.skippedNotSure ? h('p', { class: 'small muted' }, `${plural(x.skippedNotSure, 'review')} that said Not sure ${x.skippedNotSure === 1 ? 'was' : 'were'} left out.`) : null,
    x.droppedShared ? h('p', { class: 'small muted' }, `${plural(x.droppedShared, 'example')} ${x.droppedShared === 1 ? 'was' : 'were'} left out because ${x.droppedShared === 1 ? 'it shares' : 'they share'} a long quote with a held-back one.`) : null,
    x.contains ? h('p', { class: 'small' }, h('b', null, 'What is inside: '), x.contains) : null,
    h('p', { class: 'small muted' }, x.statement), x.rule ? h('p', { class: 'small muted' }, x.rule) : null)));
}

// Check against my reviews: the word rules now, and an AI in the background when the box is ticked.
function setEvalBusy(b) {
  A.evBusy = b;
  const btn = A.parts.evalBtn;
  if (btn) { btn.disabled = b; btn.lastChild.textContent = b ? 'Checking…' : 'Evaluate against my reviews'; }
}
async function runCheck() {
  if (A.evBusy) return;
  clearTimeout(A.timer);
  const ai = A.aiTick && S.engine && S.engine.key !== 'rules';
  A.ev = null; setEvalBusy(true); drawEval();
  say('Checking against your reviews.');
  try {
    const engine = ai ? { key: S.engine.key, ...(S.engine.model ? { model: S.engine.model } : {}) } : { key: 'rules' };
    const view = core.normaliseEval(await api.reviewEvaluate(ai ? { engine, consent: true } : { engine }));
    A.ev = { ok: true, ...view };
    say(view.runs[0] ? view.runs[0].text : 'The check is done.');
    if (view.state === 'running' && view.id) poll(view.id);
  } catch (e) {
    const gone = e && (e.status === 404 || e.status === 405) && !e.data;
    A.ev = { ok: false, text: gone ? 'This version of Felixa cannot check against your reviews yet.' : serverText(e, core.reviewErrorText(e)) };
    say(A.ev.text);
  }
  setEvalBusy(false);
  if (A.open) drawEval();
}
function poll(id) {
  clearTimeout(A.timer);
  A.timer = setTimeout(async () => {
    if (!A.open) return;
    try {
      const view = core.normaliseEval(await api.reviewEvaluation(id));
      if (!A.open) return;
      A.ev = { ok: true, ...view };
      drawEval();
      if (view.state === 'running') poll(id);
      else say(view.runs.length ? view.runs.map((r) => r.text).join(' ') : 'The check is done.');
    } catch { if (A.open && A.ev && A.ev.ok) { A.ev = { ok: false, text: 'We lost track of the check. Press the button to try again.' }; drawEval(); } }
  }, POLL_MS);
}
function drawEval() {
  const x = A.ev, host = A.parts.evalHost;
  if (!host) return;
  if (!x) { mount(host); return; }
  if (!x.ok) { mount(host, h('div', { class: 'callout warn', role: 'status' }, icon('info'), h('div', null, h('p', null, x.text)))); return; }
  const wait = x.ai && x.ai.state === 'running' ? h('div', { class: 'rva-wait' },
    h('div', { class: 'bar slim', role: 'progressbar', 'aria-label': 'The AI is reading the held-back examples', 'aria-valuemin': '0', 'aria-valuemax': String(x.ai.total || 1), 'aria-valuenow': String(x.ai.done), 'aria-valuetext': `${x.ai.done} of ${x.ai.total}` },
      h('div', { style: { width: `${x.ai.total ? Math.round((x.ai.done / x.ai.total) * 100) : 0}%` } })),
    h('p', { class: 'small muted' }, `${x.ai.label} is reading the held-back examples: ${x.ai.done} of ${x.ai.total}.`)) : null;
  mount(host, h('div', { class: 'callout rva-done', role: 'status' }, icon('check'), h('div', null,
    h('h4', null, 'Your reviews against the engines'),
    x.heldout ? h('p', { class: 'small muted' }, `${plural(x.heldout, 'held-back example')} from ${plural(x.chats, 'chat')}.`) : null,
    x.runs.length ? h('ul', { class: 'rva-eval' }, x.runs.map((r) => h('li', null, h('b', null, r.label), ': ', r.text || (r.rate === null ? 'not enough answers' : `${core.pctText(r.rate)} agree`)))) : h('p', null, 'The check ran, but gave no numbers.'),
    wait,
    x.ai && x.ai.state === 'error' ? h('p', { class: 'small' }, `The AI could not finish. ${x.ai.error || ''}`) : null,
    x.how ? h('details', { class: 'rva-more' }, h('summary', null, 'How is this counted?'), h('p', { class: 'small muted' }, x.how)) : null,
    h('p', { class: 'small muted' }, x.statement))));
}

function drawTeach(s) {
  const p = A.parts, id = nextId('rva-h');
  const t = s.teach || { have: s.decided, need: core.MIN_TEACH, ready: s.decided >= core.MIN_TEACH, text: s.decided >= core.MIN_TEACH ? '' : core.tooFewText(s.decided, core.MIN_TEACH) };
  const pctDone = Math.min(100, Math.round((t.have / t.need) * 100));
  const aiOn = S.engine && S.engine.key !== 'rules', tickId = nextId('rva-ai');
  const tick = aiOn ? h('input', { type: 'checkbox', id: tickId, checked: A.aiTick, on: { change: (e) => { A.aiTick = e.target.checked; } } }) : null;
  const cloud = aiOn && S.engine.key !== 'ollama';
  p.exportBtn = h('button', { class: 'btn btn-primary', type: 'button', disabled: A.expBusy, 'data-fkey': 'rva:export', on: { click: makeFiles } }, icon('download'), h('span', null, A.expBusy ? 'Making the files…' : 'Make the teaching files'));
  p.evalBtn = h('button', { class: 'btn', type: 'button', disabled: A.evBusy, 'data-fkey': 'rva:check', on: { click: runCheck } }, icon('play'), h('span', null, A.evBusy ? 'Checking…' : 'Evaluate against my reviews'));
  p.exportHost = h('div');
  p.evalHost = h('div');
  const using = A.filter.engine || A.filter.version;
  mount(p.teach, section(id, 'Teach your local AI',
    h('p', { class: 'muted' }, 'Your reviews can become teaching examples for a model that runs on your own computer. Only short masked quotes go into them.'),
    h('div', { class: 'rva-progress' },
      h('div', { class: 'bar slim', role: 'progressbar', 'aria-label': 'Reviews that can teach', 'aria-valuemin': '0', 'aria-valuemax': String(t.need), 'aria-valuenow': String(Math.min(t.have, t.need)), 'aria-valuetext': `${Math.min(t.have, t.need)} of ${t.need}` }, h('div', { style: { width: `${pctDone}%` } })),
      h('p', { class: 'small muted' }, t.text || (t.ready ? `${plural(t.have, 'review')} can teach. That is enough to make the files.` : core.tooFewText(t.have, t.need)))),
    using ? h('p', { class: 'small muted' }, 'The files use the reviews that match the engine and version you picked above.') : null,
    h('div', { class: 'rva-actions' }, p.exportBtn),
    p.exportHost,
    s.exports.length ? h('div', { class: 'rva-earlier' }, h('h4', null, 'Teaching files you made before'),
      h('ul', null, s.exports.map((x) => h('li', null, h('span', { class: 'small' }, `${x.when ? `${x.when.slice(0, 10)}: ` : ''}${x.train !== null ? `${plural(x.train, 'example')} to teach with, ${plural(x.heldout || 0, 'example')} held back.` : 'Files made.'}`), code(x.folder, 'the folder path', true))))) : null,
    guideView(A.guide || core.FALLBACK_GUIDE),
    h('div', { class: 'rva-eval-box' },
      h('h4', null, 'Evaluate against my reviews'),
      h('p', { class: 'small muted' }, 'Felixa tries the word rules on the reviews it held back, and says how often they agree with you. Use this to see if a new model is really better. ' + (cloud ? 'Nothing leaves this computer, unless you tick the box below.' : 'Nothing leaves this computer.')),
      tick ? h('label', { class: 'check', for: tickId }, tick, h('span', null, `Also test my AI engine: ${core.engineLabel(S.engine.key)}${S.engine.model ? `, ${S.engine.model}` : ''}. ${cloud ? 'The held-back short quotes go to the cloud engine I picked. Names and contact details are hidden where Felixa can see them. It can miss one. For testing only.' : 'The held-back short quotes stay on this computer.'}`)) : null,
      h('div', { class: 'rva-actions' }, p.evalBtn),
      p.evalHost)));
  drawExport(); drawEval();
}

/* ---------- 7. what the file keeps: look at it, and delete one ---------- */
async function loadKept(more) {
  const k = A.kept;
  if (k.busy) return;
  k.busy = true; k.error = ''; drawKeptList();
  try {
    const res = core.normaliseList(await api.reviewList(KEPT_PAGE, more ? k.reviews.length : 0));
    k.reviews = more ? [...k.reviews, ...res.reviews] : res.reviews; k.total = res.total; k.loaded = true;
  } catch (e) { k.error = serverText(e, core.reviewErrorText(e)); }
  k.busy = false;
  if (A.open) drawKeptList();
}
function keptItem(r) {
  const quotes = [...r.before.map((q) => ({ ...q, ctx: true })), ...r.quotes];
  return h('li', { class: 'rva-kept-row', 'data-v': r.verdict },
    h('div', { class: 'rva-kept-top' },
      h('span', { class: 'rv-badge', 'data-v': r.verdict }, rvIcon(r.verdict), verdictWord(r.verdict)), h('b', null, r.name), h('span', { class: 'tag' }, core.TYPE_LABEL[r.type] || r.type),
      r.when ? h('span', { class: 'small muted' }, r.when.slice(0, 10)) : null),
    r.reasons.length ? h('p', { class: 'small' }, core.reasonsText(RV.vocab, r.verdict, r.reasons)) : null,
    quotes.length ? h('ul', { class: 'rva-quotes', 'aria-label': 'The masked quotes that are kept' }, quotes.map((q) => h('li', { class: q.ctx ? 'ctx' : null }, h('b', null, `${q.who}: `), q.text, q.ctx ? h('span', { class: 'sr-only' }, ' (just before)') : null)))
      : h('p', { class: 'small muted' }, 'No quotes are kept for this review.'),
    h('button', { class: 'btn btn-sm btn-danger', type: 'button', 'aria-label': `Delete this review: ${r.name}`, on: { click: () => deleteOne(r) } }, icon('trash'), 'Delete this review'));
}
function drawKeptList() {
  const k = A.kept, host = A.parts.keptList;
  if (!host) return;
  mount(host,
    k.error ? h('p', { class: 'callout error', role: 'alert' }, icon('alert'), h('span', null, k.error)) : null,
    k.loaded && !k.reviews.length ? h('p', { class: 'muted' }, 'No reviews are kept.') : null,
    k.reviews.length ? h('ul', { class: 'rva-kept-list' }, k.reviews.map(keptItem)) : null,
    k.busy ? h('p', { class: 'muted', role: 'status' }, h('span', { class: 'spinner-inline', 'aria-hidden': 'true' }), 'Loading…') : null,
    k.reviews.length < k.total && !k.busy ? h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => loadKept(true) } }, `Show more (${k.total - k.reviews.length} left)`) : null);
}
function drawKept(s) {
  const p = A.parts, k = A.kept, id = nextId('rva-h'), n = (A.status && A.status.count) || s.total;
  if (!n && !k.reviews.length) { mount(p.kept); return; }
  p.keptList = h('div', { class: 'rva-kept-in' });
  mount(p.kept, section(id, 'What is kept',
    h('p', { class: 'muted small' }, 'Every short quote the file holds can be looked at here. Felixa hides names, links and numbers, but it can miss one. If you see something you do not want kept, delete that review.'),
    h('details', { class: 'evidence rva-keptbox', open: k.open, 'data-key': 'rva-kept', on: { toggle: (e) => { k.open = e.target.open; if (k.open && !k.loaded) loadKept(); } } },
      h('summary', null, icon('chevron'), `Look at the reviews that are kept (${n})`), p.keptList)));
  if (k.loaded) drawKeptList();
}
async function deleteOne(r) {
  const ok = await confirmDialog({ title: 'Delete this review?', text: `The review of "${r.name}" and its quotes are deleted from this computer. This cannot be undone.`, confirm: 'Delete', danger: true });
  if (!ok || !A.open) return;
  try {
    await api.reviewDelete(r.id);
    A.kept.reviews = A.kept.reviews.filter((x) => x.id !== r.id); A.kept.total = Math.max(0, A.kept.total - 1);
    RV.status = { ...RV.status, count: Math.max(0, (RV.status?.count || 1) - 1) };
    A.ctx.onDeletedOne && A.ctx.onDeletedOne(r.id);
    say('Review deleted.'); toastQuiet('Review deleted.');
    await load();
  } catch (e) { toastQuiet(serverText(e, core.reviewErrorText(e))); }
}

/* ---------- 8. the name, where things are kept, and delete all ---------- */
function drawKeep(s) {
  const p = A.parts, id = nextId('rva-h'), nid = nextId('rva-n');
  const name = h('input', { class: 'input', id: nid, type: 'text', maxlength: String(core.NAME_MAX), value: getReviewer(), autocomplete: 'off', spellcheck: 'false',
    on: { input: () => setReviewer(name.value), change: () => { name.value = setReviewer(name.value); toastQuiet(nameIsKept() ? 'Name saved.' : 'Name set. It is not saved in this browser until you keep your reviews.'); } } });
  const st = A.status || {}, file = st.path || core.folderText(st.folder), exportsAt = st.exports_folder;
  mount(p.keep, section(id, 'Your name and your files',
    h('div', { class: 'field rva-name' }, h('label', { for: nid }, 'Name on my reviews'), name, h('p', { class: 'small muted' }, 'It goes on new reviews. Old reviews keep the name they had. It is not part of what a review says.')),
    h('dl', { class: 'rva-where-list small' },
      file ? h('div', null, h('dt', null, 'Reviews are kept in one file'), h('dd', { class: 'mono' }, file)) : null,
      exportsAt ? h('div', null, h('dt', null, 'Teaching files go into this folder'), h('dd', { class: 'mono' }, exportsAt)) : null),
    h('p', { class: 'small muted' }, `${NOT_SENT()} If another program, such as iCloud, copies this folder, it may copy the file too.`),
    h('p', { class: 'small muted' }, 'Delete all removes your reviews and every teaching file this app made, also the ones made from the Tracks. A file of your own in those folders stays.'),
    h('div', { class: 'rva-actions' },
      h('button', { class: 'btn btn-danger', type: 'button', disabled: !A.damaged && !(s && s.total) && !(A.status && A.status.count) && !(s && s.exports && s.exports.length), 'data-fkey': 'rva:delete', on: { click: deleteAll } }, icon('trash'), 'Delete all my reviews'))));
}
async function deleteAll() {
  const n = (A.status && A.status.count) || (A.stats && A.stats.total) || 0;
  const ok = await confirmDialog({ title: 'Delete all my reviews?', text: `${n ? `All ${plural(n, 'review')} ${n === 1 ? 'is' : 'are'}` : 'Every review is'} deleted from this computer, and so are the teaching files you made, also the ones from the Tracks. This cannot be undone.`, confirm: 'Delete all', danger: true });
  if (!ok || !A.open) return;
  try {
    const res = await api.reviewDeleteAll();
    const gone = Number(res && res.deleted) || 0;
    clearTimeout(A.timer);
    A.damaged = false; A.exp = null; A.ev = null; A.filter = { engine: '', version: '' }; A.kept = { open: false, loaded: false, busy: false, total: 0, reviews: [], error: '' };
    RV.status = { ...RV.status, count: 0 };
    A.ctx.onDeleted && A.ctx.onDeleted();
    toastQuiet(gone ? `${plural(gone, 'review')} deleted.` : 'Nothing was left to delete.');
    say(gone ? `${plural(gone, 'review')} deleted.` : 'Nothing was left to delete.');
    await load();
    A.parts.title.focus({ preventScroll: true });
  } catch (e) { toastQuiet(serverText(e, core.reviewErrorText(e))); }
}
