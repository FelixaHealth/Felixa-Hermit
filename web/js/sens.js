// A very simple Sensitivity meter for the pages of the menu (Pre-toxic Patterns, Escalation, Empathy): the same four levels as the meter on Results, and the same level (S.sensitivity), so moving it here moves it there.
// One row of four choices and one line that says what this level shows on THIS page. It describes messages, never people. Nothing is stored beyond the visit.
import { h, nextId } from './dom.js';
import { S } from './state.js';
import { levelsFrom, levelOf, KEYS } from './lens.js';

// said(level 1..4) -> the line under the choices; onChange(key) draws the page again. The focus goes back to the chosen level.
export function sensitivityBar(said, onChange) {
  const L = levelsFrom(S.options && S.options.sensitivities), name = nextId('sens'), now = levelOf(S.sensitivity);
  const line = h('p', { class: 'hm-sub sens-say', role: 'status' }, said(now));
  const seg = h('div', { class: 'seg sens-seg', role: 'radiogroup', 'aria-label': 'Sensitivity' }, L.map((l) => h('label', null,
    h('input', { type: 'radio', name, value: l.key, checked: l.key === S.sensitivity, on: { change: () => { S.sensitivity = l.key; line.textContent = said(l.level); onChange(l.key); requestAnimationFrame(() => document.querySelector('.sens input:checked')?.focus({ preventScroll: true })); } } }),
    h('span', null, l.label))));
  return h('div', { class: 'sens no-print' }, h('div', { class: 'sens-row' }, h('b', { class: 'sens-title' }, 'Sensitivity'), seg), line);
}
export const levelNow = () => levelOf(S.sensitivity);

// The Empathy row as it counts at a level: at Careful only the marks the AI was sure about count (the word rules are never sure, so they count from Balanced on).
export function empathyAt(t, lv) {
  if (!t || lv >= 2) return t;
  const keep = new Set(Array.isArray(t.clear) ? t.clear : []), marked = (Array.isArray(t.marked) ? t.marked : []).filter((n) => keep.has(n));
  const series = (Array.isArray(t.series) ? t.series : []).map((s) => ({ ...s, hits: marked.filter((n) => n >= s.from_n && n <= s.to_n).length }));
  const peak = marked.length ? series.reduce((m, x, j) => (x.hits > series[m].hits ? j : m), 0) : null;
  const need = t.needs && Number(t.needs.hits) ? Number(t.needs.hits) : 4;
  return { ...t, marked, series, hits: marked.length, peak, direction: marked.length >= need ? t.direction : 'too_few', evidence: marked.slice(0, 8), examples: (Array.isArray(t.examples) ? t.examples : []).filter((x) => keep.has(x.n)) };
}
export const EMPATHY_SAYS = ['Only caring messages the AI was sure about.', 'Also likely ones. The word rules count from here on.', 'Nothing more to show for caring wording at this level.', 'Nothing more to show for caring wording at this level.'];
export const ESCALATION_SAYS = ['Only very strong wording, and exchanges that turned into conflict.', 'Also strong wording and hostile incidents.', 'Also early tension between linked messages.', 'Everything PTB marked, even marks that are not certain.'];
