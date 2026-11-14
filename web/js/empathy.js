// The Empathy window: a separate window that opens from the Empathy row of the Tracks block ("Open the Empathy window").
// It has two contents. For a run that the AI read for empathy (the row carries `reading`) it shows the owner's definition of online empathy, the three components, six signs in the wording, the same over time, the
// direction, how well the reading agrees with three AI helpers, and what it does not say (empathy_read.js). For a run read by the word rules, or one in which the AI could not read, it shows the word count: the share of
// messages with caring wording in each stretch, where those messages sit, how the first third of the stretches compares with the last third, a few of the messages, what counts and what does not, and a plain note that the six
// signs need an AI. The word count says nothing about agreement: no figure was measured for it.
// It describes messages, never people: in the word count an example shows the message number, the time and the words, and not who wrote it. Nothing here is proven.
// It does not block the page (owner, 2026-11-03: "do not block navigation"). From 1100 px wide it is a floating panel (dialog.show(): the page behind stays usable, its own Escape key, no backdrop, no scroll lock, no history
// entry). Below 1100 px it is a sheet over the page (dialog.showModal(), as Ask Felixa's sheet): the page behind it cannot be reached, so the Back button closes it, and nothing else moves (the sheet holds one history entry
// while it is open: review_kit.holdBack). It never uses lockPage.
// The window is a snapshot of one result. refreshEmpathy() (window.PTB_EMPATHY.refresh) draws it again when the result changes under it (the AI finishes) and closes it when the result has no Empathy row any more;
// window.PTB_EMPATHY.close() closes it when the result goes away. A printed report does not include it (print.css hides every dialog).
import { h, mount, nextId, plural, scroller, scrolled } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { holdBack } from './review_kit.js';
import { trackSource, trackDirLabel } from './live.js';
import { num, pct, seen, range, cap, seriesOf, section, stretchChart, strip, trendBlock, needBlock, examplesBlock, tableBlock, fit, sure, byRules, peakOf } from './empathy_parts.js';
import { readingBody } from './empathy_read.js';

export const WINDOW_KEY = 'empathy';
export const OPEN_LABEL = 'Open the Empathy window';
export const WIDE_PX = 1100;               // from this width the window floats and the page stays usable; below it the window is a sheet (the width at which Ask Felixa docks: chat.js)
// Made-up lines, to show what counts. None of them is from a chat or from a measured set. The word rules count the lines that are not in RULES_MISS (tests/test_tracks_window.py checks that against the rules).
const COUNTS = ['That sounds really hard.', 'I am sorry I hurt you.', 'How are you doing today?', 'I am here if you want to talk.'];
const RULES_MISS = ['How are you doing today?'];
const NOT_COUNTS = ['Sorry you feel that way.', 'I understand, but you are wrong.', 'Thanks for sending the file.', 'Sorry I am late, my train was slow.'];
const STEPS_AI = ['The AI reads each message.', 'It marks the ones that acknowledge a feeling or care for the other side.'];
const STEPS_RULES = ['The word rules look at each message.', 'A message counts when its wording matches a rule for caring wording. The rules read English only.'];
const STEPS_SAME = ['The messages read are cut into up to 12 stretches.', 'Each bar is the share of marked messages in its stretch.', 'The first third of the bars is compared with the last third.'];
// The notes that say why the window has only the word count (a run with the AI that sent no six signs says nothing: an older server).
export const NOTE_RULES = 'The six signs of empathy need an AI to read the chat. This window shows the word count only. To read them with an AI, go to the Engine step and run again.';
export const NOTE_WAIT = 'The AI is still reading. The six signs will appear here when it is done.';
export const NOTE_STOPPED = 'The AI did not finish, so this is the word count. The six signs are not shown. You can run again.';
export const NOTE_FAILED = 'The AI could not read the messages for empathy, so this is the word count. The six signs are not shown. You can run again.';

let current = null;                       // { dlg, opener, content, status, returnFocus, ro, modal, ... } while the window is open

// ---- the word-count content (a row with no `reading`) -------------------------------------------------------------------------------------------------------------------------------------------------
function stats(t) {
  const series = seriesOf(t), pk = peakOf(t), p = pk >= 0 ? series[pk] : null;
  const tile = (k, v, sub) => h('div', { class: 'emp-stat' }, h('span', { class: 'k' }, k), h('b', null, v), sub ? h('span', { class: 'sub' }, sub) : null);
  const none = !seen(t) ? 'Nothing was read' : num(t.hits) ? 'No single peak' : 'Not detected';
  const said = (s) => (seen(s) ? `${num(s.hits)} of ${num(s.read)}` : 'not read');
  return h('div', { class: 'emp-stats' },
    tile('Messages read', num(t.read).toLocaleString()),
    tile('With caring wording', num(t.hits).toLocaleString(), num(t.read) ? `${pct(num(t.hits) / num(t.read))} of those read` : ''),
    tile('Most in', p ? cap(range(p.from_n, p.to_n)) : none, p ? said(p) : ''),
    tile('Which way', seen(t) ? trackDirLabel(t) : 'Nothing was read', ''),
    sure(t) ? tile('How sure the AI was', `${sure(t).clear} clear`, `${sure(t).likely} likely`) : null);
}

function countsBlock(t) {
  const rules = byRules(t), yes = rules ? COUNTS.filter((l) => !RULES_MISS.includes(l)) : COUNTS;
  const col = (cls, title, ic, lines) => h('div', { class: cls }, h('h4', null, title), h('ul', null, lines.map((l) => h('li', null, icon(ic), h('span', null, l)))));
  return h('div', null,
    h('div', { class: 'emp-cn' }, col('yes', 'Counts', 'check', yes), col('no', 'Does not count', 'x', NOT_COUNTS)),
    h('p', { class: 'small muted' }, rules
      ? 'These lines are made up. The word rules match English phrases. They do not look at the messages around, so they miss many.'
      : 'These lines are made up. A message is judged in its place in the chat, so the same words can count in one place and not in another.'));
}

function flowBlock(t) {
  return h('ol', { class: 'emp-flow' }, [...(byRules(t) ? STEPS_RULES : STEPS_AI), ...STEPS_SAME].map((s) => h('li', null, s)));
}

// The other ticked tracks, in the same stretches and on the same scale as Empathy.
function sideBlock(R, t) {
  const rate = (s) => (seen(s) ? num(s.hits) / num(s.read) : 0), said = (s) => (seen(s) ? `${num(s.hits)} of ${num(s.read)}` : 'not read');
  const rows = (R.tracks || []).filter((x) => Array.isArray(x.series) && x.series.length === seriesOf(t).length);
  if (rows.length < 2) return null;
  const ceil = Math.max(0.05, ...rows.flatMap((x) => x.series.map(rate)));
  return section('Next to the other tracks', 'The same stretches and the same scale in every row. Side by side does not show that one causes another.',
    h('div', { class: 'emp-side' }, rows.map((x) => h('div', { class: 'emp-srow', 'data-key': x.key, style: { '--tc': `var(--sc-${Math.min(7, Math.max(1, num(x.colour) || 1))})` } },
      h('span', { class: 'name' }, x.name, x.key === t.key ? h('small', null, 'this window') : null),
      h('div', { class: 'trk-bars', role: 'img', 'aria-label': `${x.name}, stretch by stretch. ${x.series.map((s) => `${range(s.from_n, s.to_n)}: ${said(s)}`).join('; ')}.` },
        x.series.map((s) => h('i', { class: !seen(s) ? 'unread' : num(s.hits) ? 'on' : '', style: seen(s) ? { height: `${num(s.hits) ? Math.max(12, Math.round((rate(s) / ceil) * 100)) : 4}%` } : null }))),
      h('span', { class: 'v small muted' }, `${plural(num(x.hits), 'message')} of ${num(x.read).toLocaleString()}`)))));
}

// No figure of agreement is quoted here: the word count was not measured against anything, and a row from an older server has no six signs to measure.
function trustBlock(R, t) {
  const tr = R.tracks_read || {}, by = !byRules(t) || tr.by === 'ai', label = String(tr.model_label || '').trim();
  const kids = [];
  if (by) kids.push(h('p', null, `${label ? `This run was read by ${label}. ` : ''}The AI can be wrong, and it can miss caring wording.`));
  else kids.push(h('p', null, 'Word rules read English wording only. They miss many caring messages.'));
  kids.push(h('p', null, 'Treat each mark as a question, not an answer.'));
  if (t.limit) kids.push(h('p', { class: 'emp-limit' }, t.limit));
  return section('How far to trust this', null, h('div', { class: 'emp-trust' }, kids));
}

// Why there is no reading: the word rules read it (or the AI is still at its first look), or the AI could not read. A row the AI counted (an older server) needs no note.
export function noReadingNote(R, t, live) {
  if (!byRules(t)) return null;
  const tr = R.tracks_read || {}, eng = R.summary?.engine_used?.key ?? S.engine.key;
  if (tr.stage === 'partial') return live ? NOTE_WAIT : NOTE_STOPPED;
  return eng === 'rules' ? NOTE_RULES : NOTE_FAILED;
}

function wordCountBody(R, t, live, lead, exBlock, pin) {
  const examples = Array.isArray(t.examples) ? t.examples : [];
  return [
    lead,
    stats(t),
    section('Stretch by stretch', 'Each bar is one stretch of the chat. A taller bar means more of its messages had caring wording. In a short chat one message moves a bar a lot.', stretchChart(t), tableBlock(t)),
    section('Where they sit', 'Each line is a message with caring wording. A numbered pin points to an example below.', strip(t, examples, pin)),
    section('Up, down or about the same?', 'Felixa compares the first third of the stretches with the last third.', trendBlock(t)),
    section('Is there enough to say?', null, needBlock(t)),
    section('Examples from this chat', 'A few of the messages Felixa counted, picked evenly from them. It can be wrong about any of them.', exBlock),
    section('What counts, and what does not', null, countsBlock(t)),
    section('How this number is made', null, flowBlock(t)),
    sideBlock(R, t),
    trustBlock(R, t),
  ];
}

const hasReading = (t) => !!t && !!t.reading && typeof t.reading === 'object' && !Array.isArray(t.reading);
const titleOf = (t) => (hasReading(t) ? 'Empathy in this chat' : 'Empathy: caring wording in this chat');

function body(R, t, live) {
  const exBlock = examplesBlock(t);
  const pin = (i) => { const li = exBlock.children?.[i]; if (li) { li.scrollIntoView({ block: 'nearest' }); li.focus({ preventScroll: true }); } };
  const source = trackSource(R.tracks_read, { engineKey: R.summary?.engine_used?.key ?? S.engine.key, live });
  const reading = hasReading(t), note = reading ? null : noReadingNote(R, t, live);
  const lead = h('div', { class: 'emp-lead' },
    h('p', { class: 'emp-about' }, t.about || 'Messages that acknowledge a feeling or care for the other side.'),
    source ? h('p', { class: 'trk-source', 'data-kind': R.tracks_read?.by === 'ai' ? 'ai' : 'rules' }, icon(R.tracks_read?.by === 'ai' ? 'sparkle' : 'info'), h('span', null, source)) : null,
    note ? h('p', { class: 'emp-note', 'data-note': 'noreading' }, icon('info'), h('span', null, note)) : null,
    !seen(t) ? h('p', { class: 'muted' }, 'Nothing was read, so there is nothing to show.') : !reading && num(t.hits) < 3 ? h('p', { class: 'muted' }, 'Few or no messages were counted, so there is little to show.') : null);
  if (reading) return [lead, ...readingBody(R, t, seen(t) ? trackDirLabel(t) : 'Nothing was read')];
  return wordCountBody(R, t, live, lead, exBlock, pin);
}

// ---- the window --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
const rowOf = (R) => (Array.isArray(R?.tracks) ? R.tracks : []).find((x) => x && x.key === WINDOW_KEY);
// A row from a server that sends no numbers for the window (an older one) has no window.
export const hasWindow = (t) => !!t && t.key === WINDOW_KEY && Array.isArray(t.marked) && t.needs && typeof t.needs === 'object';
const reading = (t) => (hasReading(t) ? t.reading : null);
const signature = (t) => { const r = reading(t); return [t.source, t.hits, t.read, t.direction, seriesOf(t).length, r ? JSON.stringify([r.read, r.of, r.care_messages, r.failures && r.failures.count, r.distress && r.distress.moments, !!r.agreement, r.windows_failed]) : ''].join('|'); };

const mq = typeof matchMedia === 'function' ? matchMedia(`(min-width: ${WIDE_PX}px)`) : null;
export const isWide = () => !!mq && mq.matches;

// The page is narrower while the panel is open (empathy.css), so the words the person is reading move. The place is kept by hand (Safari has no scroll anchoring): the element under a point near the top of the page stays where it was on the screen.
function keepPlace(change) {
  let probe = scrolled() > 1 ? document.elementFromPoint(Math.min(300, window.innerWidth / 3), 140) : null;          // at the very top there is nothing to keep
  if (probe && probe.closest('dialog')) probe = null;
  const top = probe ? probe.getBoundingClientRect().top : 0;
  change();
  if (probe && probe.isConnected) { const d = probe.getBoundingClientRect().top - top; if (Math.abs(d) >= 1) scroller().scrollBy({ top: d, behavior: 'instant' }); }
}
const dock = (on) => { if (document.body.classList.contains('emp-docked') !== on) keepPlace(() => document.body.classList.toggle('emp-docked', on)); };   // the page keeps to the left of the floating panel (empathy.css)

// Puts the dialog on the screen in the way that fits the width: a floating panel (the page stays usable) or a sheet (the page is behind it and cannot be reached).
function present(me) {
  const modal = !isWide();
  me.modal = modal;
  me.dlg.classList.toggle('emp-float', !modal);
  me.dlg.classList.toggle('emp-sheet', modal);
  if (modal) { me.dlg.showModal(); if (!me.giveBack) me.giveBack = holdBack(() => closeEmpathy(true)); }          // the sheet covers the page: the Back button closes it and nothing else moves
  else { me.dlg.show(); letGo(me); }                                                                         // the floating panel holds no history entry
  dock(!modal);
}
const letGo = (me) => { const r = me.giveBack; me.giveBack = null; if (r) r(); };          // the history entry of the sheet goes with the sheet

export function openEmpathy(R, live, opener) {
  const t = rowOf(R);
  if (!hasWindow(t)) return false;
  closeEmpathy(false);
  const tid = nextId('emp-t');
  const closeBtn = h('button', { class: 'btn btn-ghost btn-icon emp-close', type: 'button', 'aria-label': 'Close the Empathy window', on: { click: () => closeEmpathy(true) } }, icon('x'));
  const content = h('div', { class: 'emp-body', tabindex: '0', role: 'region', 'aria-label': 'What the Empathy reading found in this chat' }, body(R, t, live));          // focusable: a keyboard user scrolls it with the arrow keys
  const status = h('p', { class: 'emp-update', role: 'status', hidden: true });
  const title = h('h2', { id: tid }, titleOf(t));
  const dlg = h('dialog', { class: 'emp-win', 'aria-labelledby': tid, style: { '--tc': `var(--sc-${Math.min(7, Math.max(1, num(t.colour) || 3))})` } },
    h('div', { class: 'emp-head' }, h('div', null, h('p', { class: 'emp-kicker' }, 'Track'), title), closeBtn), status, content);
  const me = { dlg, opener: opener || document.activeElement, content, status, title, returnFocus: true, sig: signature(t), source: t.source, ro: null, modal: false, moving: false, closeBtn };
  me.away = () => closeEmpathy(false);                                                    // Start over, a new chat or a deleted upload (app.js: refreshChat) closes it
  me.onDocKey = (e) => {                                                                     // Escape closes the floating panel also when the focus is on the page behind it (the panel is the last thing in the page, so a keyboard user would have to Tab through everything to reach it)
    if (e.key !== 'Escape' || e.defaultPrevented || current !== me || me.modal || dlg.contains(e.target)) return;
    if (document.querySelector('dialog:modal') || (e.target && e.target.closest && e.target.closest('dialog, [role=dialog], .drawer, .rv, .rv-overlay'))) return;          // a window or a drawer that is open has its own Escape
    closeEmpathy(true);
  };
  document.addEventListener('keydown', me.onDocKey);
  me.onMode = () => { if (me.modal === isWide()) { const inside = dlg.contains(document.activeElement); if (dlg.open) { me.moving = true; dlg.close(); } present(me); fit(content); if (inside) closeBtn.focus({ preventScroll: true }); } };
  dlg.addEventListener('close', () => {
    if (me.moving) { me.moving = false; return; }                                         // the window is only changing between the panel and the sheet
    document.removeEventListener('ptb:reset', me.away); document.removeEventListener('keydown', me.onDocKey); dock(false);
    letGo(me);
    if (mq && mq.removeEventListener) mq.removeEventListener('change', me.onMode);
    if (me.ro) me.ro.disconnect();
    dlg.remove();
    if (current === me) current = null;
    if (me.returnFocus) (me.opener && me.opener.isConnected ? me.opener : document.querySelector('[data-open-empathy]'))?.focus?.({ preventScroll: true });
  });
  dlg.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !e.defaultPrevented) { e.preventDefault(); closeEmpathy(true); } });          // its own Escape: a panel that does not hold the page does not close by itself
  document.addEventListener('ptb:reset', me.away);
  if (mq && mq.addEventListener) mq.addEventListener('change', me.onMode);
  document.body.append(dlg);
  current = me;
  present(me);
  closeBtn.focus({ preventScroll: true });
  fit(content);
  if (typeof ResizeObserver === 'function') { me.ro = new ResizeObserver(() => fit(me.content)); me.ro.observe(content); }
  return true;
}

// Closes the window. returnFocus: put the focus back on the button that opened it (the person closed it); false when the page is changing under it.
export function closeEmpathy(returnFocus = true) {
  const c = current;
  if (!c) return;
  current = null;
  c.returnFocus = returnFocus;
  if (c.dlg.open) c.dlg.close();
  else { document.removeEventListener('ptb:reset', c.away); document.removeEventListener('keydown', c.onDocKey); dock(false); letGo(c); if (mq && mq.removeEventListener) mq.removeEventListener('change', c.onMode); if (c.ro) c.ro.disconnect(); c.dlg.remove(); }
}

// Where the focus is inside the window, so that it can go back to the same place after the window is drawn again.
function focusMark(box) {
  const a = document.activeElement;
  if (!a || !box.contains(a)) return null;
  const pins = [...box.querySelectorAll('.emp-pin')], exs = [...box.querySelectorAll('.emp-ex > li')], sums = [...box.querySelectorAll('summary')];
  return pins.includes(a) ? { pin: pins.indexOf(a) } : exs.includes(a) ? { ex: exs.indexOf(a) } : sums.includes(a) ? { summary: sums.indexOf(a) } : { body: true };
}
function restoreFocus(box, m) {
  if (!m) return;
  const to = m.pin !== undefined ? box.querySelectorAll('.emp-pin')[m.pin] : m.ex !== undefined ? box.querySelectorAll('.emp-ex > li')[m.ex] : m.summary !== undefined ? box.querySelectorAll('summary')[m.summary] : null;
  (to || box).focus?.({ preventScroll: true });
}

// The result changed (the AI finished, or a new run): draw the open window again from it, or close it when there is no Empathy row to show. The scroll place, the focus and the tables that were open stay, and a line in the window
// says that the numbers changed (the page's own announcements are about the page behind, not about this window).
export function refreshEmpathy(R, live) {
  if (!current) return;
  const t = rowOf(R);
  if (!hasWindow(t)) { closeEmpathy(false); return; }
  const c = current, box = c.content, keep = box.scrollTop, mark = focusMark(box), opened = [...box.querySelectorAll('details')].map((d) => d.open), sig = signature(t), was = c.source;
  mount(box, body(R, t, live));
  box.querySelectorAll('details').forEach((d, i) => { if (opened[i]) d.setAttribute('open', ''); });
  c.title.textContent = titleOf(t);
  box.scrollTop = keep;
  fit(box);
  restoreFocus(box, mark);
  if (sig !== c.sig) {
    c.status.textContent = was !== 'ai' && t.source === 'ai' ? 'The AI finished reading. The numbers in this window changed.' : 'The numbers in this window changed.';
    c.status.hidden = false;
  }
  c.sig = sig; c.source = t.source;
}

export const isEmpathyOpen = () => !!current;
// The same content as a page of its own (empathy_page.js): the body, the title and the row of the result.
export { body as bodyOf, titleOf, rowOf };

// The page calls the window through this registry (steps.js and forget.js do not import this file): refresh(result, partial) when the result changes, close() when the result goes away.
if (typeof window !== 'undefined') window.PTB_EMPATHY = { refresh: (result, partial) => refreshEmpathy(result, partial), close: () => closeEmpathy(false) };
