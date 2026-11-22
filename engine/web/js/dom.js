import { splitScreenOnly } from './wording.js';
// Tiny DOM builder. Strings become text nodes (never HTML), so data cannot inject markup.
export function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  setProps(el, props);
  add(el, kids);
  return el;
}

export function svgEl(tag, attrs, ...kids) {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs || {})) if (v != null && v !== false) el.setAttribute(k, v === true ? '' : v);
  add(el, kids);
  return el;
}

function setProps(el, props) {
  if (!props) return;
  for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k === 'text') el.textContent = v;
    else if (k === 'on') for (const [ev, fn] of Object.entries(v)) el.addEventListener(ev, fn);
    else if (k === 'style') for (const [p, val] of Object.entries(v)) el.style.setProperty(p, val);
    else if (k === 'dataset') for (const [dk, dv] of Object.entries(v)) el.dataset[dk] = dv;
    else if (k === 'value' || k === 'checked' || k === 'disabled' || k === 'selected' || k === 'hidden' || k === 'open') el[k] = v;
    else el.setAttribute(k, v === true ? '' : String(v));
  }
}

function add(el, kids) {
  for (const k of kids.flat(Infinity)) {
    if (k == null || k === false || k === true) continue;
    el.append(k instanceof Node ? k : document.createTextNode(String(k)));
  }
}

// Text from the server, with a sentence for the screen only ("Move the meter up to see weaker signs.") in a span that the printed report hides.
export function printable(text) {
  return splitScreenOnly(text).map((p) => (p.screen ? h('span', { class: 'no-print' }, p.text) : p.text));
}

// A name from the chat, in an island of its own. <bdi> is isolated from the text around it (unicode-bidi: isolate, and it works out its own direction from the name), so a name written right to left cannot pull the arrow,
// the colon or the next name with it: "Maya → Omar" reads sender, arrow, receiver from left to right, whatever the two names are written in. Use it for every element that holds only a name.
export const bdi = (name, props) => (name == null || name === '' ? null : h('bdi', props, name));
// A list of names with a separator between them, each in its own island: "Maya, Omar".
export const bdiList = (names, sep = ', ') => (Array.isArray(names) ? names : []).flatMap((n, i) => (i ? [sep, bdi(n)] : [bdi(n)]));

export function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); return el; }
export function mount(el, ...kids) { clear(el); add(el, kids); return el; }

let uid = 0;
export const nextId = (p = 'id') => `${p}-${++uid}`;

export function parseDate(s) {
  if (!s) return null;
  const str = String(s);
  const d = new Date(/^\d{4}-\d{2}-\d{2}$/.test(str) ? `${str}T00:00` : str.replace(' ', 'T'));
  return isNaN(d) ? null : d;
}
export function fmtDate(s, withTime = true) {
  if (!s) return '';
  const d = parseDate(s);
  if (!d) return String(s);
  const o = { day: 'numeric', month: 'short', year: 'numeric' };
  if (withTime) { o.hour = '2-digit'; o.minute = '2-digit'; }
  return d.toLocaleString(undefined, o);
}
export const plural = (n, one, many) => `${Number(n).toLocaleString()} ${n === 1 ? one : (many || one + 's')}`;
export const clamp = (x, a, b) => Math.min(b, Math.max(a, x));

// A new random id, 22 characters of A-Z a-z 0-9 _ - (what the server accepts for the id of a reading: the page picks it, so it can ask how far the reading is while its request is still open).
export function randomId() {
  const b = new Uint8Array(16);
  (globalThis.crypto || window.crypto).getRandomValues(b);
  return btoa(String.fromCharCode(...b)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

// The app frame (from 1180 px): the window does not scroll, the content pane (#main) does. These give the thing that scrolls and where it is, so the code that keeps a place on the page works in both layouts.
const FRAME = typeof matchMedia === 'function' ? matchMedia('(min-width: 1180px) and (min-width: 73.6875rem)') : null;
export const scroller = () => (FRAME && FRAME.matches && document.getElementById('main')) || window;
export const scrolled = () => { const s = scroller(); return s === window ? window.scrollY : s.scrollTop; };
