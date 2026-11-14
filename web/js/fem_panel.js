// The FEM tab of the Escalation page (experimental). FEM, the Felixa Escalation Model, is read beside the Core for the same chat and shown side by side. It is not the engine of the app: the Core stays as it is, and nothing here
// replaces it. FEM reads timing and reply links as well as words and says "not read" when they are missing. It has not been tested against human labels: no accuracy is claimed. Nothing is sent to a model, nothing is kept.
import { h } from './dom.js';
import { S } from './state.js';
import { api } from './api.js';

const LEVEL = { S0: 0, S1: 1, S2: 2, S3: 3, S4: 4 };
const NAMES = ['Constructive or neutral', 'Emerging tension', 'Hostile incident', 'Escalating conflict', 'Breakdown'];
const QUIET = ['Nothing', 'Ignored', 'Frozen out', 'Shut out'];
const states = new WeakMap();          // result -> 'loading' | 'failed'

// What the Core says: the highest stage and the first message at S2 and at S3 (from the stage after each message).
export function coreFacts(E) {
  const eps = E && Array.isArray(E.episodes) ? E.episodes : [];
  const tl = eps.flatMap((e) => (Array.isArray(e.stage_timeline) ? e.stage_timeline : []));
  const first = (lv) => { const hit = tl.filter((x) => (LEVEL[x.stage] || 0) >= lv).map((x) => x.n); return hit.length ? Math.min(...hit) : null; };
  const top = eps.reduce((m, e) => Math.max(m, LEVEL[e.stage] || 0), 0);
  return { stage: top, s2: first(2), s3: first(3) };
}

// What FEM says: the same, plus the early warning and the quiet track. `read: false` carries the plain reason.
export function femFacts(F) {
  if (!F) return null;
  if (F.status !== 'read') return { read: false, failed: F.status === 'failed', reason: F.reason || 'FEM did not read this chat.' };
  const ex = Array.isArray(F.exchange_results) ? F.exchange_results : [];
  const by = ex.flatMap((x) => (x.loud && Array.isArray(x.loud.by_message) ? x.loud.by_message : []));
  const first = (lv) => { const hit = by.filter((s) => s.stage >= lv).map((s) => s.n); return hit.length ? Math.min(...hit) : null; };
  const marks = Array.isArray(F.marks) ? F.marks : [];
  const mk = (m, track) => { const hit = marks.filter((x) => x.mark === m && x.track === track).map((x) => x.n); return hit.length ? Math.min(...hit) : null; };
  const quiet = ex.flatMap((x) => (Array.isArray(x.quiet) ? x.quiet : []));
  return { read: true, stage: ex.reduce((m, x) => Math.max(m, (x.loud && x.loud.peak) || 0), 0), s2: first(2), s3: first(3), warning: mk('W', 'loud'), quiet: quiet.reduce((m, p) => Math.max(m, p.stage || 0), 0), quietMark: mk('Q', 'quiet') };
}

const at = (n) => (n == null ? 'none' : `message ${n}`);

export function differences(core, fem) {
  if (!fem || !fem.read) return [];
  const out = [];
  if (core.stage !== fem.stage) out.push(`The highest stage differs: the Core says S${core.stage}, FEM says S${fem.stage}.`);
  if (core.s3 !== fem.s3) out.push(`The first escalating message differs: the Core says ${at(core.s3)}, FEM says ${at(fem.s3)}.`);
  if (fem.warning != null) out.push(`FEM gave an early warning at message ${fem.warning}. The Core has no early warning.`);
  if (fem.quiet >= 1) out.push(`FEM's quiet track reached Q${fem.quiet} (${QUIET[fem.quiet].toLowerCase()}). The Core has no quiet track.`);
  return out;
}

function row(label, core, fem) { return h('tr', null, h('th', { scope: 'row' }, label), h('td', null, core), h('td', null, fem)); }

function analyticsBlock(a) {
  if (!a || !Array.isArray(a.speakers) || !a.speakers.length) return null;
  const rows = a.speakers.slice(0, 12).map((s) => h('tr', null, h('th', { scope: 'row' }, s.speaker), h('td', null, String(s.messages)), h('td', null, s.share == null ? 'unknown' : `${Math.round(s.share * 100)}%`), h('td', null, String(s.longest_run)),
    h('td', null, s.followed_by_another_speaker == null ? 'unknown' : `${Math.round(s.followed_by_another_speaker * 100)}%`)));
  return h('div', { class: 'fem-an' }, h('h3', null, 'The chat in numbers'), h('p', { class: 'hm-sub' }, 'From the order of messages and who wrote them. It does not say whether anything is hostile.'),
    h('table', { class: 'fem-table' }, h('thead', null, h('tr', null, h('th', null, 'Person'), h('th', null, 'Messages'), h('th', null, 'Share'), h('th', null, 'Longest run'), h('th', null, 'Followed by someone else'))), h('tbody', null, rows)),
    a.repeats && a.repeats.length ? h('p', { class: 'hm-sub' }, `${a.repeats.length} message${a.repeats.length === 1 ? '' : 's'} repeated word for word by the same person.`) : null);
}

export function femPanel(R, repaint) {
  const intro = h('p', { class: 'hm-sub' }, 'FEM is experimental and runs beside the Core. It reads times and reply links as well as words, and says "not read" when they are missing. It has not been tested against human labels, so no accuracy is claimed.');
  const wrap = (...kids) => [h('section', { class: 'esc-card fem-card', 'aria-labelledby': 'fem-h' }, h('h2', { id: 'fem-h' }, 'FEM beside the Core (experimental)'), intro, ...kids)];
  const st = states.get(R);
  if (!R.fem) {
    const btn = h('button', { class: 'btn btn-primary', type: 'button', disabled: st === 'loading' || !S.jobId, on: { click: () => {
      states.set(R, 'loading'); repaint();
      api.jobFem(S.jobId).then((got) => { if (S.result !== R) return; if (got.fem) R.fem = got.fem; if (got.escalation && !R.escalation) R.escalation = got.escalation; if (got.times && !R.times) R.times = got.times; states.delete(R); repaint(); })
        .catch(() => { if (S.result !== R) return; states.set(R, 'failed'); repaint(); });
    } } }, st === 'loading' ? 'Reading with FEM...' : 'Read this chat with FEM');
    return wrap(btn, st === 'failed' ? h('p', { class: 'field-error', role: 'alert' }, 'FEM could not read this chat now. Nothing is shown as calm. You can try again.') : null,
      !S.jobId ? h('p', { class: 'hm-sub' }, 'The chat is no longer on the server, so FEM cannot read it. Run the analysis again.') : null);
  }
  const F = femFacts(R.fem), C = coreFacts(R.escalation);
  const A = analyticsBlock(R.fem.analytics);
  if (!F.read) return wrap(h('div', { class: 'esc-note', role: 'status' }, h('p', null, h('b', null, F.failed ? 'FEM could not read this chat.' : 'FEM did not read this chat.')), h('p', null, F.reason),
    h('p', null, `The Core read it on words alone and says S${C.stage}. FEM gives no stage and no risk here, and this is not "calm".`)), A);
  const diffs = differences(C, F);
  return wrap(h('table', { class: 'fem-table', 'aria-label': 'The Core and FEM side by side' }, h('thead', null, h('tr', null, h('th', null, ''), h('th', null, 'Core'), h('th', null, 'FEM'))),
    h('tbody', null,
      row('Highest stage', `S${C.stage}: ${NAMES[C.stage]}`, `S${F.stage}: ${NAMES[F.stage]}`),
      row('First hostile incident (S2)', at(C.s2), at(F.s2)),
      row('First escalating message (S3)', at(C.s3), at(F.s3)),
      row('Early warning', 'not given', at(F.warning)),
      row('Quiet track', 'not given', F.quiet ? `Q${F.quiet}: ${QUIET[F.quiet]}${F.quietMark != null ? ` (from message ${F.quietMark})` : ''}` : 'Q0: Nothing'))),
    h('div', { class: 'fem-diff', role: 'status' }, diffs.length ? diffs.map((d) => h('p', null, d)) : h('p', null, 'The Core and FEM agree on the stage and the escalating message here.')),
    h('p', { class: 'hm-sub' }, 'Neither is shown to be right: there are no human labels for this chat. The quiet track describes a pattern and cannot tell busy from ignoring.'), A);
}
