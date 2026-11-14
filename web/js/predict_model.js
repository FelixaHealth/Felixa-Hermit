// Predictive analytics: a Bayesian forecast of the next 20 messages from what the chat has already shown. Pure: no DOM, nothing stored, nothing sent anywhere.
// The chat is cut into windows of 5 messages. Each window gets a weighted score from the Escalation, Conflict, Empathy and High Risk readings, and a level (0 calm to 3 conflict).
// Escalation: Dirichlet-multinomial transitions between levels, forecast by simulating the next 4 windows. Conflict, Healthy talk and Empathy: Beta rates that count recent windows more.
// Every forecast carries a 90% range, and is tested on the chat itself (rolling origin) against the best simple guess. The weights are judgement until there is labelled data.
// A forecast is a probability, never a promise, and a quiet High Risk reading never means "safe".
import { TYPE_OF } from './conflict_kinds.js';

export const WINDOW = 5, HORIZON = 4, MIN_WINDOWS = 4, MIN_TESTS = 8, DISCOUNT = 0.9, DRAWS = 600;
export const DEFAULT_WEIGHTS = { level: 1.0, pushback: 0.6, incidents: 0.8, repair: -0.7, empathy: -0.5 };
export const WEIGHT_NAMES = { level: 'Escalation level (0 to 3)', pushback: 'Disagreement and pushback', incidents: 'Conflict incidents', repair: 'Calming and repair', empathy: 'Empathy rate' };
export const LEVEL_CUTS = [0.5, 1.5, 2.5];                                    // score below 0.5 = level 0, below 1.5 = 1, below 2.5 = 2, else 3
export const PRIOR = { stay: 1.8, move: 0.3 };                                // Dirichlet prior of a transition: 0.3 for each level, 1.8 for staying (0.3 + 1.5)
export const CARDS = ['escalation', 'conflict', 'empathy', 'healthy'];
export const CARD_NAMES = { escalation: 'Escalation', conflict: 'Conflict', empathy: 'Empathy', healthy: 'Healthy talk' };

const num = (v) => Number(v) || 0;
const STAGE_IDX = { S0: 0, S1: 1, S2: 2, S3: 3, S4: 4 };
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

// ---- a small seeded random source and the two draws the model needs ------------------------------------------------------------------------------------------------------------------------
function rng(seed) { let a = (seed >>> 0) || 1; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function normal(r) { let u = 0, v = 0; while (!u) u = r(); while (!v) v = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
function gamma(r, k) {                                                         // Marsaglia and Tsang; k < 1 by the usual boost
  if (k < 1) return gamma(r, k + 1) * Math.pow(r() || 1e-12, 1 / k);
  const d = k - 1 / 3, c = 1 / Math.sqrt(9 * d);
  for (;;) { let x, v; do { x = normal(r); v = 1 + c * x; } while (v <= 0); v = v * v * v; const u = r(); if (u < 1 - 0.0331 * x ** 4 || Math.log(u) < 0.5 * x * x + d * (1 - v + Math.log(v))) return d * v; }
}
const beta = (r, a, b) => { const x = gamma(r, a), y = gamma(r, b); return x / (x + y); };
function dirichlet(r, alpha) { const g = alpha.map((a) => gamma(r, a)), s = g.reduce((x, y) => x + y, 0); return g.map((x) => x / s); }
const pct = (xs, q) => { const s = [...xs].sort((a, b) => a - b); return s[clamp(Math.round(q * (s.length - 1)), 0, s.length - 1)]; };
const mean = (xs) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 0);

// ---- the windows -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
export function windowsOf(R, W = DEFAULT_WEIGHTS) {
  const E = R && R.escalation; if (!E || !Array.isArray(E.episodes)) return null;
  const events = Array.isArray(E.events) ? E.events : [], total = Math.max(num(E.summary && E.summary.messages), num(R.summary && R.summary.messages_in_scope), ...events.map((e) => num(e.n)), 1);
  const K = Math.floor(total / WINDOW); if (K < 1) return { windows: [], total };
  const levelAt = new Map(), stageAt = new Map();
  for (const ep of E.episodes) { for (const x of (ep.deescalation && ep.deescalation.levels) || []) levelAt.set(x.n, num(x.level)); for (const x of ep.stage_timeline || []) stageAt.set(x.n, STAGE_IDX[x.stage] || 0); }
  const starts = new Set((E.escalation_starts || []).map((x) => num(x.n)));
  const cm = ((R.conflict && R.conflict.matches) || []).filter((m) => m.valence === 'risk' && TYPE_OF[m.detector]);
  const cmN = new Set(cm.flatMap((m) => m.messages || []).map(num));
  const held = new Set((((R.safety && R.safety.held) || []).map((x) => num(x.n))));
  const emp = ((R.tracks || []).find((t) => t.key === 'empathy') || {}).series || [];
  const wins = [];
  for (let i = 0; i < K; i++) {
    const from = i * WINDOW + 1, to = i === K - 1 ? total : (i + 1) * WINDOW, inW = (n) => n >= from && n <= to;
    let level = 0, pushback = 0, repair = 0;
    for (const e of events) {
      if (!inW(e.n)) continue;
      if (e.kind === 'repair') { repair++; continue; }
      if (e.kind === 'boundary') pushback++;
      const lv = levelAt.has(e.n) ? levelAt.get(e.n) : num(e.intensity), si = stageAt.get(e.n) || 0;
      level = Math.max(level, clamp(e.kind === 'harm' && si >= 3 ? Math.max(lv, si) : lv, 0, 3));
    }
    const incidents = Math.min(3, [...cmN].filter(inW).length + [...starts].filter(inW).length);
    let hits = 0, read = 0;
    for (const b of emp) { const lo = Math.max(from, num(b.from_n)), hi = Math.min(to, num(b.to_n)), size = Math.max(1, num(b.to_n) - num(b.from_n) + 1); if (hi >= lo && num(b.read) > 0) { const f = (hi - lo + 1) / size; hits += num(b.hits) * f; read += num(b.read) * f; } }
    const high = [...held].some(inW), rate = read > 0 ? hits / read : null;
    wins.push({ i, from, to, level, pushback, repair, incidents, empHits: hits, empRead: read, empathy: rate, high });
  }
  return { windows: wins, total, held: [...held].sort((a, b) => a - b) };
}
export function scored(wins, W = DEFAULT_WEIGHTS) {
  return wins.map((w) => {
    const x = Math.max(0, w.level * W.level + w.pushback * W.pushback + w.incidents * W.incidents + w.repair * W.repair + (w.empathy == null ? 0 : Math.min(1, w.empathy * 4) * W.empathy));
    const state = w.high ? 3 : x < LEVEL_CUTS[0] ? 0 : x < LEVEL_CUTS[1] ? 1 : x < LEVEL_CUTS[2] ? 2 : 3;
    return { ...w, x, state, healthy: state <= 1 && !w.high, incident: w.incidents > 0 };
  });
}

// ---- the four models, each fitted on the first t windows ---------------------------------------------------------------------------------------------------------------------------------------
function counts(states) { const n = Array.from({ length: 4 }, () => [0, 0, 0, 0]); for (let t = 1; t < states.length; t++) n[states[t - 1]][states[t]]++; return n; }
function hitProb(P, c, H) {                                                     // the chance to go above level c within H windows (at the top: to be at the top after H)
  if (c >= 3) { let v = [0, 0, 0, 1]; for (let h = 0; h < H; h++) { const w = [0, 0, 0, 0]; for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) w[j] += v[i] * P[i][j]; v = w; } return v[3]; }
  let v = Array(4).fill(0); v[c] = 1; let hit = 0;
  for (let h = 0; h < H; h++) { const w = [0, 0, 0, 0]; for (let i = 0; i <= c; i++) for (let j = 0; j < 4; j++) { const m = v[i] * P[i][j]; if (j > c) hit += m; else w[j] += m; } v = w; }
  return hit;
}
function endState(P, c, H) { let v = [0, 0, 0, 0]; v[c] = 1; for (let h = 0; h < H; h++) { const w = [0, 0, 0, 0]; for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) w[j] += v[i] * P[i][j]; v = w; } return v[1] + 2 * v[2] + 3 * v[3]; }
const disc = (xs) => xs.reduce((a, x, t) => a + x * Math.pow(DISCOUNT, xs.length - 1 - t), 0);
const binomTail = (th, n, k) => { let s = 0; for (let j = k; j <= n; j++) { let c = 1; for (let m = 0; m < j; m++) c = (c * (n - m)) / (m + 1); s += c * Math.pow(th, j) * Math.pow(1 - th, n - j); } return s; };

export function fit(sw, r, draws = DRAWS) {                                      // sw: scored windows (the first t). Returns the four forecasts, each { p, lo, hi } and the paths for the picture.
  const states = sw.map((w) => w.state), cur = states[states.length - 1], n = counts(states), H = HORIZON;
  const esc = [], escPath = [];
  for (let d = 0; d < draws; d++) {
    const P = n.map((row, i) => dirichlet(r, row.map((c, j) => c + (i === j ? PRIOR.stay : PRIOR.move))));
    esc.push(hitProb(P, cur, H)); escPath.push(endState(P, cur, H));
  }
  const inc = [], healthy = [], rates = { c: [], h: [] }, z = sw.map((w) => (w.incident ? 1 : 0)), hz = sw.map((w) => (w.healthy ? 1 : 0));
  const ca = 0.5 + disc(z), cb = 1 + disc(z.map((v) => 1 - v)), ha = 1 + disc(hz), hb = 1 + disc(hz.map((v) => 1 - v));
  for (let d = 0; d < draws; d++) { const th = beta(r, ca, cb); inc.push(1 - Math.pow(1 - th, H)); rates.c.push(th); const hh = beta(r, ha, hb); healthy.push(binomTail(hh, H, 3)); rates.h.push(hh); }
  const withEmp = sw.filter((w) => w.empRead > 0), half = Math.max(1, Math.floor(withEmp.length / 2));
  const hitsOf = (xs) => xs.map((w) => w.empHits), missOf = (xs) => xs.map((w) => Math.max(0, w.empRead - w.empHits));
  let emp = null, empRates = [];
  if (withEmp.length >= 2) {
    const ea = 1 + disc(hitsOf(withEmp)), eb = 1 + disc(missOf(withEmp)), first = withEmp.slice(0, half), ra = 1 + first.reduce((a, w) => a + w.empHits, 0), rb = 1 + first.reduce((a, w) => a + Math.max(0, w.empRead - w.empHits), 0);
    emp = [];
    for (let d = 0; d < Math.min(300, draws); d++) { const ref = beta(r, ra, rb); let up = 0; for (let k = 0; k < 24; k++) if (beta(r, ea, eb) >= ref) up++; emp.push(up / 24); empRates.push(beta(r, ea, eb)); }
  }
  const sum = (xs) => (xs ? { p: mean(xs), lo: pct(xs, 0.05), hi: pct(xs, 0.95) } : null);
  return { escalation: { ...sum(esc), current: cur, atTop: cur >= 3, expected: { mean: mean(escPath), lo: pct(escPath, 0.05), hi: pct(escPath, 0.95) } },
    conflict: { ...sum(inc), rate: { mean: mean(rates.c), lo: pct(rates.c, 0.05), hi: pct(rates.c, 0.95) } },
    empathy: emp ? { ...sum(emp), rate: { mean: mean(empRates), lo: pct(empRates, 0.05), hi: pct(empRates, 0.95) } } : null,
    healthy: { ...sum(healthy), rate: { mean: mean(rates.h), lo: pct(rates.h, 0.05), hi: pct(rates.h, 0.95) } } };
}

// ---- the test: cut the chat at every window from the 4th on, forecast the next 4, and look at what came --------------------------------------------------------------------------
function outcome(sw, t, card, ref) {
  const next = sw.slice(t, t + HORIZON); if (next.length < HORIZON) return null;
  if (card === 'escalation') { const c = sw[t - 1].state; return c >= 3 ? (next[HORIZON - 1].state >= 3 ? 1 : 0) : (next.some((w) => w.state > c) ? 1 : 0); }
  if (card === 'conflict') return next.some((w) => w.incident) ? 1 : 0;
  if (card === 'healthy') return next.filter((w) => w.healthy).length >= 3 ? 1 : 0;
  const rd = next.reduce((a, w) => a + w.empRead, 0); if (rd <= 0 || ref == null) return null;
  return next.reduce((a, w) => a + w.empHits, 0) / rd >= ref ? 1 : 0;
}
export function backtest(sw, seed = 7) {
  const out = {};
  for (const card of CARDS) {
    const rows = [];
    for (let t = MIN_WINDOWS; t + HORIZON <= sw.length; t++) {
      const head = sw.slice(0, t), f = fit(head, rng(seed + t * 31), 120)[card]; if (!f) continue;
      const wr = head.filter((w) => w.empRead > 0), hf = wr.slice(0, Math.max(1, Math.floor(wr.length / 2))), hr = hf.reduce((a, w) => a + w.empRead, 0);
      const ref = hr > 0 ? hf.reduce((a, w) => a + w.empHits, 0) / hr : null, o = outcome(sw, t, card, ref);
      if (o != null) rows.push({ p: f.p, o });
    }
    const n = rows.length;
    if (n < MIN_TESTS) { out[card] = { tests: n, enough: false }; continue; }
    const acc = rows.filter((x) => (x.p >= 0.5) === (x.o === 1)).length / n, yes = rows.filter((x) => x.o).length / n;
    out[card] = { tests: n, enough: true, accuracy: acc, baseline: Math.max(yes, 1 - yes), brier: mean(rows.map((x) => (x.p - x.o) ** 2)), better: acc > Math.max(yes, 1 - yes) + 0.02 };
  }
  return out;
}

// ---- words for the cards -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------
export function labelOf(card, f) {
  if (!f) return 'Not enough data';
  if (card === 'escalation') return f.atTop ? 'At the top level' : f.p >= 0.6 ? 'Likely to rise' : f.p >= 0.4 ? 'Could rise' : 'Less likely to rise';
  if (card === 'conflict') return f.p >= 0.6 ? 'Likely to repeat' : f.p >= 0.35 ? 'May repeat' : 'Less likely';
  return f.p >= 0.6 ? (card === 'empathy' ? 'Steady or better' : 'Likely healthy') : f.p >= 0.4 ? 'Mixed' : 'Weakening';
}
export const toneOf = (card, f) => { if (!f) return 'na'; const bad = card === 'escalation' || card === 'conflict'; const hi = f.p >= 0.6, lo = f.p < 0.4; return hi ? (bad ? 'worse' : 'better') : lo ? (bad ? 'better' : 'worse') : 'mixed'; };
export function reasonsOf(sw, held) {
  const out = { escalation: [], conflict: [], empathy: [], healthy: [] }, last = sw[sw.length - 1];
  let run = 0; for (let i = sw.length - 1; i >= 0 && sw[i].state >= 2; i--) run++;
  if (run >= 2) out.escalation.push(`${run} hostile windows in a row, ending at message ${last.to}.`);
  const lastRepair = [...sw].reverse().find((w) => w.repair > 0);
  out.escalation.push(lastRepair ? `The last calming message was in messages ${lastRepair.from} to ${lastRepair.to}.` : 'No calming message was found.');
  if (held && held.length) out.escalation.push(`High Risk matches are held at message ${held.slice(0, 3).join(', ')}${held.length > 3 ? ' and more' : ''}.`);
  const inc = sw.filter((w) => w.incident); if (inc.length) out.conflict.push(`${inc.length} of ${sw.length} windows held a conflict incident.`);
  let back = 0; for (let i = 1; i < sw.length; i++) if (sw[i].incident && !sw[i - 1].incident && sw.slice(0, i).some((w) => w.incident)) back++;
  if (back) out.conflict.push(`Conflict came back ${back} ${back === 1 ? 'time' : 'times'} after a quiet window.`);
  const er = sw.filter((w) => w.empRead > 0); if (er.length >= 2) { const h = Math.floor(er.length / 2), a = er.slice(0, h), b = er.slice(h), rate = (xs) => xs.reduce((s, w) => s + w.empHits, 0) / Math.max(1, xs.reduce((s, w) => s + w.empRead, 0)); out.empathy.push(`Empathy was in ${Math.round(rate(a) * 100)}% of messages early and ${Math.round(rate(b) * 100)}% later.`); }
  const hs = sw.filter((w) => w.healthy).length; out.healthy.push(`${hs} of ${sw.length} windows were calm, with no conflict.`);
  return out;
}

// ---- everything for one result ---------------------------------------------------------------------------------------------------------------------------------------------------------------------
export function predict(R, W = DEFAULT_WEIGHTS) {
  const base = windowsOf(R, W); if (!base) return null;
  const sw = scored(base.windows, W), n = sw.length;
  if (n < MIN_WINDOWS) return { tooShort: true, windows: n, total: base.total, needMessages: MIN_WINDOWS * WINDOW, held: base.held };
  const seed = (base.total * 7919 + n) >>> 0, f = fit(sw, rng(seed)), tests = backtest(sw, seed);
  const sens = {};                                                              // how far the escalation forecast moves when every weight but the level is halved or doubled
  const ps = [0.5, 1, 2].map((k) => { const W2 = { ...W }; for (const key of Object.keys(W2)) if (key !== 'level') W2[key] = W[key] * k; return fit(scored(base.windows, W2), rng(seed), 200).escalation.p; });
  sens.escalation = { lo: Math.min(...ps), hi: Math.max(...ps) };
  return { windows: n, total: base.total, sw, held: base.held, forecast: f, tests, sens, reasons: reasonsOf(sw, base.held), labels: Object.fromEntries(CARDS.map((c) => [c, labelOf(c, f[c])])), tones: Object.fromEntries(CARDS.map((c) => [c, toneOf(c, f[c])])), confidence: n >= 15 ? 'ok' : n >= 8 ? 'low' : 'very low' };
}
