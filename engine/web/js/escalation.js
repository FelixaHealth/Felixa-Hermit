// The Escalation page: how strong the wording of the messages gets, as the chat goes on, in the real time of the messages or in the order of the conversation.
// Yellow: messages with strong wording (an insult, an ultimatum, shouting). Red: very strong wording (several of these together). Dots under the bars: the flags of PTB (yellow: Mild or Moderate, red: High or Very high).
// It describes messages, never people, and quotes nothing: a message is its number and its time. Nothing here is proven. It uses the result that is in memory (the Escalation track), and keeps nothing.
import { h, mount, nextId, svgEl, scroller, scrolled } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { trackDirKey, trackDirLabel } from './live.js';
import { STRENGTH_NAMES } from './wording.js';
import { trackState, tryAgain } from './extras.js';
import { sensitivityBar, levelNow, ESCALATION_SAYS } from './sens.js';
import { incidentFigure, incidentMarks, greenWord } from './escalation_incident.js';
import { statusShown } from './safety_page.js';
import { openReview } from './review_open.js';
import { disagreementPanel } from './talk_flow.js';
import { relatedBack } from './related.js';
import { femPanel } from './fem_panel.js';

const view = { mode: 'conversation', tab: 'escalation', from: '', focusEp: '', winFrom: '', winTo: '', winError: '', step: 'auto', customN: 90, customUnit: 60, customError: '' };          // mode: 'conversation' (the order of the messages) or 'time' (the real time); tab: 'escalation' (the exchanges), 'traction' (the chart over time) or 'toxic'                                 // 'conversation' (the order of the messages) or 'time' (the real time)
const MAX_SLOTS = 36;
const num = (v) => Number(v) || 0;
const pct = (v) => `${Math.round(v * 100)}%`;

// ---- the numbers ------------------------------------------------------------------------------------------------------------------------------------------------------------------------
const flagLevel = (f) => num(f && f.risk && f.risk.level);
const flagColour = (l) => (l >= 4 ? 'red' : l >= 2 ? 'yellow' : 'low');          // High and Very high are red, Mild and Moderate are yellow, Low is neither

// By conversation: the stretches of the track (the server cut the messages read into at most 12 equal parts).
function byConversation(t, heat, flags) {
  const series = Array.isArray(t.series) ? t.series : [];
  const slots = series.map((s) => {
    const yellow = heat.yellow.filter((n) => n >= s.from_n && n <= s.to_n).length, red = heat.red.filter((n) => n >= s.from_n && n <= s.to_n).length;
    return { label: `Messages ${s.from_n} to ${s.to_n}`, from: s.from_n, to: s.to_n, read: num(s.read), yellow, red };
  });
  const place = (n) => { const i = slots.findIndex((s) => n >= s.from && n <= s.to); return i < 0 ? null : (i + 0.5) / slots.length; };
  return { slots, place, axis: [series.length ? `Message ${series[0].from_n}` : '', 'Along the chat', series.length ? `Message ${series[series.length - 1].to_n}` : ''], flagsAt: flags.map((f) => ({ x: place(num(f.first_n)), level: flagLevel(f), n: num(f.first_n) })) };
}

// By time: bars of the same length in real time. The person picks the length (every minute, 10 minutes, 30 minutes, an hour, 12 hours, 24 hours, or a length of their own), or leaves it on Automatic. A bar with no message is a night or a quiet stretch, not calm:
// when there would be more than SKIP_OVER bars, the periods with no messages are left out (a dashed line shows where time was skipped). Never more than MAX_BARS bars with messages: a shorter length that would give more is stepped up to the next one, and the page says so.
export const STEP_CHOICES = [['auto', 'Automatic'], [60, 'Every minute'], [600, 'Every 10 minutes'], [1800, 'Every 30 minutes'], [3600, 'Every hour'], [43200, 'Every 12 hours'], [86400, 'Every 24 hours'], ['custom', 'Custom']];
const LADDER = [60, 120, 300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400, 172800, 604800, 1209600, 2592000];
const MAX_BARS = 400, SKIP_OVER = 80;
export function lengthWords(sec) {
  const f = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  if (sec % 86400 === 0) return f(sec / 86400, 'day', 'days');
  if (sec % 3600 === 0) return f(sec / 3600, 'hour', 'hours');
  if (sec % 60 === 0) return f(sec / 60, 'minute', 'minutes');
  return f(sec, 'second', 'seconds');
}
// The chart can show only a stretch of the chat: win = { from, to } in seconds from the first message (either may be null). Only the messages inside it are drawn.
const pad2 = (n) => String(n).padStart(2, '0');
export const localStamp = (d) => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}T${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`;
export function byTime(R, t, heat, flags, chosen = 'auto', win = null) {
  const T = R.times;
  if (win && T && Array.isArray(T.n) && T.n.length && (win.from != null || win.to != null)) {
    const lo = win.from == null ? -Infinity : win.from, hi = win.to == null ? Infinity : win.to, idx = T.n.map((n, i) => i).filter((i) => T.s[i] >= lo && T.s[i] <= hi);
    if (!idx.length) return null;
    const off = T.s[idx[0]], base = new Date(new Date(T.base).getTime() + off * 1000);
    return byTimeIn({ ...R, times: { base: localStamp(base), n: idx.map((i) => T.n[i]), s: idx.map((i) => T.s[i] - off) } }, t, heat, flags, chosen);
  }
  return byTimeIn(R, t, heat, flags, chosen);
}
function byTimeIn(R, t, heat, flags, chosen = 'auto') {
  const T = R.times;
  if (!T || !Array.isArray(T.n) || !T.n.length) return null;
  const base = new Date(T.base), span = Math.max(...T.s, 1);
  if (Number.isNaN(base.getTime())) return null;
  const at = new Map(T.n.map((n, i) => [n, T.s[i]]));
  const midnight = base.getHours() * 3600 + base.getMinutes() * 60 + base.getSeconds();
  const make = (width) => {
    const dayStart = width >= 43200 ? midnight : 0, count = Math.max(1, Math.floor((span + dayStart) / width) + 1), slotOf = (sec) => Math.min(count - 1, Math.floor((sec + dayStart) / width)), by = new Map();
    const get = (k) => { if (!by.has(k)) by.set(k, { k, read: 0, yellow: 0, red: 0, from: null, to: null }); return by.get(k); };
    for (const n of T.n) { const sl = get(slotOf(at.get(n))); sl.read += 1; if (sl.from == null || n < sl.from) sl.from = n; if (sl.to == null || n > sl.to) sl.to = n; }
    for (const n of heat.yellow) if (at.has(n)) get(slotOf(at.get(n))).yellow += 1;
    for (const n of heat.red) if (at.has(n)) get(slotOf(at.get(n))).red += 1;
    return { width, dayStart, count, slotOf, by };
  };
  const auto = LADDER.find((w) => Math.ceil((span + 1) / w) <= MAX_SLOTS) || LADDER[LADDER.length - 1];
  const asked = chosen === 'auto' || !(Number(chosen) >= 1) ? auto : Math.round(Number(chosen));
  let b = make(asked), note = '';
  while (chosen !== 'auto' && b.by.size > MAX_BARS) {
    const next = LADDER.find((w) => w > b.width); if (!next) break;
    b = make(next);
  }
  if (b.width !== asked) note = `${lengthWords(asked)} in each bar would give more than ${MAX_BARS} bars. The page shows ${lengthWords(b.width)} in each bar instead.`;
  const { width, dayStart, count, by } = b, skip = count > SKIP_OVER;
  const kept = skip ? [...by.values()].sort((x, y) => x.k - y.k) : Array.from({ length: count }, (_, k) => by.get(k) || { k, read: 0, yellow: 0, red: 0, from: null, to: null });
  const when = (secs, wide) => { const d = new Date(base.getTime() + secs * 1000); return wide ? d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) : d.toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false }); };
  const wide = width >= 86400;
  kept.forEach((s, i) => { const a = Math.max(0, s.k * width - dayStart); s.label = when(a, wide); s.sub = s.read ? `${s.read} ${s.read === 1 ? 'message' : 'messages'}` : 'no messages'; s.gap = skip && i > 0 && kept[i - 1].k !== s.k - 1; });
  const index = new Map(kept.map((s, i) => [s.k, i]));
  const place = (n) => { if (!at.has(n)) return null; const i = index.get(b.slotOf(at.get(n))); return i == null ? null : (i + 0.5) / kept.length; };
  const first = kept.length ? kept[0].label : when(0, wide), last = kept.length ? kept[kept.length - 1].label : when(span, wide);
  return { slots: kept, place, width, wide, when, skipped: skip, note, auto: chosen === 'auto', axis: [first, `${lengthWords(width)} in each bar${skip ? ', quiet periods left out' : ''}`, last], flagsAt: flags.map((f) => ({ x: place(num(f.first_n)), level: flagLevel(f), n: num(f.first_n) })), timeOf: (n) => (at.has(n) ? when(at.get(n), false) : '') };
}


// ---- Layer 2: the exchanges as FELIXA Core finds them (docs/ESCALATION_CORE.md). Stages, the rules that were met, who was first seen, and the messages behind a reviewer-only click ------------------------------------------------------
export const STAGES = { S0: 'Constructive or neutral', S1: 'Emerging tension', S2: 'Hostile incident', S3: 'Escalating conflict', S4: 'Breakdown' };
const STAGE_CLASS = { S0: 's0', S1: 's1', S2: 's2', S3: 's3', S4: 's4' };
const CODE_NAMES = { 'ESC-01': 'Targeted dismissiveness', 'ESC-02': 'Personal attack', 'ESC-03': 'Provocation', 'ESC-04': 'Repeated pressure', 'ESC-05': 'Humiliation', 'ESC-06': 'Intimidation', 'ESC-07': 'Retaliation', 'ESC-10': 'Call to exclude or oppose', 'ESC-14': 'Repair', BND: 'Refusal or stop request' };
const INTENSITY_WORD = ['none', 'clear disrespect', 'explicit attack or pressure', 'explicit intimidation'];
const when = (t) => { if (t == null) return ''; const d = new Date(Number(t) * 1000); return Number.isNaN(d.getTime()) ? '' : d.toLocaleString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false }); };          // the times of a chat are written without a time zone: they are shown as written (the parser keeps them as UTC)
const span = (ep) => (ep.ns && ep.ns.length ? `messages ${ep.ns[0]} to ${ep.ns[ep.ns.length - 1]}` : '');
const list = (a) => (a && a.length ? a.join(', ') : 'nobody');

export function evRows(ep, events) {
  const mine = events.filter((e) => e.episode_id === ep.episode_id);
  return mine.map((e) => h('li', { class: `cx-ev ${e.kind}` }, h('span', { class: 'cx-ev-head' }, `Message ${e.n}`, e.t != null ? ` · ${when(e.t)}` : '', ` · ${e.speaker}`, e.target ? ` to ${e.target}` : ''),
    h('span', { class: 'cx-ev-code' }, e.codes.map((c) => CODE_NAMES[c] || c).join(', '), e.kind === 'harm' && e.intensity != null ? ` · strength ${e.intensity} (${INTENSITY_WORD[e.intensity]})` : '', e.evidence_status !== 'supported' ? ` · ${e.evidence_status}` : ''),
    h('q', { class: 'cx-quote' }, e.quote || '')));
}
function resolvedChip(ep) {
  const d = ep.deescalation; if (!d || d.state === 'none') return null;
  return d.resolved ? h('span', { class: 'cx-resolved' }, `\u2713 Resolved in ${d.steps} ${d.steps === 1 ? 'step' : 'steps'}`) : h('span', { class: 'cx-resolved cooling' }, d.state === 'cooling' ? 'Calming down, not resolved' : 'Calming tried, not resolved');
}
function episodeCard(ep, events, R) {
  const bns = R && R.safety ? [...new Set(blackHeld(R).filter((x) => Array.isArray(ep.ns) && ep.ns.includes(x.n)).map((x) => x.n))].sort((a, b) => a - b) : [];
  const ribbon = h('div', { class: 'cx-ribbon', role: 'img', 'aria-label': `Stage after each marked message: ${ep.stage_timeline.map((x) => `${x.n} ${x.stage}`).join(', ')}.` }, ep.stage_timeline.map((x) => h('i', { class: STAGE_CLASS[x.stage] || 's0', title: `Message ${x.n}: ${x.stage}` }, x.stage)));
  const preds = ep.predicates.length ? h('ul', { class: 'cx-preds' }, ep.predicates.map((p) => h('li', { class: p.status }, h('b', null, p.status === 'supported' ? 'Met: ' : 'Possible: '), p.note, ` (messages ${p.event_ns.join(', ')})`))) : h('p', { class: 'hm-sub' }, 'No rule for a change between linked messages was met.');
  const r = ep.roles;
  const roles = h('p', { class: 'cx-roles' }, `First observed in this transcript: ${r.first_observed || 'nobody'}. `, r.intensifying.length ? `Went on or intensified: ${list(r.intensifying)}. ` : '', r.responding.length ? `Responded: ${list(r.responding)}. ` : '', r.additional.length ? `Joined: ${list(r.additional)}. ` : '', r.de_escalating.length ? `Repaired: ${list(r.de_escalating)}.` : '');
  const rows = evRows(ep, events);
  const basis = h('details', { class: 'cx-basis' }, h('summary', null, 'How sure, and what is missing'),
    h('p', null, `Confidence: ${ep.confidence_status}. Evidence: ${String(ep.evidence_sufficiency).replace(/_/g, ' ')}. Review: ${String(ep.review_status).replace(/_/g, ' ')}.`),
    ep.confidence_basis.length ? h('ul', null, ep.confidence_basis.map((b) => h('li', null, b))) : null,
    ep.limitations.length ? h('ul', { class: 'cx-lim' }, ep.limitations.map((b) => h('li', null, b))) : null);
  const evidence = h('details', { class: 'cx-evidence no-print' }, h('summary', null, icon('eye'), 'Show the messages (for a reviewer)'), h('ul', { class: 'cx-evs' }, rows));
  return h('article', { class: `cx-card ${STAGE_CLASS[ep.stage]}`, 'data-stage': ep.stage, 'data-episode': ep.episode_id },
    h('div', { class: 'cx-head' }, h('h3', null, `Exchange ${ep.episode_id.replace(/^E0*/, '#')}, ${span(ep)}`), h('span', { class: `cx-stage ${STAGE_CLASS[ep.stage]}` }, `${ep.stage} · ${ep.stage_name}`), resolvedChip(ep), bns.length ? h('span', { class: 'cx-black' }, h('span', { class: 'esc-badge b inline', 'aria-hidden': 'true' }, 'B'), plural2(bns.length, 'black flag', 'black flags')) : null),
    ribbon, preds, roles, basis, evidence, h('button', { class: 'btn cx-asconf no-print', type: 'button', on: { click: () => { S.conflictFocus = ep.episode_id; if (ctxRef) ctxRef.go('conflict'); } } }, icon('flame'), 'See as a conflict'), bns.length ? h('details', { class: 'cx-evidence no-print' }, h('summary', null, icon('eye'), `Black flags in this exchange (for a reviewer)`), h('ul', { class: 'cx-evs' }, blackRows(R, bns))) : null);
}

function layer2(E, R) {
  if (!E || !Array.isArray(E.episodes)) return null;
  const marked = E.episodes.filter((e) => e.stage !== 'S0');
  const order = ['S4', 'S3', 'S2', 'S1'];
  const shown = [...marked].sort((a, b) => order.indexOf(a.stage) - order.indexOf(b.stage) || a.ns[0] - b.ns[0]).slice(0, 12);
  const sm = E.summary || {};
  const head = h('div', { class: 'esc-sums' },
    h('div', { class: 'esc-sum' }, h('p', { class: 'hm-l' }, 'Messages'), h('p', { class: 'hm-big' }, String(num(sm.messages)), h('span', null, ` in ${num(sm.episodes)} ${num(sm.episodes) === 1 ? 'exchange' : 'exchanges'}`))),          // the number of messages first: "3 of 50 messages" read as if only 3 messages were read (the 3 is the number of exchanges)
    h('div', { class: 'esc-sum red' }, h('p', { class: 'hm-l' }, 'With a change between linked messages'), h('p', { class: 'hm-big' }, String(num(sm.episodes_with_trajectory)), h('span', null, num(sm.episodes_with_trajectory) === 1 ? ' exchange' : ' exchanges'))),
    h('div', { class: 'esc-sum' }, h('p', { class: 'hm-l' }, 'Highest stage seen'), h('p', { class: 'esc-dir' }, `${sm.highest_stage || 'S0'}`), h('p', { class: 'hm-sub' }, 'A stage describes one exchange of messages. It says nothing about a person and it predicts nothing.')),
    h('div', { class: 'esc-sum green' }, h('p', { class: 'hm-l' }, 'Calmed down'), h('p', { class: 'hm-big' }, String(num(sm.resolved)), h('span', null, ' resolved')), h('p', { class: 'hm-sub' }, `${num(sm.green_flags)} calming ${num(sm.green_flags) === 1 ? 'message' : 'messages'}, ${num(sm.cooling)} still cooling.`)),
    h('div', { class: 'esc-sum' }, h('p', { class: 'hm-l' }, 'Set aside for the safety process'), h('p', { class: 'hm-big' }, String((E.safety_queue || []).length), h('span', null, (E.safety_queue || []).length === 1 ? ' message' : ' messages')), h('p', { class: 'hm-sub' }, 'Their words are not shown here.')));
  return h('section', { class: 'esc-card cx-section', 'aria-labelledby': 'cx-h', 'data-core': E.core_version },
    h('div', { class: 'esc-head' }, h('h2', { id: 'cx-h' }, 'Exchanges and how they developed'), h('span', { class: 'muted small' }, `FELIXA Core ${E.core_version}${R?.summary?.context?.banter_label ? ` · Banter: ${R.summary.context.banter_label}` : ''}`)),
    h('p', { class: 'hm-sub' }, 'PTB links messages by replies, threads and time. A change counts only between linked messages. A single hostile message is an incident, not a trajectory.'),
    head,
    shown.length ? h('div', { class: 'cx-list' }, shown.map((ep) => episodeCard(ep, E.events || [], R))) : h('p', { class: 'hm-sub' }, 'No exchange in this chat showed targeted wording.'),
    marked.length > shown.length ? h('p', { class: 'small muted' }, `${marked.length - shown.length} more exchanges are not shown.`) : null,
    (E.notes || []).length ? h('ul', { class: 'cx-notes' }, E.notes.map((n) => h('li', { class: 'small muted' }, n))) : null);
}

// ---- Toxic escalation: insults, humiliation, threats, aggression and hostility about who someone is, and what LED UP to them in the same exchange ------------------------------------------------------------------------
const TAG_WORDS = { insult: 'Insult', humiliation: 'Humiliation', threat: 'Threat', aggression: 'Aggression', identity: 'Hostility about who someone is' };
const tagText = (tags) => (tags || []).filter((t) => !t.startsWith('identity:') || !(tags || []).includes('identity')).map((t) => (t.startsWith('identity:') ? `Hostility about who someone is (${t.slice(9)})` : TAG_WORDS[t] || t));
const lower = (x) => String(x).charAt(0).toLowerCase() + String(x).slice(1);
function lasting(secs) {
  const m = Math.round(Number(secs) / 60);
  if (!(m >= 1)) return 'less than a minute';
  if (m < 90) return `${m} ${m === 1 ? 'minute' : 'minutes'}`;
  const hr = Math.round(m / 60); if (hr < 36) return `${hr} ${hr === 1 ? 'hour' : 'hours'}`;
  const d = Math.round(hr / 24); return `${d} ${d === 1 ? 'day' : 'days'}`;
}
const countWords = (events) => {
  const c = new Map();
  for (const e of events) { const name = lower(e.codes.map((k) => CODE_NAMES[k] || k)[0]); c.set(name, (c.get(name) || 0) + 1); }
  return [...c].map(([k, n]) => (n === 1 ? k : `${k} ${n} times`)).join(', ');
};


// ---- Toxic library names (R.safety.toxic) and the High Risk matches, shown on the Toxic escalation tab. Names and message numbers only, never words of the chat. A Toxic name never moves a stage, a flag or a mark. ------------------
const toxicMatches = (R) => ((R && R.safety && R.safety.toxic && Array.isArray(R.safety.toxic.matches)) ? R.safety.toxic.matches : []).filter((m) => m && Array.isArray(m.messages) && (m.name || m.alert_name));
function toxicByN(R) { const by = new Map(); for (const m of toxicMatches(R)) for (const n of m.messages) { if (!by.has(n)) by.set(n, []); by.get(n).push(m); } return by; }
const toxicLabel = (m) => `${m.name || m.alert_name}${m.identity_tag ? ' (about who someone is)' : ''}`;
function toxicTriangle(ms) {
  const names = [...new Set(ms.map(toxicLabel))], tip = `Toxic: ${names.join(', ')}`;
  return h('span', { class: 'tx-tri', role: 'img', tabindex: '0', 'aria-label': tip, title: tip });
}
function toxicLibrarySection(R) {
  const T = toxicMatches(R), HR = blackMatches(R, blackHeld(R)), nums = (ns) => ns.slice(0, 8).map((n) => `#${n}`).join(', ') + (ns.length > 8 ? ` and ${ns.length - 8} more` : '');
  const groups = new Map(); for (const m of T) { const k = m.alert_id || m.name; if (!groups.has(k)) groups.set(k, { m, ns: [] }); for (const n of m.messages) if (!groups.get(k).ns.includes(n)) groups.get(k).ns.push(n); }
  const toxRows = [...groups.values()].slice(0, 12).map(({ m, ns }) => h('li', { class: 'tx-row' }, toxicTriangle([m]), h('b', null, m.name || m.alert_name), m.alert_id ? h('span', { class: 'tx-id' }, m.alert_id) : null, m.identity_tag ? h('span', { class: 'sf-chip' }, 'About who someone is') : null, h('span', { class: 'tx-ns' }, `Messages ${nums(ns.sort((a, b) => a - b))}`)));
  const hrRows = HR.slice(0, 12).map((m) => h('li', { class: 'tx-row' }, h('span', { class: 'esc-badge b inline', 'aria-hidden': 'true' }, 'B'), h('b', null, m.name || m.alert_name), h('span', { class: 'tx-ns' }, `Messages ${nums([...m.messages].sort((a, b) => a - b))}`)));
  return h('section', { class: 'esc-card tx-lib', 'aria-labelledby': 'txl-h' }, h('h2', { id: 'txl-h' }, 'What the libraries found'),
    h('p', { class: 'hm-sub' }, 'Two libraries name what was found. Toxic: open abuse and mild hate. High Risk: threats, coercion, violence and hate, held for a person to review. A name is something to check, never a conclusion about anyone, and it never changes a stage or a flag.'),
    h('ul', { class: 'tx-legend' }, h('li', null, h('span', { class: 'tx-tri', 'aria-hidden': 'true' }), 'Toxic name: hover or focus it to see the type'), h('li', null, h('span', { class: 'esc-badge b inline', 'aria-hidden': 'true' }, 'B'), 'Black flag: a High Risk behaviour')),
    h('h3', null, plural2(T.length, 'Toxic match', 'Toxic matches')),
    toxRows.length ? h('ul', { class: 'tx-rows' }, toxRows) : h('p', { class: 'small muted' }, 'The Toxic word rules found nothing. They are narrow and miss a lot, so this does not mean the chat is fine.'),
    groups.size > 12 ? h('p', { class: 'small muted' }, `${groups.size - 12} more Toxic names are not shown.`) : null,
    h('h3', null, plural2(HR.length, 'High Risk match', 'High Risk matches')),
    hrRows.length ? h('ul', { class: 'tx-rows' }, hrRows) : h('p', { class: 'small muted' }, 'No High Risk behaviour is held. Finding nothing does not mean a chat is safe.'),
    HR.length > 12 ? h('p', { class: 'small muted' }, `${HR.length - 12} more are on the High Risk page.`) : null);
}

function toxicCard(group, E, R) {
  const ep = (E.episodes || []).find((x) => x.episode_id === group[0].episode_id), first = group[0], last = group[group.length - 1];
  const stageOf = new Map(((ep && ep.stage_timeline) || []).map((x) => [x.n, x.stage]));
  const toxicNs = new Set(group.map((x) => x.n));
  const path = (E.events || []).filter((e) => e.episode_id === first.episode_id && e.n >= first.start_n && e.n <= last.n).slice(-24);
  const txBy = toxicByN(R);
  const chips = h('ol', { class: 'cx-path', 'aria-label': `The steps from message ${first.start_n} to message ${last.n}` }, path.map((e) => {
    const isStart = e.n === first.start_n && first.kind === 'built_up', toxic = toxicNs.has(e.n);
    return h('li', { class: `cx-step ${e.kind}${toxic ? ' toxic' : ''}${isStart ? ' start' : ''}`, 'data-n': String(e.n) },
      isStart ? h('span', { class: 'esc-start inline', role: 'img', 'aria-label': 'Escalation started here', title: 'Escalation started here' }, icon('flag')) : null,
      txBy.has(e.n) ? toxicTriangle(txBy.get(e.n)) : null,
      h('b', null, `#${e.n}`), h('span', null, e.codes.map((k) => CODE_NAMES[k] || k).join(', ')), stageOf.get(e.n) ? h('i', { class: STAGE_CLASS[stageOf.get(e.n)] || 's0' }, stageOf.get(e.n)) : null);
  }));
  const before = path.filter((e) => e.n < first.n), kinds = [...new Set(group.flatMap((x) => tagText(x.tags)))];
  const lines = [];
  if (first.kind === 'built_up') {
    lines.push(`It built up in ${before.length} ${before.length === 1 ? 'step' : 'steps'}${first.span_s != null ? ` over ${lasting(first.span_s)}` : ''}, starting at message ${first.start_n}${first.start_t != null ? ` (${when(first.start_t)})` : ''}.`);
    if (before.length) lines.push(`The steps before the first toxic message were: ${countWords(before)}.`);
    const s0 = stageOf.get(first.start_n), s1 = stageOf.get(last.n); if (s0 && s1) lines.push(s0 === s1 ? `The exchange stayed at stage ${s1}.` : `The exchange went from stage ${s0} to stage ${s1}.`);
    const rules = (first.predicates_before || []).map((p) => p.note); if (rules.length) lines.push(`Before it, a rule for a change between linked messages was met: ${lower(rules[0])}`);
  } else lines.push('Nothing earlier in this exchange was marked, so the messages show no build-up. The first toxic message came in one step.');
  const evidence = h('details', { class: 'cx-evidence no-print' }, h('summary', null, icon('eye'), 'Show the messages (for a reviewer)'), h('ul', { class: 'cx-evs' }, path.map((e) => h('li', { class: `cx-ev ${e.kind}` }, h('span', { class: 'cx-ev-head' }, `Message ${e.n}`, e.t != null ? ` · ${when(e.t)}` : '', ` · ${e.speaker}`, e.target ? ` to ${e.target}` : ''), h('span', { class: 'cx-ev-code' }, e.codes.map((k) => CODE_NAMES[k] || k).join(', '), toxicNs.has(e.n) ? ' · toxic' : ''), h('q', { class: 'cx-quote' }, e.quote || '')))));
  return h('article', { class: `cx-card ${first.kind === 'built_up' ? 's3' : 's2'}`, 'data-episode': first.episode_id },
    h('div', { class: 'cx-head' }, h('h3', null, `Exchange ${first.episode_id.replace(/^E0*/, '#')}: ${group.length === 1 ? `toxic message ${first.n}` : `${group.length} toxic messages, ${first.n} to ${last.n}`}`), h('span', { class: `cx-stage ${first.kind === 'built_up' ? 's3' : 's2'}` }, first.kind === 'built_up' ? 'Built up' : 'Sudden')),
    h('ul', { class: 'cx-kinds' }, kinds.map((k) => h('li', null, k))),
    chips, (ep && R ? incidentFigure({ ep, E, R }) : null), h('div', { class: 'cx-lines' }, lines.map((t) => h('p', null, t))), evidence,
    h('details', { class: 'cx-basis' }, h('summary', null, 'How sure, and what is missing'), h('p', null, `Confidence: unassessed. Evidence: ${first.link_basis === 'reply' || first.link_basis === 'thread' ? 'linked by replies or threads' : 'linked by time or order only'}. Review: not reviewed.`)));
}

// ---- Black flags: the behaviours the High Risk module holds (coercion, violence, hate). On this page they come the same way as the yellow, red and green flags: on the chart, in the graph of an exchange, in the exchange cards, and with
// the messages behind a reviewer-only click. A black flag is never made from insults or aggression of the Escalation track. -------------------------------------------------------------------------------------------------------
const plural2 = (n, one, many) => `${n} ${n === 1 ? one : many}`;
function blackRows(R, ns) {
  const SF = R.safety || {};
  return ns.map((n) => { const q = (SF.messages || {})[String(n)] || {};
    return h('li', { class: 'cx-ev' }, h('span', { class: 'cx-ev-head' }, h('span', { class: 'esc-badge b inline', 'aria-hidden': 'true' }, 'B'), `Message ${n}${q.t != null ? ` · ${when(q.t)}` : ''}${q.speaker ? ` · ${q.speaker}` : ''}`), h('q', { class: 'cx-quote' }, q.quote || '')); });
}
function blackHeld(R) { const lv = levelNow(); return ((R.safety && Array.isArray(R.safety.held)) ? R.safety.held : []).filter((x) => statusShown(x.status, lv)); }
function blackGroups(R, E) {
  const eps = (E && E.episodes) || [], groups = new Map();
  for (const x of blackHeld(R)) {
    const ep = eps.find((e) => Array.isArray(e.ns) && e.ns.includes(x.n)), k = ep ? ep.episode_id : '_';
    if (!groups.has(k)) groups.set(k, { ep: ep || null, held: [] });
    groups.get(k).held.push(x);
  }
  return [...groups.values()];
}
function blackMatches(R, held) {
  const SF = R.safety || {}, seen = new Set(), out = [];
  for (const x of held) { const m = (SF.matches || []).find((q) => q.id === x.match); if (m && !seen.has(m.id)) { seen.add(m.id); out.push(m); } }
  return out;
}
function blackCard(g, R, E) {
  const ms = blackMatches(R, g.held), ns = [...new Set(ms.flatMap((m) => m.messages))].sort((a, b) => a - b), fig = g.ep ? incidentFigure({ ep: g.ep, E, R }) : null;
  return h('article', { class: 'cx-card s4 bk-card', 'data-black': g.ep ? g.ep.episode_id : 'none' },
    h('div', { class: 'cx-head' }, h('h3', null, g.ep ? `Exchange ${g.ep.episode_id.replace(/^E0*/, '#')}: ${plural2(ms.length, 'black flag', 'black flags')}` : `${plural2(ms.length, 'black flag', 'black flags')} outside a marked exchange`), h('span', { class: 'sf-chip' }, 'Held for a person to review')),
    h('ul', { class: 'cx-kinds' }, ms.map((m) => h('li', null, `${m.name}${m.characteristic_label ? ` · ${m.characteristic_label}` : ''}`))),
    fig,
    h('details', { class: 'cx-evidence no-print' }, h('summary', null, icon('eye'), 'Read the messages (for a reviewer)'), h('ul', { class: 'cx-evs' }, blackRows(R, ns))),
    h('div', { class: 'pg-act no-print' }, ms.slice(0, 3).map((m) => h('button', { class: 'btn', type: 'button', 'data-review-match': m.id, on: { click: () => openReview(m.id) } }, icon('check'), `Review: ${m.name}`))));
}
function blackSection(R) {
  const E = R.escalation, groups = blackGroups(R, E);
  if (!groups.length) return null;
  return h('section', { class: 'esc-card bk-section', 'aria-labelledby': 'bk-h' }, h('h2', { id: 'bk-h' }, 'Black flags: danger and hate'),
    h('p', { class: 'hm-sub' }, 'Behaviours that the High Risk page holds for a person to review: threats, coercion, violence and hate. Each exchange shows where it started, where it turned, and the black flags.'),
    h('div', { class: 'cx-list' }, groups.slice(0, 12).map((g) => blackCard(g, R, E))));
}

function toxicPanel(R) {
  const E = R.escalation, T = E && E.toxic;
  if (!T) return [toxicLibrarySection(R), blackSection(R), note('There is nothing to show for toxic escalation in this analysis.')];
  const inc = Array.isArray(T.incidents) ? T.incidents : [], sm = T.summary || {};
  const intro = h('p', { class: 'esc-lead' }, 'Insults, humiliation, threats, aggression and hostility about who someone is. For each exchange with such messages, this shows the steps that led up to them, in order, and where the escalation started.');
  const bk = blackSection(R), lib = toxicLibrarySection(R);
  if (!inc.length) return [intro, lib, bk, note('No insult, aggression or hostility about who someone is was found in the messages that were read. Word rules read English wording and miss a lot. An AI engine can read more.')];
  const by = sm.by_tag || {}, id = sm.identity || {};
  const tile = (label, big, unit, extra) => h('div', { class: 'esc-sum' }, h('p', { class: 'hm-l' }, label), h('p', { class: 'hm-big' }, String(big), h('span', null, unit)), extra ? h('p', { class: 'hm-sub' }, extra) : null);
  const kindsLine = Object.entries(by).map(([k, n]) => `${TAG_WORDS[k] || k} ${n}`).join(' · ');
  const idLine = Object.entries(id).map(([k, n]) => `${k} ${n}`).join(', ');
  const sums = h('div', { class: 'esc-sums' },
    tile('Toxic messages', sm.count || inc.length, ' messages', kindsLine),
    tile('Built up over several messages', sm.built_up || 0, ' messages', 'Something earlier in the same exchange was marked.'),
    tile('Came in one step', sm.sudden || 0, ' messages', 'Nothing earlier in the exchange was marked.'),
    tile('Escalation started', (E.escalation_starts || []).length, (E.escalation_starts || []).length === 1 ? ' time' : ' times', idLine ? `Hostility about who someone is: ${idLine}.` : null));
  const groups = []; for (const x of inc) { const g = groups.find((q) => q[0].episode_id === x.episode_id); if (g) g.push(x); else groups.push([x]); }
  return [intro, sums, lib, bk, h('div', { class: 'cx-list' }, groups.slice(0, 12).map((g) => toxicCard(g, E, R))), groups.length > 12 ? h('p', { class: 'small muted' }, `${groups.length - 12} more exchanges are not shown.`) : null,
    h('p', { class: 'small muted' }, 'A step is a message with marked wording.')];
}

// ---- the page -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------
function note(text, ...kids) { return h('div', { class: 'esc-note' }, h('p', null, text), ...kids); }

// ---- How escalation progresses: a made-up example of the steps, and the exchanges of this chat drawn the same way (message numbers only, never words of the chat) --------------------------------------------------
const STEPS = [
  ['S1', 'Emerging tension', 'A reply turns sharp or dismissive towards someone.', 'Made-up example: "That is not what I asked."', 'y'],
  ['S2', 'Hostile incident', 'One message attacks, mocks or humiliates someone.', 'Made-up example: "You never get anything right."', ''],
  ['S3', 'Escalating conflict', 'Messages answer each other with attacks, pressure or threats, and the wording gets stronger.', 'Made-up example: two people trade insults in turn.', 'r'],
  ['S4', 'Breakdown', 'Others join in or sides form, and the talk is no longer about the task.', 'Made-up example: three people pile onto one.', ''],
];
export const LEVEL = { S0: 0, S1: 1, S2: 2, S3: 3, S4: 4 };
function exampleSteps() {
  return h('ol', { class: 'pg-ladder', 'aria-label': 'The steps of escalation, from the lowest to the highest' }, STEPS.map(([k, name, what, ex, flag], i) => {
    const li = h('li', { class: `pg-step ${STAGE_CLASS[k]}` },
      flag ? h('span', { class: `esc-badge ${flag} pg-flag`, 'aria-hidden': 'true' }, flag === 'y' ? 'Y' : 'R') : null,
      h('b', null, `${k} · ${name}`), h('span', null, what), h('em', null, ex),
      flag ? h('strong', { class: 'pg-flagnote' }, flag === 'y' ? 'Yellow flag: this is where escalation starts.' : 'Red flag: here it has turned into conflict.') : null);
    li.style.setProperty('--lv', String(i + 1));
    return li;
  }));
}
function exchangeSteps(ep, starts, conflicts, X) {
  const tl = (ep.stage_timeline || []).slice(0, 24);
  if (!tl.length) return null;
  const st = starts.find((x) => x.episode_id === ep.episode_id), startN = st ? st.n : tl[0].n;
  const cf = (ep.stage_timeline || []).find((x) => x.stage === 'S3' || x.stage === 'S4'), conflictN = cf ? cf.n : null;
  const cols = tl.map((x) => {
    const c = h('li', { class: `pg-col ${STAGE_CLASS[x.stage] || 's0'}`, title: `Message ${x.n}: ${STAGES[x.stage] || x.stage}` },
      x.n === startN ? h('span', { class: 'esc-badge y', 'aria-hidden': 'true' }, 'Y') : null, x.n === conflictN ? h('span', { class: `esc-badge r${x.n === startN ? ' up' : ''}`, 'aria-hidden': 'true' }, 'R') : null,
      h('i', null), h('span', { class: 'pg-n' }, String(x.n)));
    c.style.setProperty('--lv', String(LEVEL[x.stage] || 0));
    return c;
  });
  const top = ep.stage_timeline[ep.stage_timeline.length - 1];
  const words = `${span(ep) ? `It covers ${span(ep)}. ` : ''}Escalation started at message ${startN}. ${conflictN != null ? `It turned into conflict at message ${conflictN}${LEVEL[top.stage] >= 4 ? ' and went on to a breakdown' : ''}.` : 'It did not turn into conflict.'}`;
  const olist = h('ol', { class: 'pg-cols', role: 'img', 'aria-label': `Stage after each marked message: ${tl.map((x) => `${x.n} ${x.stage}`).join(', ')}.` }, cols);
  olist.style.setProperty('--n', String(Math.max(6, tl.length)));
  return h('figure', { class: 'pg-ex' },
    h('figcaption', null, h('b', null, `Exchange ${ep.episode_id.replace(/^E0*/, '#')}`), ' · ', words),
    olist,
    h('details', { class: 'cx-evidence no-print pg-read' }, h('summary', null, icon('eye'), 'Read the messages (for a reviewer)'), h('ul', { class: 'cx-evs' }, evRows(ep, X.events))),
    h('div', { class: 'pg-act no-print' }, h('button', { class: 'btn', type: 'button', 'data-review-exchange': ep.episode_id, on: { click: (e) => openReview(ep.episode_id, e.currentTarget) } }, icon('check'), 'Review this exchange (in Review)')),
    (ep.stage_timeline || []).length > tl.length ? h('p', { class: 'small muted' }, `The first ${tl.length} of ${ep.stage_timeline.length} marked messages are shown.`) : null);
}
// ---- Review of the exchanges and the file to teach Ollama are in the Review section (js/review_exchanges.js, shown by js/review_admin.js) ------------------------------------------------------------------
// The marked exchanges, strongest first, with the message where each started and where it turned into conflict.
export function exchangeFacts(R) {
  const E = R && R.escalation, eps = E && Array.isArray(E.episodes) ? E.episodes : [], starts = E && Array.isArray(E.escalation_starts) ? E.escalation_starts : [];
  return eps.filter((e) => e.stage !== 'S0').sort((a, b) => LEVEL[b.stage] - LEVEL[a.stage] || (a.ns && b.ns ? a.ns[0] - b.ns[0] : 0)).map((ep) => {
    const tl = ep.stage_timeline || [], st = starts.find((x) => x.episode_id === ep.episode_id), cf = tl.find((x) => x.stage === 'S3' || x.stage === 'S4');
    return { ep, startN: st ? st.n : tl.length ? tl[0].n : null, conflictN: cf ? cf.n : null };
  });
}

const CALM = [
  ['Heated', 'Hostile messages go back and forth. The level is high.', 'Made-up example: "You never get anything right."', '', 4],
  ['A calming message', 'One side says sorry, takes it back or says they will stop. The level drops by one.', 'Made-up example: "I should not have said that. I am sorry."', 'g', 3],
  ['It keeps cooling', 'More calming messages follow, and the hostile wording does not come back.', 'Made-up example: "I hear you. Let us start again."', 'g', 2],
  ['Resolved', 'The last marked message is calming and the level is back to zero.', 'Made-up example: "Thanks for telling me."', 'ok', 1],
];
function calmSteps() {
  return h('ol', { class: 'pg-ladder pg-calm', 'aria-label': 'The steps of calming down, from the highest level to resolved' }, CALM.map(([name, what, ex, flag, lv], i) => {
    const li = h('li', { class: `pg-step calm c${i}` }, flag ? h('span', { class: `esc-badge ${flag} pg-flag`, 'aria-hidden': 'true' }, flag === 'g' ? 'G' : '\u2713') : null, h('b', null, `${i + 1} · ${name}`), h('span', null, what), h('em', null, ex));
    li.style.setProperty('--lv', String(lv)); return li;
  }));
}
function progression(eps, starts, conflicts, R) {
  const marked = eps.filter((e) => e.stage !== 'S0').sort((a, b) => LEVEL[b.stage] - LEVEL[a.stage] || (a.ns && b.ns ? a.ns[0] - b.ns[0] : 0)).slice(0, 3);
  const X = { R, events: (R.escalation && R.escalation.events) || [] };
  const figs = marked.map((e) => exchangeSteps(e, starts, conflicts, X)).filter(Boolean);
  return h('section', { class: 'esc-card pg-card', 'aria-labelledby': 'pg-h' },
    h('h2', { id: 'pg-h' }, 'How escalation progresses'),
    h('p', { class: 'hm-sub' }, 'The yellow flag marks the moment escalation starts. The red flag marks the moment it turns into conflict. The steps go up, and a chat can stop at any of them.'),
    exampleSteps(),
    h('h3', { class: 'pg-sub' }, 'The same steps in this chat'),
    h('p', { class: 'hm-sub pg-key' }, 'Each bar is a marked message, by its number. The taller and darker the bar, the higher the step.'),
    figs.length ? h('div', { class: 'pg-exs' }, figs) : h('p', { class: 'hm-sub' }, 'No exchange in this chat went past ordinary wording, so there is nothing to draw.'),
    figs.length ? h('p', { class: 'hm-sub no-print' }, 'To teach Ollama, answer the questions about these exchanges in the Review section. The teaching file is made there.') : null);
}

// What the Sensitivity meter keeps on this page: Careful, only very strong wording and exchanges that reached conflict (S3, S4); Balanced adds strong wording and hostile incidents (S2); Sensitive adds early tension (S1).
const STAGE_FROM = { S4: 1, S3: 1, S2: 2, S1: 3 };
export function escAt(E, lv) {
  if (!E || !Array.isArray(E.episodes)) return E;
  const eps = E.episodes.filter((e) => e.stage === 'S0' || (STAGE_FROM[e.stage] || 4) <= lv), ids = new Set(eps.map((e) => e.episode_id)), order = ['S0', 'S1', 'S2', 'S3', 'S4'];
  return { ...E, episodes: eps, escalation_starts: (Array.isArray(E.escalation_starts) ? E.escalation_starts : []).filter((x) => ids.has(x.episode_id)),
    summary: { ...(E.summary || {}), episodes_with_trajectory: eps.filter((e) => e.trajectory_supported).length, highest_stage: eps.reduce((m, e) => (order.indexOf(e.stage) > order.indexOf(m) ? e.stage : m), 'S0') } };
}

// The Conflict page opens an exchange here: the Escalation tab, on that exchange, with a way back.
let ctxRef = null;
export function openExchange(id, from = 'conflict') { view.tab = 'escalation'; view.from = from; view.focusEp = id || ''; }

export function viewEscalation(ctx) {
  ctxRef = ctx;
  const R = S.result;
  const meta = { title: 'Escalation', lead: '', hidden: false };
  const lead = h('p', { class: 'esc-lead' }, 'How strong the wording of the messages gets as the chat goes on.');
  if (!R) return { body: h('div', { class: 'esc-page' }, lead, note('There is no analysis in this visit yet. Run a chat with the Escalation track picked to see it here.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('upload') } }, icon('upload'), 'Start an analysis'))), hideFoot: true, eyebrow: 'Results', meta };
  const st = trackState(R, 'escalation', ctx);
  if (st === 'loading') return { body: h('div', { class: 'esc-page' }, lead, note('Reading the chat for escalation with word rules. This takes a moment.')), hideFoot: true, eyebrow: 'Results', meta };
  if (st === 'failed') return { body: h('div', { class: 'esc-page' }, lead, note('The chat could not be read for escalation.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => tryAgain(R, ctx) } }, icon('refresh'), 'Try again'))), hideFoot: true, eyebrow: 'Results', meta };
  const t = (Array.isArray(R.tracks) ? R.tracks : []).find((x) => x.key === 'escalation');
  if (!t) return { body: h('div', { class: 'esc-page' }, lead, note('The Escalation track was not picked for this analysis. Pick it on the Focus step and run again.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('focus') } }, icon('target'), 'Pick tracks'))), hideFoot: true, eyebrow: 'Results', meta };

  const build = () => {
  const lv = levelNow(), E = escAt(R.escalation, lv);
  const heat = { yellow: lv >= 2 ? ((t.heat && t.heat.yellow) || (Array.isArray(t.marked) ? t.marked : [])) : [], red: (t.heat && t.heat.red) || [] };
  const flags = Array.isArray(R.flags) ? R.flags : [];
  const chosenWidth = view.step === 'custom' ? view.customN * view.customUnit : view.step;
  const T0 = R.times, baseMs = T0 && T0.base ? new Date(T0.base).getTime() : NaN;
  const toSec = (v) => { if (!v || Number.isNaN(baseMs)) return null; const ms = new Date(v).getTime(); return Number.isNaN(ms) ? null : Math.round((ms - baseMs) / 1000); };
  let win = view.winFrom || view.winTo ? { from: toSec(view.winFrom), to: toSec(view.winTo) } : null;
  if (win && win.from != null && win.to != null && win.from > win.to) { view.winError = 'The start must be before the end.'; win = null; }
  let timeData = byTime(R, t, heat, flags, chosenWidth, win);
  if (win && !timeData) { view.winError = 'No message was written in that time. The whole chat is shown.'; win = null; timeData = byTime(R, t, heat, flags, chosenWidth); }
  if (view.mode === 'time' && !timeData) view.mode = 'conversation';
  const data = view.mode === 'time' ? timeData : byConversation(t, heat, flags);
  const total = heat.yellow.length + heat.red.length;

  // summary
  const dirKey = trackDirKey(t), dirLabel = trackDirLabel(t);
  const sums = h('div', { class: 'esc-sums' },
    h('div', { class: 'esc-sum' }, h('p', { class: 'hm-l' }, 'Messages with strong wording'), h('p', { class: 'hm-big' }, String(total), h('span', null, ` of ${num(t.read).toLocaleString('en-US')} read`))),
    h('div', { class: 'esc-sum red' }, h('p', { class: 'hm-l' }, 'Of these, very strong (red)'), h('p', { class: 'hm-big' }, String(heat.red.length), h('span', null, heat.red.length === 1 ? ' message' : ' messages'))),
    h('div', { class: 'esc-sum yellow' }, h('p', { class: 'hm-l' }, 'Strong (yellow)'), h('p', { class: 'hm-big' }, String(heat.yellow.length), h('span', null, heat.yellow.length === 1 ? ' message' : ' messages'))),
    h('div', { class: 'esc-sum' }, h('p', { class: 'hm-l' }, 'Which way it moved'), h('p', { class: `esc-dir ${dirKey}` }, dirLabel || 'Not clear'), t.summary ? h('p', { class: 'hm-sub' }, t.summary) : null));

  // the switch between the real time and the order of the conversation
  const gid = nextId('esc');
  const seg = h('div', { class: 'seg esc-seg', role: 'radiogroup', 'aria-label': 'Show the trend by' },
    h('label', null, h('input', { type: 'radio', name: gid, value: 'conversation', checked: view.mode === 'conversation', on: { change: () => { view.mode = 'conversation'; redraw(true); } } }), h('span', null, 'As the conversation goes on')),
    h('label', { class: timeData ? '' : 'off', title: timeData ? '' : 'This chat has no times we can use.' }, h('input', { type: 'radio', name: gid, value: 'time', disabled: !timeData, checked: view.mode === 'time', on: { change: () => { view.mode = 'time'; redraw(true); } } }), h('span', null, 'By real time')));

  // the length of each bar, in real time: a list (every minute ... every 24 hours, Automatic) and a length of the person's own
  const stepId = nextId('step');
  const apply = (v) => { view.step = v === 'auto' || v === 'custom' ? v : Number(v); view.customError = ''; redraw(v === 'custom' ? 'custom' : 'step'); };
  const stepSel = h('select', { class: 'input esc-step', id: stepId, 'aria-label': 'Time of each bar', on: { change: (e) => apply(e.target.value) } }, STEP_CHOICES.map(([v, l]) => h('option', { value: String(v), selected: String(view.step) === String(v) }, l)));
  let custom = null;
  if (view.step === 'custom') {
    const nId = nextId('cn'), n = h('input', { class: 'input esc-custom-n', id: nId, type: 'number', min: '1', max: '9999', step: '1', inputmode: 'numeric', value: String(view.customN), 'aria-label': 'How many', 'aria-describedby': 'esc-custom-err' });
    const unit = h('select', { class: 'input esc-custom-u', 'aria-label': 'Minutes, hours or days' }, [[60, 'minutes'], [3600, 'hours'], [86400, 'days']].map(([v, l]) => h('option', { value: String(v), selected: view.customUnit === v }, l)));
    const set = () => { const v = Number(n.value); if (!Number.isInteger(v) || v < 1 || v > 9999) { view.customError = 'Enter a whole number from 1 to 9999.'; redraw('custom'); return; } view.customN = v; view.customUnit = Number(unit.value); view.customError = ''; redraw('custom'); };
    n.addEventListener('change', set); unit.addEventListener('change', set); n.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); set(); } });
    custom = h('span', { class: 'esc-custom' }, h('label', { class: 'sr-only', for: nId }, 'How many'), n, unit);
  }
  // the stretch of the chat to show: a calendar date and an exact time for the start and for the end
  const fromTo = (sec) => localStamp(new Date(baseMs + sec * 1000)).slice(0, 16), canWin = !Number.isNaN(baseMs) && T0 && Array.isArray(T0.s) && T0.s.length;
  const wid = nextId('win'), setWin = (which, v) => { if (which === 'from') view.winFrom = v; else view.winTo = v; view.winError = ''; view.winFocus = which; redraw('win'); };
  const winRow = canWin ? h('div', { class: 'esc-win' },
    h('label', { for: `${wid}-f`, class: 'esc-win-label' }, 'Show from'), h('input', { class: 'input esc-win-from', id: `${wid}-f`, type: 'datetime-local', min: fromTo(0), max: fromTo(Math.max(...T0.s)), value: view.winFrom, on: { change: (e) => setWin('from', e.target.value) } }),
    h('label', { for: `${wid}-t`, class: 'esc-win-label' }, 'to'), h('input', { class: 'input esc-win-to', id: `${wid}-t`, type: 'datetime-local', min: fromTo(0), max: fromTo(Math.max(...T0.s)), value: view.winTo, on: { change: (e) => setWin('to', e.target.value) } }),
    view.winFrom || view.winTo ? h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => { view.winFrom = ''; view.winTo = ''; view.winError = ''; view.winFocus = 'from'; redraw('win'); } } }, icon('x'), 'Whole chat') : null,
    view.winError ? h('p', { class: 'field-error', role: 'alert' }, view.winError) : null) : null;
  const timebar = view.mode === 'time' && timeData ? h('div', { class: 'esc-timebar' }, winRow, h('label', { for: stepId, class: 'esc-step-label' }, 'Time of each bar'), stepSel, custom,
    view.customError ? h('p', { class: 'field-error', id: 'esc-custom-err', role: 'alert' }, view.customError) : h('span', { id: 'esc-custom-err', class: 'sr-only' }, ''),
    timeData.note ? h('p', { class: 'hm-sub esc-stepnote', role: 'status' }, timeData.note) : null,
    timeData.skipped ? h('p', { class: 'hm-sub' }, 'Periods with no messages are left out of the chart. A dashed line shows where time was skipped.') : null) : null;

  // the bars: one bar for each slot, as high as the number of its messages with strong wording in every 100; the colour deepens as that number climbs
  const rateOf = (sl) => (sl.read ? ((sl.yellow + sl.red) / sl.read) * 100 : 0);
  const top = Math.min(100, Math.max(10, Math.ceil(Math.max(0, ...data.slots.map(rateOf)) / 10) * 10));
  const cols = data.slots.map((sl) => {
    const rate = rateOf(sl), n = sl.yellow + sl.red;
    const col = h('div', { class: `esc-col${sl.read ? '' : ' empty'}${sl.gap ? ' gap-before' : ''}`, role: 'img', 'aria-label': `${sl.label}${sl.sub ? `, ${sl.sub}` : ''}: ${n} of ${sl.read} with strong wording, ${Math.round(rate)} in every 100.${sl.red ? ` ${sl.red} very strong.` : ''}`, title: `${sl.label}${sl.sub ? ` · ${sl.sub}` : ` · ${sl.read} messages`}\n${sl.yellow} strong, ${sl.red} very strong` });
    const bar = h('i', { class: 'bar' });
    bar.style.setProperty('--h', String(Math.round((rate / top) * 100)));
    bar.style.setProperty('--d', String(Math.min(1, rate / top).toFixed(2)));
    col.append(bar);
    return col;
  });
  const plot = h('div', { class: 'esc-plot', role: 'group', 'aria-label': 'Escalation along the chat' }, ...cols);
  plot.style.setProperty('--cols', String(Math.max(1, data.slots.length)));
  // the thin line: the recent level (the last three bars that have messages) that each bar is read against
  const lvl = []; { const seenSlots = []; data.slots.forEach((sl, i) => { if (!sl.read) return; seenSlots.push(sl); const w = seenSlots.slice(-3), W = w.reduce((x, q) => x + q.read, 0); lvl.push({ i, v: (w.reduce((x, q) => x + q.yellow + q.red, 0) / W) * 100 }); }); }
  const fit = lvl.length >= 2 ? svgEl('svg', { class: 'esc-fit', viewBox: '0 0 100 100', preserveAspectRatio: 'none', 'aria-hidden': 'true', focusable: 'false' },
    svgEl('polyline', { class: 'esc-fit-line', fill: 'none', 'vector-effect': 'non-scaling-stroke', points: lvl.map((q) => `${((q.i + 0.5) / data.slots.length) * 100},${100 - Math.min(100, (q.v / top) * 100)}`).join(' ') })) : null;
  // the direction across ALL the messages: a line fitted to every bar that has messages (told in words under the chart)
  const pts = data.slots.map((sl, i) => ({ x: i, y: sl.read ? (sl.yellow + sl.red) / sl.read : null, w: sl.read })).filter((q) => q.y !== null);
  let fitWords = '';
  if (pts.length >= 3) {
    const W = pts.reduce((acc, q) => acc + q.w, 0), mx = pts.reduce((acc, q) => acc + q.w * q.x, 0) / W, my = pts.reduce((acc, q) => acc + q.w * q.y, 0) / W;
    const sxx = pts.reduce((acc, q) => acc + q.w * (q.x - mx) ** 2, 0), sxy = pts.reduce((acc, q) => acc + q.w * (q.x - mx) * (q.y - my), 0), slope = sxx ? sxy / sxx : 0, b0 = my - slope * mx;
    const at = (x) => Math.max(0, Math.min(1, b0 + slope * x)), last = data.slots.length - 1, y0 = at(0), y1 = at(last);
    const d = Math.round((y1 - y0) * 100);
    fitWords = `Across all the messages read, the share with strong wording ${d >= 3 ? 'went up' : d <= -3 ? 'went down' : 'stayed about the same'}: from about ${Math.round(y0 * 100)}% at the start to about ${Math.round(y1 * 100)}% at the end.`;
  }
  // the badges: a yellow Y on the bar where escalation started and a red R on the bar where it turned into conflict, in each exchange. A click opens that exchange.
  const eps = (E && Array.isArray(E.episodes)) ? E.episodes : [];
  const startsRaw = Array.isArray(E && E.escalation_starts) ? E.escalation_starts : [];
  const timeOf = timeData ? timeData.timeOf : () => '';
  const conflictsRaw = eps.filter((e) => e.stage === 'S3' || e.stage === 'S4').map((e) => { const q = (e.stage_timeline || []).find((x) => x.stage === 'S3' || x.stage === 'S4'); return q ? { n: q.n, episode_id: e.episode_id } : null; }).filter(Boolean);
  const place = (x) => ({ ...x, at: typeof data.place === 'function' ? data.place(num(x.n)) : null });
  const starts = startsRaw.map(place).filter((x) => x.at != null), conflicts = conflictsRaw.map(place).filter((x) => x.at != null);
  const blacks = ((R.safety && Array.isArray(R.safety.held)) ? R.safety.held : []).filter((x) => statusShown(x.status, lv)).map((x) => ({ n: x.n, episode_id: x.episode_id, t: x.t })).map(place).filter((x) => x.at != null);          // black flags: the High Risk module only
  const greens = ((E && E.green_flags) || []).map(place).filter((x) => x.at != null);
  const oks = eps.filter((e) => e.deescalation && e.deescalation.resolved).map((e) => ({ n: e.deescalation.resolved_n, episode_id: e.episode_id, steps: e.deescalation.steps })).map(place).filter((x) => x.at != null);
  const stackY = new Map(), stackD = new Map();
  const openEx = (x) => { const ep = eps.find((e) => e.episode_id === x.episode_id || (Array.isArray(e.ns) && e.ns.includes(num(x.n)))); view.tab = 'escalation'; view.from = 'traction'; view.focusEp = ep ? ep.episode_id : ''; redraw('flag'); };
  const badge = (x, kind, rf = rateOf, tp = top, stk = stackY) => {
    const slot = Math.min(data.slots.length - 1, Math.floor(x.at * data.slots.length)), rate = rf(data.slots[slot] || {}), k = stk.get(slot) || 0; stk.set(slot, k + 1);
    const word = { y: `Escalation started here: message ${x.n}`, r: `It turned into conflict here: message ${x.n}`, b: `A High Risk behaviour, held for review: message ${x.n}`, g: `A calming message: message ${x.n}`, ok: `Resolved here: message ${x.n}` }[kind], tm = timeOf(x.n) || (x.t != null ? when(x.t) : '');
    const b = h('button', { type: 'button', class: `esc-badge ${kind}`, 'aria-label': `${word}${tm ? `, ${tm}` : ''}. Open the escalation model.`, title: `${word}${tm ? ` · ${tm}` : ''}. Click to see the model.`, on: { click: () => openEx(x) } }, { y: 'Y', r: 'R', b: 'B', g: 'G', ok: '\u2713' }[kind]);
    b.style.setProperty('--x', String(x.at * 100)); b.style.setProperty('--y', String(100 - Math.min(100, (rate / tp) * 100))); b.style.setProperty('--k', String(x.at > 0.5 ? -k : k));
    return b;
  };
  const flagsLayer = h('div', { class: 'esc-startflags' }, starts.map((x) => badge(x, 'y')), conflicts.map((x) => badge(x, 'r')), blacks.map((x) => badge(x, 'b')), greens.map((x) => badge(x, 'g')), oks.map((x) => badge(x, 'ok')));
  const levels = h('div', { class: 'esc-levels', 'aria-hidden': 'true' }, fit);
  const yAxis = h('div', { class: 'esc-y', 'aria-hidden': 'true' }, h('span', null, String(top)), h('span', null, String(top / 2)), h('span', null, '0'));
  const frame = h('div', { class: 'esc-chart' }, yAxis, h('div', { class: 'esc-stage' }, levels, plot, flagsLayer));
  const axis = h('div', { class: 'tl-axis esc-axis' }, data.axis.map((a) => h('span', null, a)));
  const legend = h('ul', { class: 'esc-legend' },
    h('li', null, h('span', { class: 'esc-badge y inline', 'aria-hidden': 'true' }, 'Y'), 'Yellow flag: escalation starts'),
    h('li', null, h('span', { class: 'esc-badge r inline', 'aria-hidden': 'true' }, 'R'), 'Red flag: it turns into conflict'),
    blacks.length ? h('li', null, h('span', { class: 'esc-badge b inline', 'aria-hidden': 'true' }, 'B'), 'Black flag: a High Risk behaviour, held for review') : null,
    greens.length ? h('li', null, h('span', { class: 'esc-badge g inline', 'aria-hidden': 'true' }, 'G'), 'Green flag: calming down') : null,
    oks.length ? h('li', null, h('span', { class: 'esc-badge ok inline', 'aria-hidden': 'true' }, '\u2713'), 'Resolved') : null,
    h('li', null, h('i', { class: 'esc-ramp', 'aria-hidden': 'true' }), 'The bar colour deepens as strong wording becomes more common'),
    h('li', null, h('b', { class: 'esc-line late' }), 'The thin line is the recent level'));

  // the strongest moments: numbers and times, never words
  const moments = (list, cls) => (list.length ? h('ul', { class: 'esc-chips' }, list.slice(0, 16).map((n) => h('li', { class: cls }, `Message ${n}`, timeOf(n) ? h('span', null, timeOf(n)) : null))) : h('p', { class: 'hm-sub' }, 'None.'));
  const moms = h('div', { class: 'esc-moments' }, h('div', { class: 'esc-m' }, h('h3', null, 'Very strong (red)'), moments(heat.red, 'red')), h('div', { class: 'esc-m' }, h('h3', null, 'Strong (yellow)'), moments(heat.yellow, 'yellow')));
  const peak = data.slots.reduce((m, sl) => (rateOf(sl) > rateOf(m) ? sl : m), data.slots[0] || {}), latest = [...data.slots].reverse().find((sl) => sl.read) || {};
  const atN = (x) => `message ${x.n}${timeOf(x.n) ? ` (${timeOf(x.n)})` : x.t != null ? ` (${when(x.t)})` : ''}`;
  const tr = h('div', { class: 'esc-trend' },
    h('p', null, starts.length ? `Escalation started at ${starts.map(atN).join(', ')}.` : 'No exchange in this chat reached a hostile incident.'),
    h('p', null, conflicts.length ? `It turned into conflict at ${conflicts.map(atN).join(', ')}.` : 'It did not turn into conflict in the exchanges read.'),
    blacks.length ? h('p', null, `A High Risk behaviour (black flag) is held at ${blacks.slice(0, 4).map(atN).join(', ')}${blacks.length > 4 ? ` and ${blacks.length - 4} more` : ''}.`) : null,
    oks.length ? h('p', null, `It calmed down and was resolved at ${oks.map((x) => `${atN(x)}, in ${x.steps} ${x.steps === 1 ? 'step' : 'steps'}`).join('; ')}.`) : greens.length ? h('p', null, `It began to calm down (green flag) at ${greens.slice(0, 3).map(atN).join(', ')}, but was not resolved.`) : null,
    rateOf(peak) > 0 ? h('p', null, `The strongest bar is ${peak.label}, at ${Math.round(rateOf(peak))} in every 100 messages.`) : null,
    latest.read ? h('p', null, rateOf(latest) > 0 ? `In the latest bar it is at ${Math.round(rateOf(latest))} in every 100 messages.` : 'In the latest bar there is no strong wording.') : null,
    fitWords ? h('p', null, fitWords) : null,
    t.trend && t.trend.early && t.trend.late ? h('p', { class: 'small muted' }, `The label above (Went up, Went down) comes from a simple rule. It compares only the first third of the chat with the last third: ${num(t.trend.early.hits)} of ${num(t.trend.early.read)} messages at first, ${num(t.trend.late.hits)} of ${num(t.trend.late.read)} at the end. The thin line uses every message.`) : null);

  const tractionPanel = () => [sums,
    h('section', { class: 'esc-card', 'aria-labelledby': 'esc-h' }, h('div', { class: 'esc-head' }, h('h2', { id: 'esc-h', class: 'sr-only' }, 'The chart over time'), seg),
      timebar,
      view.mode === 'time' && timeData && !timeData.skipped && timeData.slots.some((s) => !s.read) ? h('p', { class: 'hm-sub' }, 'A bar with no height and a dotted base means no messages were written then.') : null,
      h('p', { class: 'hm-sub' }, 'Each bar shows how many messages in every 100 had strong wording.'), frame, axis, legend, tr),
    progression(eps, starts, conflicts, R),
    h('section', { class: 'esc-card', 'aria-labelledby': 'esc-m' }, h('h2', { id: 'esc-m' }, 'The strongest moments'), h('p', { class: 'hm-sub' }, 'Message numbers and times. Open Flags on the Results page to read the messages around them.'), moms),
    R.tracks_note ? h('p', { class: 'small muted' }, R.tracks_note) : null];
  // ---- De-escalation: the green flags (what calmed things down), how often, and which exchanges were resolved, in how many steps
  const repRate = (sl) => { const g = ((E && E.green_flags) || []).filter((x) => sl.from != null && x.n >= sl.from && x.n <= sl.to).length; return sl.read ? (g / sl.read) * 100 : 0; };
  const deescPanel = () => {
    const facts = exchangeFacts({ escalation: E }), resolved = facts.filter((f) => f.ep.deescalation && f.ep.deescalation.resolved), cooling = facts.filter((f) => f.ep.deescalation && f.ep.deescalation.state === 'cooling');
    const stepsList = resolved.map((f) => f.ep.deescalation.steps), kinds = new Map(); for (const g of ((E && E.green_flags) || [])) kinds.set(greenWord(g.tag), (kinds.get(greenWord(g.tag)) || 0) + 1);
    const tile = (cls, label, big, unit, sub) => h('div', { class: `esc-sum ${cls}` }, h('p', { class: 'hm-l' }, label), h('p', { class: 'hm-big' }, String(big), h('span', null, unit)), sub ? h('p', { class: 'hm-sub' }, sub) : null);
    const dsums = h('div', { class: 'esc-sums' },
      tile('green', 'Exchanges resolved', resolved.length, ` of ${facts.length}`, 'The exchange ends on a calming message and is back to a calm level.'),
      tile('', 'Steps to resolve', stepsList.length ? Math.max(...stepsList) : '–', stepsList.length ? (Math.max(...stepsList) === 1 ? ' step' : ' steps') : '', stepsList.length ? 'Marked messages from the highest point to calm.' : 'No exchange was resolved.'),
      tile('green', 'Green flags', ((E && E.green_flags) || []).length, ' messages', [...kinds].map(([k, n]) => `${k} ${n}`).join(' · ')),
      tile('', 'Still cooling', cooling.length, cooling.length === 1 ? ' exchange' : ' exchanges', 'It came down, but not all the way.'));
    const dtop = Math.min(100, Math.max(10, Math.ceil(Math.max(0, ...data.slots.map(repRate)) / 10) * 10));
    const dcols = data.slots.map((sl) => { const rate = repRate(sl), col = h('div', { class: `esc-col${sl.read ? '' : ' empty'}${sl.gap ? ' gap-before' : ''}`, role: 'img', 'aria-label': `${sl.label}${sl.sub ? `, ${sl.sub}` : ''}: ${Math.round(rate)} calming messages in every 100.`, title: `${sl.label}${sl.sub ? ` · ${sl.sub}` : ''}\n${Math.round(rate)} calming in every 100` }), bar = h('i', { class: 'bar calm' }); bar.style.setProperty('--h', String(Math.round((rate / dtop) * 100))); col.append(bar); return col; });
    const dplot = h('div', { class: 'esc-plot', role: 'group', 'aria-label': 'Calming messages along the chat' }, ...dcols); dplot.style.setProperty('--cols', String(Math.max(1, data.slots.length)));
    const heatTop = Math.max(10, ...data.slots.map(rateOf), dtop), dline = lvl.length >= 2 ? svgEl('svg', { class: 'esc-fit', viewBox: '0 0 100 100', preserveAspectRatio: 'none', 'aria-hidden': 'true', focusable: 'false' },
      svgEl('polyline', { class: 'esc-fit-line hot', fill: 'none', 'vector-effect': 'non-scaling-stroke', points: lvl.map((q) => `${((q.i + 0.5) / data.slots.length) * 100},${100 - Math.min(100, (q.v / heatTop) * 100)}`).join(' ') })) : null;
    const dflags = h('div', { class: 'esc-startflags' }, greens.map((x) => badge(x, 'g', repRate, dtop, stackD)), oks.map((x) => badge(x, 'ok', repRate, dtop, stackD)));
    const dframe = h('div', { class: 'esc-chart' }, h('div', { class: 'esc-y', 'aria-hidden': 'true' }, h('span', null, String(dtop)), h('span', null, String(dtop / 2)), h('span', null, '0')), h('div', { class: 'esc-stage' }, h('div', { class: 'esc-levels', 'aria-hidden': 'true' }, dline), dplot, dflags));
    const dlegend = h('ul', { class: 'esc-legend' },
      h('li', null, h('span', { class: 'esc-badge g inline', 'aria-hidden': 'true' }, 'G'), 'Green flag: a calming message'),
      h('li', null, h('span', { class: 'esc-badge ok inline', 'aria-hidden': 'true' }, '✓'), 'Resolved'),
      h('li', null, h('i', { class: 'esc-ramp calm', 'aria-hidden': 'true' }), 'Green bars: calming messages in every 100'),
      h('li', null, h('b', { class: 'esc-line hot' }), 'The red line: the recent level of strong wording, to compare'));
    const dsay = h('div', { class: 'esc-trend' },
      resolved.length ? resolved.map((f) => h('p', null, `Exchange ${f.ep.episode_id.replace(/^E0*/, '#')} was resolved at message ${f.ep.deescalation.resolved_n}${timeOf(f.ep.deescalation.resolved_n) ? ` (${timeOf(f.ep.deescalation.resolved_n)})` : ''}, in ${f.ep.deescalation.steps} ${f.ep.deescalation.steps === 1 ? 'step' : 'steps'}.`)) : h('p', null, greens.length ? 'No exchange was resolved in the messages read.' : 'No calming message was found in the messages read.'),
      greens.length ? h('p', null, `The first green flag is at ${atN(greens[0])}: ${greenWord(((E.green_flags || []).find((g) => g.n === greens[0].n) || {}).tag).toLowerCase()}.`) : null);
    const show = [...facts].sort((a, b) => (b.ep.deescalation && b.ep.deescalation.state !== 'none' ? 1 : 0) - (a.ep.deescalation && a.ep.deescalation.state !== 'none' ? 1 : 0)).slice(0, 3);
    const figs = show.map((f) => { const fig = incidentFigure({ ep: f.ep, E, R }); if (!fig) return null; return h('div', { class: 'pg-ex' }, fig,
      h('details', { class: 'cx-evidence no-print pg-read' }, h('summary', null, icon('eye'), 'Read the messages (for a reviewer)'), h('ul', { class: 'cx-evs' }, evRows(f.ep, E.events || []))),
      h('div', { class: 'pg-act no-print' }, h('button', { class: 'btn', type: 'button', 'data-review-exchange': f.ep.episode_id, on: { click: (e) => openReview(f.ep.episode_id, e.currentTarget) } }, icon('check'), 'Review this exchange (in Review)'))); }).filter(Boolean);
    return [dsums,
      h('section', { class: 'esc-card', 'aria-labelledby': 'de-h' }, h('div', { class: 'esc-head' }, h('h2', { id: 'de-h', class: 'sr-only' }, 'De-escalation over time'), seg), timebar,
        h('p', { class: 'hm-sub' }, 'Each green bar shows how many messages in every 100 calmed things down: an apology, taking it back, a promise to stop, showing that someone listened.'), dframe, axis, dlegend, dsay),
      h('section', { class: 'esc-card pg-card', 'aria-labelledby': 'dg-h' }, h('h2', { id: 'dg-h' }, 'How an exchange calms down'),
        h('p', { class: 'hm-sub' }, 'Each calming message lowers the level by one. When the exchange ends on a calming message and the level is back to zero, it is resolved. The green flag marks each calming message.'),
        calmSteps(), h('h3', { class: 'pg-sub' }, 'The same, minute by minute, in this chat'),
        figs.length ? h('div', { class: 'pg-exs' }, figs) : h('p', { class: 'hm-sub' }, 'No exchange in this chat can be drawn.'),
        figs.length ? h('p', { class: 'hm-sub no-print' }, 'To teach Ollama, answer the questions about these exchanges in the Review section. The teaching file is made there.') : null),
      R.tracks_note ? h('p', { class: 'small muted' }, R.tracks_note) : null];
  };
  const back = view.from === 'traction' && view.tab === 'escalation' ? h('button', { class: 'btn pp-back no-print', type: 'button', on: { click: () => { view.tab = 'traction'; view.from = ''; view.focusEp = ''; redraw('tab'); } } }, icon('arrow-left'), 'Back to Traction') : null;
  const backC = view.from === 'conflict' && view.tab === 'escalation' ? h('button', { class: 'btn pp-back no-print', type: 'button', on: { click: () => { view.from = ''; view.focusEp = ''; ctx.go('conflict'); } } }, icon('arrow-left'), 'Back to Conflict') : null;
  const model = [relatedBack('escalation'), back, backC, layer2(E, R) || note('The escalation model is not in this analysis.')];
  const TABS = [['escalation', 'Escalation'], ['traction', 'Traction'], ['deescalation', 'De-escalation'], ['toxic', 'Toxic escalation'], ['disagreement', 'Disagreement'], ['fem', 'FEM']];
  const tabBar = h('div', { class: 'tabs esc-tabs no-print', role: 'tablist', 'aria-label': 'Parts of the Escalation page' }, TABS.map(([k, label], i) => h('button', { class: 'tab', type: 'button', role: 'tab', id: `esc-tab-${k}`, 'aria-controls': 'esc-panel', 'aria-selected': String(view.tab === k), tabindex: view.tab === k ? '0' : '-1',
    on: { click: () => { view.tab = k; view.from = ''; view.focusEp = ''; redraw('tab'); }, keydown: (e) => { const j = e.key === 'ArrowRight' ? (i + 1) % TABS.length : e.key === 'ArrowLeft' ? (i + TABS.length - 1) % TABS.length : -1; if (j >= 0) { e.preventDefault(); view.tab = TABS[j][0]; view.from = ''; view.focusEp = ''; redraw('tab'); } } } }, label)));
  const sens = sensitivityBar((n) => ESCALATION_SAYS[n - 1], () => redraw());
  return [lead, sens, tabBar, h('div', { id: 'esc-panel', class: 'esc-tabpanel', role: 'tabpanel', 'aria-labelledby': `esc-tab-${view.tab}` }, ...(view.tab === 'toxic' ? toxicPanel(R) : view.tab === 'traction' ? tractionPanel() : view.tab === 'deescalation' ? deescPanel() : view.tab === 'disagreement' ? disagreementPanel(R, ctx) : view.tab === 'fem' ? femPanel(R, () => redraw(), (st) => statusShown(st, levelNow())) : model))];
  };
  const page = h('div', { class: 'esc-page' });
  function redraw(refocus) { const y = scrolled(); mount(page, ...build()); scroller().scrollTo({ top: y, behavior: 'instant' }); if (refocus === 'tab') page.querySelector('.esc-tabs [aria-selected="true"]')?.focus({ preventScroll: true }); else if (refocus === 'flag') { const c = view.focusEp ? page.querySelector(`[data-episode="${view.focusEp}"]`) : null; const el = c || page.querySelector('.cx-section'); if (c) c.classList.add('cx-flash'); if (el) { el.setAttribute('tabindex', '-1'); el.scrollIntoView({ block: 'start', behavior: 'instant' }); el.focus({ preventScroll: true }); } } else if (refocus === 'win') page.querySelector(`.esc-win-${view.winFocus || 'from'}`)?.focus({ preventScroll: true }); else if (refocus === 'step') page.querySelector('.esc-step')?.focus({ preventScroll: true }); else if (refocus === 'custom') (view.customError ? page.querySelector('.esc-custom-n') : page.querySelector('.esc-custom-n') || page.querySelector('.esc-step'))?.focus({ preventScroll: true }); else if (refocus) page.querySelector('.esc-seg input:checked')?.focus({ preventScroll: true }); }
  redraw();
  if (view.from === 'conflict' && view.focusEp) requestAnimationFrame(() => redraw('flag'));
  return { body: page, hideFoot: true, eyebrow: 'Results', meta };
}
