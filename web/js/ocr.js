// Pictures: choose them, read the words in them, check the text. This all happens inside the Upload step.
// The pictures stay in this browser until the person presses "Read the pictures". The rules are in ocr_core.js, the fake reader for ?mock=1 is in ocr_mock.js.
// Small previews are made here, in memory, with a canvas. They are small data pictures (the page only allows its own pictures and data), so no address for a file is ever made,
// nothing is sent, and they are dropped when the person leaves the flow.
import { h, svgEl, mount, nextId, plural } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { api, MOCK } from './api.js';
import { describeError } from './errors.js';
import { callout, announce, toast, confirmDialog } from './ui.js';
import { progressPercent } from './live.js';
import { release, adoptOcr } from './forget.js';
import * as core from './ocr_core.js';
export { pictureUpload } from './ocr_core.js';

const POLL_MS = MOCK ? 450 : 800;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const fresh = () => ({ phase: 'idle', items: [], ocr: null, edit: null, error: null, notice: null, job: null, progress: null, open: new Set(), thumbs: Promise.resolve(), gate: false });
// phase: idle (nothing chosen) | choose (pictures in a list) | reading | check | sending
// gate: true while the page asks "This may not be a chat" before it shows the text (the server found no sign of a conversation)
const P = { ...fresh(), view: null, bound: false, demoTried: false, warm: false };
let R = null;                                      // the parts of the check screen that are on the page now
// The text the reader holds for this page is let go of through forget.js, like an upload or a run: a delete that does not work is kept in the note and tried again, and "Delete my upload" does not say "deleted" while it is still there.
const letGoText = (id, keepalive = false) => { if (id) release('ocr', id, keepalive); };

/* ---------- a few pictures the main icon set does not have ---------- */
const XI = {
  up: 'M12 20V9M7 13l5-5 5 5M5 4h14',
  swap: 'M7 8h12M16 4l4 4-4 4M17 16H5M8 12l-4 4 4 4',
  image: 'M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4M9 9.5h.01',
};
const xicon = (name) => svgEl('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '1.8', 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true', focusable: 'false' }, svgEl('path', { d: XI[name] }));

/* ---------- what the page can ask ---------- */
export const ocrInfo = () => (S.options && S.options.ocr) || null;
export const ocrReady = () => core.ready(ocrInfo());
const lim = () => core.limitsFrom(ocrInfo());
const kindNow = () => (P.items[0] ? P.items[0].kind : 'image');
const unit = (n) => (kindNow() === 'pdf' ? plural(n, 'page') : plural(n, 'picture'));

// For the Upload step: what to do with files that were dropped or chosen (see ocr_core.planDrop).
export function planFiles(files, uploadMb) { return core.planDrop(files, { activeKind: P.items.length ? P.items[0].kind : null, info: ocrInfo(), uploadBytes: uploadMb ? uploadMb * 1048576 : 0 }); }

export function noteLine() { return h('p', { class: 'pic-note' }, icon('lock'), h('span', null, core.NOTE)); }
function languagesNode() {
  const names = core.languageNames(ocrInfo());
  if (!names.length) return null;
  return null;                                              // the list of picture-reader languages is not shown
}

/* ---------- the Upload step asks for these ---------- */
export function createPictures(ctx, hooks) {
  P.view = { ctx, hooks, host: h('div', { class: 'pic-flow' }) };
  bindOnce();
  wireHost(P.view.host);
  if (MOCK && !P.demoTried) { P.demoTried = true; demo(); }
  return {
    node: P.view.host,
    active: () => P.phase !== 'idle',
    draw, add, offer, warn,
    reason: () => core.footReason(P.phase, P.gate),
    // on the "Here is what we found" page, when the text came from pictures
    fromNote: () => h('p', { class: 'pic-note' }, icon('eye'), h('span', null, 'You checked this text. The pictures were not kept.')),
    lead: () => (ocrReady() ? 'Add a chat file or pictures of a chat, or paste the text. It is read on this computer.' : undefined),
    // under the drop box: the one-line note, or the reason pictures cannot be read here
    dropNote() {
      const info = ocrInfo();
      if (!info) return null;
      if (!core.ready(info)) return h('p', { class: 'pic-note' }, icon('info'), h('span', null, info.reason || 'Pictures cannot be read on this computer.'));
      return h('div', { class: 'pic-note-wrap' }, noteLine(), languagesNode());
    },
    // inside the error box: the button that reads a file the server said is only pictures
    offerExtra(error, files) {
      if (!error || error.offer !== 'ocr') return null;
      if (!ocrReady()) {
        const info = ocrInfo();
        return h('p', { class: 'small' }, (info && info.reason) || 'Pictures cannot be read on this computer.');
      }
      if (!files || !files.length) return null;
      return h('div', { class: 'actions' }, h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => offer(files) } }, icon('eye'), 'Read the pictures on this computer'));
    },
  };
}

function viewOf() { return P.view; }
function sync() { const v = viewOf(); if (v) v.ctx.sync(); }
function redraw() { const v = viewOf(); if (v) v.hooks.redraw(); }
function focusSoon(el) { if (el) requestAnimationFrame(() => el.focus()); }
function focusHead() { requestAnimationFrame(() => { const v = viewOf(); const el = v && v.host.querySelector('[data-pic-head]'); if (el) el.focus(); }); }

/* ---------- adding and removing pictures ---------- */
function add(files) {
  const l = lim();
  const before = P.items.length;
  const { items, left } = core.addItems(P.items, files, l);
  const added = items.length - before;
  P.error = null;
  P.notice = left.length ? core.leftOutText(left, l) : null;
  if (!added) { if (P.phase === 'choose') draw(); return { added: 0, notice: P.notice }; }
  P.items = items;
  P.phase = 'choose';
  warmUp();
  for (const it of items.slice(before)) queueThumb(it);
  redraw(); sync(); focusHead();
  announce(`${unit(added)} added.${items.length !== added ? ` ${items.length} in the list.` : ''}${P.notice ? ` ${P.notice}` : ''}`);
  return { added, notice: P.notice };
}
function offer(files) {
  const r = add(files);
  if (r.added) { const v = viewOf(); if (v && v.hooks.began) v.hooks.began(); start(); }       // the error that offered this read is not shown any more (start draws the page again)
  else if (r.notice) toast(r.notice);
}
function warn(error) { P.error = error; P.notice = null; draw(); focusSoon(viewOf().host.querySelector('.callout.error')); }

function removeAt(i) {
  const it = P.items[i];
  P.items = P.items.filter((_, k) => k !== i);
  P.notice = null; P.error = null;
  if (!P.items.length) {
    P.phase = 'idle';
    redraw(); sync();
    focusSoon(document.querySelector('.dropzone'));
    announce('The last picture was removed.');
    return;
  }
  draw();
  const next = P.items[Math.min(i, P.items.length - 1)];
  focusBtn(next.id, 'remove');
  announce(`${it ? it.name : 'The picture'} was removed. ${unit(P.items.length)} left.`);
}
function focusBtn(id, act) {
  const v = viewOf();
  const el = v && v.host.querySelector(`.pic[data-id="${id}"] [data-act="${act}"]`);
  if (el && !el.disabled) el.focus();
}
function act(what, id) {
  const i = P.items.findIndex((x) => x.id === id);
  if (i < 0) return;
  if (what === 'remove') { removeAt(i); return; }
  const to = what === 'earlier' ? i - 1 : i + 1;
  if (to < 0 || to >= P.items.length) return;
  P.items = core.moveItem(P.items, i, to);
  P.notice = null;
  draw();
  const atEdge = (what === 'earlier' && to === 0) || (what === 'later' && to === P.items.length - 1);
  focusBtn(id, atEdge ? (what === 'earlier' ? 'later' : 'earlier') : what);
  announce(`Moved to place ${to + 1} of ${P.items.length}.`);
}

/* ---------- the first time, the reader has to be got ready: start while the person puts the pictures in order ---------- */
function warmUp() {
  const info = ocrInfo();
  if (P.warm || !info || info.available !== true || info.ready !== false) return;
  P.warm = true;
  api.ocrPrepare().then((st) => (st && st.ready ? readyNow() : watchReady())).catch(() => { P.warm = false; });
}
function readyNow() { const info = ocrInfo(); if (info) info.ready = true; paintReadyHint(); }
async function watchReady() {
  for (let i = 0; i < 120; i++) {                                    // up to about four minutes
    await sleep(2000);
    const info = ocrInfo();
    if (!info || info.ready !== false) return;
    try {
      const st = await api.ocrPrepareState();
      if (st && st.ready) { readyNow(); return; }
      if (st && !st.preparing) { P.warm = false; return; }          // it stopped without being ready: the read will say what is wrong
    } catch { /* try again */ }
  }
}
function paintReadyHint() {
  const v = viewOf(), el = v && v.host.querySelector('[data-ready-hint]');
  if (el) el.hidden = !(ocrInfo() && ocrInfo().ready === false);
}

/* ---------- small previews (in memory only) ---------- */
function queueThumb(it) { P.thumbs = P.thumbs.then(() => makeThumb(it)).then(() => paintThumb(it)); }
async function makeThumb(it) {
  if (it.kind !== 'image' || typeof createImageBitmap !== 'function') { it.state = 'none'; return; }
  try {
    let bmp;
    try { bmp = await createImageBitmap(it.file, it.size > 1500000 ? { resizeWidth: 1000, resizeQuality: 'medium' } : undefined); } catch { bmp = await createImageBitmap(it.file); }
    const scaled = (w) => {
      const k = Math.min(1, w / bmp.width), c = document.createElement('canvas');
      c.width = Math.max(1, Math.round(bmp.width * k)); c.height = Math.max(1, Math.round(bmp.height * k));
      const g = c.getContext('2d');
      g.fillStyle = '#ffffff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(bmp, 0, 0, c.width, c.height);
      return c.toDataURL('image/jpeg', 0.82);
    };
    it.view = scaled(1000); it.thumb = scaled(280); it.state = 'ok';
    if (bmp.close) bmp.close();
  } catch { it.state = 'none'; it.thumb = null; it.view = null; }
}
function paintThumb(it) {
  const v = viewOf();
  const box = v && v.host.querySelector(`.pic[data-id="${it.id}"] .pic-thumb`);
  if (box) mount(box, thumbNode(it));
}
function thumbNode(it) {
  if (it.thumb) return h('img', { src: it.thumb, alt: '', draggable: 'false' });
  if (it.state === 'wait' && it.kind === 'image') return h('span', { class: 'spinner-inline', role: 'img', 'aria-label': 'Making a small preview' });
  return h('span', { class: 'none' }, it.kind === 'pdf' ? icon('file') : xicon('image'), h('span', null, it.kind === 'pdf' ? 'PDF' : 'No preview'));
}

/* ---------- drawing ---------- */
function draw() {
  const v = viewOf();
  if (!v) return;
  if (R && R.ro) { R.ro.disconnect(); }
  R = null;
  if (P.phase === 'choose') mount(v.host, chooseView());
  else if (P.phase === 'reading') mount(v.host, readingView());
  else if ((P.phase === 'check' || P.phase === 'sending') && P.gate) mount(v.host, gateView());
  else if (P.phase === 'check' || P.phase === 'sending') { mount(v.host, checkView()); requestAnimationFrame(fitAll); }
  else mount(v.host);
}
function errorBox(e) {
  const box = callout('error', e.title, h('p', null, e.text));
  box.setAttribute('tabindex', '-1');
  return box;
}

/* ----- 1. the list of pictures ----- */
function picCard(it, i) {
  const last = i === P.items.length - 1, noun = it.kind === 'pdf' ? 'file' : 'picture';
  const btn = (what, label, ic, disabled) => h('button', {
    class: 'btn btn-icon btn-sm pic-btn', type: 'button', 'data-act': what, title: label, 'aria-label': `${label}, ${noun} ${i + 1}`, disabled,
    on: { click: () => act(what, it.id) },
  }, ic);
  return h('li', { class: 'pic', 'data-id': it.id },
    h('span', { class: 'pic-num', 'aria-hidden': 'true' }, String(i + 1)),
    h('div', { class: 'pic-thumb' }, thumbNode(it)),
    h('div', { class: 'pic-meta' },
      h('p', { class: 'pic-name' }, h('span', { class: 'sr-only' }, `${noun === 'file' ? 'File' : 'Picture'} ${i + 1}: `), it.name),
      h('p', { class: 'pic-size' }, core.sizeText(it.size))),
    h('div', { class: 'pic-actions' },
      btn('earlier', 'Move earlier', icon('arrow-left'), i === 0),
      btn('later', 'Move later', icon('arrow-right'), last),
      btn('remove', 'Remove', icon('trash'), false)));
}
function chooseView() {
  const l = lim(), n = P.items.length, pdf = kindNow() === 'pdf';
  const input = h('input', { type: 'file', hidden: true, multiple: !pdf, accept: 'image/*,.heic,.heif,.png,.jpg,.jpeg,.tif,.tiff,.gif,.bmp,.webp', on: { change: () => { const f = [...input.files]; input.value = ''; viewOf().hooks.onFiles(f); } } });
  const list = h('ol', { class: 'pic-list', 'aria-label': pdf ? 'Your PDF' : 'Your pictures, in the order of the chat' }, P.items.map(picCard));
  return h('div', { class: 'pic-in' },
    h('div', { class: 'pic-head' },
      h('h2', { tabindex: '-1', 'data-pic-head': '1' }, pdf ? 'Your PDF' : 'Your pictures'),
      pdf ? null : h('p', { class: 'muted small', role: 'status' }, l.files ? `${plural(n, 'picture')}. Up to ${l.files}.` : `${plural(n, 'picture')}.`)),
    h('p', null, pdf ? 'Felixa reads every page, in order.' : 'Put them in the order of the chat, oldest first.'),
    P.notice ? callout('warn', null, h('p', null, P.notice)) : null,
    P.error ? errorBox(P.error) : null,
    list,
    h('div', { class: 'pic-row' },
      pdf ? null : h('button', { class: 'btn', type: 'button', on: { click: () => input.click() } }, icon('plus'), 'Add more pictures'),
      h('button', { class: 'btn btn-ghost', type: 'button', on: { click: () => startAgain() } }, icon('x'), pdf ? 'Remove the PDF' : 'Remove all'),
      input),
    noteLine(),
    h('p', { class: 'muted small', 'data-ready-hint': '1', hidden: !(ocrInfo() && ocrInfo().ready === false) }, 'Felixa is getting the text reader ready. The first time can take about a minute.'),
    h('div', { class: 'pic-go' }, h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => start() } }, icon('eye'), 'Read the pictures')));
}
async function startAgain() {
  if (!(await confirmDialog({ title: 'Remove the pictures?', text: 'They are only in this browser. You can add them again.', confirm: 'Remove' }))) return;
  resetFlow();
  redraw(); sync();
  focusSoon(document.querySelector('.dropzone'));
  announce('The pictures were removed.');
}

/* ----- 2. reading ----- */
function readingView() {
  const p = P.progress || {};
  const stage = h('b', { 'data-stage': '1' }, core.progressText(p));
  const extra = h('p', { class: 'muted small', 'data-first': '1', hidden: !core.isFirstTime(p) }, 'This can take about a minute. It only happens once.');
  const fill = h('div');
  const bar = h('div', { class: 'bar slim', role: 'progressbar', 'aria-label': 'Reading progress', 'aria-valuemin': '0', 'aria-valuemax': '100', hidden: !(typeof p.percent === 'number' || p.total > 0) }, fill);
  const pages = h('p', { class: 'muted small', hidden: !(p.total > 1) });
  R = { reading: { stage, extra, fill, bar, pages } };
  paintProgress();
  return h('div', { class: 'pic-in' },
    h('h2', { tabindex: '-1', 'data-pic-head': '1' }, 'Reading the pictures'),
    h('div', { class: 'pic-busy' },
      h('div', { class: 'pic-busy-row' }, h('span', { class: 'spinner-inline', 'aria-hidden': 'true' }), h('div', { role: 'status' }, stage, extra)),
      bar, pages,
      h('div', null, h('button', { class: 'btn', type: 'button', on: { click: () => stop() } }, 'Stop'))),
    noteLine());
}
function paintProgress() {
  const r = R && R.reading;
  if (!r) return;
  const p = P.progress || {};
  const t = core.progressText(p);
  if (r.stage.textContent !== t) r.stage.textContent = t;
  r.extra.hidden = !core.isFirstTime(p);
  const has = typeof p.percent === 'number' || p.total > 0, pct = progressPercent(p);
  r.bar.hidden = !has; r.pages.hidden = !(p.total > 1);
  if (has) { r.fill.style.width = `${pct}%`; r.bar.setAttribute('aria-valuenow', String(pct)); }
  if (p.total > 1) r.pages.textContent = `${Math.min(p.done || 0, p.total)} of ${plural(p.total, 'page')} read`;
}
const failure = (res) => {
  const e = res && (res.error || (res.state === 'error' || res.status === 'error' ? {} : null));
  if (!e) return null;
  const o = e && typeof e === 'object' ? e : {};
  return Object.assign(new Error(o.message || 'The pictures could not be read.'), { code: o.code || 'ocr_failed', data: o });
};
// The answer of the server: the draft itself, or a status that holds it in `result`.
const answerOf = (res) => (res && res.result && Array.isArray(res.result.draft) ? { ...res.result, ocr_id: res.result.ocr_id || res.ocr_id } : res);
const isDone = (res) => !!res && Array.isArray(res.draft);
// A new id for a read. The page picks it, so it can ask how far the reading is while the request is still open.
function newId() {
  const b = new Uint8Array(16);
  (globalThis.crypto || window.crypto).getRandomValues(b);
  return btoa(String.fromCharCode(...b)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
function takeProgress(token, p, said) {
  if (!p || token.stop) return said;
  P.progress = p; paintProgress();
  const t = core.progressText(p);
  if (t !== said) announce(t);
  return t;
}
// While the request is open: ask now and then how far the reading is. A missing answer is fine (the reading may not have started yet), so no error stops this.
async function watchProgress(token) {
  let said = '';
  while (!token.done && !token.stop) {
    await sleep(POLL_MS);
    if (token.done || token.stop) return;
    try { const st = await api.ocrStatus(token.id); said = takeProgress(token, st && st.progress, said); } catch { /* not there yet */ }
  }
}

async function start() {
  if (!P.items.length) return;
  const token = { stop: false, id: newId(), t0: Date.now(), done: false };
  adoptOcr(token.id);                                                // the server may hold the text under this id from now on
  P.job = token; P.phase = 'reading'; P.progress = { stage: 'preparing', message: 'Reading the pictures on this computer.', done: 0, total: 1, percent: 2, first_time: false }; P.error = null; P.notice = null;
  redraw(); sync(); focusHead();
  announce('Reading the pictures.');
  const l = lim();
  try {
    const first = api.ocrStart(P.items.map((x) => x.file), token.id);
    watchProgress(token);
    let res;
    try { res = answerOf(await first); } finally { token.done = true; }
    if (token.stop) { letGoText((res && res.ocr_id) || token.id); return; }
    // a server that answers at once and reads on in the background: keep asking until it is done
    for (let said = '', fails = 0; !isDone(res); res = answerOf(res)) {
      const bad = failure(res);
      if (bad) throw bad;
      said = takeProgress(token, res && res.progress, said);
      await sleep(POLL_MS);
      if (token.stop) return;
      try { res = await api.ocrStatus((res && res.ocr_id) || token.id); fails = 0; } catch (e) { if (e && e.code === 'network' && ++fails < 4) continue; throw e; }
      if (token.stop) return;
    }
    if (!res.draft.length) throw Object.assign(new Error('none'), { code: 'ocr_no_text' });
    res.ocr_id = res.ocr_id || token.id;
    adoptOcr(res.ocr_id);
    P.ocr = res; P.edit = core.newEdit(res); P.phase = 'check'; P.progress = null; P.open = new Set(); P.gate = core.looksLikeNoChat(res);
    if (ocrInfo()) ocrInfo().ready = true;                       // the reader is built now, so the first-time note is not needed again
    redraw(); sync(); focusHead();
    announce(P.gate ? `${core.GATE_TITLE}. ${core.gateText(kindNow())}` : `${core.leadText(res, P.edit, kindNow())} ${core.checkSaid(core.counts(P.edit))}`);
  } catch (e) {
    token.done = true;
    if (token.stop) return;
    letGoText(token.id);
    P.error = describeError(e, { maxPicMb: l.mb, maxPages: l.pages, maxFiles: l.files, maxMb: l.mb });
    P.phase = 'choose'; P.progress = null; P.ocr = null; P.edit = null; P.gate = false;
    redraw(); sync();
    focusSoon(viewOf().host.querySelector('.callout.error'));
  } finally { if (P.job === token) P.job = null; }
}
function stop() {
  const j = P.job;
  if (j) { j.stop = true; letGoText(j.id); }
  P.job = null; P.phase = 'choose'; P.progress = null;
  redraw(); sync(); focusHead();
  announce('Stopped. Your pictures are still here.');
}

/* ----- 3a. "This may not be a chat": asked first when the pages hold no sign of a conversation (a report, a table). The person can go back, or look at the text anyway. ----- */
function gateView() {
  const kind = kindNow();
  return h('div', { class: 'pv pv-gate' },
    h('h2', { tabindex: '-1', 'data-pic-head': '1' }, core.GATE_TITLE),
    callout('warn', null, h('p', null, core.gateText(kind)), h('p', null, core.GATE_HELP)),
    h('div', { class: 'pv-foot' },
      h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => backToPictures() } }, icon('arrow-left'), 'Back to the pictures'),
      h('button', { class: 'btn', type: 'button', on: { click: () => showAnyway() } }, 'Show the text anyway')),
    h('p', { class: 'pic-note' }, icon('lock'), h('span', null, 'Pictures are not kept. Only the text is used.')));
}
function showAnyway() {
  P.gate = false;
  redraw(); sync(); focusHead();
  announce(`${core.leadText(P.ocr, P.edit, kindNow())} ${core.checkSaid(core.counts(P.edit))}`);
}

/* ----- 3. check the text ----- */
const nameFor = (side) => core.cleanName(P.edit.names[side]) || (side === 'left' ? 'Left' : 'Right');

function checkView() {
  const E = P.edit, res = P.ocr, kind = kindNow();
  R = { rows: new Map(), name: {}, hint: {}, last: null, ro: null };
  const tags = core.factTags(res, kind);
  const flagged = E.msgs.some((m) => m.flag);
  const notes = [core.THREAT_NOTE, core.overlapNote(res), core.noTimesNote(res), ...core.serverNotes(res)].filter(Boolean);          // THREAT_NOTE: this step shows every line in full, the Upload step after it withholds a line the hand-off screen sets aside

  R.counter = h('p', { class: 'pv-count', role: 'status', 'aria-live': 'polite' });
  R.next = h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => jumpNext() } }, icon('alert'), 'Next to check');
  R.list = h('div', { class: 'pv-pages' });
  R.err = h('div', { class: 'pv-error' });
  R.foot = h('span', { class: 'pv-foot-note', role: 'status' });
  R.go = h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => confirm() } }, 'Looks right, continue', icon('arrow-right'));
  R.back = h('button', { class: 'btn', type: 'button', on: { click: () => backToPictures() } }, icon('arrow-left'), 'Back to the pictures');
  R.body = h('div', { class: 'pv-body' }, namesCard(), h('div', { class: 'pv-bar' }, R.counter, flagged ? R.next : null), R.list);
  buildList();
  paintCounter();
  paintNames();
  if (window.ResizeObserver) { let w = 0; R.ro = new ResizeObserver(() => { const nw = R.list.clientWidth; if (nw && nw !== w) { w = nw; fitAll(); } }); R.ro.observe(R.list); }
  if (P.phase === 'sending') setBusy(true);
  return h('div', { class: 'pv' },
    h('div', { class: 'pv-head' },
      h('h2', { tabindex: '-1', 'data-pic-head': '1' }, 'Check the text'),
      h('p', { class: 'muted' }, `${core.leadText(res, E, kind)} Fix any mistakes, then continue.`),
      h('p', { class: 'muted small' }, flagged ? core.MARKED_NOTE : core.NOT_MARKED_NOTE),
      tags.length ? h('ul', { class: 'pv-tags', 'aria-label': 'What was found' }, tags.map((t) => h('li', { class: 'tag' }, t))) : null,
      ...notes.map((t) => h('p', { class: 'pic-note' }, icon('info'), h('span', null, t)))),
    R.body, R.err,
    h('div', { class: 'pv-foot' }, R.back, R.foot, R.go),
    h('p', { class: 'pic-note' }, icon('lock'), h('span', null, 'Pictures are not kept. Only the text above is used.')));
}

function namesCard() {
  const E = P.edit;
  const field = (side, label, hint) => {
    const id = nextId('pv-name');
    const input = h('input', { class: 'input', type: 'text', id, maxlength: String(core.MAX_NAME), autocomplete: 'off', spellcheck: 'false', placeholder: 'Name', 'aria-describedby': `${id}-h`, 'data-name': side,
      on: { input: () => { E.names[side] = input.value; clearFieldError(); paintNames(); } } });
    input.value = E.names[side];
    R.name[side] = input;
    const note = h('p', { class: 'hint', id: `${id}-h`, 'data-hint': side }, hint);
    R.hint[side] = { note, text: hint };
    return h('div', { class: 'field' }, h('label', { for: id }, label), input, note);
  };
  const swap = h('button', { class: 'btn pv-swap', type: 'button', on: { click: () => swapSides() } }, xicon('swap'), 'Swap sides');
  return h('div', { class: 'pv-names' }, field('left', 'Who is on the left?', 'The messages on the left side'), swap, field('right', 'Who is on the right?', 'The messages on the right side. Often the owner of the phone.'));
}
function swapSides() {
  core.swapNames(P.edit);
  R.name.left.value = P.edit.names.left; R.name.right.value = P.edit.names.right;
  paintNames();
  announce(`Sides swapped. Left is now ${nameFor('left')}. Right is now ${nameFor('right')}.`);
}
function paintNames() {
  for (const m of P.edit.msgs) paintMsg(m);
  // a side that no message follows needs no name (every message on it has a name of its own)
  for (const side of ['left', 'right']) {
    const h2 = R.hint[side], need = core.needsName(P.edit, side), here = P.edit.msgs.some((m) => !m.gone && m.side === side);
    const t = need ? h2.text : here ? `Every message on the ${side} has a name of its own.` : `No message is on the ${side}.`;           // a side with no message (all are still to pick, or all are on the other side) is not "named"
    if (h2.note.textContent !== t) h2.note.textContent = t;
    R.name[side].placeholder = need ? 'Name' : 'Not needed';
  }
}

function buildList() {
  const E = P.edit, kind = kindNow();
  R.rows.clear();
  mount(R.list, core.groupByPage(E.msgs).map((g) => pageSection(g, kind)));
}
function pageSection(g, kind) {
  const E = P.edit, label = core.pageLabel(kind, g.page);
  const src = kind === 'image' ? core.pageSource(P.ocr.files, g.page) : null;
  const item = src && src.pages === 1 && P.items.length === (P.ocr.files || []).length ? P.items[src.index] : null;
  const hid = nextId('pv-pg'), boxId = `${hid}-pic`;
  const box = h('div', { class: 'pv-pic', id: boxId, 'data-page': String(g.page), hidden: !(item && item.view && P.open.has(g.page)) });
  const showBtn = item && item.view ? h('button', { class: 'btn btn-ghost btn-sm', type: 'button', 'aria-expanded': String(P.open.has(g.page)), 'aria-controls': boxId, 'aria-label': picName(P.open.has(g.page), kind, g.page), on: { click: () => togglePic(g.page, showBtn, box, item) } }, icon('eye'), P.open.has(g.page) ? 'Hide picture' : 'Show picture') : null;
  if (!box.hidden) fillPic(box, item, g.page);
  const swap = h('button', { class: 'btn btn-ghost btn-sm', type: 'button', title: 'Use this when the picture was taken on the other phone', 'aria-label': `Swap sides here, ${label.toLowerCase()}`, on: { click: () => swapHere(g.page, label) } }, xicon('swap'), 'Swap sides here');
  return h('section', { class: 'pv-page', 'aria-labelledby': hid },
    h('div', { class: 'pv-page-head' }, h('h3', { id: hid }, label), h('div', { class: 'pv-page-acts' }, showBtn, swap)),
    box,
    h('ol', { class: 'pv-list' }, g.msgs.map((m) => msgNode(m))));
}
// The picture, and a frame round the lines of the message that is being checked (the lines are shares of the picture, so no measuring is needed).
function fillPic(box, item, page) {
  box.append(h('div', { class: 'pv-frame' }, h('img', { src: item.view, alt: `${core.pageLabel('image', page)}, as it was read. Compare it with the text.` })));
  lightUp(box, page, R && R.last);
}
function lightUp(box, page, key) {
  const frame = box.querySelector('.pv-frame');
  if (!frame) return;
  frame.querySelectorAll('.pv-line').forEach((n) => n.remove());
  const m = key && P.edit.msgs.find((x) => x.key === key);
  if (!m || m.gone) return;
  for (const b of m.boxes) {
    if (b.page !== page) continue;
    const el = h('i', { class: 'pv-line', 'aria-hidden': 'true' });
    el.style.left = `${b.x * 100}%`; el.style.top = `${b.y * 100}%`; el.style.width = `${b.w * 100}%`; el.style.height = `${b.h * 100}%`;
    frame.append(el);
  }
}
function lightAll(key) {
  if (!R) return;
  const m = P.edit.msgs.find((x) => x.key === key);
  if (!m) return;
  const box = R.list.querySelector(`.pv-pic[data-page="${m.page}"]:not([hidden])`);
  if (box) lightUp(box, m.page, key);
}
function togglePic(page, btn, box, item) {
  const on = !P.open.has(page);
  if (on) P.open.add(page); else P.open.delete(page);
  box.hidden = !on;
  if (on && !box.firstChild) fillPic(box, item, page);
  else if (on) lightUp(box, page, R && R.last);
  btn.setAttribute('aria-expanded', String(on));
  btn.setAttribute('aria-label', picName(on, kindNow(), page));
  mount(btn, icon('eye'), on ? 'Hide picture' : 'Show picture');
}
// One button for every page says the same words, so each one says which page: "Show picture, picture 2".
const picName = (open, kind, page) => `${open ? 'Hide' : 'Show'} picture, ${core.pageLabel(kind, page).toLowerCase()}`;
function swapHere(page, label) {
  const n = core.swapPage(P.edit, page);
  paintNames(); paintCounter();
  announce(n ? `Sides swapped in ${label.toLowerCase()}.` : 'No messages to swap here.');
}

function msgNode(m) {
  if (m.gone) return goneNode(m);
  const rid = nextId('pv-side');
  const ta = h('textarea', { class: 'input pv-text', rows: '1', spellcheck: 'false', 'data-key': m.key,
    on: { input: () => { core.setText(m, ta.value); clearFieldError(); fit(ta); paintMsg(m); paintCounter(); }, focus: () => { R.last = m.key; lightAll(m.key); } } });
  ta.value = m.text;
  const radios = {}, labels = {};
  const seg = h('div', { class: 'seg pv-seg', role: 'radiogroup', 'aria-label': `Who wrote message ${m.n}?` },
    ['left', 'right'].map((s) => {
      radios[s] = h('input', { type: 'radio', name: rid, value: s, on: { change: () => { core.setSide(m, s); clearFieldError(); paintMsg(m); paintCounter(); } } });
      labels[s] = h('span', null, nameFor(s));
      return h('label', null, radios[s], labels[s]);
    }));
  // a message with a name of its own (a third person, or a list with names above the messages) has a box for the name instead
  const nid = nextId('pv-who');
  const nameIn = h('input', { class: 'input pv-name', type: 'text', id: nid, maxlength: String(core.MAX_NAME), autocomplete: 'off', spellcheck: 'false', placeholder: 'Name', 'aria-label': `Name for message ${m.n}`, 'data-key': m.key,
    on: { input: () => { core.setWho(m, nameIn.value); clearFieldError(); paintMsg(m); } } });
  nameIn.value = m.who;
  const badge = h('span', { class: 'tag warn pv-badge', id: nextId('pv-chk') }, icon('alert'), 'Check this');
  const pick = h('span', { class: 'tag warn pv-pick', id: nextId('pv-pick') }, icon('alert'), 'Pick who wrote this');
  const who = h('span', { class: 'pv-who' });
  const ok = h('button', { class: 'btn btn-ghost btn-sm', type: 'button', 'aria-label': `It is right, message ${m.n}`, on: { click: () => { core.markRight(m); paintMsg(m); paintCounter(); announce(`Message ${m.n} marked as right.`); } } }, icon('check'), 'It is right');
  const merge = h('button', { class: 'btn btn-ghost btn-sm', type: 'button', 'aria-label': `Merge with the previous, message ${m.n}`, on: { click: () => mergeUp(m) } }, xicon('up'), 'Merge with the previous');
  const del = h('button', { class: 'btn btn-ghost btn-sm', type: 'button', 'aria-label': `Delete, message ${m.n}`, on: { click: () => removeOne(m) } }, icon('trash'), 'Delete');
  const time = core.timeLabel(m.t);
  const li = h('li', { class: 'pv-msg', 'data-key': m.key },
    h('div', { class: 'pv-top' }, who, h('span', { class: 'pv-n' }, `#${m.n}`), time ? h('span', { class: 'pv-time' }, time) : null, badge, pick),
    ta,
    h('div', { class: 'pv-acts' }, m.named ? nameIn : seg, ok, merge, del));
  R.rows.set(m.key, { li, who, badge, pick, ta, radios, labels, ok, merge, nameIn });
  paintMsg(m);
  return li;
}
function goneNode(m) {
  const undoBtn = h('button', { class: 'link-btn', type: 'button', 'aria-label': `Undo, message ${m.n}`, on: { click: () => undoOne(m) } }, 'Undo');
  const li = h('li', { class: 'pv-gone', 'data-key': m.key }, h('span', null, m.gone === 'merged' ? `Message ${m.n} was merged into the one before.` : `Message ${m.n} was deleted.`), undoBtn);
  R.rows.set(m.key, { li, gone: true, undo: undoBtn });
  return li;
}
function paintMsg(m) {
  const r = R && R.rows.get(m.key);
  if (!r || r.gone) return;
  const known = core.sideKnown(m), need = core.needsCheck(m), who = core.speaker(P.edit, m), shown = m.named || known;
  r.li.dataset.side = known ? m.side : 'unknown';
  r.li.dataset.check = need ? 'true' : 'false';
  r.who.textContent = m.named ? (who || 'Name?') : known ? nameFor(m.side) : 'Who wrote this?';
  r.ta.setAttribute('aria-label', `Message ${m.n}${shown ? `, ${m.named ? (who || 'no name yet') : nameFor(m.side)}${known ? `, ${m.side}` : ''}` : ', side not picked'}`);
  const missing = m.named ? !who : !known;                                       // "Pick who wrote this" only when the name is really missing: no side picked, or a name box that is empty
  r.badge.hidden = !need; r.ok.hidden = !need; r.pick.hidden = !missing;
  if (need) descAdd(r.ta, r.badge.id); else descDrop(r.ta, r.badge.id);        // a screen reader hears "Check this" after the message
  if (missing) descAdd(r.ta, r.pick.id); else descDrop(r.ta, r.pick.id);
  for (const s of ['left', 'right']) { r.radios[s].checked = m.side === s; r.labels[s].textContent = nameFor(s); }
  r.merge.disabled = !core.previousKept(P.edit, m.key);
}
function paintCounter() {
  if (!R || !R.counter) return;
  const c = core.counts(P.edit), t = core.countText(c);
  if (R.counter.textContent !== t) R.counter.textContent = t;
  R.next.disabled = c.toCheck === 0;
  const note = c.toCheck ? `${plural(c.toCheck, 'message')} still ${c.toCheck === 1 ? 'says' : 'say'} "Check this". You can continue anyway.` : '';
  if (R.foot.textContent !== note) R.foot.textContent = note;
}

function fit(ta) { ta.style.height = 'auto'; ta.style.height = `${ta.scrollHeight + 3}px`; }
function fitAll() {
  if (!R || !R.list || !R.list.isConnected) return;
  const all = [...R.list.querySelectorAll('textarea')];
  all.forEach((t) => { t.style.height = 'auto'; });
  const hs = all.map((t) => t.scrollHeight);
  all.forEach((t, i) => { t.style.height = `${hs[i] + 3}px`; });
}

function rebuild() { clearFieldError(); buildList(); paintCounter(); requestAnimationFrame(fitAll); }
function removeOne(m) {
  core.removeMsg(P.edit, m.key);
  rebuild();
  const r = R.rows.get(m.key);
  if (r && r.undo) r.undo.focus();
  announce(`Message ${m.n} was deleted. Undo is next to it.`);
}
function mergeUp(m) {
  const prev = core.mergePrev(P.edit, m.key);
  if (!prev) return;
  rebuild();
  const r = R.rows.get(prev.key);
  if (r && r.ta) { r.ta.focus(); }
  announce(`Message ${m.n} was merged into message ${prev.n}.`);
}
function undoOne(m) {
  core.restore(P.edit, m.key);
  rebuild();
  const r = R.rows.get(m.key);
  if (r && r.ta) r.ta.focus();
  announce(`Message ${m.n} is back.`);
}
function jumpNext() {
  const m = core.nextToCheck(P.edit, R.last);
  const r = m && R.rows.get(m.key);
  if (!r || !r.ta) return;
  r.ta.scrollIntoView({ block: 'center' });
  r.ta.focus({ preventScroll: true });
}

function showErr(node) { mount(R.err, node || null); }
// aria-describedby holds a list of ids: each part adds and takes away only its own
const descIds = (el) => (el.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean);
function descAdd(el, id) { const a = descIds(el); if (!a.includes(id)) { a.push(id); el.setAttribute('aria-describedby', a.join(' ')); } }
function descDrop(el, id) { const a = descIds(el).filter((x) => x !== id); if (a.length) el.setAttribute('aria-describedby', a.join(' ')); else el.removeAttribute('aria-describedby'); }
// One problem at a time, shown next to the thing to fix, and read out when it appears.
function clearFieldError() {
  const e = R && R.ferr;
  if (!e) return;
  e.node.remove();
  if (e.target) { e.target.removeAttribute('aria-invalid'); descDrop(e.target, e.node.id); }
  R.ferr = null;
}
function showFieldError(field, text, part) {
  clearFieldError();
  const row = R.rows.get(field) || {};
  const target = field === 'left' || field === 'right' ? R.name[field] : (part === 'name' && row.nameIn ? row.nameIn : row.ta);
  if (!target) return false;
  const id = nextId('pv-err'), node = h('p', { class: 'field-error', id, role: 'alert' }, text);
  if (field === 'left' || field === 'right') target.parentElement.append(node); else target.after(node);
  target.setAttribute('aria-invalid', 'true');
  descAdd(target, id);
  R.ferr = { node, target };
  return true;
}
function setBusy(on) {
  if (!R || !R.body) return;
  R.body.inert = on;
  R.body.setAttribute('aria-busy', String(on));
  R.go.disabled = on; R.back.disabled = on;
  mount(R.go, on ? h('span', { class: 'spinner-inline', 'aria-hidden': 'true' }) : null, on ? 'Continuing' : 'Looks right, continue', on ? null : icon('arrow-right'));
}
function focusField(field, part) {
  if (field === 'left' || field === 'right') { R.name[field].focus(); return; }
  const r = R.rows.get(field);
  const el = r && (part === 'name' && r.nameIn ? r.nameIn : r.ta);
  if (el) { el.scrollIntoView({ block: 'center' }); el.focus({ preventScroll: true }); }
}

async function confirm() {
  if (P.phase !== 'check') return;
  const E = P.edit, v = core.validate(E);
  if (!v.ok) {
    if (v.field === 'none') { const box = callout('error', 'Nothing to continue with', h('p', null, v.reason)); showErr(box); box.setAttribute('tabindex', '-1'); box.focus(); return; }
    showErr(null);
    showFieldError(v.field, v.short, v.part);
    focusField(v.field, v.part);
    return;
  }
  clearFieldError();
  showErr(null);
  const id = P.ocr.ocr_id, l = lim();
  P.phase = 'sending'; setBusy(true);
  try {
    const u = await api.ocrConfirm(id, core.buildConfirm(E));
    const v2 = viewOf();
    resetFlow({ forget: false });
    letGoText(id);                                              // the text is not needed any more: a delete that fails is kept and tried again (forget.js)
    v2.hooks.onUploaded(u);
  } catch (e) {
    if (P.phase !== 'sending') return;
    P.phase = 'check';
    const d = describeError(e, { maxPicMb: l.mb, maxPages: l.pages, maxFiles: l.files, maxMb: l.mb });
    if (e && e.code === 'ocr_not_found') {                      // the text was forgotten (an hour went by): the pictures are still here
      letGoText(id);                                            // the server has nothing under this id: the page stops holding it (and a later page of the tab does not ask about it)
      P.ocr = null; P.edit = null; P.gate = false; P.phase = 'choose'; P.error = d;
      redraw(); sync(); focusSoon(viewOf().host.querySelector('.callout.error'));
      return;
    }
    setBusy(false);
    // the server found something the page did not: it is shown next to the thing to fix
    const at = { invalid_names: 'left', names_needed: 'left', same_names: 'right' }[e && e.code];
    if (at && showFieldError(at, d.text)) { focusField(at); return; }
    if (e && e.code === 'sides_needed') {
      const m = core.kept(E).find((x) => !x.named && !core.sideKnown(x));
      if (m && showFieldError(m.key, 'Pick who wrote this message.')) { focusField(m.key); return; }
    }
    const box = callout('error', d.title, h('p', null, d.text));
    box.setAttribute('tabindex', '-1');
    showErr(box); box.focus();
  }
}
async function backToPictures() {
  if (core.isDirty(P.edit) && !(await confirmDialog({ title: 'Go back to the pictures?', text: 'The text you fixed is forgotten. You can read the pictures again.', confirm: 'Go back' }))) return;
  const id = P.ocr && P.ocr.ocr_id;
  letGoText(id);
  P.ocr = null; P.edit = null; P.gate = false; P.phase = 'choose'; P.error = null; P.notice = null;
  redraw(); sync(); focusHead();
}

/* ---------- leaving the flow ---------- */
// Everything is forgotten: the pictures here, and the text on the server.
// The page goes away. persisted false: it really unloads (a reload, the tab closes, the address changes), so the server lets go of the picture text now. persisted true: it only goes into the back/forward cache
// (the person went to another site and may come Back), and the text that was checked waits for that Back, like the upload and the results do (forget.js). Before, it was deleted here although the page came back
// whole: "Looks right, continue" then said "The text was forgotten" and the corrections were lost (audit wave 4, PG-08). The server forgets what nobody asks for again (README), and a text that is gone by then is said so by ocr_not_found.
export function textOnPageHide(e) {
  if (e && e.persisted) return false;
  const id = (P.ocr && P.ocr.ocr_id) || (P.job && P.job.id);
  if (!id) return false;
  letGoText(id, true);
  return true;
}
export function resetFlow({ forget = true } = {}) {
  if (P.job) P.job.stop = true;
  const id = (P.ocr && P.ocr.ocr_id) || (P.job && P.job.id);
  if (forget) letGoText(id);
  if (R && R.ro) R.ro.disconnect();
  R = null;
  Object.assign(P, fresh());
}

/* ---------- things that belong to the whole page, set up once ---------- */
const hasFiles = (e) => !!(e.dataTransfer && [...(e.dataTransfer.types || [])].includes('Files'));
function wireHost(host) {
  host.addEventListener('dragover', (e) => { if (!hasFiles(e)) return; e.preventDefault(); if (P.phase === 'choose') host.classList.add('over'); });
  host.addEventListener('dragleave', (e) => { if (!host.contains(e.relatedTarget)) host.classList.remove('over'); });
  host.addEventListener('drop', (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault(); host.classList.remove('over');
    if (P.phase === 'choose') viewOf().hooks.onFiles([...e.dataTransfer.files]);
    else toast('Finish this step first. Then you can add more pictures.');
  });
}
function bindOnce() {
  if (P.bound) return;
  P.bound = true;
  // a file dropped by mistake must not open in the browser and wipe the text that was checked
  for (const ev of ['dragover', 'drop']) window.addEventListener(ev, (e) => { if (P.phase !== 'idle' && hasFiles(e)) e.preventDefault(); });
  // a picture pasted from the clipboard (a screenshot) is added like a dropped one, but only on the Upload step and only when no chat is loaded
  document.addEventListener('paste', (e) => {
    const v = viewOf();
    if (!v || S.upload || !v.hooks.root.isConnected || (P.phase !== 'idle' && P.phase !== 'choose')) return;
    const files = [...((e.clipboardData && e.clipboardData.files) || [])];
    if (!files.length || !files.every((f) => core.kindOf(f) === 'image')) return;
    e.preventDefault();
    v.hooks.onFiles(files);
  });
  // a person who leaves while the picture text is on screen forgets it on the server too (a page that only goes into the back/forward cache keeps it for the Back, see textOnPageHide)
  window.addEventListener('pagehide', (e) => { if (!MOCK) textOnPageHide(e); });
  window.addEventListener('beforeunload', (e) => { if ((P.phase === 'check' || P.phase === 'sending') && P.edit && core.isDirty(P.edit)) { e.preventDefault(); e.returnValue = ''; } });
  document.addEventListener('ptb:reset', () => { if (P.phase !== 'idle') resetFlow(); });
  // "Start over" in the header: with pictures on the page it asks first, then forgets them
  const restart = document.getElementById('btn-restart');
  if (restart) restart.addEventListener('click', async (e) => {
    if (P.phase === 'idle' || S.upload) return;
    e.stopImmediatePropagation();
    const ok = await confirmDialog({ title: 'Start over?', text: 'The pictures and any text you checked are forgotten.', confirm: 'Start over' });
    if (!ok) return;
    resetFlow();
    const v = viewOf();
    if (v) { v.ctx.go('upload'); toast('Started over.'); }
  }, true);
}

/* ---------- ?mock=1: pictures to try the screens with ---------- */
async function demo() {
  const mode = new URLSearchParams(location.search).get('ocrdemo');
  if (!mode) return;
  try {
    const m = await import('./ocr_mock.js');
    const files = await m.demoFiles(mode === 'pdf' ? 0 : mode === 'one' ? 1 : 4);
    add(files);
    if (mode === 'read' || mode === 'check') start();
  } catch { /* the demo is optional */ }
}
