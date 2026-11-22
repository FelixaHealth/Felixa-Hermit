// Pattern diagrams: a swimlane of who says what, in order. Built with DOM builders only (no raw HTML strings).
// One renderer draws both the diagram of a real pattern (with short quotes) and the generic "How this pattern works"
// diagram (one lane, no personal text). It draws again when its box changes width, so it stays readable from 300 px up.
import { svgEl, h, nextId, clear, bdi } from './dom.js';
import { TYPE_INFO, TYPE_PATH, typesUsed } from './types.js';
import { typeIcon } from './icons.js';

const ROLE_WORDS = { asking: 'asking', answering: 'answering' };
export const roleLabel = (k) => ROLE_WORDS[k] || String(k || '').replace(/_/g, ' ');
export const cut = (s, n) => { const t = String(s || '').replace(/\s+/g, ' ').trim(); return t.length > n ? `${t.slice(0, n - 1).trimEnd()}…` : t; };

const ctx2d = document.createElement('canvas').getContext('2d');
function measure(text, font) { ctx2d.font = font; return ctx2d.measureText(text).width; }
function fit(text, font, maxW) {
  if (measure(text, font) <= maxW) return text;
  let t = text;
  while (t.length > 1 && measure(`${t}…`, font) > maxW) t = t.slice(0, -1);
  return `${t.trimEnd()}…`;
}
function wrap(text, font, maxW, maxLines) {
  const words = String(text || '').split(/\s+/).filter(Boolean), lines = [];
  let cur = '';
  for (let i = 0; i < words.length; i++) {
    const t = cur ? `${cur} ${words[i]}` : words[i];
    if (measure(t, font) <= maxW || !cur) cur = t;
    else if (lines.length === maxLines - 1) { cur = [cur, ...words.slice(i)].join(' '); break; }
    else { lines.push(cur); cur = words[i]; }
  }
  if (cur) lines.push(cur);
  return lines.map((l) => fit(l, font, maxW));
}

const CHIP_H = 22;
// One lane and typed steps: the colour of a step comes from its type, not from the person.
export const isByType = (spec) => !spec.generic && spec.lanes.length === 1 && spec.nodes.some((n) => TYPE_INFO[n.type]);

/* spec: { title, desc, lanes: [name], nodes: [{lane, who, role, label, quote, n, type}], loop: {repeats, from, to}|null, loopText, generic }
   `from`/`to` are node indexes (first and last node inside the repeating part). opts.tall: the one-column layout (the one of a phone) at any width: that is what paper gets (see mountDiagram). */
export function drawDiagram(spec, W, opts = {}) {
  const fam = getComputedStyle(document.body).fontFamily || 'sans-serif';
  const F = { name: `700 13px ${fam}`, label: `600 13px ${fam}`, quote: `italic 400 12px ${fam}`, meta: `400 11px ${fam}`, lane: `700 13px ${fam}`, chip: `700 12px ${fam}` };
  const k = Math.max(1, spec.lanes.length), wide = !opts.tall && W >= 520 && k > 1, loop = spec.loop;
  const byType = isByType(spec);                       // one person does every step (push and pull, mixed signals): the step type gives each step its colour
  const padL = 6, padR = loop ? 46 : 6, usable = Math.max(200, W - padL - padR);
  const laneW = usable / k, nw = wide ? Math.min(laneW - 16, 270) : Math.min(usable * (k > 1 ? 0.86 : 1), spec.generic ? 440 : 520);
  const nodeX = (lane) => {
    if (wide) return padL + lane * laneW + (laneW - nw) / 2;
    if (k === 1) return padL + (spec.generic ? 0 : 0);
    return padL + lane * ((usable - nw) / (k - 1));
  };
  const headH = wide ? 38 : 4, gap = 34, LH = 17, QH = 16, tw = spec.generic ? nw - 54 : nw - 24;

  // measure every node
  const nodes = spec.nodes.map((nd, i) => {
    const labelLines = wrap(nd.label, F.label, tw, spec.generic ? 4 : 3);
    const q = nd.quote ? wrap(`“${cut(nd.quote, 60)}”`, F.quote, tw, 3) : [];
    const head = spec.generic ? 0 : 30;
    const chip = !spec.generic && TYPE_INFO[nd.type] ? CHIP_H + 6 : 0;               // a row for the step type: a picture, a colour and a word
    const hgt = (spec.generic ? 14 : 4) + head + chip + labelLines.length * LH + (q.length ? 6 + q.length * QH : 0) + 12;
    return { ...nd, i, labelLines, q, x: nodeX(nd.lane), h: Math.max(spec.generic ? 52 : 64, hgt), head, chip };
  });
  // vertical positions, with room above/below the repeating part
  const a = loop ? loop.from : -1, b = loop ? loop.to : -1;
  let y = headH + (loop && a === 0 ? 34 + Math.max(0, 14 - headH) : 0);          // room above the first step for the label of the loop (its top edge sat 3 px above the picture and was cut when there is no row of names)
  nodes.forEach((nd, i) => {
    if (i > 0) y += gap + (loop && i === a ? 34 : 0) + (loop && i === b + 1 ? 14 : 0);
    nd.y = y; y += nd.h;
  });
  const H = y + (loop ? 18 : 8);

  const uid = nextId('dg');
  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, class: `dg ${wide ? 'dg-wide' : 'dg-narrow'}${opts.tall ? ' dg-paper' : ''}`, role: 'img', 'aria-labelledby': `${uid}-t ${uid}-d`, focusable: 'false' },
    svgEl('title', { id: `${uid}-t` }, spec.title), svgEl('desc', { id: `${uid}-d` }, spec.desc),
    svgEl('defs', null, svgEl('marker', { id: `${uid}-ar`, viewBox: '0 0 10 10', refX: '8.5', refY: '5', markerWidth: '7', markerHeight: '7', orient: 'auto-start-reverse' },
      svgEl('path', { d: 'M1 1 L9 5 L1 9 z', class: 'dg-head' }))));
  const g = (cls, ...kids) => svgEl('g', { class: cls }, ...kids);
  // the step type: a small picture, the type's colour and its word
  const chipEl = (type, x, y) => {
    const info = TYPE_INFO[type], w = 7 + 14 + 5 + measure(info.label, F.chip) + 10;
    return g(`dg-chip ty-${type}`,
      svgEl('rect', { x, y, width: w, height: CHIP_H, rx: CHIP_H / 2, class: 'dg-chip-bg' }),
      svgEl('svg', { x: x + 7, y: y + 4, width: 14, height: 14, viewBox: '0 0 24 24', class: 'dg-chip-ic', focusable: 'false' }, svgEl('path', { d: TYPE_PATH[type] })),
      svgEl('text', { x: x + 26, y: y + 15, class: 'dg-chip-t' }, info.label));
  };

  // lane bands + titles (wide only)
  if (wide) {
    spec.lanes.forEach((name, li) => {
      const x = padL + li * laneW;
      svg.append(svgEl('rect', { x: x + 2, y: 2, width: laneW - 4, height: H - 4, rx: 12, class: `dg-band l${li % 3}` }));
      const dotX = x + laneW / 2;
      const t = fit(name, F.lane, laneW - 40);
      const tw2 = measure(t, F.lane);
      svg.append(svgEl('circle', { cx: dotX - tw2 / 2 - 10, cy: 21, r: 5, class: `dg-dot l${li % 3}` }),
        svgEl('text', { x: dotX + 2, y: 26, 'text-anchor': 'middle', class: 'dg-lane-t' }, t));
    });
  }

  // loop group box (behind connectors and nodes)
  let loopShapes = null, loopLabel = null;
  if (loop) {
    const first = nodes[a], last = nodes[b];
    const gx = 2, gw = W - padR + 14 - 2, gy = first.y - 30, gh = last.y + last.h + 12 - gy;
    const lx = W - 17;
    const midA = first.y + 22, midB = last.y + last.h - 22;
    const rightA = first.x + nw, rightB = last.x + nw;
    const r = 14;
    const d = `M ${rightB} ${midB} H ${lx - r} Q ${lx} ${midB} ${lx} ${midB - r} V ${midA + r} Q ${lx} ${midA} ${lx - r} ${midA} H ${rightA + 3}`;
    const labelText = spec.loopText || `Repeats ${loop.repeats} ${loop.repeats === 1 ? 'time' : 'times'}`;
    const lt = fit(labelText, F.name, gw - 60), ltw = measure(lt, F.name) + 34;
    loopShapes = g('dg-loop',
      svgEl('rect', { x: gx, y: gy, width: gw, height: gh, rx: 14, class: 'dg-group' }),
      svgEl('path', { d, class: 'dg-return', 'marker-end': `url(#${uid}-ar)` }));
    loopLabel = g('dg-loop-label',
      svgEl('rect', { x: gx + 10, y: gy - 11, width: ltw, height: 24, rx: 12, class: 'dg-pill-base' }),
      svgEl('rect', { x: gx + 10, y: gy - 11, width: ltw, height: 24, rx: 12, class: 'dg-pill' }),
      svgEl('path', { d: `M ${gx + 22} ${gy + 4} a 5 5 0 1 1 1.6 3.6 M ${gx + 22} ${gy - 1} v5 h5`, class: 'dg-cycle' }),
      svgEl('text', { x: gx + 34, y: gy + 5, class: 'dg-pill-t' }, lt));
    svg.append(loopShapes);
  }

  // connectors
  const conn = g('dg-conn');
  for (let i = 0; i < nodes.length - 1; i++) {
    const p = nodes[i], q = nodes[i + 1];
    const x1 = p.x + nw / 2, y1 = p.y + p.h, x2 = q.x + nw / 2, y2 = q.y;
    let d;
    if (Math.abs(x1 - x2) < 2) d = `M ${x1} ${y1} V ${y2 - 1}`;
    else {
      const my = y1 + (y2 - y1) / 2, rr = Math.min(10, Math.abs(x2 - x1) / 2), s = x2 > x1 ? 1 : -1;
      d = `M ${x1} ${y1} V ${my - rr} Q ${x1} ${my} ${x1 + s * rr} ${my} H ${x2 - s * rr} Q ${x2} ${my} ${x2} ${my + rr} V ${y2 - 1}`;
    }
    conn.append(svgEl('path', { d, class: 'dg-arrow', 'marker-end': `url(#${uid}-ar)` }));
  }
  svg.append(conn);
  if (loopLabel) svg.append(loopLabel);

  // nodes
  for (const nd of nodes) {
    const lane = nd.lane % 3, x = nd.x;
    const tone = byType && TYPE_INFO[nd.type] ? ` ty-${nd.type} by-type` : '';
    const els = [svgEl('rect', { x, y: nd.y, width: nw, height: nd.h, rx: 12, class: `dg-node l${lane}${tone}` })];
    let ty = nd.y;
    if (!spec.generic) {
      els.push(svgEl('circle', { cx: x + 20, cy: nd.y + 19, r: 11, class: `dg-num l${lane}${tone}` }),
        svgEl('text', { x: x + 20, y: nd.y + 23.5, 'text-anchor': 'middle', class: 'dg-num-t' }, String(nd.i + 1)));
      const role = nd.role ? ` · ${roleLabel(nd.role)}` : '';
      const full = nd.who || '', roomW = nw - 38 - 50, short = full.split(/\s+/)[0];
      const nm = fit(measure(full, F.name) > roomW && short && spec.lanes.filter((l) => String(l).split(/\s+/)[0] === short).length === 1 ? short : full, F.name, roomW);          // the first name when it is the only one and the full name is too long
      const nmW = measure(nm, F.name);
      els.push(svgEl('text', { x: x + 38, y: nd.y + 23.5, class: 'dg-who' }, nm,
        role && measure(role, F.meta) <= nw - 38 - 44 - nmW ? svgEl('tspan', { class: 'dg-role' }, role) : null));
      if (nd.n != null) els.push(svgEl('text', { x: x + nw - 10, y: nd.y + 23, 'text-anchor': 'end', class: 'dg-n' }, `#${nd.n}`));
      ty = nd.y + 34;
      if (nd.chip) { els.push(chipEl(nd.type, x + 10, ty - 1)); ty += nd.chip; }
    } else {
      els.push(svgEl('circle', { cx: x + 20, cy: nd.y + 24, r: 11, class: `dg-num l${lane}` }),
        svgEl('text', { x: x + 20, y: nd.y + 28.5, 'text-anchor': 'middle', class: 'dg-num-t' }, String(nd.i + 1)));
    }
    if (spec.generic) {
      nd.labelLines.forEach((ln, li) => els.push(svgEl('text', { x: x + 40, y: nd.y + 18 + li * LH + 6, class: 'dg-label' }, ln)));
    } else {
      nd.labelLines.forEach((ln, li) => els.push(svgEl('text', { x: x + 12, y: ty + 13 + li * LH, class: 'dg-label' }, ln)));
      ty += nd.labelLines.length * LH + 6;
      nd.q.forEach((ln, li) => els.push(svgEl('text', { x: x + 12, y: ty + 10 + li * QH, class: 'dg-quote' }, ln)));
    }
    svg.append(g(`dg-step l${lane}`, ...els));
  }
  return svg;
}

// Fit the diagram to its box and draw it again when the box changes width (also when a closed <details> is opened).
const waiting = new Set();
const live = new Set();                                 // a weak reference to every picture of the page (a picture that is gone from the page is gone from here too), so that they can be drawn again for paper
const held = new WeakMap();                             // host -> its draw function: it lives as long as its host does
const weak = (d) => (typeof WeakRef === 'function' ? new WeakRef(d) : { deref: () => d });
const printing = () => typeof matchMedia === 'function' && matchMedia('print').matches;
// On paper a picture is drawn again, in one column, PAPER_W px wide (the layout of a phone, without a column for every person). A page is tall and narrow: the picture with a column for every person is
// as tall as 5 or 6 steps allow, so on paper it was scaled down until its words printed at 5.8 to 7.1 pt for 3 to 5 people (audit wave 3, P-01). In one column the height is the same for any number of people
// and the words print at 7.8 to 9.4 pt up to 6 steps (A4 and Letter), from any window. Just before printing (beforeprint) every picture is drawn like that; after printing (afterprint) the screen drawing comes back.
export const PAPER_W = 560;
export function mountDiagram(host, spec) {
  let lastW = 0, paper = false;
  const draw = () => {
    if (paper || (lastW && printing())) return;       // on paper the picture is the one drawn for paper; it is not drawn again at the width of a page, which would print it small (also when a test only pretends to print)
    const W = Math.round(host.clientWidth);
    if (W < 200 || W === lastW) return;
    lastW = W;
    clear(host).append(drawDiagram(spec, W));
  };
  draw.host = host;
  draw.paper = (on) => {                              // true: draw for paper, false: draw for the screen again
    if (spec.generic || on === paper) return;         // the picture "How this pattern works" is not printed
    paper = on;
    if (on) clear(host).append(drawDiagram(spec, PAPER_W, { tall: true }));
    else { lastW = 0; draw(); }
  };
  if (live.size > 200) for (const r of live) if (!r.deref()) live.delete(r);          // not by isConnected: a picture is mounted before its card is put on the page
  held.set(host, draw);
  live.add(weak(draw));
  waiting.add(draw);
  if (typeof ResizeObserver !== 'undefined') new ResizeObserver(draw).observe(host);
  requestAnimationFrame(() => { waiting.delete(draw); draw(); });
  return host;
}
const forPaper = (on) => {
  for (const r of [...live]) { const d = r.deref(); if (!d) live.delete(r); else if (d.host.isConnected) d.paper(on); }
};
if (typeof addEventListener === 'function') {
  addEventListener('beforeprint', () => forPaper(true));
  addEventListener('afterprint', () => forPaper(false));
}
// Draws the diagrams that are on the page right now, at once. Used after a page is drawn again, so nothing below them jumps.
export function drawPending() {
  for (const d of [...waiting]) if (d.host.isConnected) { waiting.delete(d); d(); }
}

// Words for a screen reader and the "read it as a list" view.
export function stepsInWords(spec) {
  return spec.nodes.map((nd, i) => {
    if (spec.generic) return `Step ${i + 1}. ${nd.label}`;
    const kind = TYPE_INFO[nd.type] ? ` Type: ${TYPE_INFO[nd.type].label.toLowerCase()}.` : '';
    return `Step ${i + 1}. ${nd.who}${nd.role ? ` (${roleLabel(nd.role)})` : ''}${nd.n != null ? `, message ${nd.n}` : ''}.${kind} ${nd.label}${nd.quote ? ` “${cut(nd.quote, 60)}”` : ''}`;
  });
}

export function legend(spec) {
  if (spec.generic) return null;
  const by = new Map();
  spec.nodes.forEach((nd) => {
    if (!by.has(nd.who)) by.set(nd.who, new Set());
    if (nd.role) by.get(nd.who).add(roleLabel(nd.role));
  });
  return h('ul', { class: 'dg-legend', 'aria-label': 'Who is who' }, [...by.entries()].map(([who, roles]) => {
    const lane = spec.lanes.indexOf(who);
    return h('li', null, isByType(spec) ? null : h('i', { class: `sw l${(lane < 0 ? 0 : lane) % 3}`, 'aria-hidden': 'true' }), h('b', null, bdi(who)), roles.size ? h('span', { class: 'muted' }, ` ${[...roles].join(', ')}`) : null);
  }));
}

// One small tag for a step type: picture, colour and word.
export function typeChip(t) {
  return h('span', { class: `ty-chip ty-${t}` }, typeIcon(t), TYPE_INFO[t].label);
}
// What each kind of step in this picture does. Only the kinds that are used.
export function typeLegend(spec) {
  if (spec.generic) return null;
  const used = typesUsed(spec.nodes);
  if (!used.length) return null;
  return h('ul', { class: 'dg-types', 'aria-label': 'What each kind of step does' },
    used.map((t) => h('li', null, typeChip(t), h('span', { class: 'muted' }, TYPE_INFO[t].means))));
}
