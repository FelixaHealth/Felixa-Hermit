// The DEM part of the FEM tab. DEM, the Felixa De-escalation Model, describes how a conflict comes down: levels D0 to D4, the calming messages (read by the AI reader only, no word rules), whether each was accepted, the falls and the relapses.
// It reads FEM's and TEM's stages and changes none of them. Held and unvalidated: no accuracy is claimed. A chat that DEM could not read is never shown as calm. Messages only, never people.
import { h, svgEl } from './dom.js';

const NAMES = ['D0 Quiet', 'D1 Attempt', 'D2 Easing', 'D3 Calmed', 'D4 Resolved'];
const RUNG = { 1: 'Listening', 2: 'Empathy', 3: 'Repair', 4: 'Influence', 5: 'Behaviour change' };
const OUTCOME = { accepted: 'accepted', rejected: 'rejected', waiting: 'waiting for an answer' };
const at = (n) => (n == null ? 'none' : `message ${n}`);

// What DEM says, as plain values. `read: false` carries the plain reason (never "calm").
export function demFacts(D) {
  if (!D) return null;
  if (D.status !== 'read') return { read: false, reason: D.reason || 'DEM did not read this chat.' };
  const att = Array.isArray(D.attempts) ? D.attempts : [];
  return { read: true, level: D.level, levelName: NAMES[D.level] || NAMES[0], maxLevel: D.max_level, maxName: NAMES[D.max_level] || NAMES[0],
    counts: D.counts || { tried: 0, accepted: 0, rejected: 0, waiting: 0 }, attempts: att, falls: Array.isArray(D.falls) ? D.falls : [], relapses: Array.isArray(D.relapses) ? D.relapses : [],
    resolvedAt: D.resolved_at == null ? null : D.resolved_at, rungs: Array.isArray(D.rungs_reached) ? D.rungs_reached : [], speed: D.speed == null ? null : D.speed, depth: D.depth || 0,
    endNote: D.end_note || '', hrLast: D.hr_last_held == null ? null : D.hr_last_held, fallWithoutBehaviour: !!D.fall_without_behaviour, timeline: Array.isArray(D.timeline) ? D.timeline : [],
    reader: D.reader || null, firstTryAccepted: !!D.first_try_accepted };
}

// One short sentence per attempt: the message, the rung and what the answer was. Words of the chat are never quoted.
export const attemptLine = (a) => `${at(a.n)}: ${RUNG[a.rung] || 'Calming'}${a.kind === 'third' ? ' (from someone outside the conflict)' : ''}, ${OUTCOME[a.outcome] || a.outcome}${a.res_n != null ? ` (answer at message ${a.res_n})` : ''}`;
export const fallLine = (f) => `${at(f.n)}: the stage fell from S${f.from} to S${f.to} (${f.kind === 'repair' ? 'after an accepted calming message' : f.kind === 'cooldown_only' ? 'FEM\'s cool-down alone, no calming message before it' : 'a calming message was tried and not accepted'})`;

function strip(F) {
  const tl = F.timeline; if (!tl.length) return null;
  const W = Math.max(240, Math.min(640, tl.length * 12)), bw = W / tl.length, H = 64, col = ['#bdbdbd', '#d9b44a', '#8fbf7f', '#4f9f6a', '#1f7a4d'];
  const bars = tl.map((t, i) => svgEl('rect', { x: i * bw, y: H - 10 - t.level * 11, width: Math.max(1, bw - 1), height: 10 + t.level * 11, fill: col[t.level] || col[0] }, svgEl('title', null, `Message ${t.n}: ${NAMES[t.level]}`)));
  const marks = [...F.relapses.map((n) => ['#c0392b', n]), ...(F.resolvedAt != null ? [['#1f7a4d', F.resolvedAt]] : [])].map(([c, n]) => { const i = tl.findIndex((t) => t.n === n); return i < 0 ? null : svgEl('circle', { cx: i * bw + bw / 2, cy: 6, r: 4, fill: c }); });
  return svgEl('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': 'The DEM level after each message, from D0 (low bar) to D4 (tall bar). A red dot marks a relapse, a green dot the resolved message.' }, ...bars, ...marks);
}

export function demBlock(D) {
  const F = demFacts(D); if (!F) return null;
  if (!F.read) return h('div', { class: 'esc-note fem-dem', role: 'status' }, h('h3', null, 'DEM: how the conflict came down'), h('p', null, F.reason), h('p', { class: 'hm-sub' }, 'This is not "calm": there is no DEM reading.'));
  const row = (a, b) => h('tr', null, h('th', { scope: 'row' }, a), h('td', null, b));
  const c = F.counts;
  return h('div', { class: 'fem-dem', role: 'status' }, h('h3', null, 'DEM: how the conflict came down'),
    h('p', { class: 'hm-sub' }, 'DEM describes the way down: calming messages read by the AI reader, whether the other side accepted them, and what the stage did next. It is held and unvalidated, and it describes messages, never people.'),
    h('table', { class: 'fem-table', 'aria-label': 'The DEM reading' }, h('tbody', null,
      row('Level at the end', F.levelName), row('Highest level reached', F.maxName),
      row('Calming messages', c.tried ? `${c.tried} tried: ${c.accepted} accepted, ${c.rejected} rejected, ${c.waiting} waiting` : 'none found'),
      row('Rungs reached', F.rungs.length ? F.rungs.map((r) => RUNG[r]).join(', ') : 'none'),
      row('Resolved (R)', F.resolvedAt != null ? at(F.resolvedAt) : 'not reached'),
      row('Relapses', F.relapses.length ? F.relapses.map(at).join(', ') : 'none'),
      row('Speed and depth', F.speed != null ? `${F.speed} message${F.speed === 1 ? '' : 's'} from the first accepted calming message to the first fall; the stage came down ${F.depth} step${F.depth === 1 ? '' : 's'}` : `the stage came down ${F.depth} step${F.depth === 1 ? '' : 's'}`))),
    strip(F),
    F.attempts.length ? h('ul', null, F.attempts.slice(0, 12).map((a) => h('li', null, attemptLine(a)))) : null,
    F.falls.length ? h('ul', null, F.falls.slice(0, 8).map((f) => h('li', null, fallLine(f)))) : null,
    F.endNote ? h('p', { class: 'esc-note' }, `Note: the chat ${F.endNote}.`) : null,
    F.hrLast != null ? h('p', { class: 'hm-sub' }, `High Risk was last held at message ${F.hrLast}. DEM leaves High Risk as it is.`) : null,
    F.reader ? h('p', { class: 'hm-sub' }, `Read with the AI reader ${F.reader.model}: ${F.reader.messages_read} of ${F.reader.messages_total} messages` + (F.reader.failed_windows ? `. ${F.reader.failed_windows} of ${F.reader.windows} parts could not be read.` : '.')) : null);
}
