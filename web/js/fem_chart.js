// The stage chart of the FEM tab: how hot the chat is after each message (S0 to S4) with the marks on the messages that trigger them.
// T Tension (S1), I Incident (S2), E Escalation (S3), B Breakdown (S4): the first message that reaches the stage. G a repair. Q frozen out (quiet track, a row of its own).
// An amber triangle with a skull marks a message with a Toxic match. A black HR square marks a message held for a person. Neither changes a stage.
// Not drawn yet (their per-message data is not wired): Resolved, Empathy, Disagreement.
import { svgEl, h } from './dom.js';

export const STAGE_MARKS = ['T', 'I', 'E', 'B'];
const STAGE_OF = { T: 1, I: 2, E: 3, B: 4 };
const FILL = { T: ['#FAEEDA', '#BA7517', '#633806'], I: ['#FAC775', '#854F0B', '#412402'], E: ['#F0997B', '#993C1D', '#4A1B0C'], B: ['#E24B4A', '#A32D2D', '#FFFFFF'], G: ['#9FE1CB', '#0F6E56', '#085041'] };
const QUIET_FILL = ['#CECBF6', '#534AB7', '#26215C'];
export const CATEGORY = { 'pre-toxic': { label: 'Pre-toxic (yellow)', fill: ['#FAC775', '#854F0B', '#412402'] }, toxic: { label: 'Toxic (red)', fill: ['#E24B4A', '#A32D2D', '#FFFFFF'] }, high_risk: { label: 'High Risk (black)', fill: ['#000000', '#B4B2A9', '#FFFFFF'] } };

// "10 Oct 09:10" style label for the message at `sec` seconds after `base`; elapsed ("+5m") when the chat has no real date.
function clockLabel(base, sec) {
  if (typeof sec !== 'number' || !isFinite(sec)) return '';
  const d = base ? new Date(new Date(base).getTime() + sec * 1000) : null;
  if (d && !isNaN(d)) { const p = (x) => String(x).padStart(2, '0'); return `${p(d.getHours())}:${p(d.getMinutes())}`; }
  return sec < 3600 ? `+${Math.round(sec / 60)}m` : `+${Math.round(sec / 360) / 10}h`;
}

// Disagreement from the Disagreement tab (talk_flow): a message that disagrees with the one it answers at argument level (band 0 or 1; hostile answers are already marks of the loud track). It is blue when the forecast stays low and amber when the forecast is rising or high: a disagreement that may lead to escalation.
export function disagreeFrom(T) {
  const out = new Map();
  for (const ex of (T && Array.isArray(T.exchanges) ? T.exchanges : [])) for (const m of (Array.isArray(ex.messages) ? ex.messages : [])) if (m && m.stance === 'disagree' && (m.band === 0 || m.band === 1)) out.set(m.n, { n: m.n, lead: m.forecast === 'rising' || m.forecast === 'high' });
  return [...out.values()].sort((a, b) => a.n - b.n);
}
const disagreeOf = (list, ns) => (Array.isArray(list) ? list : []).filter((d) => d && ns.has(d.n)).map((d) => ({ n: d.n, lead: !!d.lead }));

// The data of the chart from FEM's reading (the exchange that went highest), the Toxic matches and the High Risk flags. Pure: no DOM.
export function chartModel(F, flagNs = [], toxicNs = [], empathyNs = [], times = null, disagreeNs = []) {
  const exs = F && F.status === 'read' && Array.isArray(F.exchange_results) ? F.exchange_results : [];
  const best = exs.reduce((b, x) => (!b || ((x.loud && x.loud.peak) || 0) > ((b.loud && b.loud.peak) || 0) ? x : b), null);
  if (!best || !best.loud || !Array.isArray(best.loud.by_message) || !best.loud.by_message.length) return null;
  const points = best.loud.by_message.map((s) => ({ n: s.n, stage: Math.max(0, Math.min(4, Number(s.stage) || 0)) }));
  const ns = new Set(points.map((p) => p.n));
  const marks = (Array.isArray(best.marks) ? best.marks : []).filter((m) => m.track === 'loud' && (STAGE_OF[m.mark] || m.mark === 'G') && ns.has(m.n))
    .map((m) => ({ n: m.n, mark: m.mark, name: Array.isArray(m.pattern) && m.pattern[0] && m.pattern[0].name ? m.pattern[0].name : '' }));
  const quiet = (Array.isArray(best.quiet) ? best.quiet : []).filter((p) => p && p.stage >= 1)
    .map((p) => ({ person: p.person, stage: p.stage, ignored: (Array.isArray(p.ignored_ns) ? p.ignored_ns : []).filter((n) => ns.has(n)), q2: ns.has(p.q2_n) ? p.q2_n : null }));
  const only = (list) => [...new Set((Array.isArray(list) ? list : []).filter((n) => ns.has(n)))].sort((a, b) => a - b);
  const timing = (F.timing && Array.isArray(F.timing.markers) ? F.timing.markers : []).filter((m) => m && m.exchange_id === best.exchange_id && ns.has(m.n))
    .map((m) => ({ n: m.n, kind: m.kind, category: m.category, person: m.person, about: m.about || '', overlapsQuiet: !!m.overlaps_quiet, name: Array.isArray(m.pattern) && m.pattern[0] ? m.pattern[0].name : '', why: m.why || '' }));
  const resolved = (Array.isArray(best.loud.cool_downs) ? best.loud.cool_downs : []).filter((c) => c && c.to === 0 && ns.has(c.n)).map((c) => c.n);          // the loud stage came back to S0 after a repair
  const clock = times && Array.isArray(times.n) && Array.isArray(times.s) && times.n.length ? new Map(times.n.map((n, i) => [n, clockLabel(times.base, times.s[i])]).filter(([n, c]) => ns.has(n) && c)) : null;
  return { points, clock: clock && clock.size ? clock : null, marks, resolved, empathy: only(empathyNs), disagree: disagreeOf(disagreeNs, ns), quiet, timing, timingOff: F.timing && F.timing.status === 'off' ? (F.timing.reason || '') : '', hr: only(flagNs), toxic: only(toxicNs) };
}

// The message numbers with a Toxic match (the matches and the promoted ones) and with a High Risk flag, from R.safety.
export function chartMessages(SF) {
  const toxic = SF && SF.toxic ? [...(Array.isArray(SF.toxic.matches) ? SF.toxic.matches : []), ...(Array.isArray(SF.toxic.promoted) ? SF.toxic.promoted : [])].flatMap((m) => (m && Array.isArray(m.messages) ? m.messages : [])) : [];
  return { toxic, hr: [] };
}

const W = 680, X0 = 90, XR = 640, TOP = 70, ROW = 40;
const yOf = (s) => TOP + (4 - s) * ROW;

function tag(x, y, letter, [fill, stroke, ink], wide = 24) {
  return svgEl('g', null, svgEl('rect', { x: x - wide / 2, y, width: wide, height: 20, rx: 4, fill, stroke, 'stroke-width': 0.5 }),
    svgEl('text', { x, y: y + 10, 'text-anchor': 'middle', 'dominant-baseline': 'central', fill: ink, 'font-size': 14, 'font-weight': 500 }, letter));
}

function skullTriangle(x, y) {
  return svgEl('g', null, svgEl('polygon', { points: `${x},${y} ${x + 13},${y + 22} ${x - 13},${y + 22}`, fill: '#EF9F27', stroke: '#854F0B', 'stroke-width': 1, 'stroke-linejoin': 'round' }),
    svgEl('circle', { cx: x, cy: y + 15, r: 3.6, fill: '#412402' }), svgEl('rect', { x: x - 2, y: y + 17.5, width: 4, height: 2.4, rx: 0.6, fill: '#412402' }),
    svgEl('circle', { cx: x - 1.4, cy: y + 14.6, r: 0.9, fill: '#EF9F27' }), svgEl('circle', { cx: x + 1.4, cy: y + 14.6, r: 0.9, fill: '#EF9F27' }));
}

export function stageChart(model) {
  if (!model) return null;
  const N = model.points.length, step = N > 1 ? Math.min(47, (XR - X0) / (N - 1)) : 47;
  const xOf = new Map(model.points.map((p, i) => [p.n, X0 + i * step]));
  const hasQ = model.quiet.length > 0, H = 330 + (hasQ ? 90 * Math.min(model.quiet.length, 3) + 40 : 0);
  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, width: '100%', role: 'img', 'aria-label': 'Felixa Escalation Module (FEM): the stage after each message, with the marks' },
    svgEl('title', null, 'Escalation stages and marks'));
  for (let s = 0; s <= 4; s++) {
    svg.append(svgEl('line', { x1: 70, x2: 650, y1: yOf(s), y2: yOf(s), stroke: 'currentColor', 'stroke-opacity': 0.15, 'stroke-width': 0.5, 'stroke-dasharray': '3 3' }),
      svgEl('text', { x: 56, y: yOf(s), 'text-anchor': 'end', 'dominant-baseline': 'central', fill: 'currentColor', 'fill-opacity': 0.7, 'font-size': 12 }, `S${s}`));
  }
  svg.append(svgEl('polyline', { points: model.points.map((p) => `${xOf.get(p.n)},${yOf(p.stage)}`).join(' '), fill: 'none', stroke: '#888780', 'stroke-width': 2, 'stroke-linejoin': 'round' }));
  for (const p of model.points) svg.append(svgEl('circle', { cx: xOf.get(p.n), cy: yOf(p.stage), r: 4, fill: '#5F5E5A' }));
  const yAt = (n) => yOf((model.points.find((p) => p.n === n) || { stage: 0 }).stage);
  const seen = new Map();
  for (const m of model.marks) {
    const x = xOf.get(m.n), y = yAt(m.n), pal = FILL[m.mark];
    const k = seen.get(m.n) || 0; seen.set(m.n, k + 1);          // several marks on one message (T and I together) are stacked, not drawn on top of each other
    const up = (m.mark === 'B' ? 64 : 40) + 24 * k;
    svg.append(svgEl('line', { x1: x, x2: x, y1: y - up + 20, y2: y - 6, stroke: 'currentColor', 'stroke-opacity': 0.4, 'stroke-width': 0.5 }), tag(x, y - up, m.mark, pal));
  }
  for (const n of model.hr) { const x = xOf.get(n), y = yAt(n); svg.append(svgEl('line', { x1: x, x2: x, y1: y - 38, y2: y - 6, stroke: 'currentColor', 'stroke-opacity': 0.4, 'stroke-width': 0.5 }),
    svgEl('g', null, svgEl('rect', { x: x - 18, y: y - 62, width: 36, height: 22, rx: 3, fill: '#000000', stroke: '#B4B2A9', 'stroke-width': 1 }), svgEl('text', { x, y: y - 51, 'text-anchor': 'middle', 'dominant-baseline': 'central', fill: '#FFFFFF', 'font-size': 14, 'font-weight': 500 }, 'HR'))); }
  for (const n of model.resolved || []) { const x = xOf.get(n), y = yAt(n); svg.append(svgEl('line', { x1: x, x2: x, y1: y - 38, y2: y - 6, stroke: 'currentColor', 'stroke-opacity': 0.4, 'stroke-width': 0.5 }), tag(x, y - 40, 'R', ['#C0DD97', '#3B6D11', '#173404'])); }
  for (const n of model.empathy || []) { const x = xOf.get(n), y = yAt(n) + 12; svg.append(svgEl('g', null, svgEl('polygon', { points: `${x},${y} ${x + 13},${y + 22} ${x - 13},${y + 22}`, fill: '#97C459', stroke: '#3B6D11', 'stroke-width': 1, 'stroke-linejoin': 'round' }), svgEl('text', { x, y: y + 16, 'text-anchor': 'middle', 'dominant-baseline': 'central', fill: '#173404', 'font-size': 11, 'font-weight': 500 }, 'E'))); }
  for (const d of model.disagree || []) { const x = xOf.get(d.n), y = yAt(d.n) + 34; svg.append(svgEl('g', { stroke: d.lead ? '#BA7517' : '#378ADD', 'stroke-width': 2, 'stroke-linecap': 'round', fill: 'none' }, svgEl('path', { d: `M${x - 5},${y - 5} L${x + 5},${y + 5}` }), svgEl('path', { d: `M${x + 5},${y - 5} L${x - 5},${y + 5}` }))); }
  for (const n of model.toxic) svg.append(skullTriangle(xOf.get(n), yAt(n) + 12));
  const every = Math.max(1, Math.ceil(N / 14)), axisY = yOf(0) + 28; 
  model.points.forEach((p, i) => { if (i % every === 0 || i === N - 1) svg.append(svgEl('text', { x: xOf.get(p.n), y: axisY, 'text-anchor': 'middle', fill: 'currentColor', 'fill-opacity': 0.7, 'font-size': 12 }, String(p.n))); });
  if (model.clock) {
    svg.append(svgEl('text', { x: 56, y: axisY + 18, 'text-anchor': 'end', fill: 'currentColor', 'fill-opacity': 0.7, 'font-size': 11 }, 'Time'));
    model.points.forEach((p, i) => { const c = model.clock.get(p.n); if (c && (i % every === 0 || i === N - 1)) svg.append(svgEl('text', { x: xOf.get(p.n), y: axisY + 18, 'text-anchor': 'middle', fill: 'currentColor', 'fill-opacity': 0.7, 'font-size': 11 }, c)); });
  }
  if (hasQ) {
    let y = axisY + 84;
    for (const person of model.quiet.slice(0, 3)) {
      svg.append(svgEl('text', { x: 70, y: y - 56, fill: 'currentColor', 'font-size': 13, 'font-weight': 500 }, `Quiet track: ${person.person}`),
        svgEl('line', { x1: X0, x2: XR, y1: y, y2: y, stroke: 'currentColor', 'stroke-opacity': 0.2, 'stroke-width': 0.5 }));
      for (const n of person.ignored) svg.append(svgEl('circle', { cx: xOf.get(n), cy: y, r: 5, fill: 'none', stroke: 'currentColor', 'stroke-width': 1.5, 'stroke-opacity': 0.7 }));
      if (person.q2 != null) svg.append(svgEl('line', { x1: xOf.get(person.q2), x2: xOf.get(person.q2), y1: y - 20, y2: y - 6, stroke: 'currentColor', 'stroke-opacity': 0.4, 'stroke-width': 0.5 }), tag(xOf.get(person.q2), y - 42, 'Q', QUIET_FILL));
      y += 90;
    }
  }
  return svg;
}

// The legend in plain words. Only the marks that are on this chart are listed.
export function chartLegend(model) {
  if (!model) return [];
  const has = (c) => model.marks.some((m) => m.mark === c);
  const rows = [['T', 'S1 Tension: first sign of tension'], ['I', 'S2 Incident: first hostile message'], ['E', 'S3 Escalation: the hostility feeds itself'], ['B', 'S4 Breakdown: the exchange has broken down'], ['G', 'Calming: a repair message']].filter(([c]) => has(c));
  if (model.quiet.length) rows.push(['Q', 'Frozen out: third unanswered message']);
  if ((model.resolved || []).length) rows.push(['R', 'Resolved: the exchange calmed back to S0 after a repair']);
  if ((model.empathy || []).length) rows.push(['green E triangle', 'Empathy: a message that acknowledges a feeling or cares for the other side']);
  if ((model.disagree || []).length) rows.push(['cross', `Disagreement: a message that disagrees with the one it answers. Blue: the talk stays calm after it${model.disagree.some((d) => d.lead) ? '. Amber: the talk may escalate after it' : ''}`]);
  if (model.hr.length) rows.push(['HR', 'High Risk: held for a person. It never changes a stage']);
  if (model.toxic.length) rows.push(['skull', 'Toxic: a message with a toxic match. It never changes a stage']);
  return rows;
}

export function chartBlock(F, SF, flagNs, empathyNs = [], times = null, disagreeNs = []) {
  const m = chartModel(F, flagNs, chartMessages(SF).toxic, empathyNs, times); const svg = stageChart(m); if (!svg) return null;
  const legend = chartLegend(m);
  const mk = m ? m.timing.map((t) => h('li', null, h('span', { class: `fem-pill fem-pill-${t.category}` }, t.name), ` Message ${t.n}: consistent with this pattern (${t.person}${t.about ? ` toward ${t.about}` : ''}). ${t.why}`, t.overlapsQuiet ? ' It overlaps the quiet track.' : '')) : [];
  const off = m && m.timingOff ? h('p', { class: 'hm-sub' }, m.timingOff) : null;
  return h('div', { class: 'fem-chart' }, h('h3', null, 'Felixa Escalation Module (FEM)'), svg,
    mk.length ? h('div', { class: 'fem-markers' }, h('h3', null, 'Behavioural markers'), h('p', { class: 'hm-sub' }, 'These patterns need time. They describe timing and who answered whom. They say nothing about why, and they never change a stage.'), h('ul', null, mk)) : null, off,
    h('ul', { class: 'fem-legend' }, legend.map(([c, t]) => h('li', null, h('b', null, `${c === 'skull' ? 'Skull triangle' : c === 'cross' ? 'Cross' : c}: `), t))),
    h('p', { class: 'hm-sub' }, m && m.clock ? 'Numbers are messages; the line under them is the time of day each was sent. Days are not shown.' : 'Numbers are messages. This chat has no times, so no timeline is drawn.'), h('p', { class: 'hm-sub' }, 'A mark sits on the first message that reaches a stage. This describes the reading; it does not say who is to blame.'));
}
