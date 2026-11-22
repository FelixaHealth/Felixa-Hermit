// The Predictions page: a Bayesian forecast of the next 20 messages for Escalation, Conflict, Empathy and Healthy talk, with the range, the test on the chat itself and the reasons (folded).
// Cards for this chat, or Compare across the chats of the active organization. The numbers come from predict_model.js (fixed, tested math); the AI only adds reasons that point at real messages.
// Memory only. A forecast is a probability, never a promise. "Less likely" never means "safe".
import { h, mount, svgEl, nextId } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { api } from './api.js';
import { trackState, tryAgain } from './extras.js';
import { RECORDS, noteRecord, viewOf } from './workplace_runs.js';
import { activeOrgInfo } from './home.js';
import { openHelp } from './ui.js';
import { predict, DEFAULT_WEIGHTS, WEIGHT_NAMES, CARDS, CARD_NAMES, HORIZON, WINDOW, MIN_WINDOWS } from './predict_model.js';

const view = { mode: 'cards', picks: null };
const AI = { opts: null, loading: false, engine: '', model: '', consent: false, state: 'idle', reasons: null, error: '' };
const ICON = { escalation: 'flame', conflict: 'fork', empathy: 'heart', healthy: 'check' };
const COLOR = { escalation: '#D4473F', conflict: '#E3A02B', empathy: '#1D9E75', healthy: '#378ADD' };
const TONE = { worse: ['#F7C1C1', '#501313'], mixed: ['#FAC775', '#412402'], better: ['#9FE1CB', '#04342C'], na: ['var(--surface-2)', 'var(--ink-3)'] };
const TONE_CELL = { worse: '#F7C1C1', mixed: '#FAC775', better: '#9FE1CB', na: 'var(--surface-2)' };
const pctText = (v) => `${Math.round(v * 100)}%`;
const weights = () => (S.predWeights = S.predWeights || { ...DEFAULT_WEIGHTS });
const cache = new WeakMap();
function run(R) {                                                                             // one result, one set of weights: computed once
  const key = JSON.stringify(weights()), c = cache.get(R);
  if (c && c.key === key && c.has === (R.escalation ? 1 : 0)) return c.out;
  const out = predict(R, weights()); cache.set(R, { key, has: R.escalation ? 1 : 0, out }); return out;
}
const note = (text, ...kids) => h('div', { class: 'esc-note' }, h('p', null, text), ...kids);

function chart(card, P) {
  const f = P.forecast[card], sw = P.sw, W = 260, X0 = 6, N = sw.length, step = (W - 90) / Math.max(1, N - 1), Y = (v) => 50 - Math.max(0, Math.min(1, v)) * 44;
  const roll = (arr) => arr.map((_, i) => { const a = arr.slice(Math.max(0, i - 2), i + 1); return a.reduce((s, x) => s + x, 0) / a.length; });
  const hist = card === 'escalation' ? sw.map((w) => w.state / 3) : card === 'conflict' ? roll(sw.map((w) => (w.incident ? 1 : 0))) : card === 'healthy' ? roll(sw.map((w) => (w.healthy ? 1 : 0))) : sw.map((w) => (w.empathy == null ? null : Math.min(1, w.empathy * 2)));
  const band = card === 'escalation' ? { mean: f.expected.mean / 3, lo: f.expected.lo / 3, hi: f.expected.hi / 3 } : f.rate ? (card === 'empathy' ? { mean: Math.min(1, f.rate.mean * 2), lo: Math.min(1, f.rate.lo * 2), hi: Math.min(1, f.rate.hi * 2) } : f.rate) : null;
  const svg = svgEl('svg', { viewBox: `0 0 ${W} 56`, class: 'pr-svg', role: 'img', 'aria-label': `${CARD_NAMES[card]}: how it went so far, and the forecast for the next ${HORIZON * WINDOW} messages as a dashed line with a shaded area.` });
  svg.append(svgEl('line', { x1: 0, y1: 52, x2: W, y2: 52, stroke: 'var(--line-strong)', 'stroke-width': 0.6 }));
  const pts = hist.map((v, i) => (v == null ? null : [X0 + i * step, Y(v)])).filter(Boolean);
  if (pts.length) svg.append(svgEl('polyline', { points: pts.map((p) => p.join(',')).join(' '), fill: 'none', stroke: COLOR[card], 'stroke-width': 2, 'stroke-linejoin': 'round' }));
  const last = pts[pts.length - 1];
  if (last && band) {
    const x1 = W - 6;
    svg.append(svgEl('path', { d: `M${last[0]} ${last[1]} L${x1} ${Y(band.hi)} L${x1} ${Y(band.lo)} Z`, fill: COLOR[card], 'fill-opacity': 0.16 }), svgEl('polyline', { points: `${last[0]},${last[1]} ${x1},${Y(band.mean)}`, fill: 'none', stroke: COLOR[card], 'stroke-width': 2, 'stroke-dasharray': '4 3' }),
      svgEl('line', { x1: last[0], y1: 2, x2: last[0], y2: 52, stroke: 'var(--ink-3)', 'stroke-width': 0.6, 'stroke-dasharray': '2 2' }), svgEl('text', { x: last[0] + 3, y: 10, class: 'pr-now' }, 'now'));
  }
  return svg;
}

function testLine(t) {
  if (!t) return 'Not tested';
  if (!t.enough) return `Not tested: needs about ${(MIN_WINDOWS + HORIZON + 7) * WINDOW} messages`;
  return t.better ? `Tested: ${pctText(t.accuracy)} right (a plain guess: ${pctText(t.baseline)})` : `Tested: ${pctText(t.accuracy)} right, no better than a plain guess (${pctText(t.baseline)})`;
}

function card(card, P) {
  const f = P.forecast[card], t = P.tests[card], tone = P.tones[card], [bg, fg] = TONE[tone];
  const pill = h('span', { class: 'pr-pill' }, P.labels[card]); pill.style.setProperty('background', bg); pill.style.setProperty('color', fg);
  const ai = AI.reasons && AI.reasons.filter((r) => r.card === card);
  const reasons = [...(P.reasons[card] || []), ...(ai || []).map((r) => `${r.text} (message${r.messages.length > 1 ? 's' : ''} ${r.messages.join(', ')})`)];
  const why = h('details', { class: 'pr-why' }, h('summary', null, 'Why and how sure'),
    reasons.length ? h('ul', null, reasons.map((x) => h('li', null, x))) : null,
    f ? h('p', { class: 'small muted' }, `Range: ${pctText(f.lo)} to ${pctText(f.hi)} (90% sure the true chance is inside). ${P.windows} windows of ${WINDOW} messages were read.`) : null,
    t && t.enough ? h('p', { class: 'small muted' }, `${t.tests} tests on this chat. Brier score ${t.brier.toFixed(2)} (lower is better).`) : null,
    card === 'escalation' && P.sens ? h('p', { class: 'small muted' }, `If the weights were half or double: ${pctText(P.sens.escalation.lo)} to ${pctText(P.sens.escalation.hi)}.`) : null,
    card === 'escalation' && P.held && P.held.length ? h('p', { class: 'small muted' }, 'A quiet High Risk reading never means safe.') : null);
  return h('section', { class: 'esc-card pr-card', 'data-card': card, 'aria-label': CARD_NAMES[card] },
    h('div', { class: 'pr-head' }, h('span', { class: 'pr-ico', 'aria-hidden': 'true' }, icon(ICON[card])), h('h2', null, CARD_NAMES[card]), pill),
    f ? h('p', { class: 'pr-big' }, pctText(f.p), h('span', null, ` (${pctText(f.lo)} to ${pctText(f.hi)})`)) : h('p', { class: 'pr-big' }, '–', h('span', null, ' not enough data')),
    f ? chart(card, P) : null, h('p', { class: 'small muted pr-test' }, testLine(t)), why);
}

function compare(ctx, org) {
  const recs = RECORDS.filter((r) => r.result && (r.org || '') === org.id);
  if (!recs.length && S.result && S.result.demo) recs.push({ id: 'demo', name: 'Demo chat', file: 'Demo chat', result: S.result });
  if (!recs.length) return note('There are no analysed chats for this organization yet.');
  if (!view.picks) view.picks = new Set(recs.map((r) => r.id));
  const picked = recs.filter((r) => view.picks.has(r.id));
  const sel = h('div', { class: 'pr-sel', role: 'group', 'aria-label': 'Chats to compare' }, recs.map((r) => { const id = nextId('prc'); return h('label', { class: 'check', for: id }, h('input', { type: 'checkbox', id, checked: view.picks.has(r.id), on: { change: (e) => { if (e.target.checked) view.picks.add(r.id); else view.picks.delete(r.id); ctx.repaint(); } } }), h('span', null, r.name || r.file)); }));
  const rows = picked.map((r) => {
    const P = run(viewOf(r));
    if (!P || P.tooShort) return h('tr', null, h('th', { scope: 'row' }, r.name || r.file), ...CARDS.map(() => h('td', null, h('span', { class: 'pr-cell na' }, 'n/a'))), h('td', null, P && P.tooShort ? 'too short' : 'not read yet'));
    return h('tr', null, h('th', { scope: 'row' }, r.name || r.file), ...CARDS.map((c) => { const f = P.forecast[c], e = h('span', { class: 'pr-cell', title: f ? `${pctText(f.lo)} to ${pctText(f.hi)}` : '' }, f ? pctText(f.p) : 'n/a'); e.style.setProperty('background', TONE_CELL[P.tones[c]]); if (P.tones[c] !== 'na') e.style.setProperty('color', '#2b1a12'); return h('td', null, e); }),
      h('td', null, P.tests.escalation && P.tests.escalation.enough ? pctText(P.tests.escalation.accuracy) : 'too short'));
  });
  return h('section', { class: 'esc-card', 'aria-label': 'Compare chats' }, sel,
    h('div', { class: 'pr-scroll' }, h('table', { class: 'pr-table' }, h('thead', null, h('tr', null, h('th', { scope: 'col' }, 'Chat'), ...CARDS.map((c) => h('th', { scope: 'col' }, CARD_NAMES[c])), h('th', { scope: 'col' }, 'Tested'))), h('tbody', null, rows))),
    h('p', { class: 'small muted' }, 'Red is worse, amber is mixed, green is better, for that row. The colour shows what the forecast means, not the size of the number.'),
    h('details', { class: 'pr-why' }, h('summary', null, 'How to read this'), h('p', null, `Each cell is a forecast for the next ${HORIZON * WINDOW} messages. Tested is how often the Escalation forecast was right when checked on that chat itself.`)));
}

function weightsBox(ctx) {
  const W = weights();
  return h('details', { class: 'pr-why pr-weights' }, h('summary', null, 'Weights'),
    h('p', { class: 'small muted' }, 'How much each signal counts in a window. These are judgement, not fitted numbers. Change one and every forecast follows.'),
    h('div', { class: 'pr-wgrid' }, Object.keys(DEFAULT_WEIGHTS).map((k) => { const id = nextId('prw'); return h('label', { for: id }, h('span', null, WEIGHT_NAMES[k]), h('input', { class: 'input', id, type: 'number', step: '0.1', min: '-3', max: '3', value: String(W[k]), on: { change: (e) => { const v = Number(e.target.value); W[k] = Number.isFinite(v) ? Math.max(-3, Math.min(3, v)) : DEFAULT_WEIGHTS[k]; ctx.repaint(); } } })); })),
    h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => { S.predWeights = { ...DEFAULT_WEIGHTS }; ctx.repaint(); } } }, 'Reset the weights'));
}

function aiBox(ctx, P) {
  if (!AI.opts && !AI.loading) { AI.loading = true; api.safetyAiOptions().then((o) => { AI.opts = o; AI.engine = o.claude && o.claude.available ? 'claude_cli' : 'ollama'; AI.model = AI.engine === 'claude_cli' ? o.claude.default : o.default || ''; }).catch(() => { AI.opts = { models: [] }; }).finally(() => { AI.loading = false; ctx.repaint(); }); }
  const o = AI.opts, cl = o && o.claude && o.claude.available ? o.claude : null, loc = (o && o.models) || [], body = [h('p', { class: 'small muted' }, 'The AI reads the recent messages and adds reasons. It never changes the numbers, and only reasons that point at real messages are kept.')];
  if (!S.jobId || S.result == null) body.push(h('p', { class: 'small muted' }, 'This result is not on the server any more, so the AI cannot read it.'));
  else if (!o) body.push(h('p', { class: 'small muted' }, 'Looking for an AI.'));
  else if (!cl && !loc.length) body.push(h('p', { class: 'small muted' }, 'Neither the Claude command nor a local Ollama model was found.'));
  else {
    const useC = !!cl && (AI.engine === 'claude_cli' || !loc.length), list = useC ? cl.models : loc;
    if (useC && AI.engine !== 'claude_cli') AI.engine = 'claude_cli'; if (!list.some((x) => x.id === AI.model)) AI.model = useC ? cl.default : o.default || (loc[0] && loc[0].id) || '';
    if (cl && loc.length) body.push(h('div', { class: 'sf-ai-row', role: 'group', 'aria-label': 'Which AI reads' }, [['claude_cli', 'Claude (your Claude login)'], ['ollama', 'On this computer (Ollama)']].map(([k, label]) => { const id = nextId('pre'); return h('label', { class: 'check', for: id }, h('input', { type: 'radio', name: 'pr-engine', id, checked: AI.engine === k, on: { change: () => { AI.engine = k; AI.model = ''; AI.error = ''; ctx.repaint(); } } }), h('span', null, label)); })));
    const sid = nextId('prm');
    body.push(h('div', { class: 'sf-ai-row' }, h('label', { for: sid, class: 'esc-step-label' }, 'Model'), h('select', { class: 'input', id: sid, on: { change: (e) => { AI.model = e.target.value; } } }, list.map((x) => h('option', { value: x.id, selected: x.id === AI.model }, x.label))),
      h('button', { class: 'btn btn-primary', type: 'button', 'data-ai-reasons': '', disabled: AI.state === 'running', on: { click: async () => {
        AI.error = ''; if (useC && !AI.consent) { AI.error = 'Tick the box first: the text goes to Anthropic.'; ctx.repaint(); return; }
        AI.state = 'running'; ctx.repaint();
        try { const fc = Object.fromEntries(CARDS.map((c) => [c, P.forecast[c] ? { p: P.forecast[c].p, label: P.labels[c] } : null])); const r = await api.predictReasons(S.jobId, { engine: useC ? 'claude_cli' : 'ollama', model: AI.model, consent: useC ? true : false, forecast: fc }); AI.reasons = r.reasons || []; AI.state = 'done'; } catch (e) { AI.state = 'idle'; AI.error = (e && e.message) || 'The AI could not add reasons.'; }
        ctx.repaint(); } } }, icon('sparkle'), AI.state === 'running' ? 'Reading' : AI.reasons ? 'Ask again' : 'Add AI reasons')));
    if (useC) body.push(h('label', { class: 'check', for: 'pr-consent' }, h('input', { type: 'checkbox', id: 'pr-consent', checked: AI.consent, on: { change: (e) => { AI.consent = e.target.checked; AI.error = ''; } } }), h('span', null, cl.consent_text)));
  }
  if (AI.error) body.push(h('p', { class: 'field-error', role: 'alert' }, AI.error));
  if (AI.reasons) body.push(h('p', { class: 'small muted' }, AI.reasons.length ? `${AI.reasons.length} reasons added. They show in "Why and how sure" on each card.` : 'The AI found no reason that points at a real message.'));
  return h('details', { class: 'pr-why pr-ai', open: AI.state !== 'idle' }, h('summary', null, icon('sparkle'), 'What the AI adds'), ...body);
}

export function viewPredictions(ctx) {
  const R = S.result, meta = { title: 'Predictions', lead: '', hidden: false }, org = activeOrgInfo();
  const lead = h('p', { class: 'esc-lead' }, `What the next ${HORIZON * WINDOW} messages may bring.`);
  if (R && !S.running) noteRecord(org.id);                                    // a result that arrived by another way is listed too (Compare needs it)
  const wrap = (...k) => ({ body: h('div', { class: 'esc-page pr-page' }, lead, ...k), hideFoot: true, eyebrow: 'Results', meta });
  if (!R) return wrap(note('There is no analysis in this visit yet. Run a chat to see predictions here.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('upload') } }, icon('upload'), 'Start an analysis')));
  const st = trackState(R, 'escalation', ctx);
  if (st === 'loading') return wrap(note('Reading the chat for predictions. This takes a moment.'));
  if (st === 'failed') return wrap(note('The chat could not be read for predictions.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => tryAgain(R, ctx) } }, icon('refresh'), 'Try again')));
  if (!R.escalation) return wrap(note('The Escalation track was not picked for this analysis. Pick it on the Focus step and run again.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('focus') } }, icon('target'), 'Pick tracks')));
  const P = run(R);
  const seg = h('div', { class: 'seg pr-seg no-print', role: 'group', 'aria-label': 'View' }, [['cards', 'Cards'], ['compare', 'Compare']].map(([k, label]) => h('button', { class: 'tab', type: 'button', 'aria-pressed': String(view.mode === k), on: { click: () => { view.mode = k; ctx.repaint(); } } }, label)));
  const info = h('button', { class: 'cf-info no-print', type: 'button', title: 'About predictive analytics', 'aria-label': 'About predictive analytics', on: { click: (e) => openHelp(e.currentTarget, 'predictive') } }, icon('info'));
  const chips = [h('span', { class: 'pr-chip' }, `Next ${HORIZON * WINDOW} messages`)];
  if (P && !P.tooShort) { chips.push(h('span', { class: 'pr-chip' }, `Based on ${P.total} messages`)); chips.push(h('span', { class: `pr-chip ${P.confidence === 'ok' ? '' : 'warn'}` }, P.confidence === 'ok' ? 'Enough to test' : P.confidence === 'low' ? 'Low confidence: a short chat' : 'Very low confidence: a very short chat')); }
  const top = h('div', { class: 'pr-top' }, seg, ...chips, info);
  const held = P && P.held && P.held.length ? h('p', { class: 'pr-held' }, icon('shield'), `${P.held.length} High Risk ${P.held.length === 1 ? 'match is' : 'matches are'} held for a person. A low forecast never means safe.`) : null;
  if (view.mode === 'compare') return wrap(top, compare(ctx, org), weightsBox(ctx));
  if (!P) return wrap(top, note('This chat could not be read for predictions.'));
  if (P.tooShort) return wrap(top, note(`This chat is too short to predict. It has ${P.total} messages and needs about ${P.needMessages}.`), held);
  return wrap(top, held, h('div', { class: 'pr-grid' }, CARDS.map((c) => card(c, P))), aiBox(ctx, P), weightsBox(ctx));
}
