// Small page helpers shared by the review page parts: pictures, the page lock for a full-screen layer, the "Undo" message and the reviewer's name.
import { h, mount, svgEl } from './dom.js';
import { icon } from './icons.js';
import { cleanName } from './review_core.js';

/* ---------- pictures: every answer has its own shape and its own word, never colour alone ---------- */
const CIRCLE = 'M3 12a9 9 0 1 0 18 0a9 9 0 1 0 -18 0z';
const SHAPES = {
  right: [CIRCLE, 'M8 12.5l3 3 5-6'],
  wrong: [CIRCLE, 'M9 9l6 6M15 9l-6 6'],
  not_sure: [CIRCLE, 'M9.6 9.4a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1.1 1-1.1 1.7M12 16.6h.01'],
  clipboard: ['M9 4h6v3H9zM7 5.5H5v15h14v-15h-2', 'M9 14l2 2 4-4'],
  undo: ['M9 5L4 10l5 5', 'M4 10h9a6 6 0 0 1 0 12h-3'],
  graph: ['M4 20V10M10 20V4M16 20v-8M22 20H2'],
  folder: ['M3 7a1 1 0 0 1 1-1h5l2 2h8a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z'],
  copy: ['M9 9h11v11H9z', 'M5 15H4V4h11v1'],
};
export function rvIcon(name, cls) {
  if (name === 'partly') {
    return svgEl('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '1.8', 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true', focusable: 'false', class: cls || null },
      svgEl('path', { d: CIRCLE }), svgEl('path', { d: 'M12 3a9 9 0 0 0 0 18z', fill: 'currentColor' }));
  }
  const paths = SHAPES[name];
  if (!paths) return icon(name, cls);
  return svgEl('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '1.8', 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true', focusable: 'false', class: cls || null },
    ...paths.map((d) => svgEl('path', { d })));
}

/* ---------- a full-screen layer: the page behind it cannot be reached, but the layer never traps ---------- */
// The queue and the Review and teaching page are full-screen tasks. They close with Esc, with their own buttons, with the Back button of the browser (the layer holds one history entry for that),
// and with "Back to results" or a step of the row of steps in their header (the steps of the page itself lie behind the layer). `close` is what closes this layer; lockPage(false) is called when it has closed.
// The sheet of Ask Felixa, the sheet of the Empathy window and the Help drawer cover the page too, and hold a history entry in the same way (holdBack): the Back button closes them and nothing else moves.
const BEHIND = '.topbar, .area-bar, .privacy-strip, .shell, .footer, .skip, #chat-root, .settings-dock';
let layers = [], pageLayer = null, expected = 0, later = [], stepsOf = { list: [], go: null, ok: () => true };          // layers: what holds a history entry now, the one opened last on top
export function lockPage(on, close) {
  document.querySelectorAll(BEHIND).forEach((n) => { if (on) n.setAttribute('inert', ''); else n.removeAttribute('inert'); });
  document.body.classList.toggle('rv-open', !!on);
  if (on) { if (pageLayer) layers = layers.filter((x) => x !== pageLayer); pageLayer = layerEnter(close); }
  else { const l = pageLayer; pageLayer = null; layerLeave(l); }
}
export const layerOpen = () => layers.length > 0;
function layerEnter(close) {
  const l = { close: typeof close === 'function' ? close : () => {}, pushed: false, hash: location.hash };
  try { history.pushState({ ptbLayer: 1 }, '', location.href); l.pushed = true; } catch { /* no history entry: Esc and the buttons still close it */ }
  layers.push(l);
  return l;
}
function layerLeave(l) {
  const i = l ? layers.indexOf(l) : -1;
  if (i < 0) return;                                                                                         // it is not held any more: the Back button already closed it
  layers.splice(i, 1);
  if (l.pushed && history.state && history.state.ptbLayer) { expected++; history.back(); }          // the layer closed by itself: its history entry goes too (the page ignores the event that this causes)
}
// A sheet or a drawer that covers the page holds one history entry while it is open, so that the Back button closes it and nothing else moves. `close` closes it. Returns what to call when it has closed by itself (a button, Escape, a change of width).
export function holdBack(close) { const l = layerEnter(close); return () => layerLeave(l); }
// app.js asks on every popstate. true: the event was the layer's (its own Back, or the Back that it asked for itself), and the page must not move. A typed address closes the layer too, and the page then goes there (false).
export function layerPopstate() {
  if (expected > 0) { expected--; flush(); return true; }
  if (!layers.length) return false;
  const l = layers.pop(); l.pushed = false;
  l.close();
  return location.hash === l.hash;
}
// What is to be done after a layer has gone: when the layer's history entry is still being taken away (history.back() is not at once) the work waits for it, because a step pushed on the history before that would be taken away instead.
function flush() { const todo = later; later = []; setTimeout(() => todo.forEach((f) => f()), 0); }
export function afterLayer(fn) {
  if (expected <= 0) { fn(); return; }
  later.push(fn);
  setTimeout(() => { if (later.includes(fn)) { later = later.filter((f) => f !== fn); expected = Math.max(0, expected - 1); fn(); } }, 600);          // the Back never came (nothing to go back to): do it anyway
}
// The steps of the page, for the row in the header of a layer: [{ id, label }], what to do when one is chosen, and which ones can be reached. Set by app.js.
export function setLayerSteps(o) { stepsOf = { list: o.list || [], go: o.go || null, ok: o.ok || (() => true) }; }
// "Back to results" (the steps of a new analysis are in the menu on the left). It closes the layer first (close({ quiet: true })), then the page goes there.
export function layerNav(close) {
  const pick = (id) => { close({ quiet: true }); afterLayer(() => { if (stepsOf.go) stepsOf.go(id); }); };
  return h('nav', { class: 'rv-steps', 'aria-label': 'Go to a step' },
    h('button', { class: 'btn btn-sm btn-primary', type: 'button', 'data-fkey': 'rv:to-results', on: { click: () => pick('results') } }, icon('arrow-left'), 'Back to results'));          // only "Back to results": the steps are in the menu on the left (owner request 2026-11-09)
}
export const typingIn = (el) => !!el && el instanceof Element && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) && !/^(radio|checkbox|button|submit)$/i.test(el.type || ''));
// Only a modal dialog (a question that must be answered) stops the keys of the Review. A window that is open beside the page, like the Empathy window, does not.
export const dialogOpen = () => { try { return !!document.querySelector('dialog:modal'); } catch { return !!document.querySelector('dialog[open]'); } };

/* ---------- the "Undo" message ---------- */
let host = null, timer = null, stop = null;
function toastHost() {
  if (host && host.isConnected) return host;
  host = h('div', { id: 'rv-toast-host', class: 'rv-toast-host' });
  document.body.append(host);
  return host;
}
// A short message with one button. Returns a function that removes it. The words are hidden from screen readers here because announce() already says them.
export function toastAction(text, label, onPress, ms = 9000) {
  const box = toastHost();
  clearTimeout(timer);
  const gone = () => { clearTimeout(timer); mount(box); if (stop === gone) stop = null; };
  stop = gone;
  mount(box, h('div', { class: 'toast rv-toast' },
    h('span', { 'aria-hidden': 'true' }, text),
    h('button', { class: 'rv-toast-btn', type: 'button', 'aria-label': `${label} my last review`, on: { click: () => { gone(); onPress(); } } }, rvIcon('undo'), label)));
  timer = setTimeout(gone, ms);
  return gone;
}
export function toastQuiet(text, ms = 5000) {
  const box = toastHost();
  clearTimeout(timer);
  mount(box, h('div', { class: 'toast rv-toast', 'aria-hidden': 'true' }, text));
  timer = setTimeout(() => mount(box), ms);
}
export const hideToast = () => { if (stop) stop(); else if (host) mount(host); };

/* ---------- the name on the reviews: typed once ---------- */
// The name is written to this browser only once the person keeps their reviews (the tick, or reviews already kept). Before that it lives in this page only,
// and a name that an earlier version left in the browser is taken out again, because "Nothing is stored unless you keep your reviews".
const NAME_KEY = 'ptb-reviewer';
let name = 'Me', kept = false;
try { name = cleanName(localStorage.getItem(NAME_KEY)); } catch { name = 'Me'; }
export const getReviewer = () => name;
export const nameIsKept = () => kept;
function store() {
  try { if (kept) localStorage.setItem(NAME_KEY, name); else localStorage.removeItem(NAME_KEY); } catch { /* not remembered, still works */ }
}
// Says whether the person keeps their reviews. Only then is the name remembered in this browser.
export function keepReviewerName(on) { kept = !!on; store(); }
// Only what the server accepts in a name stays (letters, numbers, spaces and . ' -). Nothing typed here is part of a review.
export function setReviewer(v) {
  name = cleanName(v);
  if (kept) store();
  return name;
}
