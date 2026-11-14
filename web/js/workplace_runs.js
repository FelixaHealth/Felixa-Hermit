// The Workplace library: every analysis of this visit (file, engine, counts) and the graphs on top. Kept in memory only, so closing the page clears it.
// Counts: Pre-toxic = flags found, Toxic = toxic messages found by the Escalation track, High Risk = matches held by the High Risk page.
import { h, mount, svgEl } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { api } from './api.js';
import { hasTrack } from './extras.js';
import { engineLabel } from './review_core.js';
import { DRV, drvLoad } from './drive_state.js';

export const RECORDS = [];
const COLORS = { pre: '#E3A02B', toxic: '#D4473F', high: '#14452F' };
const NAMES = { pre: 'Pre-toxic', toxic: 'Toxic', high: 'High Risk' };

// The result as the Workplace and Compare read it: the result itself, plus the Escalation and Empathy readings that were made in the background for it.
export function viewOf(rec) {
  if (!rec.extra) return rec.result;
  if (rec.view) return rec.view;
  const R = rec.result, got = rec.extra, have = new Set((R.tracks || []).map((t) => t.key));
  rec.view = { ...R, escalation: R.escalation || got.escalation, tracks: [...(R.tracks || []), ...(got.tracks || []).filter((t) => !have.has(t.key))] };
  return rec.view;
}
export function countsOf(R) {
  const pre = Array.isArray(R && R.flags) ? R.flags.length : 0;
  const tx = R && R.escalation && R.escalation.toxic;
  const toxic = tx ? Number((tx.summary && tx.summary.count) || (Array.isArray(tx.incidents) ? tx.incidents.length : 0)) : null;
  const high = R && R.safety && R.safety.summary ? Number(R.safety.summary.held || 0) : null;
  return { pre, toxic, high };
}
export const DEMO_FOLDER = [['sample', 'Sample work chat'], ['sentinel', 'Cybersecurity firm, 20 people'], ['hate', 'Violence and hate'], ['gaming', 'Toxic gaming chat'], ['black_flags', 'Black flags']];
export function noteRecord(orgId) {
  const R = S.result; if (!R || R.demo) return;                              // the demo is never listed as a real analysis
  const id = S.jobId || `run${RECORDS.length}`;
  let rec = RECORDS.find((x) => x.id === id);
  if (!rec) {
    rec = { id, jobId: S.jobId, at: new Date(), file: (S.upload && S.upload.filename) || 'Pasted text', name: '', org: orgId || '', result: R };
    const was = S.pendingChatId && RECORDS.find((x) => x.id === S.pendingChatId);                  // a saved chat that was sent to be analysed keeps the name the person gave it
    if (was) { rec.name = was.name; rec.org = was.org; RECORDS.splice(RECORDS.indexOf(was), 1); }
    if (S.pendingName) { rec.name = S.pendingName; rec.org = S.pendingOrg || rec.org; }
    S.pendingChatId = ''; S.pendingName = ''; S.pendingOrg = '';
    RECORDS.unshift(rec);
    if (S.jobId && !(R.escalation && hasTrack(R, 'empathy'))) api.jobTracks(S.jobId, ['escalation', 'empathy']).then((got) => { if (got) { rec.extra = got; rec.view = null; } }).catch(() => {});          // kept beside the result, never put into it: the Results page must not show tracks that were not picked          // the Predictions page compares chats, so each one keeps what it needs
  }
  rec.result = R;
}
export const clearRecords = () => { RECORDS.length = 0; };
export const hasRealRuns = () => RECORDS.some((r) => r.result);
let demoResult = null;
export async function loadDemoResult() {
  if (demoResult) return demoResult;
  const res = await fetch('demo/showcase_result.json', { credentials: 'same-origin' });
  if (!res.ok) throw new Error('no demo');
  demoResult = await res.json();
  return demoResult;
}
const eng = (R) => { const e = R.summary && R.summary.engine_used; return (e && e.key ? engineLabel(e.key) : engineLabel('rules')).replace(' (no AI)', ''); };
const when = (d) => d.toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false });
const day = (d) => d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
const num = (v) => (v == null ? '–' : String(v));
const nameOf = (r) => r.name || r.file;
const done = (recs) => recs.filter((r) => r.result);

function tile(ico, label, big, unit) { return h('div', { class: 'hm-tile wk-tile' }, h('span', { class: 'wk-ico', 'aria-hidden': 'true' }, icon(ico)), h('div', null, h('p', { class: 'hm-l' }, label), h('p', { class: 'hm-big' }, String(big), unit ? h('span', null, ` ${unit}`) : null))); }

function engineChart(recs) {
  const by = new Map(); recs.forEach((r) => { const k = eng(r.result); by.set(k, (by.get(k) || 0) + 1); });
  const rows = [...by].sort((a, b) => b[1] - a[1]), top = Math.max(1, ...rows.map((x) => x[1]));
  return h('ul', { class: 'wk-eng', 'aria-label': 'Analyses by engine' }, rows.map(([name, n]) => { const i = h('i'); i.style.setProperty('--w', String(Math.round((n / top) * 100))); return h('li', null, h('span', { class: 'wk-eng-n' }, name), h('span', { class: 'wk-eng-bar' }, i), h('b', null, String(n))); }));
}

const plain = (recs) => recs.map((r) => ({ r, c: countsOf(viewOf(r)) }));
function foundChart(recs) {
  const data = plain(recs.slice(0, 8).reverse()), top = Math.max(1, ...data.flatMap((d) => [d.c.pre, d.c.toxic || 0, d.c.high || 0]));
  const GW = 46, W = Math.max(200, data.length * GW + 8), base = 105, u = 80 / top;
  const svg = svgEl('svg', { viewBox: `0 0 ${W} 130`, class: 'wk-svg', role: 'img', 'aria-label': `Pre-toxic, Toxic and High Risk found in each of the last ${data.length} analyses, numbered in order.` });
  svg.append(svgEl('defs', null, svgEl('linearGradient', { id: 'wkg', x1: 0, y1: 0, x2: 0, y2: 1 }, svgEl('stop', { offset: '0', 'stop-color': '#F0B23A' }), svgEl('stop', { offset: '1', 'stop-color': '#CC8412' }))));
  svg.append(svgEl('line', { x1: 0, y1: base, x2: W, y2: base, stroke: 'var(--line-strong)' }));
  data.forEach((d, i) => {
    const x0 = 4 + i * GW;
    ['pre', 'toxic', 'high'].forEach((k, j) => { const v = d.c[k] || 0, hh = v ? Math.max(3, v * u) : 0; if (hh) svg.append(svgEl('rect', { x: x0 + j * 14, y: base - hh, width: 12, height: hh, rx: 3, fill: k === 'pre' ? 'url(#wkg)' : COLORS[k] }, svgEl('title', null, `${NAMES[k]}: ${v}`))); });
    svg.append(svgEl('text', { x: x0 + 19, y: 121, 'text-anchor': 'middle', class: 'wk-lbl' }, String(i + 1)));
  });
  return svg;
}

function trendChart(recs) {
  const data = plain([...recs].reverse());                                                    // oldest first
  const W = 200, base = 105, top = Math.max(1, ...data.flatMap((d) => [d.c.pre, d.c.toxic || 0, d.c.high || 0])), u = 80 / top;
  const svg = svgEl('svg', { viewBox: `0 0 ${W} 130`, class: 'wk-svg', role: 'img', 'aria-label': `Trend of Pre-toxic, Toxic and High Risk over ${data.length} analyses in time order.` });
  svg.append(svgEl('line', { x1: 0, y1: base, x2: W, y2: base, stroke: 'var(--line-strong)' }));
  const X = (i) => (data.length === 1 ? W / 2 : 14 + (i * (W - 28)) / (data.length - 1));
  ['pre', 'toxic', 'high'].forEach((k) => {
    const pts = data.map((d, i) => [X(i), base - (d.c[k] || 0) * u]);
    svg.append(svgEl('polyline', { points: pts.map((p) => p.join(',')).join(' '), fill: 'none', stroke: COLORS[k], 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-dasharray': k === 'high' ? '4 3' : null }));
    pts.forEach((p, i) => svg.append(svgEl('circle', { cx: p[0], cy: p[1], r: 3, fill: COLORS[k] }, svgEl('title', null, `${NAMES[k]}: ${data[i].c[k] == null ? '–' : data[i].c[k]} (analysis ${i + 1})`))));
  });
  const last = data.length - 1;
  svg.append(svgEl('text', { x: X(0), y: 121, 'text-anchor': data.length === 1 ? 'middle' : 'start', class: 'wk-lbl' }, day(data[0].r.at)));
  if (last > 0) svg.append(svgEl('text', { x: X(last), y: 121, 'text-anchor': 'end', class: 'wk-lbl' }, day(data[last].r.at)));
  return svg;
}

function engineTable(recs) {
  const by = new Map();
  plain(recs).forEach(({ r, c }) => { const k = eng(r.result), t = by.get(k) || { n: 0, pre: 0, toxic: 0, high: 0 }; t.n++; t.pre += c.pre; t.toxic += c.toxic || 0; t.high += c.high || 0; by.set(k, t); });
  const rows = [...by].sort((a, b) => b[1].n - a[1].n), all = rows.reduce((s, [, t]) => ({ n: s.n + t.n, pre: s.pre + t.pre, toxic: s.toxic + t.toxic, high: s.high + t.high }), { n: 0, pre: 0, toxic: 0, high: 0 });
  const row = (name, t, last) => h('tr', { class: last ? 'wk-all' : null }, h('th', { scope: 'row' }, name), h('td', null, String(t.n)), h('td', null, String(t.pre)), h('td', null, String(t.toxic)), h('td', null, String(t.high)));
  return h('table', { class: 'wk-table' }, h('caption', { class: 'sr-only' }, 'Analyses, Pre-toxic, Toxic and High Risk found, by engine'),
    h('thead', null, h('tr', null, h('th', { scope: 'col' }, 'Engine'), ...[['bars', 'Analyses'], ['layers', 'Pre-toxic'], ['alert', 'Toxic'], ['shield', 'High Risk']].map(([i, t]) => h('th', { scope: 'col' }, h('span', { class: 'wk-th' }, icon(i), t))))),
    h('tbody', null, rows.map(([name, t]) => row(name, t)), rows.length > 1 ? row('All engines', all, true) : null));
}

const chip = (k, text) => { const s = h('span', { class: 'wk-chip' }, h('i', { class: 'wk-dot' }), text); s.firstChild.style.setProperty('background', COLORS[k]); return s; };

function nameBox(rec, rerender) {
  const input = h('input', { class: 'input wk-name-in', type: 'text', maxlength: '80', value: nameOf(rec), 'aria-label': 'Name of this chat' });
  const save = () => { rec.name = input.value.replace(/\s+/g, ' ').trim().slice(0, 80); rerender(); };
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); save(); } else if (e.key === 'Escape') rerender(); });
  setTimeout(() => { input.focus(); input.select(); }, 0);
  return h('div', { class: 'wk-rename' }, input, h('button', { class: 'btn btn-sm btn-primary', type: 'button', on: { click: save } }, 'Save'), h('button', { class: 'btn btn-sm', type: 'button', on: { click: rerender } }, 'Cancel'));
}

function chatRow(rec, ctx, state, rerender, orgName) {
  const del = h('button', { class: 'btn btn-ghost btn-sm', type: 'button', 'aria-label': `Remove ${nameOf(rec)} from this folder`, on: { click: () => { RECORDS.splice(RECORDS.indexOf(rec), 1); rerender(); } } }, icon('x'));
  const rename = h('button', { class: 'wk-pen', type: 'button', 'aria-label': `Rename ${nameOf(rec)}`, on: { click: () => { state.editing = rec.id; rerender(); } } }, icon('edit'));
  const main = state.editing === rec.id ? nameBox(rec, () => { state.editing = ''; rerender(); })
    : h('span', { class: 'wp-main' }, h('span', { class: 'wp-name' }, nameOf(rec), rename), h('span', { class: 'wp-sub' }, rec.result
      ? `${when(rec.at)} · ${eng(rec.result)} · ${Number(rec.result.summary && rec.result.summary.messages_in_scope || 0).toLocaleString('en-US')} messages`
      : `Saved ${when(rec.at)} · ${Math.max(1, Math.round(rec.blob.size / 1024))} KB · not analysed yet`));
  if (!rec.result) {
    const go = h('button', { class: 'btn btn-sm', type: 'button', 'data-analyse': rec.id, on: { click: () => { S.pendingFile = rec.blob; S.pendingChatId = rec.id; ctx.go('upload'); } } }, icon('play'), 'Analyse');
    return h('li', { class: 'wk-run', 'data-run': rec.id }, h('span', { class: 'wp-ico', 'aria-hidden': 'true' }, icon('file')), main, h('span', { class: 'wk-acts' }, go, del));
  }
  const c = countsOf(viewOf(rec)), cur = rec.result === S.result;
  const open = h('button', { class: 'btn btn-sm', type: 'button', 'data-open-run': rec.id, on: { click: () => { if (!cur) { S.result = rec.result; S.jobId = rec.jobId === S.jobId ? rec.jobId : null; S.view = null; } ctx.go('results'); } } }, icon('eye'), 'Open results');
  return h('li', { class: `wk-run${cur ? ' on' : ''}`, 'data-run': rec.id }, h('span', { class: 'wp-ico', 'aria-hidden': 'true' }, icon('file')), main,
    h('span', { class: 'wk-counts' }, chip('pre', `${c.pre} Pre-toxic`), chip('toxic', `${num(c.toxic)} Toxic`), chip('high', `${num(c.high)} High Risk`)), h('span', { class: 'wk-acts' }, open, DRV.status && DRV.status.connected ? saveBtn(rec, orgName, rerender) : null, del));
}
function saveBtn(rec, orgName, rerender) {
  const was = DRV.saved.has(rec.id);
  return h('button', { class: 'btn btn-sm', type: 'button', 'data-drive-save': rec.id, disabled: was, on: { click: () => { DRV.error = ''; api.driveSave({ org: orgName, name: nameOf(rec), result: rec.result, job_id: rec.jobId || null }).then(() => { DRV.saved.add(rec.id); drvLoad(orgName, rerender, true); }).catch((e) => { DRV.error = (e && e.message) || 'It could not be saved to Drive.'; rerender(); }); } } }, icon('cloud'), was ? 'Saved to Drive' : 'Save to Drive');
}

function demoRow(key, title, ctx, orgId) {
  const go = h('button', { class: 'btn btn-sm', type: 'button', 'data-analyse-demo': key, on: { click: () => { S.pendingDemo = key; S.pendingName = title; S.pendingOrg = orgId || ''; ctx.go('upload'); } } }, icon('play'), 'Analyse');
  return h('li', { class: 'wk-run wk-demo-chat', 'data-demo-chat': key }, h('span', { class: 'wp-ico', 'aria-hidden': 'true' }, icon('file')),
    h('span', { class: 'wp-main' }, h('span', { class: 'wp-name' }, title, h('span', { class: 'wp-tag wk-tagdemo' }, 'Demo')), h('span', { class: 'wp-sub' }, 'Made-up chat · not analysed yet')), h('span', { class: 'wk-acts' }, go));
}
const FOLDER = { open: false, editing: '' };
const DEMO = { rec: null, asked: false };
export function workplaceDash(ctx, orgId, orgName = 'Organization', demoOrg = false) {
  if (S.result && !S.running) noteRecord(orgId);                       // a result that arrived by another way is listed too
  const host = h('div', { class: 'wk' });
  const draw = () => {
    drvLoad(orgName, draw);                                    // the Save to Drive buttons need to know if Drive is connected; connecting happens in Settings
    const mine = RECORDS.filter((r) => (r.org || '') === (orgId || '')), real = done(mine), example = !hasRealRuns() && DEMO.rec;          // no real analysis yet: one example stands in
    if (!hasRealRuns() && !DEMO.rec && !DEMO.asked) { DEMO.asked = true; loadDemoResult().then((R) => { DEMO.rec = { id: 'demo', file: 'Demo chat', name: '', at: new Date(), org: orgId || '', result: R, demo: true }; draw(); }).catch(() => {}); }
    const ok = example ? [DEMO.rec] : real;
    const n = ok.length, msgs = ok.reduce((s, r) => s + Number(r.result.summary && r.result.summary.messages_in_scope || 0), 0);
    const add = h('input', { type: 'file', hidden: true, id: 'wk-add', on: { change: (e) => { const f = e.target.files && e.target.files[0]; if (!f) return; RECORDS.unshift({ id: `saved${Date.now()}${RECORDS.length}`, org: orgId || '', at: new Date(), file: f.name, name: '', blob: f, result: null }); FOLDER.open = true; draw(); } } });
    const folder = h('details', { class: 'wk-folder hm-tile', open: FOLDER.open, on: { toggle: (e) => { FOLDER.open = e.target.open; } } },
      h('summary', null, icon('chat'), h('span', { class: 'wk-folder-n' }, 'Chats'), h('span', { class: 'wp-sub' }, `${mine.length + (demoOrg ? DEMO_FOLDER.length : 0)} ${mine.length + (demoOrg ? DEMO_FOLDER.length : 0) === 1 ? 'chat' : 'chats'} in this organization`)),
      h('div', { class: 'wk-folder-in' }, h('div', { class: 'wk-folder-bar' }, h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => add.click() } }, icon('upload'), 'Add chat'), add, h('span', { class: 'hm-sub' }, 'Add chat only saves the file here. Nothing is read until you press Analyse.')),
        mine.length || demoOrg ? h('ul', { class: 'wk-runs' }, mine.map((r) => chatRow(r, ctx, FOLDER, draw, orgName)), demoOrg ? DEMO_FOLDER.map(([key, title]) => demoRow(key, title, ctx, orgId)) : null) : h('p', { class: 'muted' }, 'No chats yet. Add one, or run an analysis: it is put here.'),
        h('p', { class: 'hm-sub' }, 'Kept in memory for this visit only. Closing the page clears the folder.')));
    if (!n) { mount(host, h('div', { class: 'hm-empty wk-empty' }, h('h2', null, 'No analyses yet'), h('p', { class: 'muted' }, 'Every analysis of this organization is counted here, and its chat is put in the Chats folder.'), h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('upload') } }, icon('upload'), 'Start an analysis')), folder); return; }
    const key = h('div', { class: 'wk-key' }, chip('pre', 'Pre-toxic'), chip('toxic', 'Toxic'), chip('high', 'High Risk'));
    const graph = (id, label, ...kids) => h('section', { class: 'hm-tile wk-g', 'aria-labelledby': id }, h('p', { class: 'hm-l', id }, label), ...kids);
    mount(host, example ? h('p', { class: 'hm-sub wk-example' }, 'Example data from a made-up chat. It goes away after your first analysis.') : null, h('div', { class: 'wk-top' }, tile('file', 'Analyses', n, n === 1 ? 'run' : 'runs'), tile('message', 'Messages read', msgs.toLocaleString('en-US'), 'messages'), tile('chat', 'Chats in folder', example ? 1 : mine.length, (example ? 1 : mine.length) === 1 ? 'chat' : 'chats')),
      h('div', { class: 'wk-graphs' }, graph('wk-f', 'Found in each analysis', foundChart(ok)), graph('wk-t', 'Trend over all chats', trendChart(ok)), graph('wk-e', 'Engines used', engineChart(ok))), key,
      h('section', { class: 'hm-tile', 'aria-label': 'Found by engine' }, engineTable(ok)),
      folder);
  };
  draw();
  return host;
}
