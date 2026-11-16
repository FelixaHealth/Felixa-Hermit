// The stage chart of the FEM tab: how hot the chat is after each message (S0 to S4) with the marks on the messages that trigger them.
// T Tension (S1), I Incident (S2), E Escalation (S3), B Breakdown (S4): the first message that reaches the stage. G a repair. Q frozen out (quiet track, a row of its own).
// An amber triangle with a skull marks a message with a Toxic match. A black HR square marks a message held for a person. Neither changes a stage.
// Not drawn yet (their per-message data is not wired): Resolved, Empathy, Disagreement.
import { svgEl, h } from './dom.js';

export const STAGE_MARKS = ['T', 'I', 'E', 'B'];
const STAGE_OF = { T: 1, I: 2, E: 3, B: 4 };
const FILL = { T: ['#FAEEDA', '#BA7517', '#633806'], I: ['#FAC775', '#854F0B', '#412402'], E: ['#F0997B', '#993C1D', '#4A1B0C'], B: ['#E24B4A', '#A32D2D', '#FFFFFF'], G: ['#9FE1CB', '#0F6E56', '#085041'] };
const QUIET_FILL = ['#CECBF6', '#534AB7', '#26215C'];

// The data of the chart from FEM's reading (the exchange that went highest), the Toxic matches and the High Risk flags. Pure: no DOM.
export function chartModel(F, flagNs = [], toxicNs = []) {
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
  return { points, marks, quiet, hr: only(flagNs), toxic: only(toxicNs) };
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
    svgEl('text', { x, y: y + 10, 'text-anchor': 'middle', 'dominant-baseline': 'central', style: `fill:${ink};font-size:14px;font-weight:500` }, letter));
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
  const hasQ = model.quiet.length > 0, H = hasQ ? 390 : 300 - 0;
  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, width: '100%', role: 'img', 'aria-label': 'Stage after each message, with the marks' },
    svgEl('title', null, 'Escalation stages and marks'));
  for (let s = 0; s <= 4; s++) {
    svg.append(svgEl('line', { x1: 70, x2: 650, y1: yOf(s), y2: yOf(s), stroke: 'currentColor', 'stroke-opacity': 0.15, 'stroke-width': 0.5, 'stroke-dasharray': '3 3' }),
      svgEl('text', { x: 56, y: yOf(s), 'text-anchor': 'end', 'dominant-baseline': 'central', style: 'font-size:12px;fill:currentColor;opacity:.7' }, `S${s}`));
  }
  svg.append(svgEl('polyline', { points: model.points.map((p) => `${xOf.get(p.n)},${yOf(p.stage)}`).join(' '), fill: 'none', stroke: '#888780', 'stroke-width': 2, 'stroke-linejoin': 'round' }));
  for (const p of model.points) svg.append(svgEl('circle', { cx: xOf.get(p.n), cy: yOf(p.stage), r: 4, fill: '#5F5E5A' }));
  const yAt = (n) => yOf((model.points.find((p) => p.n === n) || { stage: 0 }).stage);
  for (const m of model.marks) {
    const x = xOf.get(m.n), y = yAt(m.n), pal = FILL[m.mark];
    const up = m.mark === 'B' ? 64 : 40;
    svg.append(svgEl('line', { x1: x, x2: x, y1: y - up + 20, y2: y - 6, stroke: 'currentColor', 'stroke-opacity': 0.4, 'stroke-width': 0.5 }), tag(x, y - up, m.mark, pal));
  }
  for (const n of model.hr) { const x = xOf.get(n), y = yAt(n); svg.append(svgEl('line', { x1: x, x2: x, y1: y - 38, y2: y - 6, stroke: 'currentColor', 'stroke-opacity': 0.4, 'stroke-width': 0.5 }),
    svgEl('g', null, svgEl('rect', { x: x - 18, y: y - 62, width: 36, height: 22, rx: 3, fill: '#000000', stroke: '#B4B2A9', 'stroke-width': 1 }), svgEl('text', { x, y: y - 51, 'text-anchor': 'middle', 'dominant-baseline': 'central', style: 'fill:#FFFFFF;font-size:14px;font-weight:500' }, 'HR'))); }
  for (const n of model.toxic) svg.append(skullTriangle(xOf.get(n), yAt(n) + 12));
  const every = Math.max(1, Math.ceil(N / 14)), axisY = yOf(0) + 28;
  model.points.forEach((p, i) => { if (i % every === 0 || i === N - 1) svg.append(svgEl('text', { x: xOf.get(p.n), y: axisY, 'text-anchor': 'middle', style: 'font-size:12px;fill:currentColor;opacity:.7' }, String(p.n))); });
  if (hasQ) {
    let y = axisY + 36;
    for (const person of model.quiet.slice(0, 3)) {
      svg.append(svgEl('text', { x: 70, y: y - 22, style: 'font-size:13px;font-weight:500;fill:currentColor' }, `Quiet track: ${person.person}`),
        svgEl('line', { x1: X0, x2: XR, y1: y, y2: y, stroke: 'currentColor', 'stroke-opacity': 0.2, 'stroke-width': 0.5 }));
      for (const n of person.ignored) svg.append(svgEl('circle', { cx: xOf.get(n), cy: y, r: 5, fill: 'none', stroke: 'currentColor', 'stroke-width': 1.5, 'stroke-opacity': 0.7 }));
      if (person.q2 != null) svg.append(svgEl('line', { x1: xOf.get(person.q2), x2: xOf.get(person.q2), y1: y - 20, y2: y - 6, stroke: 'currentColor', 'stroke-opacity': 0.4, 'stroke-width': 0.5 }), tag(xOf.get(person.q2), y - 42, 'Q', QUIET_FILL));
      y += 56;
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
  if (model.hr.length) rows.push(['HR', 'High Risk: held for a person. It never changes a stage']);
  if (model.toxic.length) rows.push(['skull', 'Toxic: a message with a toxic match. It never changes a stage']);
  return rows;
}

export function chartBlock(F, SF, flagNs) {
  const m = chartModel(F, flagNs, chartMessages(SF).toxic); const svg = stageChart(m); if (!svg) return null;
  const legend = chartLegend(m);
  return h('div', { class: 'fem-chart' }, h('h3', null, 'The stage after each message'), svg,
    h('ul', { class: 'fem-legend' }, legend.map(([c, t]) => h('li', null, h('b', null, `${c === 'skull' ? 'Skull triangle' : c}: `), t))),
    h('p', { class: 'hm-sub' }, 'A mark sits on the first message that reaches a stage. This describes the reading; it does not say who is to blame.'));
}
