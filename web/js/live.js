// Time estimates, the "the AI is still reading" wording, and the difference between the quick results and the final ones.
// No DOM in this file, so the node tests can load it.
import { joinAnd } from './types.js';

export const isPartial = (R) => !!R && R.stage === 'rules';

// The quick results carry a note that says "The AI is still reading". When the run is stopped or the AI fails, that is no longer true, so the note says what is true instead
// (the page and the file the person saves both use it).
const STILL_READING = /the ai is still reading/i;
export const UNFINISHED_NOTE = 'The AI did not finish, so these results come from word rules only.';
// The sentence under the Tracks block says the same while the first look is shown ("The AI is still reading, so this first look uses the word rules only. It will change."): it is one sentence of a paragraph, so only
// that sentence (and the "It will change." after it) goes, and the true one takes its place.
const settledTracksNote = (text) => [...String(text).split(/(?<=[.!?])\s+/).filter((s) => !STILL_READING.test(s) && !/^it will change\.?$/i.test(s.trim())), UNFINISHED_NOTE].join(' ');
export function settled(R) {
  const notes = R && R.summary && R.summary.notes;
  let out = R;
  if (Array.isArray(notes) && notes.some((n) => STILL_READING.test(String(n)))) out = { ...out, summary: { ...out.summary, notes: notes.map((n) => (STILL_READING.test(String(n)) ? UNFINISHED_NOTE : n)) } };
  if (R && typeof R.tracks_note === 'string' && STILL_READING.test(R.tracks_note)) out = { ...out, tracks_note: settledTracksNote(R.tracks_note) };
  return out;
}

/* ---------- Screening and In-depth ---------- */
// The AI always reads every message it is given, up to AI_CAP in one run. The two depths differ in what it does after the first read.
export const AI_CAP = 2000;
export const MODE_TEXT = {
  screening: { use: 'A precise first look at the whole chat.', does: 'Reads every message, then checks each flag once.' },
  in_depth: { use: 'A slower second look for decisions that matter.', does: 'Reads again with more context, then tries to prove each flag wrong.' },
};
export const MODE_LABEL = { screening: 'Screening', in_depth: 'In-depth' };
// An old server, an old chat suggestion or an old saved file says quick or thorough. They are the same two choices under their new names.
export const MODE_ALIAS = { quick: 'screening', thorough: 'in_depth' };
export const modeKey = (k) => MODE_ALIAS[k] || k;
export const cap = (s) => String(s || '').charAt(0).toUpperCase() + String(s || '').slice(1);
export const modeLabel = (k) => MODE_LABEL[modeKey(k)] || cap(String(k || '').replace(/_/g, ' '));
export const modesOf = (e) => (Array.isArray(e?.modes) ? e.modes.filter((m) => m && typeof m.key === 'string') : []);
export function defaultMode(e) {
  const ms = modesOf(e);
  return (ms.find((m) => modeKey(m.key) === 'screening') || ms[0] || {}).key || 'screening';
}
// The words on a depth card: what to use it for (the server's use_when), and what it does (the server's description, else ours).
export function modeText(m) {
  const own = MODE_TEXT[modeKey(m?.key)] || {};
  return { use: String(m?.use_when || own.use || ''), does: String(m?.description || own.does || '') };
}
// The most messages the AI reads in one run with this depth (the server says reads_up_to; an older one said max_messages).
export const modeReads = (m, fallback = AI_CAP) => (Number(m?.reads_up_to) > 0 ? Number(m.reads_up_to) : Number(m?.max_messages) > 0 ? Number(m.max_messages) : fallback);

// "less than a minute", "about 1 minute", "about 3 minutes", "about an hour", "more than an hour"
export function approx(sec) {
  const s = Math.max(0, Math.round(Number(sec) || 0));
  if (s < 45) return 'less than a minute';
  const m = Math.round(s / 60);
  if (m <= 1) return 'about 1 minute';
  if (m >= 90) return 'more than an hour';
  if (m >= 60) return 'about an hour';
  return `about ${m} minutes`;
}
// Seconds the AI needs for this many messages, from the server's number per 100 messages. null when it is not known.
// A mode may say the most messages the AI reads (max_messages): a longer chat then takes no longer than that.
// by_model (optional) has the number for each model, because a slower model takes longer: the number for the model that is picked comes first.
export function modeSeconds(mode, messages, model) {
  const own = mode?.by_model && model != null ? Number(mode.by_model[model]) : 0;
  const per = own > 0 ? own : Number(mode?.estimate_per_100_messages_seconds), cap = Number(mode?.max_messages);
  const n = cap > 0 ? Math.min(messages, cap) : messages;
  if (!(per > 0) || !(n > 0)) return null;
  return Math.max(5, Math.round((per * n) / 100));
}
// How far along the AI is, 0 to 100: the server's own overall percent when it has one, else the parts done of the parts there are.
export function progressPercent(p) {
  if (!p) return 0;
  const pct = typeof p.percent === 'number' && Number.isFinite(p.percent) ? p.percent : p.total ? (p.done / p.total) * 100 : 0;
  return Math.max(0, Math.min(100, Math.round(pct)));
}
// What one run costs in US dollars for this many messages read, from the points the server sends (cost_points: model -> [[messages, dollars] ...], read along a straight line). null when it is not known; 0 when it is free.
export function modeCost(mode, messages, model) {
  if (mode?.free) return 0;
  const pts = (mode?.cost_points && (mode.cost_points[model] || Object.values(mode.cost_points)[0])) || null;
  if (!pts || !(messages >= 0)) return null;
  for (let i = 1; i < pts.length; i++) {
    const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
    if (messages <= x1) return y0 + ((y1 - y0) * (Math.max(0, messages) - x0)) / (x1 - x0);
  }
  return pts[pts.length - 1][1];
}
// "free", "less than $0.01", "about $0.35", "about $12"
export function dollars(usd) {
  if (usd === null || usd === undefined || !Number.isFinite(usd)) return null;
  if (usd === 0) return 'free';
  if (usd < 0.01) return 'less than $0.01';
  return usd < 10 ? `about $${usd.toFixed(2)}` : `about $${Math.round(usd)}`;
}
export function engineSeconds(engine, modeKey, messages, model) {
  const ms = modesOf(engine);
  return modeSeconds(ms.find((m) => m.key === modeKey) || ms[0], messages, model);
}

/* ---------- the Tracks pass ---------- */
// With a track ticked and an AI engine chosen, the AI reads the messages once more for the tracks, `messages_per_call` at a time. The server works the extra out in server/ptb_app/estimate.py (track_reads, track_calls,
// track_call_seconds, track_chars) and sends its numbers in GET /api/options, engine_modes.tracks. An older server sends none, has no Tracks pass either, and then nothing is added here.
// Seconds: the extra calls run side by side like the others, so calls x the seconds of one call / calls at once x overhead (all from the server's numbers, so it is the server's sum).
// Price: the server sends no price per token, so the characters the pass sends (the instructions of each call, which grow with each ticked track, and each message) are priced like the characters of the depth's own
// first read, from the cost points of the depth (they follow the prices of the server). The answers of this pass are shorter than those of the first read, and an answer costs more than a question: that is `out`.
const FIRST_READ_CHARS = {            // estimate.py INPUT_CHARS: [messages read, characters sent by the first read of a run]; measured with a stand-in model that logs every prompt; the lines between the points are straight
  screening: [[0, 0], [100, 174856], [350, 495213], [1000, 1124224], [2000, 2240000]],
  in_depth: [[0, 0], [100, 349839], [350, 1059502], [1000, 2550573], [2000, 5100000]],
};
const CAN_READ = 0.95;                // estimate.py PLAYABLE: the share of the messages in scope the AI can choose from (cost points count messages in scope)
const FIRST_OUTPUT = 0.05;            // estimate.py OUTPUT_SHARE: the answers of the first read are about 5 percent of what is sent
const OUTPUT_PRICE = 6.5;             // an answer costs 5 (Anthropic) to 8 (OpenAI) times as much as the same amount of text sent
const lineAt = (pts, x) => {
  for (let i = 1; i < pts.length; i++) { const [x0, y0] = pts[i - 1], [x1, y1] = pts[i]; if (x <= x1) return y0 + ((y1 - y0) * (Math.max(0, x) - x0)) / (x1 - x0); }
  return pts[pts.length - 1][1];
};
// { calls, reads, seconds, usd } of the Tracks pass for `messages` messages in scope, `ticked` ticked tracks, an engine key and model, and the depth (a mode of the engine, for its cost points).
// `em` is engine_modes of GET /api/options. Everything is 0 with Word rules, with no track ticked, with no messages, or when the server sent no numbers.
// The pass reads with the stronger model of the engine, not with the model of the run (server: config.TRACKS_MODEL, sent in engine_modes.tracks.model as {engine: {weaker: stronger}}). A model that is not in the table, and a server that sends no
// table (an older one), keep the model of the run. The local engine has one number for every model.
// `chosen`: the model the person picked for the tracks (js/settings_core.js). It is used as it is: a weaker model than the run's is not lifted to the stronger one.
export const tracksModelOf = (em, key, model, chosen) => {
  if (chosen) return chosen;
  const t = em && em.tracks && em.tracks.model && em.tracks.model[key];
  return (t && typeof t === 'object' && t[model]) || model;
};
// The price of a million tokens, [questions, answers], of a model, from engine_modes.price (estimate.py PRICE_PER_MTOK). A model the table does not know is priced like the first (the weakest) one of the engine, as estimate.known_model does.
// null for an engine with no price (the local one) or from a server that sends none.
export function priceOf(em, key, model) {
  const t = em && em.price && em.price.usd_per_million_tokens && em.price.usd_per_million_tokens[key], ids = t && typeof t === 'object' ? Object.keys(t) : [];
  const p = ids.length ? t[ids.includes(model) ? model : ids[0]] : null;
  return Array.isArray(p) && p.length === 2 && p.every((x) => Number.isFinite(Number(x))) ? [Number(p[0]), Number(p[1])] : null;
}
// `empathy`: Empathy is one of the `ticked` tracks. A server with the Empathy pass (it sends engine_modes.empathy) reads Empathy in a pass of its own, so the calls and the characters of that pass come on top of those of the Tracks
// pass over the other ticked tracks (estimate.py: others, empathy_calls, empathy_chars, track_work). An older server sends no `empathy`, reads it with the others, and then the page counts one pass, as before.
export function trackPass(em, key, model, messages, ticked, mode, chosen, empathy = false) {
  const none = { calls: 0, reads: 0, seconds: 0, usd: 0 };
  const ep = empathy === true && em && em.empathy && typeof em.empathy === 'object' ? em.empathy : null;
  const t = em && em.tracks, k = Math.max(Math.floor(Number(ticked)), ep ? 1 : 0), n = Number(messages), per = Number(t && t.messages_per_call), tbl = t && t.seconds_per_call && t.seconds_per_call[key];
  if (key === 'rules' || !tbl || !(per > 0) || !(k > 0) || !(n > 0)) return none;
  const eng = (em.estimate && em.estimate.engines && em.estimate.engines[key]) || {}, most = Number(eng.reads_up_to) > 0 ? Number(eng.reads_up_to) : AI_CAP;
  const reads = Math.min(most, Math.ceil((Number(t.share_read) > 0 ? Number(t.share_read) : 0.97) * n)), pass = Math.ceil(reads / per), others = ep ? k - 1 : k;
  const calls = (others > 0 ? pass : 0) + (ep ? pass : 0);                                                 // the Tracks pass over the other tracks, and the Empathy pass
  const tm = tracksModelOf(em, key, model, chosen);
  const one = [tbl[tm], tbl.default, ...Object.values(tbl)].map(Number).find((x) => x > 0);          // the model that reads the tracks, else the engine's own one (Ollama has one for every model), else the first
  if (!one) return none;
  const parallel = Math.max(1, Number(eng.calls_at_once) || 1), overhead = Number(em.estimate && em.estimate.overhead) > 0 ? Number(em.estimate.overhead) : 1;
  const seconds = ((calls * one) / parallel) * overhead;
  let usd = 0;
  const pts = !mode || mode.free ? null : mode.cost_points && (mode.cost_points[tm] || mode.cost_points[model] || Object.values(mode.cost_points)[0]), table = FIRST_READ_CHARS[modeKey(mode && mode.key)];
  const c = t.chars || {}, ec = (ep && ep.chars) || {}, pr = em.price, pm = priceOf(em, key, tm) || priceOf(em, key, model), share = Number(pr && pr.output_share && pr.output_share.tracks);
  const sent = (others > 0 ? pass * (Number(c.base) + Number(c.per_track) * others) + reads * Number(c.per_message) : 0) + (ep ? pass * Number(ec.base) + reads * Number(ec.per_message) : 0);          // characters sent: the Tracks pass, and the Empathy pass
  if (mode && !mode.free && pm && Number(pr.chars_per_token) > 0 && share >= 0) {                                // the server sent its prices (engine_modes.price): the server's own sum, to the cent and below
    const exact = ((sent / Number(pr.chars_per_token)) * (pm[0] + share * pm[1])) / 1e6;
    if (Number.isFinite(exact)) usd = exact;
  } else if (pts && pts.length && table) {                                                                       // an older server: the price is worked out from the cost points of the depth (about 2 percent off)
    const [x, y] = pts[pts.length - 1], first = lineAt(table, Math.min(most, Math.ceil(CAN_READ * x))), out = Number(t.output_share) >= 0 ? Number(t.output_share) : 0.03;
    const price = (sent * (y / first) * (1 + out * OUTPUT_PRICE)) / (1 + FIRST_OUTPUT * OUTPUT_PRICE);
    if (y > 0 && first > 0 && Number.isFinite(price)) usd = price;
  }
  return { calls, reads, seconds, usd };
}

// The page's own copies of four numbers of the server's price sum (estimate.py: INPUT_CHARS, PLAYABLE, OUTPUT_SHARE, and the ratio of an answer's price to a question's). The server does not send them in GET /api/options, so web/tests/tracks_ui.mjs
// compares these with estimate.py and fails when they drift apart.
export const PRICE_COPIES = { FIRST_READ_CHARS, CAN_READ, FIRST_OUTPUT, OUTPUT_PRICE };

// The one short line under the title of the Tracks block: who read the tracks (result.tracks_read, from the server). null when the server sent none (an older one): the page then says nothing new.
// engineKey: the engine the run used. live: the AI is still reading, so the first look is on the screen.
// The line says what only it says, in few words. The AI line carries the caveat itself, so it is read at the top of the block and not only in the small sentence under the rows. The lines for the first look and for a stopped run do not repeat
// "the AI is still reading" and "the AI did not finish": the banner, the callout at the top and the sentence under the rows say it. The last sentence of the Word rules line is for the screen only: a printed report has no Engine step to go to,
// so results.js puts it in a span that the printed report hides.
export const TRACK_CHOOSE_AI = 'Choose an AI engine for a fuller reading.';
// The label on the right of a track's name. The server's `direction` gives the first four; a track in which no message was found (and some were read) says "Not detected", never "nothing strong enough".
export const TRACK_DIRECTION = { rose: 'Went up', fell: 'Went down', steady: 'About the same', too_few: 'Too few to say', none: 'Not detected' };
export const trackDirKey = (t) => (t && Number(t.hits) === 0 && Number(t.read) > 0 ? 'none' : t?.direction);
// The label of a row. Word rules find little, so a row they read says who looked: "Not detected by word rules". (A row from an older server has no `source` and says "Not detected".)
export const trackDirLabel = (t) => { const k = trackDirKey(t); return k === 'none' && t && t.source === 'rules' ? 'Not detected by word rules' : TRACK_DIRECTION[k] || ''; };
export function trackSource(tr, { engineKey, live } = {}) {
  if (!tr || typeof tr !== 'object') return null;
  const n = (x) => (Number.isFinite(Number(x)) ? Number(x) : null), read = n(tr.read), of = n(tr.of), left = Math.max(0, n(tr.left_out) || 0);
  if (tr.by === 'ai') {
    // `of` counts every message that could be read, `left_out` those the AI was not given (a chat longer than it reads in one run). When a part failed, the sentence under the rows counts the messages the AI was given (of minus left_out),
    // so the line gives that total too: two totals in one block would be two answers to one question. With no failure the whole count is more telling ("2,000 of 3,000").
    const given = of === null ? null : of - left, total = given !== null && read !== null && read < given ? given : of;
    const by = typeof tr.model_label === 'string' && tr.model_label.trim() ? ` (${tr.model_label.trim().slice(0, 40)})` : '';          // the model that read them: the stronger model of the engine
    return `${read !== null && total !== null && read < total ? `Read by the AI${by}: ${read.toLocaleString()} of ${total.toLocaleString()} messages` : `Read by the AI${by}`}. It can be wrong.`;
  }
  if (tr.by !== 'rules') return null;
  if (tr.stage === 'partial') return live ? 'First look with word rules.' : 'Word rules only.';
  return engineKey === 'rules' ? `Word rules only. They find little. ${TRACK_CHOOSE_AI}` : 'Word rules only. The AI could not read this.';
}

/* ---------- how long is left ---------- */
// job: { estimate (seconds, from the server or from the Engine step), startedAt (ms), progress: {done, total, eta_seconds?} }
// Returns seconds left, a negative number when it runs late, or null when nobody knows.
// The server's own number (progress.eta_seconds) comes first when it has one.
export function remainingSeconds(job, now = Date.now()) {
  if (!job) return null;
  const eta = job.progress && job.progress.eta_seconds;
  if (typeof eta === 'number' && Number.isFinite(eta) && eta >= 0) return eta;
  const spent = Number.isFinite(job.startedAt) ? Math.max(0, (now - job.startedAt) / 1000) : 0;
  const est = Number(job.estimate) > 0 ? Number(job.estimate) : 0;
  if (est && est - spent > 5) return est - spent;
  const p = job.progress;
  if (p && p.total > 1 && p.done > 0 && p.done < p.total && spent > 3) return (spent / p.done) * (p.total - p.done);
  return est ? est - spent : null;
}
// How far along the run is, 0 to 1: the parts done when the server says (that is the direct measure), else the share of the estimated time that has passed. null when nobody knows.
export function runShare(job, now = Date.now()) {
  if (!job) return null;
  const p = job.progress;
  if (p && (typeof p.percent === 'number' || p.total > 0)) return progressPercent(p) / 100;
  const est = Number(job.estimate) > 0 ? Number(job.estimate) : 0;
  if (!est) return null;
  const spent = Number.isFinite(job.startedAt) ? Math.max(0, (now - job.startedAt) / 1000) : 0;
  return Math.min(1, spent / est);
}
// "The AI is nearly done." is said only when the run really is nearly done: a short time left is not enough when the AI has not started (0 of 3).
export const NEARLY = 0.6;
export function waitText(sec, share) {
  if (sec == null) return 'Results will get better soon.';
  if (sec < -5) return 'This is taking a little longer than planned.';
  if (sec <= 15 && share != null && share >= NEARLY) return 'The AI is nearly done.';
  return `Results will get better in ${approx(sec)}.`;
}

/* ---------- what changed between the quick results and the final ones ---------- */
const arr = (x) => (Array.isArray(x) ? x : []);
const spanOf = (p) => {
  const a = p?.span?.from_n, b = p?.span?.to_n;
  if (a != null && b != null) return [a, b];
  const ns = arr(p?.mechanism?.steps).map((s) => s.n).filter((n) => n != null);
  return ns.length ? [Math.min(...ns), Math.max(...ns)] : null;
};
const overlaps = (x, y) => !!x && !!y && x[0] <= y[1] && y[0] <= x[1];
export const hintSig = (x) => `${x?.category_id ?? ''}|${arr(x?.evidence).map((e) => e.n).join(',')}`;
const flagState = (f) => `${f?.risk?.level}|${f?.confidence?.band}`;

// The Tracks (a track ticked on the Focus step) are read by the word rules in the first look and with the AI's marks in the final result, so the swap can change them more than anything else. The views at a level (lens.js, viewAt) do not
// hold them, so this takes the two whole results (finishRun does that): { tracksChanged: how many tracks read differently, tracksByAi: they are now read by the AI and were not }. Nothing changed when no track is ticked, and from a server
// that sends no `tracks_read` or no `source` (an older one) a track only counts as changed when its numbers differ.
export function diffTracks(prev, next) {
  const was = new Map(arr(prev?.tracks).map((t) => [t.key, t]));
  const tracksChanged = arr(next?.tracks).filter((t) => { const o = was.get(t.key); return !o || o.source !== t.source || o.hits !== t.hits || o.read !== t.read; }).length;
  return { tracksChanged, tracksByAi: next?.tracks_read?.by === 'ai' && prev?.tracks_read?.by !== 'ai' };
}

export function diffResults(prev, next) {
  const d = { hintsAdded: 0, patternsAdded: 0, patternsBacked: 0, flagsAdded: 0, flagsRemoved: 0, flagsChanged: 0, flagsLater: 0, patternsLater: 0,
    idMap: {}, newPatterns: [], newHints: [], newFlags: [], changedFlags: [], ...diffTracks(prev, next) };
  const had = new Set(arr(prev?.hints).map(hintSig));
  for (const x of arr(next?.hints)) { const s = hintSig(x); if (!had.has(s)) { d.hintsAdded++; d.newHints.push(s); } }

  // The same pattern is the same kind with messages that overlap. Its number may change, so we keep a map from the old id to the new one.
  const free = arr(prev?.patterns).slice();
  for (const np of arr(next?.patterns)) {
    const at = free.findIndex((op) => op.key === np.key && overlaps(spanOf(op), spanOf(np)));
    if (at < 0) { d.patternsAdded++; d.newPatterns.push(np.id); continue; }
    const [op] = free.splice(at, 1);
    d.idMap[op.id] = np.id;
    if (op.source === 'rules' && np.source && np.source !== 'rules') d.patternsBacked++;
  }
  // Not in the list of this level any more is not the same as gone: a check can move a finding to a later level, and then the result still holds it (candidates) and the meter shows it.
  const shownIds = new Set(arr(next?.patterns).map((p) => p.id));
  const later = arr(next?.candidates?.patterns).filter((p) => !shownIds.has(p.id));
  for (const op of free) {
    const at = later.findIndex((np) => np.key === op.key && overlaps(spanOf(op), spanOf(np)));
    if (at >= 0) { later.splice(at, 1); d.patternsLater++; }
  }

  const old = new Map(arr(prev?.flags).filter((f) => f.key != null).map((f) => [f.key, f]));
  for (const f of arr(next?.flags).filter((x) => x.key != null)) {
    const o = old.get(f.key);
    if (!o) { d.flagsAdded++; d.newFlags.push(f.key); continue; }
    old.delete(f.key);
    if (flagState(o) !== flagState(f)) { d.flagsChanged++; d.changedFlags.push(f.key); }
  }
  const stays = new Set(arr(next?.candidates?.flags).map((f) => f.key));
  for (const k of old.keys()) { if (stays.has(k)) d.flagsLater++; else d.flagsRemoved++; }
  return d;
}

const count = (n, one, many) => `${n.toLocaleString()} ${n === 1 ? one : many}`;
// "3 new hints and 2 patterns were added."
export function describeChange(d) {
  const added = [];
  if (d.hintsAdded) added.push(count(d.hintsAdded, 'new hint', 'new hints'));
  if (d.patternsAdded) added.push(count(d.patternsAdded, 'pattern', 'patterns'));
  if (d.flagsAdded) added.push(count(d.flagsAdded, 'flag', 'flags'));
  const out = [];
  if (added.length) out.push(`${joinAnd(added)} ${added.length > 1 || d.hintsAdded + d.patternsAdded + d.flagsAdded > 1 ? 'were' : 'was'} added.`);
  if (d.patternsBacked) out.push(`${d.patternsBacked === 1 ? '1 pattern is' : `${d.patternsBacked.toLocaleString()} patterns are`} now backed by the AI too.`);
  if (d.flagsChanged) out.push(`${d.flagsChanged === 1 ? '1 flag was' : `${d.flagsChanged.toLocaleString()} flags were`} changed.`);
  if (d.flagsRemoved) out.push(`${d.flagsRemoved === 1 ? '1 flag was' : `${d.flagsRemoved.toLocaleString()} flags were`} removed.`);
  const moved = [];
  if (d.flagsLater) moved.push(count(d.flagsLater, 'flag', 'flags'));
  if (d.patternsLater) moved.push(count(d.patternsLater, 'pattern', 'patterns'));
  if (moved.length) out.push(`${joinAnd(moved)} moved to a higher level. Move the meter to see ${(d.flagsLater || 0) + (d.patternsLater || 0) === 1 ? 'it' : 'them'}.`);
  // The Tracks come last, so the toast (it shows the first sentence) and the sentences above keep their order. With a sentence about them, "found nothing new, so your results stay the same" is never said.
  if (d.tracksByAi) out.push('The tracks are now read by the AI.');
  else if (d.tracksChanged) out.push(`${d.tracksChanged === 1 ? '1 track was' : `${Number(d.tracksChanged).toLocaleString()} tracks were`} changed.`);
  return out.length ? out.join(' ') : 'The AI found nothing new, so your results stay the same.';
}

// What the page keeps after the swap: the sentence, and which cards get a "New" tag.
export function changeFrom(d) {
  return { text: describeChange(d), hintsAdded: d.hintsAdded, patternsAdded: d.patternsAdded,
    patterns: new Set(d.newPatterns), hints: new Set(d.newHints), flags: new Set(d.newFlags), changedFlags: new Set(d.changedFlags), idMap: d.idMap };
}

// "Fastest", "Best", "Balanced" for a list of choices, each { id, sec, usd } (null when not known). Fastest: the shortest time. Best: the dearest, the biggest model (a bigger model reads more carefully; nothing is proven).
// Balanced: of the rest, the one in the middle on price. With only one choice, or no figures, none gets a word.
export function recommend(list) {
  const L = list.filter((x) => x && Number.isFinite(x.sec) && Number.isFinite(x.usd));
  const out = new Map();
  if (L.length < 2) return out;
  const fast = [...L].sort((a, b) => a.sec - b.sec || a.usd - b.usd)[0];
  out.set(fast.id, 'Fastest');
  const rest = L.filter((x) => x !== fast);
  const best = [...rest].sort((a, b) => b.usd - a.usd || b.sec - a.sec)[0];
  if (best && (best.usd > fast.usd || best.sec > fast.sec)) out.set(best.id, 'Best');
  const mid = rest.filter((x) => x !== best).sort((a, b) => a.usd - b.usd);
  if (mid.length) out.set(mid[Math.floor((mid.length - 1) / 2)].id, 'Balanced');
  return out;
}
