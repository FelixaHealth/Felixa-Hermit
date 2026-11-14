// Parts of the Empathy window that both of its contents use (empathy.js: the window, and the word-count content; empathy_read.js: the content of the AI reading): small number helpers, the bar chart, the strip of marks,
// the comparison behind "Went up" and "Went down", the "is there enough" gauges, the examples and the table.
// The charts are plain boxes (no SVG, no library), so their text keeps the size of the page's text and the window stays readable from 300 px up. Everything the server sends goes in as text, never as HTML.
// Every function here survives a part that is missing (undefined, null, a number that is not one): it draws less, never an error and never "NaN".
import { h, nextId, fmtDate } from './dom.js';
import { icon } from './icons.js';
import { trackDirKey, trackDirLabel } from './live.js';

export const GAP_MIN = 5;                          // a jump of this many message numbers or more between two stretches is a part that was not read (a few set-aside messages are not)
const PIN = 28;                                    // the least room between the middles of two pins (a pin is 24 px wide)

export const num = (x) => (Number.isFinite(Number(x)) ? Number(x) : 0);
export const pct = (x) => `${Math.round(Math.max(0, Math.min(1, num(x))) * 100)}%`;
export const seen = (s) => num(s && s.read) > 0;
export const rate = (s) => (seen(s) ? num(s.hits) / num(s.read) : 0);
const top = (v) => [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1].find((x) => x >= v) || 1;          // the halves of these are whole numbers of percent
export const said = (s) => (seen(s) ? `${num(s.hits)} of ${num(s.read)}` : 'not read');
export const range = (a, b) => (num(a) === num(b) ? `message ${num(a).toLocaleString()}` : `messages ${num(a).toLocaleString()} to ${num(b).toLocaleString()}`);
export const cap = (s) => String(s ?? '').charAt(0).toUpperCase() + String(s ?? '').slice(1);
export const clean = (s) => String(s ?? '').replace(/[‪-‮⁦-⁩]/g, '');          // a message can hold marks that turn the text around; the window shows it in its own order
export const seriesOf = (t) => (t && Array.isArray(t.series) ? t.series.filter((s) => s && typeof s === 'object') : []);
export const axisTop = (t) => top(Math.max(...seriesOf(t).map(rate), rate(t), 0.05) * 1.05);
export const byRules = (t) => !t || t.source !== 'ai';

// Parts of the chat the AI did not read, between the first and the last stretch: [[from, to], ...]. The server says exactly which messages the AI was given and could not read (`unread`); a server that does not
// (an older one, the fake one) leaves the page to see it from the message numbers that jump between two stretches. Parts shorter than GAP_MIN are not marked (a few set-aside messages are not a part that failed).
export function gapsOf(t) {
  const s = seriesOf(t), out = [];
  if (!s.length) return out;
  const first = num(s[0].from_n), last = num(s[s.length - 1].to_n);
  if (Array.isArray(t.unread)) return t.unread.filter((r) => Array.isArray(r) && num(r[1]) - num(r[0]) + 1 >= GAP_MIN && num(r[0]) > first && num(r[1]) < last).map((r) => [num(r[0]), num(r[1])]);
  for (let i = 1; i < s.length; i++) { const a = num(s[i - 1].to_n), b = num(s[i].from_n); if (b - a - 1 >= GAP_MIN) out.push([a + 1, b - 1]); }
  return out;
}
export const gapBefore = (series, i, gaps) => (i > 0 ? gaps.find(([a, b]) => a > num(series[i - 1].to_n) && b < num(series[i].from_n)) : undefined);          // the part that was not read just before stretch i
// The stretch with the most caring wording, when there is one: a stretch of fewer than 3 messages read is too small to name, and a tie is no peak. -1 when there is none.
export function peakOf(t) {
  const named = seriesOf(t).map((s, i) => ({ i, r: rate(s) })).filter(({ i }) => num(seriesOf(t)[i].read) >= 3 && num(seriesOf(t)[i].hits) > 0);
  if (!named.length) return -1;
  const best = Math.max(...named.map((x) => x.r)), tops = named.filter((x) => Math.abs(x.r - best) < 1e-9);
  return tops.length === 1 ? tops[0].i : -1;
}

// ---- headings and sections ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------
export function heading(text, hint) {
  const id = nextId('emp-h');
  return { id, node: h('div', { class: 'emp-sec-head' }, h('h3', { id }, text), hint ? h('p', { class: 'small muted' }, hint) : null) };
}
export function section(title, hint, ...kids) {
  const hd = heading(title, hint);
  return h('section', { class: 'emp-sec', 'aria-labelledby': hd.id }, hd.node, ...kids);
}

// ---- the bars ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
// The bars, stretch by stretch. A taller bar is a bigger share of its stretch. The dashed line is the share over the whole chat. `what` is what the bars count, in the words of the text for a screen reader
// ("caring wording", "a sign of distress"); t.series[].hits is the number the bar shows.
export function stretchChart(t, what = 'caring wording', peak = true) {
  const series = seriesOf(t), n = series.length;
  if (!n) return h('p', { class: 'muted' }, 'No stretch was read.');
  const rates = series.map(rate), whole = rate(t), ceil = axisTop(t), pk = peak ? peakOf(t) : -1, gaps = gapsOf(t);
  const gapText = gaps.length ? ` ${gaps.slice(0, 3).map(([a, b]) => cap(range(a, b))).join(', ')}${gaps.length > 3 ? ' and more' : ''} ${gaps.length === 1 && gaps[0][0] === gaps[0][1] ? 'was' : 'were'} not read.` : '';
  const desc = series.map((s) => `${range(s.from_n, s.to_n)}: ${said(s)}`).join('; ');
  const cols = series.map((s, i) => {
    const bar = h('i', { class: `emp-bar${!seen(s) ? ' unread' : !num(s.hits) ? ' zero' : ''}${i === pk ? ' peak' : ''}`, title: `${range(s.from_n, s.to_n)}: ${said(s)}`, style: !seen(s) ? { height: '38%' } : { height: num(s.hits) ? `${Math.max(3, (rates[i] / ceil) * 100)}%` : '2px' } });
    return h('div', { class: `emp-col${gapBefore(series, i, gaps) ? ' after-gap' : ''}` }, h('span', { class: 'emp-val' }, seen(s) && num(s.hits) ? String(num(s.hits)) : ''), bar);
  });
  const labs = series.map((s) => h('span', null, num(s.from_n).toLocaleString()));          // every label is there; fit() hides the ones that would touch their neighbour
  return h('div', { class: 'emp-chart', role: 'img', 'aria-label': `Share of messages with ${what}, stretch by stretch. ${desc}.${gapText} The whole chat: ${pct(whole)}.` },
    h('div', { class: 'emp-y', 'aria-hidden': 'true' }, h('span', null, pct(ceil)), h('span', null, pct(ceil / 2)), h('span', null, '0%')),
    h('div', { class: 'emp-plot', 'aria-hidden': 'true' },
      h('div', { class: 'emp-avg', style: { bottom: `${Math.min(100, (whole / ceil) * 100)}%` } }),
      h('div', { class: 'emp-cols' }, cols)),
    h('div', { class: 'emp-labs', 'aria-hidden': 'true' }, labs),
    h('p', { class: 'emp-axis small muted', 'aria-hidden': 'true' }, `Message ${num(series[0].from_n).toLocaleString()} to ${num(series[n - 1].to_n).toLocaleString()}. The number over a bar is how many messages in that stretch had ${what}. The dashed line is the share over the whole chat: ${pct(whole)}.${gapText}`));
}

// "clear" marks are the ones the AI was sure of (3), "likely" the others it counted (2). The word rules have no such thing.
export const sure = (t) => (t.source === 'ai' && Array.isArray(t.clear) && num(t.hits) ? { clear: t.clear.length, likely: Math.max(0, num(t.hits) - t.clear.length) } : null);

// A line for the whole chat: one mark for each message with caring wording, a dashed box where nothing was read, and a numbered pin for each example.
export function strip(t, examples, pin) {
  const series = seriesOf(t);
  if (!series.length) return null;
  const first = num(series[0].from_n), last = num(series[series.length - 1].to_n), span = Math.max(1, last - first), at = (n) => Math.max(0, Math.min(100, ((num(n) - first) / span) * 100)), gaps = gapsOf(t);
  const SLOTS = 160, slotOf = (n) => Math.min(SLOTS - 1, Math.floor((at(n) / 100) * SLOTS)), slots = new Set((Array.isArray(t.marked) ? t.marked : []).map(slotOf)), clearSlots = new Set((Array.isArray(t.clear) ? t.clear : []).map(slotOf));          // at most 160 marks, however long the chat is
  const wrap = h('div', { class: 'emp-strip-wrap' }), inner = h('div', { class: 'emp-strip-in' });          // the pins sit in `inner`, as wide as the strip; `wrap` has room on both sides for the focus ring of a pin at either end
  const line = h('div', { class: 'emp-strip', role: 'img', 'aria-label': `Where the messages with caring wording sit, from message ${first.toLocaleString()} to ${last.toLocaleString()}.${gaps.length ? ' Dashed boxes are parts that were not read.' : ''}` });
  const box = (from, to, why) => line.append(h('i', { class: 'gap', title: why, style: { left: `${at(from)}%`, width: `${Math.max(1, at(to) - at(from))}%` } }));
  series.filter((s) => !seen(s)).forEach((s) => box(s.from_n, s.to_n, `${cap(range(s.from_n, s.to_n))} were not read`));
  gaps.forEach(([a, b]) => box(a, b, `${cap(range(a, b))} ${a === b ? 'was' : 'were'} not read`));
  [...slots].forEach((k) => line.append(h('b', { class: clearSlots.has(k) ? 'tick clear' : 'tick', style: { left: `${(k / SLOTS) * 100}%` } })));
  inner.append(line); wrap.append(inner);
  examples.forEach((e, i) => inner.append(h('button', { class: 'emp-pin', type: 'button', 'data-at': String(at(e.n)), style: { left: `${at(e.n)}%` }, 'aria-label': `Example ${i + 1}, message ${num(e.n).toLocaleString()}`, on: { click: () => pin(i) } }, String(i + 1))));
  return h('div', { class: 'emp-strip-box' }, wrap, h('div', { class: 'emp-strip-axis small muted', 'aria-hidden': 'true' }, h('span', null, `Message ${first.toLocaleString()}`), h('span', null, `Message ${last.toLocaleString()}`)),
    sure(t) ? h('p', { class: 'small muted' }, 'Bold lines are messages the AI was clear about. Faint lines are ones it found likely.') : null,
    gaps.length || series.some((s) => !seen(s)) ? h('p', { class: 'small muted' }, 'A dashed box is a part of the chat that was not read.') : null);
}

// The comparison behind "Went up" and "Went down": the first third of the stretches against the last third, on the same scale as the bars above.
export function trendBlock(t) {
  const tr = t.trend, nd = t.needs || {}, series = seriesOf(t);
  if (!tr || !tr.early || !tr.late) return h('p', { class: 'muted' }, `With fewer than ${num(nd.stretches) || 3} stretches there is nothing to compare.`);
  const ceil = axisTop(t), inside = (p) => series.filter((s) => num(s.from_n) >= num(p.from_n) && num(s.to_n) <= num(p.to_n)).length;
  const part = (label, p) => {
    const r = rate(p);
    return h('div', { class: 'emp-trow' },
      h('span', { class: 'lab' }, h('b', null, label), h('small', null, `${cap(range(p.from_n, p.to_n))}, ${inside(p)} of ${series.length} stretches`)),
      h('span', { class: 'emp-tbar', 'aria-hidden': 'true' }, h('i', { style: { width: `${Math.max(num(p.hits) ? 2 : 0, Math.min(100, (r / ceil) * 100))}%` } })),
      h('span', { class: 'val' }, num(p.read) ? `${pct(r)} (${num(p.hits)} of ${num(p.read)})` : 'not read'));
  };
  const dk = trackDirKey(t);
  return h('div', null,
    h('div', { class: 'emp-trend' }, part('First third', tr.early), part('Last third', tr.late)),
    h('p', { class: 'emp-verdict' }, dk === 'none' ? null : h('span', { class: `trk-dir ${dk}` }, trackDirLabel(t)), h('span', null, t.summary || '')),
    h('p', { class: 'small muted' }, `Up or down is said only when the share changes by at least ${num(nd.points) || 8} percentage points and by at least ${num(nd.ratio) || 1.5} times.`));
}

// What a direction needs. Each line: what the run has, what is needed, and whether that is enough.
export function needBlock(t) {
  const nd = t.needs || {}, series = seriesOf(t);
  const rows = [['Messages read', num(t.read), num(nd.read) || 12], ['Messages with caring wording', num(t.hits), num(nd.hits) || 4], ['Stretches', series.length, num(nd.stretches) || 3]];
  const enough = rows.every(([, have, need]) => have >= need);
  return h('div', null,
    h('p', null, `To say which way it moved, Felixa needs at least ${rows[0][2].toLocaleString()} messages read, ${rows[1][2]} with caring wording and ${rows[2][2]} stretches.`),
    h('ul', { class: 'emp-needs' }, rows.map(([k, have, need]) => h('li', { 'data-ok': String(have >= need) },
      icon(have >= need ? 'check' : 'minus'),
      h('span', { class: 'k' }, k),
      h('span', { class: 'emp-meter', 'aria-hidden': 'true' }, h('i', { style: { width: `${Math.min(100, (have / need) * 100)}%` } })),
      h('span', { class: 'v' }, `${have.toLocaleString()} (needs ${need.toLocaleString()})`)))),
    h('p', { class: enough ? '' : 'emp-lack' }, !seen(t)
      ? 'Nothing was read, so there is nothing to count.'
      : num(t.hits) === 0
        ? 'Not detected: no message with caring wording was found in the messages read. That does not mean there was none.'
        : enough ? 'That is enough to give a direction.' : 'That is not enough yet, so no direction is given. The messages are still counted. More messages can help.'));
}

export function examplesBlock(t) {
  const list = Array.isArray(t.examples) ? t.examples.filter((e) => e && typeof e === 'object') : [];
  if (!list.length) return h('p', { class: 'muted' }, !seen(t) ? 'Nothing was read.' : num(t.hits) ? 'No examples were kept for this run.' : 'No examples, because no message was counted.');
  const items = list.map((e, i) => h('li', { tabindex: '-1', id: nextId('emp-ex') },
    h('span', { class: 'num', 'aria-hidden': 'true' }, String(i + 1)),
    h('div', null, h('p', { class: 'meta' }, `Example ${i + 1}: message ${num(e.n).toLocaleString()}${e.at ? `, ${fmtDate(e.at)}` : ''}`), h('p', { class: 'quote', dir: 'auto' }, clean(e.text)))));
  return h('ol', { class: 'emp-ex' }, items);
}

export function tableBlock(t) {
  const series = seriesOf(t), gaps = gapsOf(t), rows = [];
  series.forEach((s, i) => {
    const g = gapBefore(series, i, gaps);
    if (g) rows.push(h('tr', { class: 'gap' }, h('td', null, cap(range(g[0], g[1]))), h('td', null, 'not read'), h('td', null, ''), h('td', null, '')));
    rows.push(h('tr', null, h('td', null, cap(range(s.from_n, s.to_n))), h('td', null, seen(s) ? num(s.read).toLocaleString() : 'not read'), h('td', null, seen(s) ? num(s.hits).toLocaleString() : ''), h('td', null, seen(s) ? pct(rate(s)) : '')));
  });
  return h('details', { class: 'emp-table-wrap' }, h('summary', null, 'Show the numbers as a table'),
    h('table', { class: 'emp-table' },
      h('caption', { class: 'sr-only' }, 'Messages with caring wording in each stretch of the chat'),
      h('thead', null, h('tr', null, ['Stretch', 'Read', 'With caring wording', 'Share'].map((c) => h('th', { scope: 'col' }, c)))),
      h('tbody', null, rows)));
}

// ---- layout that needs the width of the window --------------------------------------------------------------------------------------------------------------------------------------------------------
// Done once the window is on the screen, and again when it changes size: a label or a number that would touch its neighbour is hidden (the table has all of them), and pins that would sit on each other are moved apart.
export function fit(root) {
  root.querySelectorAll('.emp-chart').forEach((chart) => {
    const plot = chart.querySelector('.emp-plot'), cols = [...chart.querySelectorAll('.emp-col')], labs = [...chart.querySelectorAll('.emp-labs span')];
    if (!plot || !cols.length || !plot.clientWidth) return;
    const w = plot.clientWidth / cols.length, longest = Math.max(...labs.map((s) => s.textContent.length), 1), step = Math.max(1, Math.ceil((longest * 7.5 + 10) / w));
    labs.forEach((s, i) => { s.toggleAttribute('data-off', i % step !== 0); s.style.removeProperty('transform'); });          // data-off: no room for it beside the next one (it is not drawn at all, so it cannot reach out of the window either)
    cols.forEach((c) => { const v = c.querySelector('.emp-val'); if (v && v.textContent) v.toggleAttribute('data-off', v.textContent.length * 8 + 4 > w); });
    const shown = labs.filter((s) => !s.hasAttribute('data-off')), last = shown[shown.length - 1];
    if (last) {                                                                                  // the last label is centred on its column and may reach past the right edge of the chart: move it back in
      const g = document.createRange(); g.selectNodeContents(last);
      const over = g.getBoundingClientRect().right - chart.getBoundingClientRect().right;
      if (over > 0) last.style.setProperty('transform', `translateX(${-Math.ceil(over)}px)`);
    }
  });
  root.querySelectorAll('.emp-strip-in').forEach((wrap) => {
    const pins = [...wrap.querySelectorAll('.emp-pin')], W = wrap.clientWidth, half = PIN / 2 - 1;
    if (!pins.length || !W) return;
    const pos = [];
    pins.forEach((p, i) => pos.push(Math.max((parseFloat(p.dataset.at) / 100) * W, i ? pos[i - 1] + PIN : half)));
    for (let i = pins.length - 1; i >= 0; i--) pos[i] = Math.min(pos[i], W - half - (pins.length - 1 - i) * PIN);
    pins.forEach((p, i) => p.style.setProperty('left', `${(Math.max(half, pos[i]) / W) * 100}%`));
  });
}

