// A graph of one exchange, minute after minute: how it began (the first yellow flag), what was going on inside it (every message, and the strength of the marked ones), the toxic messages (black flags), where it turned into
// conflict (red), the calming messages (green flags) and where it was resolved (a tick). It uses only the result that is in memory: message numbers and times, never the words. The exchange is the one the Core found; nothing is guessed.
import { h, svgEl } from './dom.js';
import { levelNow } from './sens.js';
import { statusShown } from './safety_page.js';

export const GREEN_WORDS = { apology: 'Said sorry', owning: 'Took it back', stopping: 'Said they would stop', listening: 'Showed they listened', restart: 'Offered a fresh start', other: 'Repair words' };
export const greenWord = (tag) => GREEN_WORDS[tag] || GREEN_WORDS.other;
const WIDTHS = [1, 2, 5, 10, 15, 30, 60, 120, 360, 720, 1440];            // minutes in each bar: the smallest that gives at most MAX bars
const MAX = 120;
const num = (v) => Number(v) || 0;
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const BADGE = { y: 'Y', r: 'R', b: 'B', g: 'G', ok: '✓' };

// The black flags are the behaviours of the High Risk module only (R.safety.held: message numbers, held for a person to review). Insults and aggression of the Escalation track are not black flags.
export function incidentMarks(ep, E, R) {
  const starts = Array.isArray(E.escalation_starts) ? E.escalation_starts : [], st = starts.find((x) => x.episode_id === ep.episode_id);
  const events = (E.events || []).filter((e) => e.episode_id === ep.episode_id).sort((a, b) => a.n - b.n);
  const firstHarm = events.find((e) => e.kind === 'harm' && e.evidence_status === 'supported' && num(e.intensity) >= 1);
  const tl = ep.stage_timeline || [], cf = tl.find((x) => x.stage === 'S3' || x.stage === 'S4');
  const held = ((R && R.safety && Array.isArray(R.safety.held)) ? R.safety.held : []).filter((x) => (ep.ns || []).includes(x.n) && statusShown(x.status, levelNow())).map((x) => x.n);
  const d = ep.deescalation || {};
  return { events, y: st ? st.n : firstHarm ? firstHarm.n : null, r: cf ? cf.n : null, b: [...new Set(held)], g: (d.green_flags || []).map((x) => x.n), ok: d.resolved ? d.resolved_n : null, d };
}

export function incidentFigure({ ep, E, R }) {
  const M = incidentMarks(ep, E, R), events = M.events;
  if (!events.length) return null;
  const T = R && R.times && Array.isArray(R.times.n) ? R.times : null, sec = new Map(T ? T.n.map((n, i) => [n, T.s[i]]) : []);
  const nStart = M.y != null ? M.y : events[0].n, nEnd = events[events.length - 1].n;
  const msgs = (ep.ns || events.map((e) => e.n)).filter((n) => n >= nStart && n <= nEnd);
  if (!msgs.length) return null;
  const useTime = !!T && msgs.every((n) => sec.has(n));
  let count, widthMin = 0, binOf, s0 = 0;
  if (useTime) {
    s0 = sec.get(msgs[0]); const spanMin = Math.max(1, Math.floor((sec.get(msgs[msgs.length - 1]) - s0) / 60) + 1);
    widthMin = WIDTHS.find((w) => Math.ceil(spanMin / w) <= MAX) || 1440; count = Math.ceil(spanMin / widthMin);
    binOf = (n) => Math.max(0, Math.min(count - 1, Math.floor((sec.get(n) - s0) / 60 / widthMin)));
  } else { count = msgs.length; binOf = (n) => Math.max(0, msgs.indexOf(n)); }
  const bins = Array.from({ length: count }, () => ({ count: 0, ev: [] }));
  for (const n of msgs) bins[binOf(n)].count += 1;
  for (const e of events) if (e.n >= nStart && e.n <= nEnd) bins[binOf(e.n)].ev.push(e);
  const levelAt = new Map(((M.d && M.d.levels) || []).map((x) => [x.n, x.level]));
  let carry = 0; const level = bins.map((b) => { for (const e of b.ev) if (levelAt.has(e.n)) carry = levelAt.get(e.n); return carry; });
  const barOf = (b, i) => {                                                  // the strongest marked message of the bar: its strength (hostile: 1 to 3, red) or what it brought down (calming: green)
    const harm = b.ev.filter((e) => e.kind === 'harm').sort((p, q) => num(q.intensity) - num(p.intensity))[0];
    if (harm) return { cls: `h${Math.min(3, Math.max(1, num(harm.intensity)))}`, pct: (Math.min(3, Math.max(1, num(harm.intensity))) / 3) * 100 };
    const rep = b.ev.find((e) => e.kind === 'repair');
    if (rep) return { cls: 'rep', pct: (Math.max(1, num(((M.d && M.d.green_flags) || []).find((g) => g.n === rep.n)?.level_before)) / 3) * 100 };
    if (b.ev.length) return { cls: 'bnd', pct: 22 };
    return { cls: '', pct: 0 };
  };
  const maxCount = Math.max(1, ...bins.map((b) => b.count));
  const top = h('div', { class: 'ix-top' }), lane = h('div', { class: 'ix-lane' });
  top.style.setProperty('--n', String(count)); lane.style.setProperty('--n', String(count));
  const bars = bins.map((b, i) => barOf(b, i));
  bins.forEach((b, i) => {
    const col = h('div', { class: `ix-col${b.count ? '' : ' quiet'}`, title: `${useTime ? `${atText(sec, T, msgs, binOf, i, s0, widthMin)} · ` : ''}${plural(b.count, 'message', 'messages')}${b.ev.length ? `, marked: ${b.ev.map((e) => `#${e.n}`).join(', ')}` : ''}` });
    if (bars[i].pct) { const bar = h('i', { class: `ix-ev ${bars[i].cls}` }); bar.style.setProperty('--h', String(Math.round(bars[i].pct))); col.append(bar); }
    top.append(col);
    const m = h('div', { class: 'ix-mc' }, b.count ? h('i', null) : null); if (b.count) m.firstChild.style.setProperty('--h', String(Math.max(12, Math.round((b.count / maxCount) * 100)))); lane.append(m);
  });
  const line = svgEl('svg', { class: 'ix-line', viewBox: '0 0 100 100', preserveAspectRatio: 'none', 'aria-hidden': 'true', focusable: 'false' },
    svgEl('polyline', { class: 'esc-fit-line', fill: 'none', 'vector-effect': 'non-scaling-stroke', points: level.map((v, i) => `${((i + 0.5) / count) * 100},${100 - (v / 3) * 100}`).join(' ') }));
  const layer = h('div', { class: 'ix-badges' }), stack = new Map();
  const put = (n, kind, word) => {
    if (n == null || n < nStart || n > nEnd) return;
    const i = binOf(n), k = stack.get(i) || 0; stack.set(i, k + 1);
    const b = h('span', { class: `esc-badge ${kind} ix-b`, role: 'img', 'aria-label': `${word}: message ${n}`, title: `${word}: message ${n}` }, BADGE[kind]);
    b.style.setProperty('--x', String(((i + 0.5) / count) * 100)); b.style.setProperty('--y', String(100 - bars[i].pct)); b.style.setProperty('--k', String(i + 0.5 > count / 2 ? -k : k)); layer.append(b);
  };
  put(M.y, 'y', 'Escalation started'); put(M.r, 'r', 'Turned into conflict'); for (const n of M.b) put(n, 'b', 'High Risk behaviour'); for (const n of M.g) put(n, 'g', 'Calming message'); put(M.ok, 'ok', 'Resolved');
  top.append(line, layer);
  const fmt = (s) => { if (!T) return ''; const d = new Date(new Date(T.base).getTime() + s * 1000); return d.toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false }); };
  const axis = h('div', { class: 'tl-axis ix-axis' }, h('span', null, useTime ? fmt(s0) : `Message ${nStart}`), h('span', null, useTime ? `${widthMin === 1 ? '1 minute' : widthMin % 60 === 0 ? plural(widthMin / 60, 'hour', 'hours') : `${widthMin} minutes`} in each bar` : 'One bar for each message'), h('span', null, useTime ? fmt(sec.get(msgs[msgs.length - 1])) : `Message ${nEnd}`));
  const tm = (n) => (useTime ? ` (${fmt(sec.get(n))})` : '');
  const words = [`It runs from message ${nStart}${tm(nStart)} to message ${nEnd}${tm(nEnd)}.`];
  if (M.y != null) words.push(`Escalation started at message ${M.y}${tm(M.y)}.`);
  if (M.r != null) words.push(`It turned into conflict at message ${M.r}.`);
  if (M.b.length) words.push(`A High Risk behaviour (black flag) is held at message ${M.b[0]}${tm(M.b[0])}.`);
  if (M.d.resolved) words.push(`It calmed down and was resolved at message ${M.ok}, in ${plural(num(M.d.steps), 'step', 'steps')}.`);
  else if (M.g.length) words.push(`It began to calm down at message ${M.g[0]}, but was not resolved.`);
  else words.push('It did not calm down in the messages read.');
  const legend = h('ul', { class: 'esc-legend ix-legend' }, [['y', 'Starts'], ['r', 'Turns into conflict'], ...(M.b.length ? [['b', 'High Risk behaviour']] : []), ['g', 'Calming'], ['ok', 'Resolved']].map(([k, w]) => h('li', null, h('span', { class: `esc-badge ${k} inline`, 'aria-hidden': 'true' }, BADGE[k]), w)));
  return h('figure', { class: 'ix', 'data-exchange': ep.episode_id },
    h('figcaption', null, h('b', null, `Minute by minute, exchange ${ep.episode_id.replace(/^E0*/, '#')}`), h('span', { class: 'ix-words' }, words.join(' '))),
    h('div', { class: 'ix-plot', role: 'img', 'aria-label': `${words.join(' ')} Bars show the strongest marked message in each stretch; the lower strip shows how many messages were written.` }, top, lane), axis, legend);
}
function atText(sec, T, msgs, binOf, i, s0, widthMin) {
  const d = new Date(new Date(T.base).getTime() + (s0 + i * widthMin * 60) * 1000);
  return d.toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false });
}
