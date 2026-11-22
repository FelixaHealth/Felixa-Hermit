// The sensitivity meter: a slider with four snap stops, and the card under it that says what the chosen level shows and when to use it.
// The same meter sits at the top of the results (resultsMeter), where moving it shows more or less of the result at once, with no new run.
// Text is always set as text nodes, never as HTML.
import { h, nextId, clamp } from './dom.js';
import { icon } from './icons.js';
import { openHelp } from './ui.js';
import { levelsFrom, levelOf, valueText, DEFAULT_KEY, itemsText, partsText, outsideText, countsText, checkLabel, checkNoteText } from './lens.js';

// Where stop i sits, in percent of the width: the middle of its quarter, so the four labels line up under the four stops.
const at = (i, n) => ((i + 0.5) / n) * 100;
const many = (n, one, more) => `${Number(n).toLocaleString()} ${n === 1 ? one : more}`;

/* ---------- the slider ---------- */
// levels: options.sensitivities. value: the key at the start. onChange(key, level) runs when a PERSON moves it (not when set() does).
// label or labelledBy names the slider for a screen reader.
export function levelMeter({ levels, value, onChange, label, labelledBy }) {
  const L = levelsFrom(levels), n = L.length;
  let idx = Math.max(0, L.findIndex((l) => l.key === value));
  let counts = null;                                                  // { 1: 3, 2: 7, ... } on the results page

  const stops = L.map((l, i) => h('i', { class: 'lm-stop', style: { '--x': `${at(i, n)}%` } }));
  const thumb = h('div', { class: 'lm-thumb', 'aria-hidden': 'true' });
  const rail = h('div', { class: 'lm-rail' }, h('div', { class: 'lm-fill' }), stops, thumb);
  const slider = h('div', {
    class: 'lm-slider', role: 'slider', tabindex: '0', 'aria-orientation': 'horizontal', 'aria-valuemin': '1', 'aria-valuemax': String(n),
    ...(labelledBy ? { 'aria-labelledby': labelledBy } : { 'aria-label': label || 'Sensitivity' }),
  }, rail);
  // the big labels under the stops: for the eye only (the slider says the same to a screen reader)
  const cells = L.map((l) => h('li', { class: 'lm-label' },
    h('span', { class: 'lm-n' }, `Level ${l.level}`), h('span', { class: 'lm-name' }, l.label), h('span', { class: 'lm-count' })));
  const hit = h('div', { class: 'lm-hit' }, slider, h('ol', { class: 'lm-labels', 'aria-hidden': 'true' }, cells));
  const el = h('div', { class: 'lm' },
    hit);          // no captions at the two ends of the meter (owner request 2026-11-09): the card below says what each level shows

  // pos: where the thumb is in percent while it is being dragged; without it the thumb sits on its stop
  function paint(pos) {
    const l = L[idx];
    rail.style.setProperty('--p', `${pos == null ? at(idx, n) : pos}%`);
    rail.dataset.last = String(pos == null ? idx === n - 1 : pos >= at(n - 1, n));          // on the last level the colour runs to the end of the rail: no empty space
    slider.setAttribute('aria-valuenow', String(l.level));
    slider.setAttribute('aria-valuetext', valueText(l) + (counts && counts[l.level] != null ? `. ${many(counts[l.level], 'item', 'items')}` : ''));
    thumb.textContent = String(l.level);
    stops.forEach((s, i) => s.classList.toggle('on', i <= idx));
    cells.forEach((c, i) => { if (i === idx) c.setAttribute('aria-current', 'true'); else c.removeAttribute('aria-current'); });
    el.dataset.level = String(l.level);
  }
  function commit(i) {
    i = clamp(i, 0, n - 1);
    if (i === idx) return;
    idx = i;
    paint();
    if (onChange) onChange(L[idx].key, L[idx]);
  }

  // keyboard: arrows, Home and End (Page Up and Page Down too)
  slider.addEventListener('keydown', (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const k = e.key;
    let to = null;
    if (k === 'ArrowRight' || k === 'ArrowUp' || k === 'PageUp') to = idx + 1;
    else if (k === 'ArrowLeft' || k === 'ArrowDown' || k === 'PageDown') to = idx - 1;
    else if (k === 'Home') to = 0;
    else if (k === 'End') to = n - 1;
    if (to == null) return;
    e.preventDefault();
    commit(to);
  });

  // mouse, finger and pen: press or tap anywhere on the meter (the labels too) to jump to that stop, or drag. The thumb follows the finger and settles on a stop.
  // A finger may also be the start of a scroll (the page scrolls up and down over the meter), so a touch changes nothing until it is a tap or a sideways drag.
  // A finger is held by the part it went down on (the thumb, a label) from the first moment; setPointerCapture() below hands it to the whole meter, and that part LOSES it. That event bubbles up to the meter
  // and is not the end of the drag (audit wave 4, PG-01: a drag with a finger never moved the level, only a mouse did).
  let dragging = false, touch = null, pid = null, anchor = null;      // touch: where a finger went down and has not yet moved sideways. pid: the pointer that drags. anchor: a press on a label, until it moves sideways
  const SLACK = 8;                                                    // px: less than this sideways is a press, not a drag
  const labelOf = (e) => { const c = e.target && e.target.closest ? e.target.closest('.lm-label') : null; return c ? cells.indexOf(c) : -1; };
  // The stop at the pointer: its place along the rail. A press on a label takes the level of that label: big text puts the four labels two by two (meter.css), and then a label is not under its own stop (audit wave 4, PG-02).
  const where = (e, label = -1) => {
    const r = rail.getBoundingClientRect(), x = clamp((e.clientX - r.left) / (r.width || 1), 0, 1), i = clamp(Math.floor(x * n), 0, n - 1);
    if (label >= 0 && label !== i) return { i: label, pos: at(label, n) };
    return { i, pos: clamp(x, 0.5 / n, 1 - 0.5 / n) * 100 };
  };
  const grab = (e, label = -1) => {
    dragging = true; pid = e.pointerId; touch = null; hit.classList.add('dragging');
    try { hit.setPointerCapture(e.pointerId); } catch { /* an old browser: the drag still works while the pointer stays on the meter */ }
    const p = where(e, label);
    anchor = label >= 0 ? { x: e.clientX } : null;                   // a press on a label stays on that level until the pointer has moved sideways (the label is not always under the place on the rail)
    commit(p.i); paint(p.pos);
  };
  hit.addEventListener('pointerdown', (e) => {
    if (e.isPrimary === false) return;                                // a second finger is not followed
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    slider.focus({ preventScroll: true });
    if (e.pointerType === 'touch') { touch = { x: e.clientX, y: e.clientY, id: e.pointerId, label: labelOf(e) }; return; }
    grab(e, labelOf(e));
  });
  hit.addEventListener('pointermove', (e) => {
    if (touch && e.pointerId === touch.id && !dragging) {
      if (Math.abs(e.clientX - touch.x) < SLACK) return;              // not a sideways drag (yet)
      grab(e); return;
    }
    if (!dragging || e.pointerId !== pid) return;
    if (anchor) { if (Math.abs(e.clientX - anchor.x) < SLACK) return; anchor = null; }
    const p = where(e);
    commit(p.i); paint(p.pos);
  });
  const end = (e) => {
    if (e && e.type === 'lostpointercapture' && e.target !== hit) return;          // a part of the meter (the thumb, a label) let go of the finger because the meter took it: the drag goes on
    const mine = dragging ? pid : touch ? touch.id : null;
    if (mine == null || (e && e.pointerId !== mine)) return;          // nothing to end, or another finger
    const tap = touch && e && e.type === 'pointerup' && Math.abs(e.clientY - touch.y) < 10 && Math.abs(e.clientX - touch.x) < SLACK;
    const label = touch ? touch.label : -1;
    touch = null;
    if (tap) { commit(where(e, label).i); return; }                   // a tap with a finger: jump to that stop
    if (!dragging) return;
    dragging = false; pid = null; anchor = null; hit.classList.remove('dragging'); paint();
  };
  hit.addEventListener('pointerup', end);
  hit.addEventListener('pointercancel', end);
  hit.addEventListener('lostpointercapture', end);

  paint();
  return {
    el,
    focus: () => slider.focus(),
    get: () => L[idx].key,
    // move the thumb without calling onChange
    set(key) { const i = L.findIndex((l) => l.key === key); if (i >= 0 && i !== idx) { idx = i; paint(); } },
    // how many items show at each level, under the labels: { 1: 3, 2: 7, 3: 11, 4: 16 }; null takes them away
    setCounts(c) {
      counts = c || null;
      cells.forEach((cell, i) => {
        const v = c ? c[L[i].level] : null;
        cell.lastChild.textContent = v == null ? '' : many(v, 'item', 'items');
      });
      el.classList.toggle('has-counts', !!c);
      paint();
    },
  };
}

/* ---------- the card under the meter ---------- */
// Two short lines (Shows, Use it when) and a tiny bar of what you will see. defaultKey puts a "Default" tag on that level.
export function levelCard({ levels, value, defaultKey = null, live = true }) {
  const L = levelsFrom(levels);
  const title = h('p', { class: 'lm-card-title' });
  const tag = h('span', { class: 'tag ok' }, 'Default');
  const shows = h('span'), use = h('span');
  const EXPLAIN = ['strong, plain evidence.', 'fits well, with some doubt.', 'may be the start of something.', 'faint, and may be a false alarm.'];          // one short line for each kind of finding
  const segs = L.map((l, j) => h('li', { class: 'lm-ex' }, h('b', null, `${l.adds}: `), EXPLAIN[j] || ''));
  const el = h('div', { class: 'lm-card', ...(live ? { 'aria-live': 'polite', 'aria-atomic': 'true' } : {}) },
    h('div', { class: 'lm-card-top' }, title, tag),
    h('p', { class: 'lm-line' }, h('b', null, 'Shows: '), shows),
    h('p', { class: 'lm-line' }, h('b', null, 'Use it when: '), use),
    h('div', { class: 'lm-more' }, h('span', { class: 'lm-more-t' }, 'What you see'), h('ul', { class: 'lm-explain' }, segs)));
  function set(key) {
    const i = Math.max(0, L.findIndex((l) => l.key === key)), l = L[i];
    title.textContent = l.title;
    shows.textContent = l.shows;
    use.textContent = l.use_when;
    tag.hidden = !defaultKey || l.key !== defaultKey;
    segs.forEach((s, j) => { s.hidden = j > i; });          // only what this level shows
  }
  set(value);
  return { el, set };
}

/* ---------- the Sensitivity step ---------- */
export function senseStep({ levels, value, onChange, labelledBy }) {
  const card = levelCard({ levels, value, defaultKey: DEFAULT_KEY });
  const meter = levelMeter({ levels, value, labelledBy, onChange: (key, l) => { card.set(key); onChange(key, l); } });
  return {
    el: h('div', { class: 'lm-wrap' }, meter.el, card.el,
      h('p', { class: 'hint' }, 'You can move this later, on the results page. No new run is needed.')),
    meter, card,
  };
}

/* ---------- the same meter at the top of the results ---------- */
let lensFolded = false;                                              // the card starts open; the round button folds it, and it stays as the person left it
// fixed: the result has no min_level (an older server), so it cannot show more or less. The card then says which level the run used.
export function resultsMeter({ levels, value, onChange, fixed = false, title = 'Sensitivity Meter' }) {
  const hid = nextId('lens');
  if (fixed) {
    const L = levelsFrom(levels), used = L.find((l) => l.key === value) || L[1];
    return {
      el: h('section', { class: 'lens lens-fixed no-print', 'aria-labelledby': hid, 'data-anchor': 'sec:lens' },
        h('h2', { id: hid }, title),
        h('p', null, `This run used ${used.title}. To see more or less, run it again with another level.`)),
      update() {},
    };
  }
  const card = levelCard({ levels, value, live: false });
  const L0 = levelsFrom(levels); let nowKey = value, hideT = null;
  // The explanation of a level is hidden. It shows under the meter while the pointer is over the levels (or the focus is on the meter), and for a moment after the meter was moved.
  card.el.classList.add('lm-tip'); card.el.hidden = true;
  const showTip = (key) => { clearTimeout(hideT); card.set(key); card.el.hidden = false; };
  const hideTip = () => { clearTimeout(hideT); card.el.hidden = true; card.set(nowKey); };
  const flashTip = (key) => { showTip(key); hideT = setTimeout(hideTip, 2600); };
  const meter = levelMeter({ levels, value, labelledBy: hid, onChange: (key, l) => { nowKey = key; flashTip(key); onChange(key, l); } });
  meter.el.addEventListener('pointerover', (e) => { const li = e.target.closest && e.target.closest('.lm-label'); if (li) { const i = [...li.parentElement.children].indexOf(li); if (L0[i]) showTip(L0[i].key); } });
  meter.el.addEventListener('pointerleave', hideTip);
  meter.el.addEventListener('focusin', () => showTip(nowKey));
  meter.el.addEventListener('focusout', hideTip);
  const count = h('p', { class: 'lens-count', role: 'status' });
  const parts = h('p', { class: 'small muted' }), outside = h('p', { class: 'small muted' });
  const each = h('p', { class: 'sr-only' });                           // the counts of all four levels in one line, for a screen reader (the eye has them under the labels)
  const foldBtn = h('button', { class: 'fold-btn no-print lens-fold', type: 'button', 'aria-expanded': String(!lensFolded), 'aria-label': `${lensFolded ? 'Show' : 'Hide'} ${title}`, on: { click: () => { lensFolded = !lensFolded; el.classList.toggle('lens-folded', lensFolded); foldBtn.setAttribute('aria-expanded', String(!lensFolded)); foldBtn.setAttribute('aria-label', `${lensFolded ? 'Show' : 'Hide'} ${title}`); } } }, icon('chevron'));
  const el = h('section', { class: `lens no-print${lensFolded ? ' lens-folded' : ''}`, 'aria-labelledby': hid, 'data-anchor': 'sec:lens' },
    h('div', { class: 'lens-head' },
      h('div', null, h('div', { class: 'lens-title' }, h('h2', { id: hid }, title), h('button', { class: 'btn btn-ghost btn-icon about-i', type: 'button', 'aria-label': 'About the Sensitivity Meter', title: 'About the Sensitivity Meter', on: { click: (e) => openHelp(e.currentTarget, 'meter') } }, icon('info'))), h('p', { class: 'small muted' }, 'Move the meter. No new run is needed.')),
      h('div', { class: 'lens-sum' }, count, parts, outside), foldBtn),
    each,
    h('div', { class: 'lens-body' }, meter.el, card.el));
  return {
    el, meter,
    // key: the level shown now. tallies: what tallies() in lens.js gives. The page calls this after it redraws, also when a person moved the meter.
    update(key, tallies) {
      nowKey = key; meter.set(key); card.set(key);
      const t = tallies[levelOf(key)];
      meter.setCounts(Object.fromEntries(Object.keys(tallies).map((k) => [k, tallies[k].total])));
      count.textContent = itemsText(t);
      parts.textContent = partsText(t);
      outside.textContent = outsideText(t);
      each.textContent = `Items at each level. ${countsText(tallies)}`;
    },
  };
}

// "Not confirmed on a second look": a small tag for a flag, pattern or hint that a check could not confirm (the server's own words for the tag), and the plain reason in one line.
export function unconfirmedTag(x) {
  const l = checkLabel(x);
  return l ? h('span', { class: 'unconf', title: checkNoteText(x) || 'The AI looked at this again and could not confirm it.' }, icon('info'), l) : null;
}
export function checkNote(x) {
  const t = checkNoteText(x);
  return t ? h('p', { class: 'small muted check-note' }, t) : null;
}
