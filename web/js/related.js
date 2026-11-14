// "See in Conflict", "See in Escalation" and "See in High Risk" on a pattern: a button appears only when that page really has something in the same messages as the pattern.
// The place it leads to has a "Back to Patterns Map" button. Pure lookups on the result already in memory; nothing is stored.
import { h } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { api } from './api.js';
import { buildIncidents } from './conflict_model.js';
import { openExchange } from './escalation.js';

let nav = null;
export const setNav = (n) => { nav = n; };                          // { go, repaint }, given by the app at start

const nsOf = (p) => new Set(((p && p.mechanism && p.mechanism.steps) || []).map((s) => Number(s.n)).filter((n) => Number.isFinite(n) && n > 0));
// The exchanges of a result that did not pick the Escalation track are read in the background and kept here, beside the result: they are never put into it (the Results page must not show a track that was not picked).
const extras = new WeakMap(), asked = new WeakSet();
function escalationOf(R) {
  if (R.escalation) return R.escalation;
  const x = extras.get(R); if (x) return x;
  if (!asked.has(R) && S.jobId && R === S.result && nav) { asked.add(R); api.jobTracks(S.jobId, ['escalation']).then((got) => { if (got && got.escalation) { extras.set(R, got.escalation); nav.repaint(); } }).catch(() => {}); }
  return null;
}
const best = (items, key) => items.reduce((m, x) => (x.hits > (m ? m.hits : 0) ? x : m), null) && items.reduce((m, x) => (x.hits > (m ? m.hits : 0) ? x : m), null)[key];

export function relatedLinks(R, p) {
  const ns = nsOf(p), out = { conflict: null, escalation: null, safety: false };
  if (!R || !ns.size) return out;
  const E = escalationOf(R);                                                      // the buttons come when the exchanges are there
  if (E && Array.isArray(E.episodes)) {
    const eps = E.episodes.filter((e) => e.stage !== 'S0').map((e) => ({ id: e.episode_id, hits: (e.ns || []).filter((n) => ns.has(Number(n))).length }));
    out.escalation = best(eps, 'id') || null;
    const M = buildIncidents({ ...R, escalation: E });
    if (M) out.conflict = best(M.incidents.map((i) => ({ id: i.id, hits: i.steps.filter((s) => ns.has(s.n)).length })), 'id') || null;
  }
  const SF = R.safety;
  if (SF) {
    const risk = (SF.matches || []).filter((m) => m.valence === 'risk' && (m.messages || []).some((n) => ns.has(Number(n))));
    out.safety = risk.length > 0 || (SF.held || []).some((x) => ns.has(Number(x.n)));
  }
  return out;
}

export function relatedRow(R, p) {
  const l = relatedLinks(R, p);
  if (!l.conflict && !l.escalation && !l.safety) return null;
  const go = (page, before) => () => { S.relatedFrom = p.id; S.relatedBack = page; if (before) before(); nav.go(page); };
  const btn = (label, ico, fn, key) => h('button', { class: 'btn btn-sm', type: 'button', 'data-related': key, on: { click: fn } }, icon(ico), label);
  return h('div', { class: 'pt-related no-print', role: 'group', 'aria-label': 'Related places' },
    l.escalation ? btn('See in Escalation', 'flame', go('escalation', () => openExchange(l.escalation, 'patterns')), 'escalation') : null,
    l.conflict ? btn('See in Conflict', 'fork', go('conflict', () => { S.conflictFocus = l.conflict; }), 'conflict') : null,
    l.safety ? btn('See in High Risk', 'shield', go('safety'), 'safety') : null);
}

// The button on the place that was reached: it goes back to the pattern on the Patterns Map.
export function relatedBack(page) {
  if (S.relatedBack !== page || !nav) return null;
  return h('button', { class: 'btn pp-back no-print', type: 'button', 'data-related-back': '', on: { click: () => { S.jumpPattern = S.relatedFrom || true; S.relatedBack = ''; nav.go('results'); } } }, icon('arrow-left'), 'Back to Patterns Map');
}
