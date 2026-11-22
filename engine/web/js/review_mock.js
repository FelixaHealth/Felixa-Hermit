// The fake review store for ?mock=1 (dev only). It lives in this page and writes nothing anywhere, so every review screen can be seen without a server.
// It answers the same routes as the server, in the same shapes: status, vocab, POST review, session, context, stats, list, guide, export, evaluate, delete.
// Extra switches (combine with &): reviews=N fills the store with N made-up reviews (reviews=12 is too few to teach, reviews=40 is enough),
// consent=1 starts with the consent already given, reviewsoff=1 turns the feature off like an older server, reviewfail=1 makes saving fail (reviewfail=2: the folder cannot be written, reviewfail=3: the file is busy, like the two codes of the server),
// reviewdamaged=1 is a review file that cannot be read (only Delete all works), nocontext=1 has no "messages before" route like an older server, noguide=1 has no guide route.
// No top-level use of location, so node can load this file for the tests.
import { DANGER_NOTE } from './wording.js';
import { MIN_TEACH, WEAK_MIN, DEFAULT_VOCAB, FALLBACK_GUIDE, ONLY_NOT_SURE, cautionFor, findItem, sessionTarget, itemRefOf, itemMessages, messageIndex, contextBefore, engineInfo } from './review_core.js';

export const VOCAB = DEFAULT_VOCAB;
const VERDICT_KEYS = ['right', 'partly', 'wrong', 'not_sure'];
const FOLDER = '/Users/you/PTB-app/data';
const ALLOWED = ['job_id', 'run_ref', 'item_type', 'item_key', 'item_ref', 'verdict', 'reasons', 'reviewer', 'consent', 'consent_keep'];
const CONSENT_TEXT = 'Keep my reviews on this computer so Felixa can learn from them. Only short masked quotes are kept. You can delete everything any time.';
const STATEMENT = 'Not proven. Small data. A few dozen reviews can teach a small AI only a little, and they can make it worse. Test any new model on the held-back file before you use it.';
const store = { ready: false, consent: false, reviews: [], nextId: 1, off: false, damaged: false, resultOf: null, exports: [], evals: new Map() };

const err = (status, code, message, extra) => { const e = new Error(message); e.code = code; e.status = status; e.data = { code, message, ...(extra || {}) }; return e; };
const reasonLabel = (verdict, code) => VOCAB.verdicts.find((v) => v.key === verdict)?.reasons.find((r) => r.code === code)?.label || code;
const BAD = 'That did not work. Check your choices and try again.';

// What the server keeps as the general key: the behaviour id of a flag, the pattern kind, the category of a hint.
export function storeKey(type, item) {
  if (type === 'flag') return { key: item.behaviour?.id || String(item.key), name: item.behaviour?.name || 'Flag' };
  if (type === 'pattern') return { key: item.key || String(item.id), name: item.name || 'Pattern' };
  return { key: item.category_key || item.category_id || 'hint', name: item.category_name || 'Hint' };
}
// Right agrees. Wrong and Partly right do not. Not sure, and Partly right because more context is needed, say nothing either way.
export function agreesFor(verdict, reasons) {
  if (verdict === 'right') return true;
  if (verdict === 'wrong') return false;
  if (verdict === 'partly') return (reasons || []).includes('needs_more_context') ? null : false;
  return null;
}
const AGREE_WORDS = { true: 'You and the engine agree.', false: 'You see it differently.' };
const agreementOf = (r) => ({ engine_level: r.engine_level ?? null, engine_confidence: r.engine_confidence ?? null, engine_band: r.engine_band ?? null, agrees: r.agrees, text: AGREE_WORDS[r.agrees] || '' });

/* ---------- the numbers: the same shape as GET /api/review/stats ---------- */
const counts = (list) => { const c = { right: 0, partly: 0, wrong: 0, not_sure: 0 }; for (const r of list) c[r.verdict]++; return { ...c, reviews: list.length, decided: c.right + c.partly + c.wrong }; };
const rates = (c) => ({ rate: c.decided ? +((c.right + 0.5 * c.partly) / c.decided).toFixed(3) : null, strict_rate: c.decided ? +(c.right / c.decided).toFixed(3) : null, decided: c.decided, caution: c.decided ? cautionFor(c.decided) : (c.reviews ? ONLY_NOT_SURE : 'no reviews yet') });
const bar = (c) => VERDICT_KEYS.map((v) => ({ verdict: v, count: c[v], share: c.reviews ? +(c[v] / c.reviews).toFixed(3) : 0 }));
export function computeStats(reviews, filter = {}) {
  const sel = reviews.filter((r) => (!filter.engine || r.engine.key === filter.engine) && (!filter.version || r.versions.engine === filter.version));
  const c = counts(sel), groups = new Map();
  for (const r of sel) { const k = `${r.item_type}:${r.item_key}`; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(r); }
  const by_key = [...groups.values()].map((g) => { const gc = counts(g), gr = rates(gc); return { item_type: g[0].item_type, key: g[0].item_key, name: g[0].name, ...gc, ...gr, bar: bar(gc), top_reasons: [], text: `${g[0].name}: ${gc.right} right, ${gc.partly} partly right, ${gc.wrong} wrong, ${gc.not_sure} not sure.` }; })
    .sort((a, b) => b.reviews - a.reviews || a.key.localeCompare(b.key));
  const reasons = (v) => { const rows = sel.filter((r) => r.verdict === v), m = new Map(); for (const r of rows) for (const code of r.reasons) m.set(code, (m.get(code) || 0) + 1); return [...m.entries()].sort((a, b) => b[1] - a[1]).map(([code, count]) => ({ code, label: reasonLabel(v, code), count, share: +(count / (rows.length || 1)).toFixed(3) })); };
  const eng = new Map(), ver = new Map();
  for (const r of reviews) { eng.set(r.engine.key, (eng.get(r.engine.key) || 0) + 1); const k = `${r.versions.engine}|${r.versions.cues}|${r.versions.risk}`; ver.set(k, (ver.get(k) || 0) + 1); }
  return {
    filter: { engine: filter.engine || null, model: null, version: filter.version || null, item_type: null },
    available: { engines: [...eng.entries()].sort().map(([key, count]) => ({ key, count })), models: [], versions: [...ver.entries()].sort().map(([k, count]) => { const [engine, cues, risk] = k.split('|'); return { engine, cues, risk, count }; }) },
    totals: { ...c, runs: new Set(sel.map((r) => r.job_id)).size, keys: by_key.length }, agreement: rates(c), by_key, wrong_reasons: reasons('wrong'), partly_reasons: reasons('partly'),
    thresholds: { trust: 10, weakest: WEAK_MIN },
    how: 'Right counts as 1, Partly right as a half and Wrong as 0. Not sure is left out. Agreement is that sum divided by the number of reviews that are not Not sure. It shows how often you agreed with the engine. It does not show that you or the engine are right.',
  };
}

/* ---------- made-up reviews (reviews=N) ---------- */
function excerptsOf(type, item) {
  const rows = type === 'pattern' ? (item.mechanism?.steps || []).map((s) => ({ who: s.who, text: s.excerpt })) : (item.evidence || []).map((e) => ({ who: e.who, text: e.text }));
  const labels = new Map();
  return rows.filter((r) => r.text).slice(0, 3).map((r) => { if (!labels.has(r.who)) labels.set(r.who, `P${labels.size + 1}`); return { who: labels.get(r.who), text: String(r.text).replace(/\s+/g, ' ').slice(0, 240) }; });
}
export function seedReviews(n, result) {
  let s = 20261030;
  const rnd = () => { s = (s * 1664525 + 1013904223) % 4294967296; return s / 4294967296; };
  const pool = [];
  for (const f of result?.flags || []) pool.push({ type: 'flag', ...storeKey('flag', f), ref: itemRefOf(result, 'flag', f), item: f });
  for (const p of result?.patterns || []) pool.push({ type: 'pattern', ...storeKey('pattern', p), ref: itemRefOf(result, 'pattern', p), item: p });
  for (const x of result?.hints || []) pool.push({ type: 'hint', ...storeKey('hint', x), ref: itemRefOf(result, 'hint', x), item: x });
  if (!pool.length) return [];
  const out = [];
  for (let i = 0; i < n; i++) {
    const it = pool[i % pool.length];
    const good = 0.3 + 0.55 * (((i % pool.length) * 37) % 10) / 10;           // some items are weaker than others
    const roll = rnd();
    const verdict = roll < good ? 'right' : roll < good + (1 - good) * 0.45 ? 'partly' : roll < 0.97 ? 'wrong' : 'not_sure';
    const list = VOCAB.verdicts.find((v) => v.key === verdict).reasons;
    const first = list[Math.floor(rnd() * list.length)].code;
    const reasons = rnd() < 0.3 ? [...new Set([first, list[Math.floor(rnd() * list.length)].code])] : [first];
    const info = engineInfo(it.type, it.item), day = 1 + (i % 12), date = `2026-10-${String(20 + (i % 9)).padStart(2, '0')}`;
    out.push({ id: i + 1, created_at: `${date}T10:00:00Z`, updated_at: `${date}T10:30:00Z`, job_id: `run-${day}`, run: `run-${day}`,
      item_type: it.type, item_key: it.key, item_ref: it.ref, name: it.name, verdict, reasons, reviewer: 'Me',
      engine: i % 3 === 0 ? { key: 'ollama', model: 'qwen2.5:7b', mode: 'quick' } : { key: 'rules', model: null, mode: null },
      versions: { app: '0.4.0', engine: i % 4 === 0 ? '0.3.0' : '0.4.0', cues: 'c1', risk: 'r1' },
      engine_level: info.level, engine_confidence: typeof info.conf === 'number' ? info.conf : null, engine_band: typeof info.conf === 'string' ? info.conf : null,
      excerpts: excerptsOf(it.type, it.item), context_before: [], agrees: agreesFor(verdict, reasons), saved: true });
  }
  return out;
}

/* ---------- the held-back part of an export: about 15 of every 100 runs, chosen by a one-way sum of the run's name ---------- */
export const heldOut = (run) => { let h = 0x811c9dc5; for (const ch of String(run)) { h ^= ch.charCodeAt(0); h = Math.imul(h, 0x01000193) >>> 0; } return h % 100 < 15; };

function ensureReady(q) {
  if (store.ready) return;
  store.ready = true;
  store.off = q.get('reviewsoff') === '1';
  store.consent = q.get('consent') === '1';
  store.damaged = q.get('reviewdamaged') === '1';             // like a review file that cannot be read: only Delete all works
}
// A result with every finding of the run: the plain lists hold only what the chosen level shows, `candidates` holds all of them (like the server, which looks an item up there).
const full = (R) => (R && R.candidates && typeof R.candidates === 'object' ? { ...R, flags: R.candidates.flags || R.flags, patterns: R.candidates.patterns || R.patterns, hints: R.candidates.hints || R.hints } : R);
// The result a review is about. In the page this is looked up among the results the mock built, final ones first (a test may hand one in).
async function resultsNow(inject) {
  if (inject) return [full(inject)];
  if (store.resultOf) return [full(await store.resultOf())].filter(Boolean);
  const m = await import('./mock.js');
  const all = m.builtResults ? m.builtResults().slice() : [m.currentResult()].filter(Boolean);
  return all.sort((a, b) => (b.stage === 'final') - (a.stage === 'final')).map(full);
}
const resultNow = async (inject) => (await resultsNow(inject))[0] || null;
// the result that holds this item (the first one that does)
async function resultWith(inject, type, key) {
  const all = await resultsNow(inject);
  return all.find((R) => sessionTarget(R, type, key)) || all[0] || null;
}
const keptOnly = (list) => list.filter((r) => r.saved);

export function resetMock() { Object.assign(store, { ready: false, consent: false, reviews: [], nextId: 1, off: false, damaged: false, resultOf: null, exports: [], evals: new Map() }); }
export function setResultSource(fn) { store.resultOf = fn; }

const teachNumbers = (kept) => {
  const usable = kept.filter((r) => r.verdict !== 'not_sure'), held = usable.filter((r) => heldOut(r.run));
  return { usable, held, made: usable.length - held.length };
};

/* ---------- the messages of one item, with the two before (GET /api/review/context) ---------- */
function contextFor(R, type, item) {
  const msgs = itemMessages(type, item), index = messageIndex(R);
  const rows = msgs.filter((m) => m.n !== null && m.n !== undefined && m.text);
  if (!rows.length) return [];
  let before = contextBefore(msgs, index, 2);
  if (before.length < 2) {                                                  // the sample results hold few neighbours, so the mock makes up the missing ones (clearly marked)
    const first = rows[0], other = (R.summary?.participants || ['Maya', 'Priya']).find((w) => w !== first.who) || 'Maya';
    const made = [{ n: Math.max(1, first.n - 2), who: other, text: 'Mock mode: this earlier message is made up, so you can see how the messages before a quote look.' }, { n: Math.max(1, first.n - 1), who: first.who, text: 'Mock mode: another made-up message, just before the quote.' }];
    before = [...before, ...made].filter((m, i, a) => a.findIndex((x) => x.n === m.n) === i).slice(-2);
  }
  return [...before.map((m) => ({ n: m.n, who: m.who, at: null, text: m.text, role: 'context', kind: 'text' })), ...rows.map((m) => ({ n: m.n, who: m.who, at: m.at || null, text: m.text, role: 'evidence', kind: 'text' }))];
}

/* ---------- evaluate against my reviews ---------- */
const ORDER = { not_shown: 0, partly: 1, shown: 2 }, AS_DECISION = { right: 'shown', partly: 'partly', wrong: 'not_shown' };
const points = (label, said) => 1 - Math.abs(ORDER[AS_DECISION[label]] - ORDER[said]) / 2;
function summary(method, engine, rows, total) {
  const said = (r) => (method === 'rules' ? (((r.id * 7) % 5) < 3 ? 'shown' : 'not_shown') : (((r.id * 3) % 7) < 4 ? 'shown' : (((r.id * 3) % 7) < 6 ? 'partly' : 'not_shown')));
  const rated = rows.filter((r) => method !== 'rules' || r.verdict !== 'partly');
  const pts = rated.reduce((a, r) => a + points(r.verdict, said(r)), 0), n = rated.length, then = rated.reduce((a, r) => a + { right: 1, partly: 0.5, wrong: 0 }[r.verdict], 0);
  const rate = n ? +(pts / n).toFixed(3) : null, thenRate = n ? +(then / n).toFixed(3) : null, caution = n >= 10 ? null : (n ? `only ${n} example${n === 1 ? '' : 's'}: too few to trust` : 'no examples');
  const who = method === 'rules' ? 'The word rules' : 'The AI', pct = (x) => `${Math.round(x * 100)} percent`;
  return { method, engine: { key: engine.key, model: engine.model || null }, state: 'done', examples: n, heldout: total, capped: false, skipped: method === 'rules' ? { needs_an_ai: rows.length - rated.length } : {},
    agreement: { rate, points: +pts.toFixed(2), scored: n, then_rate: thenRate, caution },
    text: n ? `${who} agree with you on ${pct(rate)} of ${n} held-back examples. When you reviewed, the engine agreed on ${pct(thenRate)} of the same ones.${caution ? ` (${caution})` : ''}` : `${who} could not be tested on any held-back example.`,
    how: "Your answer and the engine's answer are put on one line: not shown, partly, shown. The same answer scores 1, one step apart scores a half and opposite answers score 0. The engine only sees the short masked quotes here, not the whole chat, so use this to compare one version with another. It is not a score.",
    statement: 'Not proven. Small data. A few examples cannot show that an engine is good.' };
}
function evalView(e) {
  const ai = e.ai ? (e.polls >= 3 ? { state: 'done', engine: { key: e.ai.key, model: e.ai.model }, progress: { done: e.ai.total, total: e.ai.total }, result: summary('second_look', e.ai, e.rows, e.rows.length), error: null }
    : { state: 'running', engine: { key: e.ai.key, model: e.ai.model }, progress: { done: Math.min(e.ai.total - 1, e.polls * 8), total: e.ai.total }, result: null, error: null }) : null;
  return { id: e.id, state: ai && ai.state === 'running' ? 'running' : 'done', heldout: { examples: e.rows.length, runs: new Set(e.rows.map((r) => r.run)).size }, rules: e.rules, ai, statement: 'Not proven. Small data. A few examples cannot show that an engine is good.' };
}

// method, path (with its query), { json, result? (for tests), search? (the page's own query for tests) }
export async function reviewRequest(method, fullPath, { json, result, search } = {}) {
  const [path, qs = ''] = String(fullPath).split('?');
  const q = new URLSearchParams(qs);
  const pageQ = new URLSearchParams(search !== undefined ? search : (typeof location !== 'undefined' ? location.search : ''));
  if (!store.ready) {
    ensureReady(pageQ);
    const n = Math.max(0, Math.min(500, Math.floor(Number(pageQ.get('reviews')) || 0)));
    if (n) {
      store.consent = true;
      const base = await resultNow(result).catch(() => null) || await fetch('mock/result.json', { cache: 'no-store' }).then((r) => r.json()).catch(() => null);
      store.reviews = seedReviews(n, base);
      store.nextId = n + 1;
    }
  }
  const route = `${method} ${path}`, kept = keptOnly(store.reviews);

  if (route === 'GET /api/review/status') {
    if (store.off) return { enabled: false, consent_given: false, count: 0 };
    const file = `${FOLDER}/ptb_reviews.db`;
    return { enabled: true, consent_given: store.consent, count: kept.length, reviewer: 'Me', consent_text: CONSENT_TEXT, folder: FOLDER, file: 'ptb_reviews.db', path: file, exists: kept.length > 0,
      exports_folder: `${FOLDER}/exports`, storage_text: kept.length ? `Your reviews are kept in one file on this computer: ${file}. Only short masked quotes are kept. The file is not sent anywhere.` : `Nothing is saved yet. When you save a review, it goes into one file on this computer: ${file}. The file is not sent anywhere.`,
      min_to_teach: MIN_TEACH, problem: store.damaged ? 'The review file could not be used. You can remove it with Delete all my reviews.' : null };
  }
  if (store.off) throw err(404, 'not_found', 'Not found.');
  if (store.damaged && route !== 'DELETE /api/review' && route !== 'GET /api/review/vocab' && route !== 'GET /api/review/guide') throw err(500, 'review_file_unreadable', 'The review file could not be used. You can remove it with Delete all my reviews.');
  if (route === 'GET /api/review/vocab') {                                  // the real shape: the verdicts, then the reasons of each
    return { verdicts: VOCAB.verdicts.map((v, i) => ({ code: v.key, label: v.label, key: String(i + 1) })), reasons: Object.fromEntries(VOCAB.verdicts.map((v) => [v.key, v.reasons.map((r) => ({ ...r }))])), max_reasons: 3, item_types: ['flag', 'hint', 'pattern'] };
  }

  if (route === 'POST /api/review') {
    if (pageQ.get('reviewfail') === '1') throw err(500, 'review_file_unreadable', 'The review file could not be used. You can remove it with Delete all my reviews.');
    if (pageQ.get('reviewfail') === '2') throw err(500, 'review_folder_not_writable', 'Felixa cannot write in the reviews folder, so nothing was kept. Check the folder and the free space on the disk.');
    if (pageQ.get('reviewfail') === '3') throw err(503, 'review_file_busy', 'The review file is busy. Try again in a moment.');
    const b = json && typeof json === 'object' ? json : {};
    if (Object.keys(b).some((k) => !ALLOWED.includes(k))) throw err(422, 'invalid_request', BAD);
    const v = VOCAB.verdicts.find((x) => x.key === b.verdict);
    const reasons = Array.isArray(b.reasons) ? b.reasons : null;
    const run = b.job_id || b.run_ref;
    if (!v || !reasons || reasons.length > 3 || new Set(reasons).size !== reasons.length || reasons.some((c) => !v.reasons.some((r) => r.code === c))
      || !['flag', 'hint', 'pattern'].includes(b.item_type) || typeof run !== 'string' || !run || typeof b.item_key !== 'string' || !b.item_key
      || (b.reviewer !== undefined && (typeof b.reviewer !== 'string' || b.reviewer.length > 24)) || (b.consent_keep !== undefined && typeof b.consent_keep !== 'boolean') || (b.consent !== undefined && typeof b.consent !== 'boolean')) {
      throw err(422, 'invalid_request', BAD);
    }
    const R = await resultWith(result, b.item_type, b.item_ref || b.item_key).catch(() => null);
    if (!R) throw err(404, 'job_not_found', 'That result is gone. Please run the analysis again.');
    const ref = sessionTarget(R, b.item_type, b.item_ref || b.item_key), item = ref ? findItem(R, b.item_type, ref) : null;
    if (!item) throw err(404, 'item_not_found', 'Felixa could not find that item in the results.');
    const tick = b.consent === true || b.consent_keep === true;
    const info = engineInfo(b.item_type, item), sk = storeKey(b.item_type, item), used = R.summary?.engine_used || { key: 'rules' };
    const agrees = agreesFor(b.verdict, reasons);
    const answer = { ok: true, saved: false, id: null, created: false, verdict: b.verdict, reasons, item: { type: b.item_type, key: sk.key, ref, name: sk.name }, engine: { key: used.key, model: used.model || null, mode: used.mode || null },
      agreement: { engine_level: info.level, engine_confidence: typeof info.conf === 'number' ? info.conf : null, engine_band: typeof info.conf === 'string' ? info.conf : null, agrees, text: AGREE_WORDS[agrees] || '' } };
    if (!tick && !store.consent) return { ...answer, consent_given: false, count: kept.length };
    store.consent = true;
    const row = { id: store.nextId, created_at: new Date().toISOString(), updated_at: new Date().toISOString(), job_id: run, run, item_type: b.item_type, item_key: sk.key, item_ref: ref, name: sk.name, verdict: b.verdict, reasons: [...reasons],
      reviewer: b.reviewer || 'Me', engine: answer.engine, versions: { app: '0.4.0', engine: '0.4.0', cues: 'c1', risk: 'r1' }, engine_level: info.level, engine_confidence: answer.agreement.engine_confidence, engine_band: answer.agreement.engine_band,
      excerpts: excerptsOf(b.item_type, item), context_before: [], agrees, saved: true };
    const old = store.reviews.find((r) => r.run === run && r.item_type === row.item_type && r.item_ref === ref);
    if (old) { row.id = old.id; Object.assign(old, row, { created_at: old.created_at }); } else { store.reviews.push(row); store.nextId++; }
    return { ...answer, saved: true, id: row.id, created: !old, reviewer: row.reviewer, consent_given: true, count: keptOnly(store.reviews).length, kept: { quotes: row.excerpts.length, context: 0, withheld: 0 } };
  }
  if (route === 'GET /api/review/session') {
    const id = q.get('job_id') || '';
    const items = kept.filter((r) => r.run === id).map((r) => ({ id: r.id, item_type: r.item_type, item_key: r.item_key, item_ref: r.item_ref, verdict: r.verdict, reasons: r.reasons, reviewer: r.reviewer, updated_at: r.updated_at, agreement: agreementOf(r) }));
    return { job_id: id, count: items.length, items };
  }
  if (route === 'GET /api/review/context') {
    if (pageQ.get('nocontext') === '1') throw err(404, 'http_404', 'Not Found');
    const type = q.get('item_type'), R = await resultWith(result, type, q.get('item_ref') || q.get('item_key')).catch(() => null);
    if (!R) throw err(404, 'job_not_found', 'That result is gone. Please run the analysis again.');
    const ref = sessionTarget(R, type, q.get('item_ref') || q.get('item_key')), item = ref ? findItem(R, type, ref) : null;
    if (!item) throw err(404, 'item_not_found', 'Felixa could not find that item in the results.');
    const messages = contextFor(R, type, item);
    return { item: { type, key: storeKey(type, item).key, ref, name: storeKey(type, item).name }, messages, has_context: messages.some((m) => m.role === 'context') };
  }
  if (route === 'GET /api/review/stats') {
    const s = computeStats(kept, { engine: q.get('engine') || '', version: q.get('version') || '' }), t = teachNumbers(kept);
    return { ...s, consent_given: store.consent, count: kept.length, reviewer: 'Me',
      storage: { folder: FOLDER, file: 'ptb_reviews.db', path: `${FOLDER}/ptb_reviews.db`, exists: kept.length > 0, exports_folder: `${FOLDER}/exports`, text: `Your reviews are kept in one file on this computer: ${FOLDER}/ptb_reviews.db.` },
      teach: { have: t.made, need: MIN_TEACH, ready: t.made >= MIN_TEACH, text: t.made >= MIN_TEACH ? `You have ${t.made} usable reviews. That is enough to try teaching a small AI. It is still small data.` : `Too few reviews to teach anything yet: ${t.made} of ${MIN_TEACH}` },
      exports: store.exports.slice(0, 5) };
  }
  if (route === 'GET /api/review/list') {
    const limit = Math.max(1, Math.min(200, Number(q.get('limit')) || 50)), offset = Math.max(0, Number(q.get('offset')) || 0);
    const rows = [...kept].sort((a, b) => String(b.updated_at).localeCompare(String(a.updated_at)) || b.id - a.id);
    return { total: rows.length, limit, offset, reviews: rows.slice(offset, offset + limit).map((r) => ({ id: r.id, created_at: r.created_at, updated_at: r.updated_at, reviewer: r.reviewer, item_type: r.item_type, item_key: r.item_key, item_ref: r.item_ref,
      engine: r.engine, versions: r.versions, engine_level: r.engine_level, engine_confidence: r.engine_confidence, engine_band: r.engine_band, verdict: r.verdict, reasons: r.reasons, excerpts: r.excerpts, context_before: r.context_before, run: String(r.run).slice(0, 8), name: r.name, agreement: agreementOf(r) })) };
  }
  if (route === 'GET /api/review/guide') {
    if (pageQ.get('noguide') === '1') throw err(404, 'http_404', 'Not Found');
    return JSON.parse(JSON.stringify(FALLBACK_GUIDE));
  }
  if (route === 'GET /api/review/export' || route === 'POST /api/review/export') {
    const t = teachNumbers(kept);
    if (t.made < MIN_TEACH) throw err(422, 'too_few_reviews', `Too few reviews to teach anything yet: ${t.made} of ${MIN_TEACH}`, { have: t.made, need: MIN_TEACH });
    const stamp = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14).replace(/^(\d{8})/, '$1-'), folder = `${FOLDER}/exports/${stamp}`;
    const out = { ok: true, folder, name: stamp, files: ['train.jsonl', 'eval.jsonl', 'manifest.json', 'README.txt', 'Modelfile.example'], sizes: {},
      counts: { train: t.made, eval: t.held.length, skipped_not_sure: kept.length - t.usable.length, dropped_shared_quote: 0 },
      manifest: { created_at: new Date().toISOString(), format: 'ptb-review-teach-1', counts: { reviews: kept.length, train: t.made, eval: t.held.length },
        split: { rule: 'About 15 of every 100 chats are held back for testing. Each chat has a short one-way code, and the code decides, so the same chat is always on the same side. Held-back chats are never in the training file.', held_out_percent: 15, decided_by: 'run_hash', stable: true },
        contains: `Short quotes only (at most 240 characters each). The speakers are P1, P2 and so on. Felixa hides names, links, emails and phone numbers where it can see them. It can miss one. ${DANGER_NOTE} Pasted text and whole chats are left out. Look at the quotes before you share a file.`, statement: STATEMENT },          // letter for letter review_export.CONTAINS (audit wave 4, MC-02)
      text: `Made ${t.made} training examples and ${t.held.length} held-back examples. They are in a folder on this computer.`, statement: STATEMENT };
    store.exports.unshift({ name: stamp, folder, created_at: out.manifest.created_at, counts: { train: t.made, eval: t.held.length } });
    return out;
  }
  if (route === 'POST /api/review/evaluate') {
    const b = json && typeof json === 'object' ? json : {};
    if (Object.keys(b).some((k) => !['engine', 'consent'].includes(k)) || (b.engine && Object.keys(b.engine).some((k) => !['key', 'model'].includes(k)))) throw err(422, 'invalid_request', BAD);
    const ai = b.engine && b.engine.key !== 'rules' ? b.engine : null;
    if (ai && b.consent !== true) throw err(400, 'consent_required', `To test with an AI, tick the box that says it may read the short quotes. Names and contact details are hidden where Felixa can see them. It can miss one. ${ai.key === 'ollama' ? 'With the local AI they stay on this computer.' : 'With Claude the quotes are sent to Anthropic.'}`);          // review_routes.py, letter for letter
    const rows = teachNumbers(kept).held;
    if (!rows.length) throw err(422, 'no_heldout', 'No chats are held back yet, so there is nothing to test on. Review more chats first.');
    const id = `ev${store.evals.size + 1}`, e = { id, rows, polls: 0, rules: summary('rules', { key: 'rules' }, rows, rows.length), ai: ai ? { key: ai.key, model: ai.model || null, total: Math.min(40, rows.length) } : null };
    store.evals.set(id, e);
    return evalView(e);
  }
  const ev = /^GET \/api\/review\/evaluate\/([\w-]+)$/.exec(route);
  if (ev) {
    const e = store.evals.get(ev[1]);
    if (!e) throw err(404, 'not_found', 'Not found.');
    e.polls++;
    return evalView(e);
  }
  if (route === 'DELETE /api/review') { const n = store.reviews.length, x = store.exports.length; store.reviews = []; store.exports = []; store.evals.clear(); store.consent = false; store.damaged = false; return { ok: true, deleted: n, exports_deleted: x }; }       // like the server: the consent goes with the file
  const one = /^DELETE \/api\/review\/(\d+)$/.exec(route);
  if (one) {
    const at = store.reviews.findIndex((r) => r.id === Number(one[1]));
    if (at < 0) throw err(404, 'not_found', 'Not found.');
    store.reviews.splice(at, 1);
    return { ok: true };
  }
  throw err(404, 'not_found', `Mock has no route ${route}`);
}
