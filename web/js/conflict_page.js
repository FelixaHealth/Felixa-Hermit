// The Conflict page: conflict shown on one graph and as named incidents. The kinds are coloured (pressure, attacks, pulling away, calming); the line is how hot it got (the Escalation page's levels); each incident is an
// exchange that can be opened on the Escalation page. Quotes sit behind a hover and a folded list, on by default. Definitions are in About. Nothing is stored; it describes messages, never people.
import { h, mount, svgEl, nextId } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { trackState, tryAgain } from './extras.js';
import { sensitivityBar, levelNow, ESCALATION_SAYS } from './sens.js';
import { KINDS, LADDER } from './conflict_kinds.js';
import { buildIncidents, SLOTS } from './conflict_model.js';
import { escAt, openExchange } from './escalation.js';
import { openHelp } from './ui.js';
import { relatedBack } from './related.js';

const view = { sel: 0, quotes: true };
const note = (text, ...kids) => h('div', { class: 'esc-note' }, h('p', null, text), ...kids);
const when = (t) => { if (t == null) return ''; const d = new Date(Number(t) * 1000); return Number.isNaN(d.getTime()) ? '' : d.toLocaleString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false }); };
const chip = (kind, text) => { const k = KINDS[kind], e = h('span', { class: 'cf-tag' }, text); e.style.setProperty('background', k.color); e.style.setProperty('color', k.ink); return e; };
const soft = (kind, text) => { const k = KINDS[kind], e = h('span', { class: 'cf-tag' }, text); e.style.setProperty('background', k.soft); e.style.setProperty('color', kind === 'calm' ? '#0F6E56' : 'var(--ink)'); return e; };
const stateTag = (st) => (st === 'calmed' ? soft('calm', 'Calmed down') : st === 'calming' ? soft('calm', 'Calming down') : soft('attacks', 'Still heated'));

let tipEl = null, host = null;
function tipShow(node, ev) { tipEl.replaceChildren(...[].concat(node)); tipEl.hidden = false; tipMove(ev); }
function tipMove(ev) { const r = host.getBoundingClientRect(); let x = ev.clientX - r.left + 14; const y = ev.clientY - r.top + 14, w = tipEl.offsetWidth; if (x + w > r.width) x = Math.max(0, ev.clientX - r.left - w - 14); tipEl.style.setProperty('left', `${x}px`); tipEl.style.setProperty('top', `${y}px`); }
function hover(el, make) { el.addEventListener('mouseenter', (e) => tipShow(make(), e)); el.addEventListener('mousemove', tipMove); el.addEventListener('mouseleave', () => { tipEl.hidden = true; }); el.addEventListener('focus', () => { const r = el.getBoundingClientRect(); tipShow(make(), { clientX: r.left + r.width / 2, clientY: r.top }); }); el.addEventListener('blur', () => { tipEl.hidden = true; }); }

function stepTip(s) {
  return [h('div', null, chip(s.kind, KINDS[s.kind].name), ' ', h('b', null, s.label)), h('div', { class: 'cf-tip-sub' }, `Message ${s.n}${s.t != null ? ` · ${when(s.t)}` : ''}${s.speaker ? ` · ${s.speaker}` : ''}`), h('div', null, s.why),
    h('div', null, 'How hot: ', h('b', null, LADDER[Math.min(4, s.heat)])), view.quotes && s.quote ? h('q', { class: 'cf-quote' }, s.quote) : null];
}
const FLAG_WORDS = { Y: ['#EF9F27', '#412402', 'Escalation started here', 'The first marked message.'], R: ['#E24B4A', '#FFFFFF', 'It turned into conflict', 'The wording reached open conflict.'], G: ['#1D9E75', '#FFFFFF', 'It started to calm down', 'The first calming message.'] };

function graph(M) {
  const X0 = 72, SW = 52, BASE = 190, LU = 34, sel = M.incidents[view.sel];
  const svg = svgEl('svg', { viewBox: '0 0 600 224', class: 'cf-svg', role: 'img', 'aria-label': `Conflict along the chat: ${M.summary.count} incidents. Bars are the kinds of conflict and the black line is how hot it got.` });
  LADDER.forEach((t, k) => { const y = BASE - k * LU; svg.append(svgEl('line', { x1: X0 - 6, y1: y, x2: 596, y2: y, stroke: 'var(--line)', 'stroke-width': 0.5 }), svgEl('text', { class: 'cf-ts', x: 2, y: y + 4 }, t)); });
  const slotOf = (n) => Math.min(SLOTS - 1, Math.floor((n - 1) / M.size));
  M.incidents.forEach((inc, i) => {
    const a = slotOf(inc.from), b = slotOf(inc.to), x = X0 + a * SW - 5, w = (b - a + 1) * SW - 4, on = i === view.sel;
    const band = svgEl('rect', { class: 'cf-hit', x, y: 30, width: w, height: BASE - 30, rx: 6, fill: KINDS[inc.kind].color, 'fill-opacity': on ? 0.2 : 0.07, stroke: on ? 'var(--ink)' : 'none', 'stroke-width': 1.2 });
    const dot = svgEl('g', { class: 'cf-hit', role: 'button', tabindex: 0, 'aria-label': `Incident ${inc.number}: ${inc.name}` }, svgEl('circle', { cx: x + w / 2, cy: 20, r: 9, fill: on ? 'var(--ink)' : 'var(--surface)', stroke: 'var(--line-strong)', 'stroke-width': 0.5 }), svgEl('text', { x: x + w / 2, y: 20, 'text-anchor': 'middle', 'dominant-baseline': 'central', class: 'cf-num', fill: on ? 'var(--surface)' : 'var(--ink)' }, String(inc.number)));
    for (const el of [band, dot]) { el.addEventListener('click', () => { view.sel = i; redraw(); }); hover(el, () => [h('div', null, h('b', null, `Incident ${inc.number}: ${inc.name}`)), h('div', { class: 'cf-tip-sub' }, `Messages ${inc.from} to ${inc.to}`), h('div', null, 'Click to look inside.')]); }
    dot.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); view.sel = i; redraw(); } });
    svg.append(band, dot);
  });
  M.slots.forEach((sl) => { let y = BASE; for (const k of ['calm', 'pressure', 'attacks', 'away']) for (const s of sl.kinds[k]) { y -= 14; const r = svgEl('rect', { class: 'cf-hit', x: X0 + sl.i * SW, y, width: 38, height: 14, fill: KINDS[k].color, opacity: s.incident === sel.number ? 1 : 0.45, stroke: 'var(--surface)', 'stroke-width': 1 }); hover(r, () => stepTip(s)); svg.append(r); } });
  svg.append(svgEl('polyline', { points: M.slots.map((sl) => `${X0 + sl.i * SW + 19},${BASE - sl.heat * LU}`).join(' '), fill: 'none', stroke: 'var(--ink)', 'stroke-width': 2.5, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }));
  const slotHeat = (n) => M.slots[slotOf(n)].heat;
  M.incidents.forEach((inc) => Object.entries(inc.flags).forEach(([f, n]) => {
    const x = X0 + slotOf(n) * SW + 19, y = BASE - slotHeat(n) * LU - 15, fw = FLAG_WORDS[f];
    const g = svgEl('g', { class: 'cf-hit', tabindex: 0, role: 'img', 'aria-label': `${fw[2]}: message ${n}` }, svgEl('circle', { cx: x, cy: y, r: 9, fill: fw[0] }), svgEl('text', { x, y, 'text-anchor': 'middle', 'dominant-baseline': 'central', class: 'cf-num', fill: fw[1] }, f));
    hover(g, () => [h('div', null, h('b', null, fw[2])), h('div', null, fw[3]), h('div', { class: 'cf-tip-sub' }, `Message ${n}`)]); svg.append(g);
  }));
  [0, 3, 6, 9].forEach((t) => svg.append(svgEl('text', { class: 'cf-ts', x: X0 + t * SW + 19, y: 214, 'text-anchor': 'middle' }, `Msg ${t * M.size + 1}`)));
  return svg;
}

function stepChart(inc) {
  const n = inc.steps.length, sw = 60, W = Math.max(430, n * sw), base = 118, u = 24;
  const svg = svgEl('svg', { viewBox: `0 0 ${W} 178`, width: W, class: 'cf-svg cf-steps', role: 'img', 'aria-label': `Inside incident ${inc.number}: one bar for each step, the taller the hotter.` });
  svg.append(svgEl('line', { x1: 0, y1: base, x2: W, y2: base, stroke: 'var(--line-strong)' }));
  const pts = inc.steps.map((s, j) => `${j * sw + sw / 2},${base - Math.max(0.25, s.heat) * u}`);
  inc.steps.forEach((s, j) => { const hgt = Math.max(0.25, s.heat) * u, x = j * sw + sw / 2; const r = svgEl('rect', { class: 'cf-hit', tabindex: 0, x: x - 22, y: base - hgt, width: 44, height: hgt, rx: 4, fill: KINDS[s.kind].color, 'aria-label': `${s.label}, message ${s.n}` }); hover(r, () => stepTip(s)); svg.append(r, svgEl('text', { class: 'cf-ts', x, y: base + 16, 'text-anchor': 'middle' }, s.short.length > 9 ? `${s.short.slice(0, 8)}.` : s.short), svgEl('text', { class: 'cf-ts muted', x, y: base + 32, 'text-anchor': 'middle' }, String(s.n))); });
  svg.append(svgEl('polyline', { points: pts.join(' '), fill: 'none', stroke: 'var(--ink)', 'stroke-width': 2, 'stroke-linejoin': 'round' }));
  pts.forEach((p) => { const [cx, cy] = p.split(','); svg.append(svgEl('circle', { cx, cy, r: 3.5, fill: 'var(--ink)' })); });
  return svg;
}

function detail(M, ctx) {
  const inc = M.incidents[view.sel], rows = inc.steps.map((s) => h('li', { class: 'cf-row' }, h('span', { class: 'cf-row-head' }, (() => { const d = h('i', { class: 'cf-dot' }); d.style.setProperty('background', KINDS[s.kind].color); return d; })(), h('b', null, s.label), h('span', { class: 'muted' }, ` Message ${s.n}${s.t != null ? ` · ${when(s.t)}` : ''}${s.speaker ? ` · ${s.speaker}` : ''}`)), view.quotes && s.quote ? h('q', { class: 'cf-quote' }, s.quote) : null));
  const go = h('button', { class: 'btn', type: 'button', 'data-open-exchange': inc.id, on: { click: () => { openExchange(inc.id); ctx.go('escalation'); } } }, icon('flame'), `Open ${inc.id.replace(/^E0*/, 'Exchange ')} in Escalation`);
  const left = h('div', { class: 'cf-det-l' },
    h('div', { class: 'cf-head' }, h('h3', null, `Incident ${inc.number}`), ...inc.types.map((t) => chip(t[1], t[0])), stateTag(inc.state)),
    h('p', { class: 'muted' }, `Messages ${inc.from} to ${inc.to}`),
    h('div', { class: 'cf-facts' }, inc.facts.map((f, i) => (i === 3 ? stateTag(inc.state) && h('span', { class: 'cf-tag soft' }, f) : h('span', { class: 'cf-tag soft' }, f)))),
    h('p', { class: 'cf-story' }, inc.story),
    h('div', { class: 'cf-acts no-print' }, h('button', { class: 'btn', type: 'button', disabled: M.incidents.length < 2, on: { click: () => { view.sel = (view.sel + M.incidents.length - 1) % M.incidents.length; redraw(); } } }, icon('arrow-left'), 'Previous'), h('button', { class: 'btn', type: 'button', disabled: M.incidents.length < 2, on: { click: () => { view.sel = (view.sel + 1) % M.incidents.length; redraw(); } } }, 'Next', icon('arrow-right')), go),
    h('details', { class: 'cf-msgs no-print' }, h('summary', null, icon('eye'), 'The messages'), h('ul', { class: 'cf-rows' }, rows)));
  return h('section', { class: 'esc-card cf-detail', 'aria-labelledby': 'cf-det-h' }, h('h2', { id: 'cf-det-h', class: 'sr-only' }, `Incident ${inc.number}: ${inc.name}`),
    h('div', { class: 'cf-det' }, left, h('div', { class: 'cf-stepbox' }, h('p', { class: 'muted cf-cap' }, 'Inside this incident: taller bar = hotter'), h('div', { class: 'cf-scroll', tabindex: 0, role: 'group', 'aria-label': 'Steps of this incident, scrolls sideways' }, stepChart(inc)))));
}

let page = null, current = null;
function redraw() { if (page && page.isConnected && current) { const y = document.getElementById('main'); const top = y ? y.scrollTop : 0; mount(page, ...[relatedBack('conflict'), ...current()].filter(Boolean)); if (y) y.scrollTop = top; } }

export function viewConflict(ctx) {
  const R = S.result, meta = { title: 'Conflict', lead: '', hidden: false };
  const lead = h('p', { class: 'esc-lead' }, 'Conflict in your chat: what kind, how hot, and how it calmed.');
  if (!R) return { body: h('div', { class: 'esc-page' }, lead, note('There is no analysis in this visit yet. Run a chat to see Conflict here.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('upload') } }, icon('upload'), 'Start an analysis'))), hideFoot: true, eyebrow: 'Results', meta };
  const st = trackState(R, 'escalation', ctx);
  if (st === 'loading') return { body: h('div', { class: 'esc-page' }, lead, note('Reading the chat for conflict. This takes a moment.')), hideFoot: true, eyebrow: 'Results', meta };
  if (st === 'failed') return { body: h('div', { class: 'esc-page' }, lead, note('The chat could not be read for conflict.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => tryAgain(R, ctx) } }, icon('refresh'), 'Try again'))), hideFoot: true, eyebrow: 'Results', meta };
  if (!R.escalation) return { body: h('div', { class: 'esc-page' }, lead, note('The Escalation track was not picked for this analysis. Pick it on the Focus step and run again.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('focus') } }, icon('target'), 'Pick tracks'))), hideFoot: true, eyebrow: 'Results', meta };
  page = h('div', { class: 'esc-page cf-page' });
  host = h('div', { class: 'cf-host' }); tipEl = h('div', { class: 'cf-tip', hidden: true, role: 'tooltip' });
  if (S.conflictFocus) { view.focusId = S.conflictFocus; S.conflictFocus = ''; }
  current = () => {
    const lv = levelNow(), M = buildIncidents({ ...R, escalation: escAt(R.escalation, lv) });
    const qid = nextId('cfq'), qbox = h('input', { type: 'checkbox', id: qid, checked: view.quotes, on: { change: (e) => { view.quotes = e.target.checked; redraw(); } } });
    const sens = sensitivityBar((n) => ESCALATION_SAYS[n - 1], () => redraw());
    if (!M || !M.incidents.length) return [h('div', { class: 'cf-top' }, lead, sens), note('No conflict was found in this chat at this level of the meter.')];
    if (view.focusId) { const k = M.incidents.findIndex((i) => i.id === view.focusId); if (k >= 0) view.sel = k; view.focusId = ''; }
    view.sel = Math.min(view.sel, M.incidents.length - 1);
    const sm = M.summary, tags = h('div', { class: 'cf-tags' }, h('span', { class: 'cf-tag soft' }, `${sm.count} ${sm.count === 1 ? 'incident' : 'incidents'}`), soft('calm', `${sm.calmed} calmed down`), sm.hottest != null ? h('span', { class: 'cf-tag soft' }, `Hottest: message ${sm.hottest}`) : null, soft(sm.now === 'Calmer' ? 'calm' : 'attacks', `Now: ${sm.now.toLowerCase()}`));
    const legend = h('div', { class: 'cf-legend' }, ['pressure', 'attacks', 'away', 'calm'].map((k) => { const d = h('i', { class: 'cf-sw' }); d.style.setProperty('background', KINDS[k].color); return h('span', null, d, ` ${KINDS[k].name}`); }), h('button', { class: 'cf-info', type: 'button', title: 'What do these mean?', 'aria-label': 'What do these mean?', on: { click: (e) => openHelp(e.currentTarget, 'conflict') } }, icon('info')), h('span', { class: 'muted cf-hot' }, 'Line = how hot'));
    const list = h('div', { class: 'cf-list' }, M.incidents.map((inc, i) => { const d = h('span', { class: 'cf-num-dot' }, String(inc.number)); d.style.setProperty('background', KINDS[inc.kind].color); d.style.setProperty('color', KINDS[inc.kind].ink);
      const b = h('button', { class: 'cf-inc', type: 'button', 'aria-pressed': String(i === view.sel), on: { click: () => { view.sel = i; redraw(); } } }, d, h('span', { class: 'cf-inc-t' }, h('b', null, inc.name), h('span', { class: 'muted' }, `Messages ${inc.from} to ${inc.to}`), h('span', { class: 'cf-inc-s' }, ...inc.types.map((t) => { const x = h('i', { class: 'cf-dot' }); x.style.setProperty('background', KINDS[t[1]].color); return x; }), stateTag(inc.state)))); return b; }));
    return [h('div', { class: 'cf-top' }, h('div', { class: 'cf-top-l' }, lead, tags), h('div', { class: 'cf-top-r no-print' }, h('label', { class: 'check', for: qid }, qbox, h('span', null, 'Quotes')), sens)),
      h('div', { class: 'cf-grid' }, h('section', { class: 'esc-card', 'aria-labelledby': 'cf-g-h' }, h('h2', { id: 'cf-g-h', class: 'sr-only' }, 'Conflict along the chat'), legend, graph(M)), list),
      detail(M, ctx)];
  };
  mount(page, ...[relatedBack('conflict'), ...current()].filter(Boolean));
  mount(host, page, tipEl);
  return { body: host, hideFoot: true, eyebrow: 'Results', meta };
}
