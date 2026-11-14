// The labelling step in Review, without the page: what a label file holds, how one is read back, and the counts (how often the Disagreement reading was right, false alarms and misses, how often two people agree, and how a later reading scores against the saved labels).
// A label file is JSON lines, one line for each exchange a person checked: message numbers, what the reader said, and the person's answers. It holds no words unless the person ticked the box for the marked words.
// A label says what the exchange really was (the stage, when the reading was wrong), and it is keyed by the exchange itself (`xkey`), so that the same labels can score a later version of the reading on the same chat.
// Everything here is plain functions on plain data (no page, no storage), so it can be tried without a browser (web/tests/label_model.mjs).

export const TASK = 'disagreement_exchange';
export const ANSWERS = ['right', 'wrong', 'not_sure'];
export const QUESTIONS = ['stance', 'said', 'stage'];
export const WAYS = { stance: ['too_many', 'too_few'], said: ['too_sharp', 'missed'], stage: ['too_high', 'too_low'] };
export const WAY_WORDS = { too_many: 'too many disagreements', too_few: 'too few disagreements', too_sharp: 'read as sharper than it was', missed: 'sharp messages missed', too_high: 'stage too high', too_low: 'stage too low' };
export const STAGES = ['S0', 'S1', 'S2', 'S3', 'S4'];
export const BANTER = ['strict', 'standard', 'relaxed'];                // the banter levels of the reading (contexts.py): a label says which one it was made at
export const MAX_LINES = 20000;
export const MAX_PEOPLE = 20;                 // names counted and compared: a file with hundreds of names would give thousands of pair tables
export const TRUST_MIN = 10;                   // fewer exchanges than this: too few to trust (the same number as in review_core.js)
const isStage = (s) => STAGES.includes(s);
const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
const plainObject = (o) => o !== null && typeof o === 'object' && !Array.isArray(o);

// A short hash of text (53 bits). It only has to tell one question from another, so two people who check the same exchange of the same chat get the same key.
function hash(text) {
  let h1 = 0xdeadbeef, h2 = 0x41c6ce57;
  for (let i = 0; i < text.length; i++) { const c = text.charCodeAt(i); h1 = Math.imul(h1 ^ c, 2654435761); h2 = Math.imul(h2 ^ c, 1597334677); }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(36);
}

const nsOf = (ex) => (ex && Array.isArray(ex.ns) ? ex.ns : []);                // a damaged list of message numbers is no list

// The key of one question: the exchange as the reader found and read it (its numbers, times, speakers and readings, the numbers the questions quote for the whole talk, the stretch that is listed, and the fingerprint of its messages that the server made).
// Another chat, another time frame or another reading is another question.
export function itemKey(T, ex) {
  const msgs = Array.isArray(ex.messages) ? ex.messages : [], S = ex.summary || {}, w = ex.window || {};
  return hash(`${T && T.version}|${ex.episode_id}|${typeof ex.fp === 'string' ? ex.fp : ''}|${nsOf(ex).join(',')}|${S.highest_stage}.${S.highest_now}.${S.messages}.${S.replies}.${S.disagreeing}.${S.agreeing}.${S.calm_disagreement ? 1 : 0}|${w.from_n}.${w.to_n}.${w.total}.${w.shown}|${msgs.map((m) => `${m.n}.${m.t == null ? '' : m.t}.${m.speaker}.${m.band}.${m.stance}.${m.stage_now}.${m.what}.${m.answers == null ? '' : m.answers}`).join(';')}`);
}
// The key of the exchange itself, without any reading: the message numbers and the fingerprint the server made of the messages (their order, writers and text; the words are not kept). It is the same for every version of the reading,
// so a label made today can score the reading of tomorrow on the same chat. The number of the exchange ("E003") is left out, because it moves when an earlier exchange appears or goes. A result without the fingerprint has no such key ('').
export function exchangeKey(T, ex) {
  if (!ex || typeof ex.fp !== 'string' || !ex.fp) return '';
  return hash(`x|${ex.fp}|${nsOf(ex).join(',')}`);
}
// The reading of the result now, for each exchange that has a key: { stage } by exchange key.
export function currentReading(T) {
  const out = new Map();
  for (const ex of T && Array.isArray(T.exchanges) ? T.exchanges : []) { const k = exchangeKey(T, ex); if (k) out.set(k, { stage: ex.summary && ex.summary.highest_stage }); }
  return out;
}
export const PAGE = 'this page';               // the source of the answers that are on the page (not of an added file)

// What the reader said about one exchange, in numbers. The lists of message numbers cover the messages that were drawn (the talk may be longer than the window).
export function readerSnapshot(ex) {
  const msgs = Array.isArray(ex.messages) ? ex.messages : [], S = ex.summary || {}, w = ex.window || {};
  const ns = (b) => msgs.filter((m) => m.band === b).map((m) => m.n);
  return { stage: S.highest_stage, stage_now: S.highest_now, messages: S.messages, replies: S.replies, disagreeing: S.disagreeing, agreeing: S.agreeing, attacks: ns(3), off_topic: ns(2), helpful: ns(0), calm: !!S.calm_disagreement, shown: w.shown == null ? msgs.length : w.shown };
}

const cleanWay = (q, w) => (WAYS[q].includes(w) ? w : undefined);
// A wrong answer has to go one way or the other. Where only one way is possible (stage S0 can only be too low, S4 only too high; nothing marked sharp can only have missed some; no reply that disagrees can only have too few) the way is implied.
export function impliedWay(q, r) {
  if (!r) return undefined;
  if (q === 'stance') { if (r.disagreeing === 0) return 'too_few'; if (Number.isFinite(r.replies) && Number.isFinite(r.disagreeing) && r.disagreeing >= r.replies) return 'too_many'; return undefined; }
  if (q === 'said') { if (!Array.isArray(r.attacks) || !Array.isArray(r.off_topic)) return undefined; return r.attacks.length || r.off_topic.length ? undefined : 'missed'; }
  if (q === 'stage') return r.stage === 'S0' ? 'too_low' : r.stage === 'S4' ? 'too_high' : undefined;
  return undefined;
}
export const waysFor = (q, r) => { const w = impliedWay(q, r); return w ? [w] : WAYS[q]; };
// The stages a Wrong answer can name as the real one: every stage but the one the reader said.
export const stagesFor = (r) => STAGES.filter((s) => !r || s !== r.stage);
// The stage the exchange really was, as far as the person said: the reader's stage when the answer was Right, the stage that was named when it was Wrong. Nothing when it is not known.
export function trueStage(l) {
  if (l.answers.stage === 'right') return l.reader.stage;
  if (l.answers.stage === 'wrong' && l.truth && isStage(l.truth.stage)) return l.truth.stage;
  return undefined;
}
// Which way a wrong stage went: from the stage that was named when there is one, else from the way that was said (a file of the first form), else from the stage the reader said (S0 can only be too low, S4 only too high).
function stageWay(l) {
  if (l.truth && isStage(l.truth.stage)) return STAGES.indexOf(l.truth.stage) < STAGES.indexOf(l.reader.stage) ? 'too_high' : 'too_low';
  return l.way.stage || impliedWay('stage', l.reader);
}
const wayOf = (l, q) => (q === 'stage' ? stageWay(l) : l.way[q] || impliedWay(q, l.reader));
// One line of a label file for one exchange, or null when no question was answered. `mine` is { stance, said, stage, way: { stance, said }, truth: { stage } }. `opts`: { reviewer, when, words, engine } (`engine`: which engine read the chat, as one short text).
// When a wrong stage names the real one, the way (too high or too low) is written from it, so the two cannot disagree. The reading's own id (`reader.rules`) and the banter level it was read at (`reader.banter`) come from the result.
export function labelLine(T, ex, mine, opts = {}) {
  const answers = {}, way = {};
  for (const q of QUESTIONS) {
    const a = mine && mine[q];
    if (!ANSWERS.includes(a)) continue;
    answers[q] = a;
    const w = a === 'wrong' && mine.way ? cleanWay(q, mine.way[q]) : undefined;
    if (w) way[q] = w;
  }
  if (!Object.keys(answers).length) return null;
  const reader = { version: T && T.version, rules: T && typeof T.rules === 'string' ? T.rules : undefined, banter: T && BANTER.includes(T.banter) ? T.banter : undefined, engine: typeof opts.engine === 'string' && opts.engine ? opts.engine.slice(0, 60) : undefined, ...readerSnapshot(ex) };
  const xkey = exchangeKey(T, ex);
  const line = { task: TASK, v: 2, chat: hash(`${T && T.version}|${(T && T.exchanges ? T.exchanges : []).map((e) => `${e.episode_id}:${nsOf(e).join(',')}`).join('|')}`), item: itemKey(T, ex), ...(xkey ? { xkey } : {}), exchange: ex.episode_id, reviewer: String(opts.reviewer || 'Me').slice(0, 40), when: opts.when || new Date().toISOString(), reader, answers };
  if (answers.stage === 'wrong' && mine.truth && isStage(mine.truth.stage) && mine.truth.stage !== reader.stage) {
    line.truth = { stage: mine.truth.stage };
    way.stage = STAGES.indexOf(mine.truth.stage) < STAGES.indexOf(reader.stage) ? 'too_high' : 'too_low';
  }
  if (Object.keys(way).length) line.way = way;
  if (opts.words) line.words = (ex.messages || []).filter((m) => m.quote).map((m) => ({ n: m.n, speaker: m.speaker, text: String(m.quote) }));
  return line;
}

// A label file read back. Lines that are not ours, not whole or not in the shape are counted and left out. Nothing is trusted: every field is checked, and only the fields we know are kept.
export function parseLabelFile(text, source = '') {
  const lines = [], out = { lines, bad: 0, source };
  const raw = String(text || '').split(/\r?\n/);
  const names = new Set();
  for (let i = 0; i < raw.length && i < MAX_LINES; i++) {
    const t = raw[i].trim(); if (!t) continue;
    let o; try { o = JSON.parse(t); } catch { out.bad++; continue; }
    const ok = clean(o);
    if (!ok || (!names.has(ok.reviewer) && names.size >= MAX_PEOPLE)) { out.bad++; continue; }
    names.add(ok.reviewer); ok.source = source; lines.push(ok);
  }
  for (let i = MAX_LINES; i < raw.length; i++) if (raw[i].trim()) out.bad++;                          // lines beyond the cap are counted as not read (an empty last line is not a line)
  return out;
}
function clean(o) {
  if (!plainObject(o) || o.task !== TASK || (o.v !== 1 && o.v !== 2) || typeof o.item !== 'string' || !o.item || o.item.length > 40 || typeof o.exchange !== 'string' || o.exchange.length > 20 || typeof o.chat !== 'string' || o.chat.length > 40) return null;
  if (!plainObject(o.answers) || !plainObject(o.reader) || !isStage(o.reader.stage)) return null;
  const answers = {}, way = {};
  for (const q of QUESTIONS) {
    if (!own(o.answers, q)) continue;
    if (!ANSWERS.includes(o.answers[q])) return null;
    answers[q] = o.answers[q];
    if (o.answers[q] === 'wrong' && plainObject(o.way) && own(o.way, q)) { const w = cleanWay(q, o.way[q]); if (w) way[q] = w; }
  }
  if (!Object.keys(answers).length) return null;
  const num = (v) => (Number.isFinite(v) ? v : null);
  const reviewer = typeof o.reviewer === 'string' && o.reviewer.trim() ? o.reviewer.trim().slice(0, 40) : 'Me';
  const when = typeof o.when === 'string' ? o.when.slice(0, 40) : '';
  const r = o.reader, list = (a) => (Array.isArray(a) ? a.filter((n) => Number.isFinite(n)).slice(0, 400) : null);                     // no list: not known (it is not the same as an empty list)
  const xkey = typeof o.xkey === 'string' && o.xkey && o.xkey.length <= 40 ? o.xkey : '';
  const truth = answers.stage === 'wrong' && plainObject(o.truth) && isStage(o.truth.stage) && o.truth.stage !== r.stage ? { stage: o.truth.stage } : undefined;
  const line = { chat: o.chat, item: o.item, xkey, exchange: o.exchange, reviewer, when, answers, way, reader: { version: typeof r.version === 'string' ? r.version.slice(0, 40) : '', rules: typeof r.rules === 'string' ? r.rules.slice(0, 16) : '', banter: BANTER.includes(r.banter) ? r.banter : '', engine: typeof r.engine === 'string' ? r.engine.slice(0, 60) : '', stage: r.stage, stage_now: isStage(r.stage_now) ? r.stage_now : r.stage, messages: num(r.messages), replies: num(r.replies), disagreeing: num(r.disagreeing), attacks: list(r.attacks), off_topic: list(r.off_topic), helpful: list(r.helpful), calm: !!r.calm } };
  if (truth) line.truth = truth;
  return line;
}

// One set of answers for each person and exchange. When a person checked the same exchange more than once, the later answer to each question stands and the questions that only the earlier one answered stay (a line later in the list wins a tie).
export function latest(lines) {
  const order = lines.map((l, i) => [l, i]).sort((a, b) => (a[0].when < b[0].when ? -1 : a[0].when > b[0].when ? 1 : a[1] - b[1]));
  const by = new Map();
  for (const [l, i] of order) {
    const k = `${l.reviewer}\u0000${l.item}`, old = by.get(k);
    if (!old) { by.set(k, { ...l, answers: { ...l.answers }, way: { ...l.way }, ...(l.truth ? { truth: { ...l.truth } } : {}), stage_when: l.answers.stage ? l.when : '', i }); continue; }
    for (const q of QUESTIONS) if (l.answers[q]) {
      old.answers[q] = l.answers[q];
      if (l.way[q]) old.way[q] = l.way[q]; else delete old.way[q];
      if (q === 'stage') { old.stage_when = l.when; if (l.truth) old.truth = { ...l.truth }; else delete old.truth; }
    }
    if (l.xkey) old.xkey = l.xkey;                                                   // a file of the first form has none: the line that has one gives it
    old.when = l.when; old.source = l.source; old.reader = l.reader; old.i = i;
  }
  return [...by.values()].sort((a, b) => a.i - b.i);
}
// How many lines repeat a name and an exchange (two people with one name look like this).
export const repeated = (lines) => lines.length - latest(lines).length;

const heated = (l) => STAGES.indexOf(l.reader.stage) >= 2;
// The counts for each person: right, wrong and not sure for each question, which way the wrong ones went, false alarms (the tab called an exchange S2 or higher and the stage was too high) and misses (S0 or S1 and too low),
// and the stage the tab said against the stage it really was (`stages.matrix[said][was]`, for the exchanges where the real stage is known).
// `all` is the number of exchanges the person checked in a group, `checked` the number of those answered Right or Wrong for the stage (or for how it was said), so a person can see how much the count rests on.
export function tally(lines) {
  const people = new Map();
  for (const l of latest(lines)) {
    if (!people.has(l.reviewer)) people.set(l.reviewer, { reviewer: l.reviewer, exchanges: 0, keys: new Set(), q: Object.fromEntries(QUESTIONS.map((q) => [q, { right: 0, wrong: 0, not_sure: 0, ways: {}, unsaid: 0 }])), heated: { all: 0, checked: 0, false_alarms: 0 }, quiet: { all: 0, checked: 0, misses: 0 }, sharp: { all: 0, checked: 0, too_sharp: 0 },
      stages: { known: 0, matrix: STAGES.map(() => STAGES.map(() => 0)) } });
    const p = people.get(l.reviewer); p.exchanges++; p.keys.add(l.xkey || l.item);
    for (const q of QUESTIONS) {
      const a = l.answers[q]; if (!a) continue;
      p.q[q][a]++;
      if (a === 'wrong') { const w = wayOf(l, q); if (w) p.q[q].ways[w] = (p.q[q].ways[w] || 0) + 1; else p.q[q].unsaid++; }
    }
    const g = heated(l) ? p.heated : p.quiet; g.all++;
    if (l.answers.stage === 'right' || l.answers.stage === 'wrong') {
      g.checked++;
      if (l.answers.stage === 'wrong' && wayOf(l, 'stage') === (heated(l) ? 'too_high' : 'too_low')) g[heated(l) ? 'false_alarms' : 'misses']++;
    }
    const was = trueStage(l);
    if (was) { p.stages.matrix[STAGES.indexOf(l.reader.stage)][STAGES.indexOf(was)]++; p.stages.known++; }
    if ((l.reader.attacks || []).length || (l.reader.off_topic || []).length) {
      p.sharp.all++;
      if (l.answers.said === 'right' || l.answers.said === 'wrong') { p.sharp.checked++; if (l.answers.said === 'wrong' && wayOf(l, 'said') === 'too_sharp') p.sharp.too_sharp++; }
    }
  }
  for (const p of people.values()) { p.distinct = p.keys.size; delete p.keys; }                    // `exchanges` counts the readings that were checked, `distinct` the exchanges they are of (one exchange checked under two readings is one exchange)
  return [...people.values()].sort((a, b) => b.exchanges - a.exchanges || a.reviewer.localeCompare(b.reviewer));
}

// The real stage each person gave to each exchange (by the key of the exchange, not of the reading): the latest line of a person that has one, and that line (it says what the reading was when it was checked).
function truthByExchange(lines) {
  const out = new Map();
  for (const l of latest(lines)) {
    const was = trueStage(l); if (!was || !l.xkey) continue;
    if (!out.has(l.reviewer)) out.set(l.reviewer, new Map());
    const m = out.get(l.reviewer), old = m.get(l.xkey);
    if (!old || l.stage_when >= old.when) m.set(l.xkey, { stage: was, when: l.stage_when, line: l });                  // the latest stage answer of the person for the exchange (not the latest line that touched a reading of it)
  }
  return out;
}

// Two people who checked the same exchanges: for each question, how many both answered right or wrong and how many of those they answered alike. Where they agree, how often the reader was right.
// `truth`: for the exchanges where both named the real stage (also when they checked different readings of it), how many named the same stage.
export function agreement(lines, only) {
  const last = latest(lines), by = new Map(), truths = truthByExchange(lines);
  for (const l of last) { if (!by.has(l.reviewer)) by.set(l.reviewer, new Map()); by.get(l.reviewer).set(l.item, l); }
  const names = [...by.keys()].filter((n) => !only || only.includes(n)).sort().slice(0, MAX_PEOPLE), out = [];
  for (let i = 0; i < names.length; i++) for (let j = i + 1; j < names.length; j++) {
    const A = by.get(names[i]), B = by.get(names[j]), pair = { a: names[i], b: names[j], items: 0, q: {}, truth: { both: 0, same: 0 } };
    for (const q of QUESTIONS) pair.q[q] = { both: 0, agree: 0, reader_right: 0, reader_wrong: 0 };
    for (const [item, la] of A) {
      const lb = B.get(item); if (!lb) continue;
      pair.items++;
      for (const q of QUESTIONS) {
        const x = la.answers[q], y = lb.answers[q];
        if (!['right', 'wrong'].includes(x) || !['right', 'wrong'].includes(y)) continue;
        pair.q[q].both++;
        if (x === y) { pair.q[q].agree++; pair.q[q][x === 'right' ? 'reader_right' : 'reader_wrong']++; }
      }
    }
    const ta = truths.get(names[i]), tb = truths.get(names[j]);
    if (ta && tb) for (const [k, a] of ta) { const b = tb.get(k); if (b) { pair.truth.both++; if (a.stage === b.stage) pair.truth.same++; } }
    if (pair.items || pair.truth.both) out.push(pair);
  }
  return out.sort((a, b) => b.items + b.truth.both - (a.items + a.truth.both));
}

// A later reading scored against the saved labels: for each person whose lines came from added files (not from this page), the exchanges they gave a real stage to that are in the result now, how the stage of the reading now compares with it
// (the same, too high, too low), how many readings changed since the label was made and whether the change made it right or wrong, how many labels were made at another banter level than the reading now, how many with other word lists than the ones now (a label that names its banter level and is at another one counts only as another level: the level is in the id of the rules), and how many with another engine (the engine's flags are part of what the reading is made from; the id of the rules cannot see them).
// `labels` is the number of exchanges with a real stage and a key, `found` of them are in the result now. `old_form` counts lines with no exchange key (from an earlier form of the file, or from a result that had none): they cannot be matched to a reading.
// `current` is currentReading(T), `rules` the id of the rules now (T.rules), `engine` the engine of the result now (as in labelLine), `banter` the banter level of the reading now (T.banter).
export function rescore(lines, current, rules, engine, banter) {
  const out = [], by = new Map();
  for (const l of lines) { if (l.source === PAGE) continue; if (!by.has(l.reviewer)) by.set(l.reviewer, []); by.get(l.reviewer).push(l); }
  for (const [name, mine] of by) {
    const truths = truthByExchange(mine).get(name) || new Map();
    const old_form = latest(mine).filter((l) => !l.xkey).length;
    if (!truths.size && !old_form) continue;
    const r = { reviewer: name, labels: truths.size, old_form, found: 0, missing: 0, same: 0, high: 0, low: 0, changed: 0, better: 0, worse: 0, other_banter: 0, other_rules: 0, other_engine: 0 };
    for (const [k, t] of truths) {
      const now = current.get(k);
      if (!now || !isStage(now.stage)) { r.missing++; continue; }
      r.found++;
      const a = STAGES.indexOf(now.stage), b = STAGES.indexOf(t.stage), was = t.line.reader;
      if (a === b) r.same++; else if (a > b) r.high++; else r.low++;
      if (was.stage !== now.stage) { r.changed++; if (now.stage === t.stage) r.better++; else if (was.stage === t.stage) r.worse++; }
      if (banter && was.banter && was.banter !== banter) r.other_banter++;                                       // (the level is in the id of the rules: such a label is not counted as another list of words as well)
      else if (rules && was.rules && was.rules !== rules) r.other_rules++;
      if (engine && was.engine && was.engine !== engine) r.other_engine++;
    }
    out.push(r);
  }
  return out.sort((a, b) => b.labels - a.labels || a.reviewer.localeCompare(b.reviewer)).slice(0, MAX_PEOPLE);
}

// The words of one count, for the page: "18 of 24".
export const ofText = (n, total) => `${n} of ${total}`;
