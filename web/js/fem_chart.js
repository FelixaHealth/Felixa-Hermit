// The chart of the FEM tab (Felixa Escalation Module). Escalation Stage (S0 to S4) after each message, over time, with the marks:
// T Tension (S1), I Incident (S2), E Escalation (S3), B Breakdown (S4): the first message that reaches the stage. G a repair, R resolved (back to S0 after a repair).
// Q frozen out, a named timing pattern (Pestering, Flooding ...), a skull triangle for a Toxic match, a black HR square for a message held for a person, a green triangle for Empathy.
// Toxic and High Risk never change a stage. Below the time line: one line for each person who takes part in the conflict (clickable: their line is highlighted and the marks of other people fade).
// Disagreement and conflict are not drawn here: they involve at least two people and have their own tabs. Names are the pseudonyms of the run (P1, P2 ...); no message text is shown.
import { svgEl, h } from './dom.js';

export const STAGE_MARKS = ['T', 'I', 'E', 'B'];
const STAGE_OF = { T: 1, I: 2, E: 3, B: 4 };
const FILL = { T: ['#FAEEDA', '#BA7517', '#633806'], I: ['#FAC775', '#854F0B', '#412402'], E: ['#F0997B', '#993C1D', '#4A1B0C'], B: ['#E24B4A', '#A32D2D', '#FFFFFF'], G: ['#9FE1CB', '#0F6E56', '#085041'], R: ['#C0DD97', '#3B6D11', '#173404'], Q: ['#CECBF6', '#534AB7', '#26215C'], HR: ['#000000', '#B4B2A9', '#FFFFFF'] };
export const CATEGORY = { 'pre-toxic': { label: 'Pre-toxic (yellow)', fill: ['#FAC775', '#854F0B', '#412402'] }, toxic: { label: 'Toxic (red)', fill: ['#E24B4A', '#A32D2D', '#FFFFFF'] }, high_risk: { label: 'High Risk (black)', fill: ['#000000', '#B4B2A9', '#FFFFFF'] } };
const PEOPLE = ['#0F9D8A', '#D4537E', '#3C3489', '#8A6D3B', '#1B8FB0', '#7A7A00', '#444441', '#B8860B'];          // one colour for each pseudonym, in order of first appearance
export const AUDIENCE_FROM = { kids: 0, general: 1, gaming_adults: 2, gaming_shooter: 3, gaming_team: 2, gaming_casual: 1 };          // the stage the filter starts at for each audience (the owner's design: the meter belongs to the audience): Kids see everything from S0, General from S1 (Tension), Gaming and adults from S2 (Incident)
export const defaultFrom = (name) => (Object.prototype.hasOwnProperty.call(AUDIENCE_FROM, name) ? AUDIENCE_FROM[name] : AUDIENCE_FROM.general);
// The Toxic module (TEM) block to read for the audience: the shooters and team blocks are lenient with game banter (soft Toxic rows are not counted); Gaming and adults reads the team block; every other audience reads the default block.
export const temFor = (tem, name) => { if (!tem || typeof tem !== 'object') return null; const by = tem.by_setting && typeof tem.by_setting === 'object' ? tem.by_setting : {}; const key = name === 'gaming_shooter' ? 'gaming_shooter' : (name === 'gaming_team' || name === 'gaming_adults') ? 'gaming_team' : null; return (key && by[key]) || tem; };
const STAGE_NAMES = ['S0 Calm', 'S1 Tension', 'S2 Incident', 'S3 Escalation', 'S4 Breakdown'];
const chosen = new WeakMap();          // the stage a person picked for this reading
const GROUP_GAP = 3;          // marks of one kind this many messages apart or less are drawn as one group
const MAX_LANES = 6;
const MIN_ACTS = 2;          // a person is in the conflict with at least this many harm, Toxic or held messages: one is not a line

// The data of the chart from FEM's reading (the exchange that went highest), the Toxic matches, the High Risk flags and the Empathy marks. Pure: no DOM.
export function chartModel(F, flagNs = [], toxicNs = [], empathyNs = [], times = null, tem = null) {
  const exs = F && F.status === 'read' && Array.isArray(F.exchange_results) ? F.exchange_results : [];
  const best = exs.reduce((b, x) => (!b || ((x.loud && x.loud.peak) || 0) > ((b.loud && b.loud.peak) || 0) ? x : b), null);
  if (!best || !best.loud || !Array.isArray(best.loud.by_message) || !best.loud.by_message.length) return null;
  const lineOf = (v) => Math.max(0, Math.min(4, Number(v) || 0));
  const points = best.loud.by_message.map((s) => ({ n: s.n, stage: lineOf(s.stage), fem: lineOf(s.stage), wording: 0 }));
  const ns = new Set(points.map((p) => p.n));
  // The Toxic module (TEM, R.safety.tem): the higher of the two stages wins on the line, and a rise that comes from wording is labelled. HR is not a stage: it is a black mark that stays.
  const wordingAt = new Map((tem && Array.isArray(tem.timeline) ? tem.timeline : []).filter((t) => t && ns.has(t.n)).map((t) => [t.n, lineOf(t.stage)]));
  if (wordingAt.size) for (const p of points) { p.wording = wordingAt.get(p.n) || 0; p.stage = Math.max(p.fem, p.wording); }
  const drivers = []; let run = null;          // runs of messages where the wording stage is the higher one
  for (const p of points) { if (p.wording > p.fem) { if (!run) { run = { from: p.n, stage: p.wording }; drivers.push(run); } run.stage = Math.max(run.stage, p.wording); } else run = null; }
  let marks = (Array.isArray(best.marks) ? best.marks : []).filter((m) => m.track === 'loud' && (STAGE_OF[m.mark] || m.mark === 'G') && ns.has(m.n))
    .map((m) => ({ n: m.n, mark: m.mark, name: Array.isArray(m.pattern) && m.pattern[0] && m.pattern[0].name ? m.pattern[0].name : '', driver: 'conflict' }));
  if (wordingAt.size) {          // T I E B on the first message where the combined line reaches the stage; the driver says which stage got there first
    const names = ['T', 'I', 'E', 'B'], fromLine = [];
    for (let st = 1; st <= 4; st++) { const p = points.find((q) => q.stage >= st); if (p) fromLine.push({ n: p.n, mark: names[st - 1], name: '', driver: p.fem >= st ? 'conflict' : 'wording' }); }
    marks = [...fromLine, ...marks.filter((m) => m.mark === 'G')];
  }
  const quiet = (Array.isArray(best.quiet) ? best.quiet : []).filter((p) => p && p.stage >= 1)
    .map((p) => ({ person: p.person, stage: p.stage, ignored: (Array.isArray(p.ignored_ns) ? p.ignored_ns : []).filter((n) => ns.has(n)), q2: ns.has(p.q2_n) ? p.q2_n : null }));
  const only = (list) => [...new Set((Array.isArray(list) ? list : []).filter((n) => ns.has(n)))].sort((a, b) => a - b);
  const timing = (F.timing && Array.isArray(F.timing.markers) ? F.timing.markers : []).filter((m) => m && m.exchange_id === best.exchange_id && ns.has(m.n))
    .map((m) => ({ n: m.n, kind: m.kind, category: m.category, person: m.person, about: m.about || '', overlapsQuiet: !!m.overlaps_quiet, name: Array.isArray(m.pattern) && m.pattern[0] ? m.pattern[0].name : '', why: m.why || '' }));
  const resolved = (Array.isArray(best.loud.cool_downs) ? best.loud.cool_downs : []).filter((c) => c && c.to === 0 && ns.has(c.n)).map((c) => c.n);          // the loud stage came back to S0 after a repair
  // Minutes since the first message (needs times; none without them).
  const sec = times && Array.isArray(times.n) && Array.isArray(times.s) ? new Map(times.n.map((n, i) => [n, times.s[i]]).filter(([n, s]) => ns.has(n) && typeof s === 'number' && isFinite(s))) : new Map();
  const first = sec.size ? sec.get(points.find((p) => sec.has(p.n)).n) : 0;
  const minutes = sec.size ? new Map([...sec].map(([n, s]) => [n, Math.max(0, Math.round((s - first) / 60))])) : null;
  // Who wrote which message, and who takes part in the conflict: someone with a counted harm message, a Toxic match or a held message.
  const speaker = new Map(((F.behaviour && Array.isArray(F.behaviour.per_message)) ? F.behaviour.per_message : []).filter((m) => m && ns.has(m.n) && m.speaker).map((m) => [m.n, String(m.speaker)]));
  const order = []; for (const p of points) { const s = speaker.get(p.n); if (s && !order.includes(s)) order.push(s); }
  const colour = new Map(order.map((s, i) => [s, PEOPLE[i % PEOPLE.length]]));
  const matchesOf = tem && Array.isArray(tem.matches) ? tem.matches.filter((m) => m && ns.has(m.n)) : [];
  const banter = [...new Set(matchesOf.filter((m) => m.counted === false && !m.hr).map((m) => m.n))].sort((a, b) => a - b);          // soft Toxic rows read as game banter: shown faded, no stage
  const hrBanter = [...new Set(matchesOf.filter((m) => m.hr && m.game_banter).map((m) => m.n))].sort((a, b) => a - b);          // a held match on game talk: keeps its mark and says a person decides
  const hrPhrase = [...new Set(matchesOf.filter((m) => m.hr && m.phrase_only).map((m) => m.n))].sort((a, b) => a - b);          // a held match that came from a phrase alone
  const tox = only(toxicNs).filter((n) => !banter.includes(n)), hr = only([...(Array.isArray(flagNs) ? flagNs : []), ...(tem && Array.isArray(tem.matches) ? tem.matches.filter((m) => m && m.hr).map((m) => m.n) : [])]);
  const harm = new Map();
  for (const e of Array.isArray(F.events) ? F.events : []) if (e && e.kind === 'harm' && e.counts !== false && ns.has(e.n) && e.speaker) harm.set(String(e.speaker), (harm.get(String(e.speaker)) || 0) + 1);
  for (const n of [...tox, ...hr]) { const s = speaker.get(n); if (s) harm.set(s, (harm.get(s) || 0) + 1); }
  const conflict = [...harm].filter(([, c]) => c >= MIN_ACTS).sort((a, b) => b[1] - a[1] || order.indexOf(a[0]) - order.indexOf(b[0])).map(([p]) => p);
  return { banter, hrBanter, hrPhrase, points, drivers, minutes, marks, resolved, empathy: only(empathyNs), quiet, timing, timingOff: F.timing && F.timing.status === 'off' ? (F.timing.reason || '') : '', hr, toxic: tox, speaker, colour, conflict };
}

// The message numbers with a Toxic match (the matches and the promoted ones) and with a High Risk flag, from R.safety.
export function chartMessages(SF) {
  const toxic = SF && SF.toxic ? [...(Array.isArray(SF.toxic.matches) ? SF.toxic.matches : []), ...(Array.isArray(SF.toxic.promoted) ? SF.toxic.promoted : [])].flatMap((m) => (m && Array.isArray(m.messages) ? m.messages : [])) : [];
  return { toxic, hr: [] };
}

export const groupsOf = (ns, gap = GROUP_GAP) => { const out = []; for (const n of [...ns].sort((a, b) => a - b)) { const g = out[out.length - 1]; if (g && n - g[g.length - 1] <= gap) g.push(n); else out.push([n]); } return out; };

const W = 680, X0 = 100, XR = 652;
const yS = (s) => 96 + (4 - s) * 30;

const skull = (x, y) => svgEl('g', null, svgEl('polygon', { points: `${x},${y - 8} ${x + 7},${y + 5} ${x - 7},${y + 5}`, fill: '#EF9F27', stroke: '#854F0B', 'stroke-linejoin': 'round' }), svgEl('circle', { cx: x, cy: y + 0.5, r: 2.1, fill: '#412402' }));
const empathyTri = (x, y) => svgEl('g', null, svgEl('polygon', { points: `${x},${y - 8} ${x + 8},${y + 6} ${x - 8},${y + 6}`, fill: '#97C459', stroke: '#3B6D11', 'stroke-linejoin': 'round' }), svgEl('text', { x, y: y + 2, 'text-anchor': 'middle', 'dominant-baseline': 'central', fill: '#173404', 'font-size': 10, 'font-weight': 500 }, 'E'));
function tag(x, top, letter, pal, w = 15) {
  return svgEl('g', null, svgEl('rect', { x: x - w / 2, y: top, width: w, height: 16, rx: 3, fill: pal[0], stroke: pal[1], 'stroke-width': 0.5 }),
    svgEl('text', { x, y: top + 8, 'text-anchor': 'middle', 'dominant-baseline': 'central', fill: pal[2], 'font-size': 11, 'font-weight': 500 }, letter));
}
const stem = (x, y1, y2) => svgEl('line', { x1: x, x2: x, y1, y2, stroke: 'currentColor', 'stroke-opacity': 0.3, 'stroke-width': 0.5 });
const bracket = (x1, x2, yEdge, yBar) => svgEl('path', { d: `M${x1},${yEdge} L${x1},${yBar} L${x2},${yBar} L${x2},${yEdge}`, fill: 'none', stroke: 'currentColor', 'stroke-opacity': 0.45, 'stroke-width': 1 });
function personIcon(x, y, colour, who, k = 1, clickable = true) {
  const g = svgEl('g', { class: clickable ? 'fem-pi' : null, fill: colour, 'data-person': who, tabindex: clickable ? 0 : null, role: clickable ? 'button' : null, 'aria-label': clickable ? `Highlight ${who}` : null },
    svgEl('circle', { cx: x, cy: y - 3 * k, r: 3 * k }), svgEl('path', { d: `M${x - 5 * k},${y + 6 * k} A${5 * k},${5 * k} 0 0 1 ${x + 5 * k},${y + 6 * k} Z` }));
  return g;
}

export function stageChart(model, from = 0) {
  if (!model) return null;
  const N = model.points.length, step = N > 1 ? Math.min(40, (XR - X0) / (N - 1)) : 0;
  const xOf = new Map(model.points.map((p, i) => [p.n, X0 + i * step]));
  const Y = new Map(model.points.map((p) => [p.n, yS(p.stage)]));
  const timed = !!model.minutes;
  const lanes = model.conflict.slice(0, MAX_LANES);
  const laneTop = yS(0) + (timed ? 36 : 22);
  const H = laneTop + (lanes.length ? 36 + 40 * lanes.length : 0) + 14;
  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, width: '100%', role: 'img', 'aria-label': 'Felixa Escalation Module (FEM): the escalation stage over time, with the marks and the people in the conflict' }, svgEl('title', null, 'Felixa Escalation Module (FEM)'));
  svg.append(svgEl('text', { x: 14, y: 26, fill: 'currentColor', 'font-size': 12, 'font-weight': 500 }, 'Escalation Stage'));
  for (let s = 0; s <= 4; s++) svg.append(svgEl('line', { x1: 76, x2: 660, y1: yS(s), y2: yS(s), stroke: 'currentColor', 'stroke-opacity': 0.15, 'stroke-width': 0.5, 'stroke-dasharray': '3 3' }),
    svgEl('text', { x: 66, y: yS(s), 'text-anchor': 'end', 'dominant-baseline': 'central', fill: 'currentColor', 'fill-opacity': 0.75, 'font-size': 11 }, `S${s}`));
  model.points.slice(1).forEach((p, i) => { const a = model.points[i]; const seg = svgEl('line', { x1: xOf.get(a.n), y1: Y.get(a.n), x2: xOf.get(p.n), y2: Y.get(p.n), stroke: '#888780', 'stroke-width': 2, 'stroke-linecap': 'round' }); if (Math.max(a.stage, p.stage) < from) seg.setAttribute('class', 'fem-low'); svg.append(seg); });
  for (const p of model.points) { const c = svgEl('circle', { cx: xOf.get(p.n), cy: Y.get(p.n), r: 2, fill: '#5F5E5A' }); if (p.stage < from) c.setAttribute('class', 'fem-low'); svg.append(c); }
  const stageAt = (n) => (model.points.find((p) => p.n === n) || { stage: 0 }).stage;
  const put = (el, n) => { if (stageAt(n) < from) el.setAttribute('class', `${el.getAttribute('class') || ''} fem-low`.trim()); svg.append(el); };          // below the chosen stage a mark is faded (the colour-coded filter, S0 to S4)
  const isIn = (who) => model.conflict.includes(who);
  const colourOf = (who) => model.colour.get(who) || '#5F5E5A';
  const whoOf = (ns) => [...new Set(ns.map((n) => model.speaker.get(n)).filter(Boolean))];
  const pulse = { T: 'fem-fl-t', E: 'fem-fl-e', B: 'fem-fl-b' };
  // Free space: above the line and below the line, per row, so that marks never lie on top of each other.
  const above = [], below = [];
  const room = (list, x1, x2, from = 0) => { for (let k = from; k < 5; k++) if (!list.some((r) => r.k === k && x1 < r.x2 + 2 && x2 > r.x1 - 2)) { list.push({ k, x1, x2 }); return k; } return 4; };
  const own = (el, people) => { if (people.length) el.setAttribute('data-who', people.join(' ')); return el; };
  const mk = (el, people) => { el.setAttribute('class', 'fem-mk'); return own(el, people); };
  // Stage marks T I E B R and G (repairs in groups).
  const tags = [...model.marks.filter((m) => STAGE_OF[m.mark]).map((m) => ({ n: m.n, mark: m.mark, driver: m.driver })), ...model.resolved.map((n) => ({ n, mark: 'R' }))];
  for (const t of tags) {
    const x = xOf.get(t.n), k = room(above, x - 8, x + 8), top = Y.get(t.n) - 22 - 20 * k;
    const tg = tag(x, top, t.mark, FILL[t.mark]); if (pulse[t.mark]) tg.firstChild.setAttribute('class', pulse[t.mark]);          // the box of T, E and B pulses; the letter stays
    const g = svgEl('g', null, stem(x, top + 16, Y.get(t.n) - 4), tg);
    if (t.driver === 'wording') g.append(svgEl('title', null, 'First reached by wording (Toxic module)'));
    put(g, t.n);
  }
  for (const grp of groupsOf(model.marks.filter((m) => m.mark === 'G').map((m) => m.n))) {
    const x1 = xOf.get(grp[0]), x2 = xOf.get(grp[grp.length - 1]), cx = (x1 + x2) / 2, k = room(above, cx - 8, cx + 8), yb = Y.get(grp[0]) - 8 - 20 * k, who = whoOf(grp);
    const g = svgEl('g', null, bracket(x1, x2, Y.get(grp[0]), yb), tag(cx, yb - 16, 'G', FILL.G));
    who.filter(isIn).forEach((p, i) => g.append(personIcon(cx + 14 + 10 * i, yb - 8, colourOf(p), p, 0.7)));
    put(mk(g, who), grp[0]);
  }
  for (const q of model.quiet) if (q.q2 != null) {
    const x = xOf.get(q.q2), k = room(above, x - 8, x + 8), top = Y.get(q.q2) - 22 - 20 * k;
    put(mk(svgEl('g', null, stem(x, top + 16, Y.get(q.q2) - 4), tag(x, top, 'Q', FILL.Q)), [q.person]), q.q2);
  }
  // Named timing patterns (the name only; the reason is in the tooltip).
  for (const t of model.timing) {
    const x = xOf.get(t.n), w = t.name.length * 6.3 + 14;
    let l = x - w + 6, k = room(above, l, l + w); if (k > 2) { l = x - 6; k = room(above, l, l + w, 0); }
    const top = Y.get(t.n) - 22 - 20 * k, pal = (CATEGORY[t.category] || CATEGORY['pre-toxic']).fill;
    const g = svgEl('g', null, svgEl('title', null, `${t.name}: ${t.why}`), stem(x, top + 16, Y.get(t.n) - 4), svgEl('rect', { x: l, y: top, width: w, height: 16, rx: 3, fill: pal[0], stroke: pal[1], 'stroke-width': 0.5 }),
      svgEl('text', { x: l + w / 2, y: top + 8, 'text-anchor': 'middle', 'dominant-baseline': 'central', fill: pal[2], 'font-size': 11, 'font-weight': 500 }, t.name));
    if (isIn(t.person)) g.append(personIcon(l - 8, top + 8, colourOf(t.person), t.person, 0.7));
    put(mk(g, [t.person]), t.n);
  }
  for (const d of model.drivers || []) { const x = xOf.get(d.from), y = Y.get(d.from); svg.append(svgEl('text', { x, y: y + 14, 'text-anchor': 'middle', fill: 'currentColor', 'fill-opacity': 0.75, 'font-size': 9 }, 'wording')); below.push({ k: 0, x1: x - 18, x2: x + 18 }); }          // a rise from wording is labelled
  // Below the line: Toxic, High Risk and Empathy, in groups.
  const belowGroup = (ns, symbol, fade = true, note = '', soft = false) => {
    for (const grp of groupsOf(ns)) {
      const x1 = xOf.get(grp[0]), x2 = xOf.get(grp[grp.length - 1]), cx = (x1 + x2) / 2, k = room(below, x1 - 8, x2 + 40), yb = Y.get(grp[0]) + 16 + 24 * k, who = whoOf(grp);
      const g = svgEl('g', null); if (note) g.append(svgEl('title', null, note));
      if (grp.length > 1) g.append(bracket(x1, x2, yb - 4, yb + 2));
      g.append(symbol(cx, yb + 16));
      who.filter(isIn).forEach((p, i) => g.append(personIcon(cx + 22 + 11 * i, yb + 16, colourOf(p), p, 0.7)));
      const el = mk(g, who); if (soft) el.setAttribute('class', 'fem-mk fem-low');
      if (fade) put(el, grp[0]); else svg.append(el);          // the High Risk mark is never faded by the filter
    }
  };
  belowGroup(model.toxic, (x, y) => skull(x, y));
  belowGroup(model.banter || [], (x, y) => skull(x, y), true, 'Read as game banter: not counted, no stage', true);          // faded by the guard of the Toxic module
  belowGroup(model.hr, (x, y) => tag(x, y - 8, 'HR', FILL.HR, 24), false, (model.hrBanter || []).length ? 'May be game banter, a person decides' : (model.hrPhrase || []).length ? 'Phrase only, a person decides' : '');
  belowGroup(model.empathy, (x, y) => empathyTri(x, y));
  // Time (minutes since the first message).
  let axisBottom = yS(0) + 8;
  if (timed) {
    const every = Math.max(1, Math.ceil(N / 14)), ay = yS(0) + 22;
    svg.append(svgEl('text', { x: 70, y: ay, 'text-anchor': 'end', fill: 'currentColor', 'font-size': 11, 'font-weight': 500 }, 'Time'));
    model.points.forEach((p, i) => { if (i % every === 0 || i === N - 1) { const m = model.minutes.get(p.n); if (m != null) svg.append(svgEl('text', { x: xOf.get(p.n), y: ay, 'text-anchor': 'middle', fill: 'currentColor', 'fill-opacity': 0.8, 'font-size': 11 }, `${m}m`)); } });
    axisBottom = ay + 14;
  }
  // One line for each person in the conflict.
  const bands = new Map(), people = new Map();
  if (lanes.length) {
    svg.append(svgEl('line', { x1: 76, x2: 660, y1: axisBottom, y2: axisBottom, stroke: 'currentColor', 'stroke-opacity': 0.2, 'stroke-width': 0.5 }));
    lanes.forEach((who, i) => {
      const ly = axisBottom + 36 + 40 * i, mine = model.points.map((p) => p.n).filter((n) => model.speaker.get(n) === who);
      const band = svgEl('rect', { class: 'fem-hi', x: 8, y: ly - 28, width: 656, height: 40, rx: 6 }); bands.set(who, band); svg.append(band);
      svg.append(personIcon(32, ly - 3, colourOf(who), who, 1), svgEl('text', { x: 46, y: ly, 'dominant-baseline': 'central', fill: 'currentColor', 'font-size': 12, 'font-weight': 500 }, who),
        svgEl('line', { x1: 76, x2: 660, y1: ly, y2: ly, stroke: 'currentColor', 'stroke-opacity': 0.15, 'stroke-width': 0.5 }));
      const special = new Set();
      for (const n of mine.filter((n) => model.hr.includes(n))) { special.add(n); svg.append(tag(xOf.get(n), ly - 8, 'HR', FILL.HR, 22)); }          // the High Risk mark is never faded
      for (const n of mine.filter((n) => model.toxic.includes(n) && !special.has(n))) { special.add(n); put(skull(xOf.get(n), ly), n); }
      for (const n of mine.filter((n) => !special.has(n))) put(svgEl('circle', { cx: xOf.get(n), cy: ly, r: 2.4, fill: '#5F5E5A' }), n);
      for (const m of model.marks.filter((m) => m.mark === 'G' && model.speaker.get(m.n) === who)) put(tag(xOf.get(m.n), ly - 26, 'G', FILL.G), m.n);
      for (const t of model.timing.filter((t) => t.person === who)) { const w = t.name.length * 6.3 + 14, x = xOf.get(t.n), pal = (CATEGORY[t.category] || CATEGORY['pre-toxic']).fill;
        svg.append(svgEl('g', null, svgEl('rect', { x: x - w + 6, y: ly - 26, width: w, height: 16, rx: 3, fill: pal[0], stroke: pal[1], 'stroke-width': 0.5 }), svgEl('text', { x: x - w / 2 + 6, y: ly - 18, 'text-anchor': 'middle', 'dominant-baseline': 'central', fill: pal[2], 'font-size': 11, 'font-weight': 500 }, t.name))); }
    });
  }
  // Click a person (on the chart or on a line): their line is highlighted and the marks of other people fade.
  let sel = null;
  const show = () => {
    for (const [who, band] of bands) band.classList.toggle('on', sel === who);
    svg.querySelectorAll('.fem-pi').forEach((el) => el.classList.toggle('on', !!sel && el.getAttribute('data-person') === sel));
    svg.querySelectorAll('.fem-mk').forEach((el) => el.classList.toggle('dim', !!sel && !(el.getAttribute('data-who') || '').split(' ').includes(sel)));
  };
  const wire = () => svg.querySelectorAll('.fem-pi').forEach((el) => { const who = el.getAttribute('data-person'); if (!bands.has(who)) { el.removeAttribute('class'); el.removeAttribute('tabindex'); el.removeAttribute('role'); return; }
    const go = () => { sel = sel === who ? null : who; show(); }; el.addEventListener('click', go); el.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } }); });
  wire();
  return svg;
}

// The legend: the letter inside a box, as on the chart. Only the marks that are on this chart are listed.
export function chartLegend(model) {
  if (!model) return [];
  const has = (c) => model.marks.some((m) => m.mark === c);
  const rows = [['T', 'Tension (S1)'], ['I', 'Incident (S2)'], ['E', 'Escalation (S3)'], ['B', 'Breakdown (S4)'], ['G', 'Repair']].filter(([c]) => has(c));
  if ((model.resolved || []).length) rows.push(['R', 'Resolved']);
  if (model.quiet.some((q) => q.q2 != null)) rows.push(['Q', 'Frozen out']);
  if (model.hr.length) rows.push(['HR', 'High Risk']);
  if (model.toxic.length) rows.push(['skull', 'Toxic']);
  if ((model.empathy || []).length) rows.push(['empathy', 'Empathy']);
  rows.push(['dot', 'A message with no mark']);
  if ((model.drivers || []).length) rows.push(['wording', 'A rise from wording (Toxic module); other rises come from the conflict']);
  return rows;
}

const keyIcon = (c) => {
  if (c === 'skull') return svgEl('svg', { width: 22, height: 20, 'aria-hidden': 'true' }, svgEl('polygon', { points: '11,2 20,18 2,18', fill: '#EF9F27', stroke: '#854F0B' }), svgEl('circle', { cx: 11, cy: 13, r: 2.6, fill: '#412402' }));
  if (c === 'empathy') return svgEl('svg', { width: 22, height: 20, 'aria-hidden': 'true' }, svgEl('polygon', { points: '11,2 20,18 2,18', fill: '#97C459', stroke: '#3B6D11' }), svgEl('text', { x: 11, y: 15, 'text-anchor': 'middle', fill: '#173404', 'font-size': 10, 'font-weight': 500 }, 'E'));
  if (c === 'wording') return svgEl('svg', { width: 22, height: 20, 'aria-hidden': 'true' }, svgEl('text', { x: 11, y: 13, 'text-anchor': 'middle', fill: 'currentColor', 'font-size': 8 }, 'wording'));
  if (c === 'dot') return svgEl('svg', { width: 22, height: 20, 'aria-hidden': 'true' }, svgEl('circle', { cx: 11, cy: 10, r: 2.4, fill: '#5F5E5A' }));
  return h('span', { class: `fem-key fem-key-${c}` }, c);
};

export function chartBlock(F, SF, flagNs, empathyNs = [], times = null) {
  const aud = F && F.profile && F.profile.name; const m = chartModel(F, flagNs, chartMessages(SF).toxic, empathyNs, times, temFor(SF && SF.tem, aud)); if (!m) return null; let from = chosen.has(F) ? chosen.get(F) : defaultFrom(aud);
  const holder = h('div', { class: 'fem-svgbox' }), chips = h('div', { class: 'fem-from', role: 'group', 'aria-label': 'Show from stage' });
  const draw = () => { holder.replaceChildren(stageChart(m, from)); chips.querySelectorAll('button').forEach((b, i) => b.setAttribute('aria-pressed', String(i === from))); };
  chips.append(h('span', { class: 'hm-sub' }, 'Show from'), ...STAGE_NAMES.map((name, i) => h('button', { type: 'button', class: `fem-chip fem-chip-${i}`, 'aria-pressed': String(i === from), on: { click: () => { from = i; chosen.set(F, i); draw(); } } }, name)));
  const svg = holder; draw();
  const off = m.timingOff ? h('p', { class: 'hm-sub' }, m.timingOff) : null;
  return h('div', { class: 'fem-chart' }, h('h3', null, 'Felixa Escalation Module (FEM)'), chips, svg,
    h('ul', { class: 'fem-keys' }, chartLegend(m).map(([c, t]) => h('li', null, keyIcon(c), t))),
    m.minutes ? null : h('p', { class: 'hm-sub' }, 'This chat has no times, so no time line is drawn.'), off,
    h('p', { class: 'hm-sub' }, 'A mark sits on the first message that reaches a stage. It describes messages, not who is to blame. Click a person to see their own line. The Show from buttons fade everything below a stage (Kids start at S0, General at S1, Gaming and adults at S2, shooters at S3). Disagreement and conflict are not drawn here: open the Disagreement and Conflict tabs.'));
}
