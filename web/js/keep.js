// Keeps what a person was doing when a page is drawn again, for example when the AI finishes and the results are swapped:
// where they had scrolled to, which cards were open, and which button had the focus.
// Cards and sections carry data-anchor, open cards carry data-key, buttons carry data-fkey (see results.js and patterns.js).
import { drawPending } from './diagram.js';
import { scroller, scrolled } from './dom.js';

const anchorsIn = (root) => [...root.querySelectorAll('[data-anchor]')];

// The last card or section that starts above the middle of the screen and has not scrolled out of sight.
function pickAnchor(root) {
  const mid = window.innerHeight * 0.5;
  let best = null;
  for (const el of anchorsIn(root)) {
    const r = el.getBoundingClientRect();
    if (r.bottom <= 4) continue;
    if (r.top > mid) break;                       // anchors come in page order, so the rest are further down
    best = { key: el.dataset.anchor, top: r.top };
  }
  return best;
}

export function capture(root = document.getElementById('main')) {
  if (!root) return null;
  const a = document.activeElement;
  let focus = null;
  if (a && a !== document.body && root.contains(a)) {
    const sum = a.closest('summary'), keyed = a.closest('[data-fkey]');
    if (keyed) focus = keyed.dataset.fkey;
    else if (sum && sum.parentElement.dataset.key) focus = `sum:${sum.parentElement.dataset.key}`;
  }
  return {
    open: [...root.querySelectorAll('details[data-key]')].filter((d) => d.open).map((d) => d.dataset.key),
    anchor: pickAnchor(root), scrollY: scrolled(), focus,
  };
}

// idMap: the new number of a pattern whose number changed (old id -> new id), so its open cards stay open.
export function restore(snap, { idMap = {} } = {}) {
  const root = document.getElementById('main');
  if (!snap || !root) return;
  const remap = (k) => String(k).replace(/^(sum:)?(p:|pattern:|explain:)([^:]+)/, (m, s, pre, id) => `${s || ''}${pre}${idMap[id] ?? id}`);

  const want = new Set(snap.open.map(remap));
  root.querySelectorAll('details[data-key]').forEach((d) => { if (want.has(d.dataset.key)) d.open = true; });
  drawPending();                                  // draw the diagrams now, so nothing below them moves later

  const fix = () => {
    if (snap.scrollY < 40) { scroller().scrollTo({ top: 0, behavior: 'instant' }); return; }     // at the top: stay at the top, where the new note is
    const key = snap.anchor && remap(snap.anchor.key);
    const el = key && anchorsIn(root).find((e) => e.dataset.anchor === key);
    if (el) scroller().scrollBy({ top: el.getBoundingClientRect().top - snap.anchor.top, behavior: 'instant' });
    else scroller().scrollTo({ top: snap.scrollY, behavior: 'instant' });
  };
  fix();
  requestAnimationFrame(fix);                     // once more after the next paint, in case something settled late

  if (snap.focus) {
    const k = remap(snap.focus);
    const el = k.startsWith('sum:')
      ? [...root.querySelectorAll('details[data-key]')].find((d) => `sum:${d.dataset.key}` === k)?.querySelector('summary')
      : [...root.querySelectorAll('[data-fkey]')].find((e) => e.dataset.fkey === k);
    el?.focus({ preventScroll: true });
  }
}
