// Review and teaching: the parts that need no page (no DOM, no fetch), so node can test them.
// A review is one of four words (Right, Partly right, Wrong, Not sure) and 1 to 3 reasons from a closed list. There is no free text anywhere.
// Everything here is about messages, never about people.
const arr = (x) => (Array.isArray(x) ? x : []);
const num = (x) => (x !== null && x !== '' && x !== undefined && Number.isFinite(Number(x)) ? Number(x) : null);
const int = (x) => Math.max(0, Math.round(Number(x) || 0));
const plural = (n, one, many) => `${Number(n).toLocaleString()} ${n === 1 ? one : many || `${one}s`}`;

export const VERDICTS = ['right', 'partly', 'wrong', 'not_sure'];
export const MAX_REASONS = 3;
export const MIN_TEACH = 30;            // what the server asks for before it teaches. The server's own number wins when it says one.
export const TRUST_MIN = 10;            // fewer reviews than this: too few to trust
export const WEAK_MIN = 5;              // the "weakest" list only counts items with at least this many reviews
export const NAME_MAX = 24;
export const TYPES = ['flag', 'pattern', 'hint'];
export const TYPE_LABEL = { flag: 'Flag', pattern: 'Pattern', hint: 'Hint' };
export const VERDICT_LABEL = { right: 'Right', partly: 'Partly right', wrong: 'Wrong', not_sure: 'Not sure' };
export const ORDERS = [{ key: 'chat', label: 'In the order of the chat' }, { key: 'strongest', label: 'Strongest first' }];
export const REVIEW_IDEA = 'How do I review?';
export const CONSENT_TEXT = 'Keep my reviews on this computer so Felixa can learn from them. Only short masked quotes are kept. You can delete everything any time.';
// Is this typed question about how to review or teach? Narrow on purpose: the Review & run step, "review my settings" and the like are not this.
export function asksAboutReview(text) {
  const t = String(text == null ? '' : text).toLowerCase();
  if (!t || t.length > 200) return false;
  return /\bhow (do|can|could|would|should|to) (i |we )?(review|teach)\b/.test(t)
    || /\b(how|where|what)\b.{0,40}\b(review|reviewing)\b.{0,30}\b(flags?|hints?|patterns?|items?|cards?|answers?)\b/.test(t)
    || /\bwhy (can'?t|can i not|can we not|cannot|am i not|are we not)\b.{0,20}\breview\b/.test(t)           // "why can I not review flags?" (the question that started this feature)
    || /\b(can|could) (i|we) (review|teach)\b/.test(t)
    || /\breview and teaching\b/.test(t)
    || /\bteach (my |the |a )?(local )?(ai|model)\b/.test(t);
}
// What Felixa says when asked how to review. Plain words, short lines. The chat shows lines that start with "- " as a list.
export const REVIEW_HELP = [
  'You can say if a flag, a hint or a pattern is right. This helps Felixa learn.',
  [
    '- Press "Review this" at the bottom of a card. Or press Review at the top of the results to go through everything one by one.',
    '- Pick Right, Partly right, Wrong or Not sure. Then pick 1 to 3 reasons. You never type any text.',
    '- Click a card and press 1 to 4 to answer fast.',
    '- Your answers stay on this page, unless you tick the box to keep them on this computer. Then only short masked quotes are saved.',
    '- Open Review and teaching at the top to see how often you and the engine agree, or to delete everything.',
  ].join('\n'),
].join('\n\n');

// What the page knows about the review feature. review.js fills it in when it starts.
export const RV = { enabled: false, status: null, vocab: null };
export const reviewEnabled = () => !!RV.enabled;

export const typeKey = (type, key) => `${type}:${key}`;
export const splitKey = (tk) => { const i = String(tk).indexOf(':'); return [String(tk).slice(0, i), String(tk).slice(i + 1)]; };

/* ---------- the closed lists of words, as the server gives them ---------- */
// The same lists the server holds. The page uses them only when the server cannot give its own (an older server): the server still checks every answer.
export const DEFAULT_VOCAB = { verdicts: [
  { key: 'right', label: 'Right', reasons: [
    { code: 'quote_shows_it', label: 'The quote shows it' },
    { code: 'pattern_repeats', label: 'The pattern repeats' },
    { code: 'mechanism_fits', label: 'The mechanism fits' }] },
  { key: 'partly', label: 'Partly right', reasons: [
    { code: 'too_strong', label: 'Real but too strong' },
    { code: 'too_weak', label: 'Real but too weak' },
    { code: 'right_idea_wrong_person', label: 'Right idea, wrong person' },
    { code: 'needs_more_context', label: 'Needs more context' }] },
  { key: 'wrong', label: 'Wrong', reasons: [
    { code: 'friendly_or_joking', label: 'Friendly or joking' },
    { code: 'normal_request', label: 'Normal request' },
    { code: 'not_what_words_mean', label: 'Not what the words mean' },
    { code: 'wrong_person', label: 'Wrong person' },
    { code: 'quote_out_of_context', label: 'Quote taken out of context' },
    { code: 'media_or_system_line', label: 'Just a media or system line' }] },
  { key: 'not_sure', label: 'Not sure', reasons: [
    { code: 'need_earlier_messages', label: 'Need earlier messages' },
    { code: 'need_to_know_people', label: 'Need to know the people' },
    { code: 'cannot_tell', label: 'Cannot tell' }] },
] };

// Returns { verdicts: [{ key, label, reasons: [{ code, label }] }] } in the order Right, Partly right, Wrong, Not sure, or null when the answer is not usable.
// Two shapes are understood: { verdicts: [{ key, label, reasons }] } and { verdicts: [{ code, label, key: "1" }], reasons: { right: [...], ... } }.
export function normaliseVocab(raw) {
  const list = arr(raw && raw.verdicts);
  const side = raw && raw.reasons && typeof raw.reasons === 'object' && !Array.isArray(raw.reasons) ? raw.reasons : {};
  const out = [];
  for (const key of VERDICTS) {
    const v = list.find((x) => x && (x.key === key || x.code === key));
    if (!v) return null;
    const reasons = (Array.isArray(v.reasons) ? v.reasons : arr(side[key])).filter((r) => r && typeof r.code === 'string' && r.code && typeof r.label === 'string' && r.label)
      .map((r) => ({ code: String(r.code), label: String(r.label).slice(0, 60) })).slice(0, 8);
    out.push({ key, label: typeof v.label === 'string' && v.label ? String(v.label).slice(0, 30) : VERDICT_LABEL[key], reasons });
  }
  return { verdicts: out };
}
export const verdictInfo = (vocab, key) => (vocab ? vocab.verdicts.find((v) => v.key === key) || null : null);
export const reasonLabel = (vocab, verdict, code) => (verdictInfo(vocab, verdict)?.reasons.find((r) => r.code === code)?.label) || String(code).replace(/_/g, ' ');
export const reasonsText = (vocab, verdict, codes) => arr(codes).map((c) => reasonLabel(vocab, verdict, c)).join(', ');

// '' when the answer can be saved, else a short plain sentence that says what is missing.
export function reasonProblem(vocab, verdict, reasons) {
  const v = verdictInfo(vocab, verdict);
  if (!v) return 'Pick Right, Partly right, Wrong or Not sure.';
  const r = arr(reasons);
  if (!r.length && v.reasons.length) return `Pick 1 to ${MAX_REASONS} reasons.`;
  if (r.length > MAX_REASONS) return `Pick at most ${MAX_REASONS} reasons.`;
  if (r.some((c) => !v.reasons.some((x) => x.code === c))) return 'One of those reasons does not fit that answer.';
  if (new Set(r).size !== r.length) return 'Each reason can be picked once.';
  return '';
}

/* ---------- the items of a result, and the name each one goes by ---------- */
// A hint has no id of its own. Its reference is "<category key>-<number of its first message>", with "-2", "-3" for a repeat. The server works it out the same way.
const refCache = new WeakMap();
export function hintRefList(hints) {
  if (!Array.isArray(hints)) return [];
  const hit = refCache.get(hints);
  if (hit && hit.len === hints.length) return hit.refs;
  const seen = new Map(), refs = [];
  for (const x of hints) {
    const ev = arr(x && x.evidence), first = ev[0] && typeof ev[0] === 'object' && ev[0].n != null ? ev[0].n : 0;
    const base = `${(x && (x.category_key || x.category_id)) || 'hint'}-${first}`, k = (seen.get(base) || 0) + 1;
    seen.set(base, k);
    refs.push(k === 1 ? base : `${base}-${k}`);
  }
  refCache.set(hints, { len: hints.length, refs });
  return refs;
}
export const patternRef = (p) => String(p && p.uid != null && p.uid !== '' ? p.uid : p && p.id);       // the uid stays the same when the AI renumbers the patterns; older results have the id only
export const flagRef = (f) => String(f && f.key);
// The name the page and the server both use for one item of this result (null when the item is not in it).
export function itemRefOf(R, type, item) {
  if (!R || !item) return null;
  if (type === 'flag') return item.key != null && item.key !== '' ? flagRef(item) : null;
  if (type === 'pattern') return item.uid != null || item.id != null ? patternRef(item) : null;
  const hs = arr(R.hints), i = hs.indexOf(item);
  return i < 0 ? null : hintRefList(hs)[i];
}
export function findItem(R, type, key) {
  if (!R || key == null || key === '') return null;
  const k = String(key);
  if (type === 'flag') return arr(R.flags).find((f) => f && String(f.key) === k) || null;
  if (type === 'pattern') return arr(R.patterns).find((p) => p && p.uid != null && String(p.uid) === k) || arr(R.patterns).find((p) => p && String(p.id) === k) || null;
  if (type === 'hint') {
    const hs = arr(R.hints), at = hintRefList(hs).indexOf(k);
    if (at >= 0) return hs[at];
    return /^\d+$/.test(k) ? hs[Number(k)] || null : null;                      // a number is the place in the list (older pages)
  }
  return null;
}
// Other names the server might know one item by, best first. The page tries the next one only when the server says it cannot find the item.
export function keyCandidates(R, type, item) {
  const out = [];
  const add = (v) => { if (v !== null && v !== undefined && v !== '' && !out.includes(String(v))) out.push(String(v)); };
  if (!item) return out;
  if (type === 'flag') add(item.key);
  else if (type === 'pattern') { add(item.uid); add(item.id); }
  else {
    const hs = arr(R && R.hints), i = hs.indexOf(item);
    if (i >= 0) { add(hintRefList(hs)[i]); add(i); }
    const cat = item.category_key || item.category_id;
    if (cat && hs.filter((x) => x && (x.category_key || x.category_id) === cat).length === 1) add(cat);      // the category names one hint only when it is the only one of its kind
  }
  return out;
}
// The page's own key for an item the server names in a session answer. The server may give the reference, or the general key (behaviour, kind of pattern, category of a hint).
export function sessionTarget(R, type, key, taken = () => false) {
  const hit = findItem(R, type, key);
  if (hit) return itemRefOf(R, type, hit);
  if (!R || key == null || key === '') return null;
  const k = String(key);
  const same = type === 'flag' ? arr(R.flags).filter((f) => f && f.behaviour && String(f.behaviour.id) === k)
    : type === 'pattern' ? arr(R.patterns).filter((p) => p && String(p.key) === k)
      : type === 'hint' ? arr(R.hints).filter((x) => x && (x.category_key === k || x.category_id === k)) : [];
  for (const it of same) { const ref = itemRefOf(R, type, it); if (ref && !taken(ref)) return ref; }
  return null;
}
export function itemName(type, item) {
  if (!item) return TYPE_LABEL[type] || 'Item';
  if (type === 'flag') return item.behaviour?.name || 'Flag';
  if (type === 'pattern') return item.name || 'Pattern';
  return item.category_name || 'Hint';
}
// Who the messages are from and toward, in words, as parts: a string is words of the page, { name } is a name from the chat (the page puts each name in its own island, see dom.js bdi, so a name written right to left cannot
// pull the words around it). Describes messages, never people.
export function itemPeopleParts(type, item) {
  if (!item) return [];
  if (type === 'flag') return item.target ? ['Messages from ', { name: item.actor }, ' toward ', { name: item.target }] : ['Messages from ', { name: item.actor }, ' to the group or no one in particular'];
  if (type === 'pattern') {
    const who = [...new Set(Object.values(item.roles || {}).filter((x) => typeof x === 'string' && x))];
    return who.length ? ['Messages between ', ...who.flatMap((w, i) => (i ? [' and ', { name: w }] : [{ name: w }]))] : [];
  }
  return [];
}
// The same words as one string.
export function itemPeople(type, item) {
  return itemPeopleParts(type, item).map((p) => (typeof p === 'string' ? p : p.name)).join('');
}

const firstN = (list) => { const ns = arr(list).map((e) => num(e && e.n)).filter((n) => n !== null); return ns.length ? Math.min(...ns) : Infinity; };
const spanStart = (p) => { const a = num(p?.span?.from_n); return a !== null ? a : firstN(p?.mechanism?.steps); };

// The queue: flags, then patterns, then hints. "strongest" puts the strongest of each kind first; "chat" follows the order of the messages in the chat.
// keep (optional) is a function (type, item) that says if an item belongs in the queue, for example the ones the sensitivity meter shows.
export function buildQueue(R, order = 'strongest', keep = null) {
  const ok = (type) => (x) => !keep || keep(type, x);
  const flags = arr(R && R.flags).filter((f) => f && f.key != null && f.key !== '').filter(ok('flag'))
    .map((f) => ({ type: 'flag', key: flagRef(f), name: itemName('flag', f), rank: num(f.risk?.value) ?? num(f.risk?.level) ?? 0, at: num(f.first_n) ?? firstN(f.evidence), item: f }));
  const patterns = arr(R && R.patterns).filter((p) => p && (p.uid != null || p.id != null) && p.uid !== '' && p.id !== '').filter(ok('pattern'))
    .map((p) => ({ type: 'pattern', key: patternRef(p), name: itemName('pattern', p), rank: num(p.strength) ?? 0, at: spanStart(p), item: p }));
  const refs = hintRefList(arr(R && R.hints));
  const hints = arr(R && R.hints).map((x, i) => ({ type: 'hint', key: refs[i], name: itemName('hint', x), rank: num(x?.strength) ?? 0, at: firstN(x?.evidence), item: x })).filter((x) => x.item && ok('hint')(x.item));
  const byChat = (a, b) => a.at - b.at || a.rank - b.rank || (a.key < b.key ? -1 : a.key > b.key ? 1 : 0);
  const byStrength = (a, b) => b.rank - a.rank || byChat(a, b);
  const cmp = order === 'chat' ? byChat : byStrength;
  return [...flags.sort(cmp), ...patterns.sort(cmp), ...hints.sort(cmp)];
}
// Where the queue starts: the first item that has no answer yet (0 when all have one).
export function firstUnreviewed(queue, has) {
  const i = arr(queue).findIndex((it) => !has(typeKey(it.type, it.key)));
  return i < 0 ? 0 : i;
}

/* ---------- the quotes of an item, and the messages just before them ---------- */
const clean = (s) => String(s == null ? '' : s).replace(/\s+/g, ' ').trim();
// The quotes the item points to, in message order. A step with no message number (a silence) keeps its place after the step before it.
export function itemMessages(type, item) {
  if (!item) return [];
  const out = [];
  if (type === 'flag' || type === 'hint') {
    for (const e of arr(item.evidence)) out.push({ n: num(e.n), who: clean(e.who), text: clean(e.text), at: e.at || null, note: clean(e.cue), before: arr(e.before) });
  } else {
    const steps = arr(item.mechanism?.steps), seen = new Set();
    let last = 0;
    for (const s of steps) {
      const n = num(s.n);
      if (n !== null) { seen.add(n); last = n; }
      out.push({ n, k: n !== null ? n : last + 0.5, who: clean(s.who), text: clean(s.excerpt), note: clean(s.what_happens), before: arr(s.before) });
    }
    for (const e of arr(item.evidence)) { const n = num(e && e.n); if (n !== null && !seen.has(n)) out.push({ n, who: clean(e.who), text: clean(e.excerpt || e.text), note: '', before: [] }); }
  }
  return out.map((m, i) => ({ ...m, k: m.k ?? (m.n !== null ? m.n : 1e9), i })).sort((a, b) => a.k - b.k || a.i - b.i);
}
// Every message the result shows anywhere, by number. The result has no other part of the chat, so this is all the page can use for context.
export function messageIndex(R) {
  const idx = new Map();
  const put = (n, who, text) => {
    const k = num(n), t = clean(text);
    if (k === null || k < 1 || !t) return;
    const old = idx.get(k);
    if (!old || t.length > old.text.length) idx.set(k, { n: k, who: clean(who), text: t });
  };
  const evid = (list) => { for (const e of arr(list)) { put(e?.n, e?.who, e?.text || e?.excerpt); for (const b of arr(e?.before)) put(b?.n, b?.who, b?.text); } };
  for (const f of arr(R && R.flags)) evid(f.evidence);
  for (const x of arr(R && R.hints)) evid(x.evidence);
  for (const p of arr(R && R.patterns)) { evid(p.mechanism?.steps); evid(p.evidence); evid(p.counter_evidence); }
  return idx;
}
// Up to `count` messages just before the first quote. A server may send them with the quote (`before`); else the page uses messages it already has.
export function contextBefore(msgs, index, count = 2) {
  const first = arr(msgs).find((m) => m.n !== null && m.n !== undefined);
  if (!first) return [];
  const given = arr(first.before).map((b) => ({ n: num(b.n), who: clean(b.who), text: clean(b.text) })).filter((b) => b.text && (b.n === null || b.n < first.n));
  if (given.length) return given.slice(-count);
  const out = [];
  for (let k = first.n - count; k < first.n; k++) { const m = index && index.get(k); if (m) out.push({ n: k, who: m.who, text: m.text }); }
  return out;
}
export const cutText = (s, max = 240) => { const t = clean(s); return t.length > max ? `${t.slice(0, max - 1).trimEnd()}…` : t; };

/* ---------- what the engine said ---------- */
// The level and the confidence the engine gave this item, from the results the page holds.
export function engineInfo(type, item) {
  if (!item) return { level: null, conf: null };
  if (type === 'flag') return { level: num(item.risk?.level), conf: item.confidence ? num(item.confidence.value) : null };
  if (type === 'pattern') return { level: num(item.strength) === null ? null : Math.max(1, Math.min(5, Math.round(num(item.strength)))), conf: item.confidence || null };
  return { level: num(item.strength), conf: null };
}
export function confidenceText(c) {
  if (c === null || c === undefined || c === '') return '';
  if (typeof c === 'number') return Number.isFinite(c) ? `${Math.round(c <= 1 ? c * 100 : c)}%` : '';
  const s = String(c).replace(/_/g, ' ').trim();
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : '';
}
export function engineSaid(type, level, conf) {
  const l = num(level);
  if (l === null) return 'The engine gave no strength for this.';
  const c = confidenceText(conf);
  return `The engine said: strength ${l} of ${type === 'hint' ? 3 : 5}${c ? `, confidence ${c}` : ''}.`;                  // "Level" is only the meter; this is the strength of the item
}
export const agreementWords = (agrees) => (agrees === true ? 'You and the engine agree.' : agrees === false ? 'You see it differently.' : '');
// The same rule the server uses (review_vocab.agrees): Right agrees, Wrong and Partly right do not, and Not sure (or Partly right because more context is needed) says nothing either way.
// The page uses it only when the server could not answer (the run is gone), so that the reveal still says whether you agree.
export const agreesLocally = (verdict, reasons) => (verdict === 'right' ? true : verdict === 'wrong' ? false : verdict === 'partly' ? (arr(reasons).includes('needs_more_context') ? null : false) : null);
// The server's answer wins; the page fills the gaps from the results it holds. `fallback` is the page's own agreement, used only when there is no answer from the server at all.
export function mergeAgreement(server, local, fallback = null) {
  const a = server && typeof server === 'object' ? server : null;
  return {
    level: a && a.engine_level !== undefined && a.engine_level !== null ? a.engine_level : local?.level ?? null,
    conf: a && a.engine_confidence !== undefined && a.engine_confidence !== null ? a.engine_confidence : a && a.engine_band ? a.engine_band : local?.conf ?? null,
    agrees: a ? (typeof a.agrees === 'boolean' ? a.agrees : null) : fallback,
  };
}

/* ---------- the little summary ---------- */
export function tally(entries) {
  const t = { right: 0, partly: 0, wrong: 0, not_sure: 0, total: 0, agree: 0, differ: 0 };
  for (const e of arr(entries)) {
    if (!e || !VERDICTS.includes(e.verdict)) continue;
    t[e.verdict]++; t.total++;
    if (e.agreement && e.agreement.agrees === true) t.agree++;
    else if (e.agreement && e.agreement.agrees === false) t.differ++;
  }
  return t;
}
export function summaryText(t) {
  if (!t || !t.total) return 'You have not reviewed anything yet.';
  const parts = [t.right && `${t.right} right`, t.partly && `${t.partly} partly`, t.wrong && `${t.wrong} wrong`, t.not_sure && `${t.not_sure} not sure`].filter(Boolean);
  return `You reviewed ${plural(t.total, 'item')}: ${parts.join(', ')}.`;
}
export function agreeSummary(t) {
  const n = t.agree + t.differ;
  return n ? `You and the engine agreed on ${t.agree} of ${n}.` : '';
}

/* ---------- numbers for the Review and teaching page ---------- */
export const ONLY_NOT_SURE = 'only Not sure answers so far: nothing to compare yet';       // reviews that all say Not sure exist, they just say nothing about the engine (the server says the same)
export const cautionFor = (n) => (n >= TRUST_MIN ? null : n === 0 ? ONLY_NOT_SURE : `only ${plural(n, 'review')}: too few to trust`);
export function pctText(v) {
  const x = num(v);
  if (x === null) return 'Not enough yet';
  return `${Math.round(Math.max(0, Math.min(100, x <= 1 ? x * 100 : x)))}%`;
}
export function rowCounts(row) {
  const r = { right: int(row?.right), partly: int(row?.partly), wrong: int(row?.wrong), not_sure: int(row?.not_sure) };
  const sum = r.right + r.partly + r.wrong + r.not_sure;
  return { ...r, n: Math.max(int(row?.n), sum) };
}
export function rowText(row) {
  const c = rowCounts(row);
  const parts = [c.right && `${c.right} right`, c.partly && `${c.partly} partly right`, c.wrong && `${c.wrong} wrong`, c.not_sure && `${c.not_sure} not sure`].filter(Boolean);
  return `${plural(c.n, 'review')}${parts.length ? `: ${parts.join(', ')}` : ''}`;
}
// How much of each answer, in whole percents that add up to 100 (the last one takes what is left).
export function rowShares(row) {
  const c = rowCounts(row);
  if (!c.n) return VERDICTS.map((k) => ({ key: k, n: 0, pct: 0 }));
  let left = 100;
  return VERDICTS.map((k, i) => {
    const last = i === VERDICTS.length - 1;
    const pct = last ? left : Math.round((c[k] / c.n) * 100);
    left -= pct;
    return { key: k, n: c[k], pct: Math.max(0, pct) };
  });
}
// Right out of the reviews that said right, partly right or wrong. Not sure is left out. null when nobody gave an answer.
export function rightShare(row) {
  const c = rowCounts(row), d = c.right + c.partly + c.wrong;
  return d ? c.right / d : null;
}
export const tooFewText = (have, need) => `Too few reviews to teach anything yet: ${int(have)} of ${int(need) || MIN_TEACH}`;

// How often the reviewer agreed with the engine: Right counts 1, Partly right counts a half, Wrong counts 0. Not sure is left out. null when nobody gave an answer.
export function agreementOf(row) {
  const c = rowCounts(row), d = c.right + c.partly + c.wrong;
  return d ? (c.right + 0.5 * c.partly) / d : null;
}
export const decidedOf = (row) => { const c = rowCounts(row); return c.right + c.partly + c.wrong; };
export const HOW_AGREEMENT = 'Right counts as 1, Partly right as a half and Wrong as 0. Not sure is left out. It shows how often you agreed with the engine. It does not show that you or the engine are right.';
export const ENGINE_LABEL = { rules: 'Word rules (no AI)', ollama: 'Felixa PTB engine', claude_cli: 'Claude', anthropic: 'Anthropic API', openai: 'OpenAI API' };          // the names on the Engine step
export const engineLabel = (key) => ENGINE_LABEL[key] || String(key || 'Unknown').replace(/_/g, ' ');
const textOf = (v, max = 80) => (typeof v === 'string' || typeof v === 'number' ? String(v) : '').replace(/\s+/g, ' ').trim().slice(0, max);       // text only: an object or a list is never written as "[object Object]"
const sortRows = (a, b) => b.n - a.n || TYPES.indexOf(a.type) - TYPES.indexOf(b.type) || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0);

// The items where the engine and the reviewer agree least, among those with at least WEAK_MIN answers that were not "not sure". Same rule as the server.
export function weakestOf(items, limit = 5) {
  return arr(items).filter((r) => r && r.decided >= WEAK_MIN && r.rate !== null && r.rate < 1)
    .sort((a, b) => a.rate - b.rate || b.decided - a.decided || TYPES.indexOf(a.type) - TYPES.indexOf(b.type) || (a.key < b.key ? -1 : a.key > b.key ? 1 : 0))
    .slice(0, limit)
    .map((r) => ({ type: r.type, key: r.key, name: r.name, decided: r.decided, rate: r.rate, caution: cautionFor(r.decided),
      text: `${r.name}: you agreed ${pctText(r.rate)} of the time (${plural(r.decided, 'review')}).` }));
}

// One plain model of the stats answer. Two shapes are understood:
//   { total, agreement_rate, by_item: [{ item_type, key, name, n, right, partly, wrong, not_sure }], top_wrong_reasons: [{ code, label, n }], weakest, caution }
//   { totals, agreement: { rate }, by_key: [{ item_type, key, name, reviews, right, ... }], wrong_reasons: [{ code, label, count }], weakest, available: { engines, versions }, how }
// The numbers per item are worked out here from the counts, so every number on the page uses the same rule.
export function normaliseStats(raw) {
  const r = raw && typeof raw === 'object' ? raw : {};
  const rows = Array.isArray(r.by_item) ? r.by_item : Array.isArray(r.by_key) ? r.by_key : [];
  const items = [];
  for (const x of rows) {
    if (!x || typeof x !== 'object') continue;
    const type = TYPES.includes(x.item_type) ? x.item_type : TYPES.includes(x.type) ? x.type : null;
    if (!type || x.key == null || x.key === '') continue;
    const c = rowCounts({ ...x, n: x.n != null ? x.n : x.reviews });
    items.push({ type, key: String(x.key), name: textOf(x.name) || String(x.key), ...c, decided: c.right + c.partly + c.wrong, rate: agreementOf(c), caution: cautionFor(c.right + c.partly + c.wrong) });
  }
  items.sort(sortRows);
  const t = r.totals && typeof r.totals === 'object' ? r.totals : null;
  const sum = (k) => items.reduce((a, x) => a + x[k], 0);
  const counts = { right: int(t ? t.right : sum('right')), partly: int(t ? t.partly : sum('partly')), wrong: int(t ? t.wrong : sum('wrong')), not_sure: int(t ? t.not_sure : sum('not_sure')) };
  const decided = counts.right + counts.partly + counts.wrong;
  const total = Math.max(int(t ? t.reviews : r.total), decided + counts.not_sure);
  const serverRate = num(r.agreement_rate !== undefined ? r.agreement_rate : r.agreement && r.agreement.rate);
  const rate = decided ? agreementOf(counts) : serverRate;                    // from the counts when there are any; the server's own number only when there is nothing to count
  const reasons = (list) => arr(list).filter((x) => x && typeof x.code === 'string').map((x) => ({ code: x.code, label: textOf(x.label, 60) || x.code.replace(/_/g, ' '), n: int(x.n !== undefined ? x.n : x.count) })).filter((x) => x.n > 0).sort((a, b) => b.n - a.n);
  const av = r.available && typeof r.available === 'object' ? r.available : {};
  const engines = arr(r.engines).length ? arr(r.engines) : arr(av.engines);
  const versionsRaw = arr(r.versions).length ? arr(r.versions) : arr(av.versions);
  const byVersion = new Map();
  for (const v of versionsRaw) {
    if (!v || typeof v !== 'object') continue;
    const key = textOf(v.key !== undefined ? v.key : v.engine, 40);
    if (!key) continue;
    byVersion.set(key, (byVersion.get(key) || 0) + int(v.n !== undefined ? v.n : v.count));
  }
  return {
    total, counts, decided, rate, caution: total ? cautionFor(decided) : null, items,
    wrongReasons: reasons(r.top_wrong_reasons || r.wrong_reasons), partlyReasons: reasons(r.partly_reasons),
    weakest: weakestOf(items),
    engines: engines.filter((e) => e && (e.key || e.key === '')).map((e) => ({ key: String(e.key), label: textOf(e.label, 40) || engineLabel(e.key), n: int(e.n !== undefined ? e.n : e.count) })).filter((e) => e.key),
    versions: [...byVersion.entries()].sort((a, b) => (a[0] < b[0] ? -1 : 1)).map(([key, n]) => ({ key, label: `Version ${key}`, n })),
    how: textOf(r.how, 400) || HOW_AGREEMENT,
    teach: r.teach && typeof r.teach === 'object' && Number.isFinite(Number(r.teach.have)) ? { have: int(r.teach.have), need: int(r.teach.need) || MIN_TEACH, ready: !!r.teach.ready, text: textOf(r.teach.text, 200) } : null,
    exports: arr(r.exports).filter((e) => e && typeof e === 'object' && e.folder).map((e) => ({ name: textOf(e.name, 40), folder: textOf(e.folder, 400), when: textOf(e.created_at, 40), train: e.counts ? int(e.counts.train) : null, heldout: e.counts ? int(e.counts.eval !== undefined ? e.counts.eval : e.counts.heldout) : null })).slice(0, 5),
    storage: r.storage && typeof r.storage === 'object' ? { path: textOf(r.storage.path, 400), folder: textOf(r.storage.folder, 400), exports: textOf(r.storage.exports_folder, 400), text: textOf(r.storage.text, 400), exists: !!r.storage.exists } : null,
  };
}

// The answer to "make the teaching files": where the files are, which ones, and how many examples went where.
// The server names the held-back count "eval" (older notes say "heldout"); both are read.
const ruleOf = (v) => (typeof v === 'string' ? v : v && typeof v === 'object' && typeof v.rule === 'string' ? v.rule : '');      // the split rule is a sentence, or an object that holds the sentence as "rule"
export function normaliseExport(raw) {
  const r = raw && typeof raw === 'object' ? raw : {};
  const c = r.counts && typeof r.counts === 'object' ? r.counts : {};
  const m = r.manifest && typeof r.manifest === 'object' ? r.manifest : {};
  const files = arr(r.files).map((f) => (typeof f === 'string' ? f : f && (f.name || f.path) ? String(f.name || f.path) : '')).filter(Boolean).map((f) => f.split('/').pop());
  const first = (...v) => v.find((x) => x !== undefined && x !== null);
  return {
    folder: textOf(r.folder, 400), files, train: int(c.train), heldout: int(first(c.heldout, c.held_out, c.eval)),
    skippedNotSure: int(c.skipped_not_sure), droppedShared: int(c.dropped_shared_quote),
    statement: textOf(r.statement || m.statement || m.note || m.plain_statement, 300) || 'Not proven. Small data. A few dozen reviews can easily make a model worse, so test it on the held-back file first.',
    rule: textOf(ruleOf(m.split_rule) || ruleOf(m.split), 400), contains: textOf(m.contains, 300),
  };
}
// { have, need } from a "too few reviews" answer, wherever the server put the numbers.
export function tooFewFrom(err) {
  const d = err && err.data && typeof err.data === 'object' ? err.data : {};
  const have = num(d.have), need = num(d.need);
  if (have !== null || need !== null || /too_few/i.test(String(err && err.code))) return { have: have === null ? 0 : int(have), need: need === null ? MIN_TEACH : int(need) };
  return null;
}
// The name on the reviews: letters, numbers, spaces and . ' - only, at most NAME_MAX characters. 'Me' when nothing is left.
export function cleanName(v) {
  let t = String(v == null ? '' : v).replace(/[^\p{L}\p{N}_ .'’-]/gu, '').replace(/\s+/g, ' ').trim(), digits = 0;
  t = [...t].filter((c) => !/\p{N}/u.test(c) || ++digits <= 4).join('');                  // the server allows at most 4 digits in a name (so a phone number cannot be typed in)
  t = t.slice(0, NAME_MAX).trim();
  return t || 'Me';
}
export function folderText(folder, file = 'ptb_reviews.db') {
  const f = clean(folder);
  if (!f) return '';
  return /\.db$/i.test(f) ? f : `${f.replace(/\/+$/, '')}/${file}`;
}

/* ---------- plain error words ---------- */
export function reviewErrorText(err) {
  const code = String(err?.code || '').toLowerCase(), status = Number(err?.status) || 0;
  if (code === 'network' || (status === 0 && !code)) return 'We could not reach PTB. Check that it is still running, then try again.';
  if (status === 404 && /job/.test(code)) return 'That run is gone, so Felixa cannot find this item any more.';
  if (status === 409 || code === 'result_not_ready') return 'There is no result to review yet. Try again in a moment.';
  if (code === 'review_file_unreadable') return 'The review file could not be used. You can remove it with Delete all my reviews.';
  if (code === 'review_folder_not_writable') return 'Felixa cannot write in the reviews folder, so nothing was kept. Check the folder and the free space on the disk.';   // the server's words (review_store.UNWRITABLE_TEXT), letter for letter
  if (code === 'review_file_busy') return 'The review file is busy. Try again in a moment.';                                                                            // review_store.BUSY_TEXT
  if (status === 404 || /item_not_found/.test(code)) return 'Felixa could not find this item in the results.';
  if (status === 422 || /invalid|validation|bad_request/.test(code)) return 'That answer was not accepted. Please pick again.';
  if (status === 429) return 'Too many requests at once. Wait a moment and try again.';
  return 'Something went wrong. Nothing was saved.';
}

/* ---------- what the server says about the review file (GET /api/review/status) ---------- */
export function normaliseStatus(raw) {
  const o = raw && typeof raw === 'object' ? raw : {};
  return {
    enabled: !!o.enabled, consent_given: !!o.consent_given, count: int(o.count), folder: textOf(o.folder, 400), path: textOf(o.path, 400), exports_folder: textOf(o.exports_folder, 400),
    storage_text: textOf(o.storage_text, 500), consent_text: textOf(o.consent_text, 400), min_to_teach: int(o.min_to_teach) || MIN_TEACH, problem: textOf(o.problem, 300),
  };
}

/* ---------- the plain steps of "How to teach your local AI" ---------- */
// The server gives these steps (GET /api/review/guide) and the page shows them as they are. This copy is used only when the server has none.
export const FALLBACK_GUIDE = {
  title: 'How to teach your local AI',
  intro: 'Your reviews can teach a small AI that runs on this computer. Felixa only prepares the files. It does not train anything, and it does not download anything.',
  steps: [
    { title: 'Review enough items', text: `You need at least ${MIN_TEACH} reviews that say Right, Partly right or Wrong. Not sure does not count. More is better.` },
    { title: 'Make the teaching files', text: 'Press the button above. Felixa writes a folder on this computer. It holds the teaching file, a file kept apart to test with, a list of what is inside and an example Modelfile.' },
    { title: 'Train an adapter', text: 'An adapter is a small add-on file. It changes how a big AI model answers, and the big model stays as it is. You make it with a training tool of your own. Use the teaching file only. Never train on the file that was kept apart.' },
    { title: 'Give the adapter to Ollama', text: 'A Modelfile is a short recipe for Ollama. It names the base model and the adapter. Copy the example, set the two names, save it as Modelfile and run the command. The adapter must come from the same base model.', command: 'ollama create ptb-taught -f Modelfile' },
    { title: 'Test before you trust', text: 'Press Evaluate against my reviews and pick the new model. It is tested only on the examples that were kept apart. Compare it with the word rules. If it is not better, do not use it.' },
    { title: 'Use it, or not', text: 'To use it, pick it in the Engine step under Local AI (Ollama). Nothing changes until you pick it. You can delete all your reviews and files at any time.' },
  ],
  words: [
    { term: 'Teaching file', text: 'One example on each line: a few masked messages, the item that was found, and your answer.' },
    { term: 'Held-back examples', text: 'Examples from chats the AI never learns from. They show if it really got better.' },
    { term: 'Adapter', text: 'A small file made by a training tool. It adds what was learned to a base model.' },
    { term: 'Modelfile', text: 'A short text file that tells Ollama which base model to start from and which adapter to add.' },
    { term: 'Masked quote', text: 'A short piece of a message. Felixa hides names, links, emails and phone numbers where it can see them, and it can miss one. The speakers are P1, P2 and so on.' },          // letter for letter the server's guide (review_export.py): names are not always found (audit wave 4, MC-02)
  ],
  limits: ['Not proven. Small data. A few dozen reviews can teach a small AI only a little, and they can make it worse.', 'A reviewer can be wrong too. The files hold your answers, not the truth.'],
};
export function normaliseGuide(raw) {
  const r = raw && typeof raw === 'object' ? raw : null;
  const steps = arr(r && r.steps).filter((x) => x && typeof x.title === 'string' && typeof x.text === 'string').map((x) => ({ title: textOf(x.title, 80), text: textOf(x.text, 600), command: typeof x.command === 'string' ? textOf(x.command, 120) : '' })).slice(0, 12);
  if (!steps.length) return null;
  const pairs = (list, a, b) => arr(list).filter((x) => x && typeof x[a] === 'string' && typeof x[b] === 'string').map((x) => ({ term: textOf(x[a], 60), text: textOf(x[b], 400) }));
  return { title: textOf(r.title, 80) || FALLBACK_GUIDE.title, intro: textOf(r.intro, 500), steps, words: pairs(r.words, 'term', 'text').slice(0, 10), limits: arr(r.limits).filter((x) => typeof x === 'string').map((x) => textOf(x, 400)).slice(0, 6) };
}

/* ---------- "Check against my reviews" ---------- */
// The server's view: { id, state, heldout: { examples, runs }, rules: summary, ai: null | { state, engine, progress: { done, total }, result: summary, error }, statement }
// and a summary is { method, engine, examples, heldout, capped, skipped, agreement: { rate, then_rate, caution }, text, how, statement }.
const summaryRun = (x, label) => {
  const a = x && typeof x.agreement === 'object' && x.agreement ? x.agreement : {};
  return { label, method: textOf(x && x.method, 20), text: textOf(x && x.text, 400), n: int(x && x.examples), rate: num(a.rate), then: num(a.then_rate), caution: a.caution ? textOf(a.caution, 100) : null, capped: !!(x && x.capped) };
};
export function normaliseEval(raw) {
  const r = raw && typeof raw === 'object' ? raw : {};
  const runs = [];
  if (r.rules && typeof r.rules === 'object') runs.push(summaryRun(r.rules, 'The word rules'));
  const ai = r.ai && typeof r.ai === 'object' ? r.ai : null;
  let aiState = null;
  if (ai) {
    const e = ai.engine && typeof ai.engine === 'object' ? ai.engine : {}, label = `${engineLabel(e.key)}${e.model ? `: ${e.model}` : ''}`;
    const pr = ai.progress && typeof ai.progress === 'object' ? ai.progress : {};
    aiState = { state: ai.state === 'running' ? 'running' : ai.state === 'error' ? 'error' : 'done', label, done: int(pr.done), total: int(pr.total), error: ai.error && ai.error.message ? textOf(ai.error.message, 200) : null };
    if (ai.result && typeof ai.result === 'object') runs.push(summaryRun(ai.result, label));
  }
  const h = r.heldout && typeof r.heldout === 'object' ? r.heldout : {};
  const how = (r.rules && r.rules.how) || (ai && ai.result && ai.result.how) || '';
  return { id: typeof r.id === 'string' ? r.id : null, state: r.state === 'running' ? 'running' : 'done', heldout: int(h.examples), chats: int(h.runs), runs, ai: aiState,
    statement: textOf(r.statement, 200) || 'Not proven. Small data. A few examples cannot show that an engine is good.', how: textOf(how, 500) };
}

/* ---------- what the file keeps: the list of kept reviews ---------- */
export function normaliseList(raw) {
  const r = raw && typeof raw === 'object' ? raw : {};
  const quote = (q) => ({ who: textOf(q && q.who, 6), text: textOf(q && q.text, 260) });
  const okQuote = (q) => q && typeof q === 'object' && typeof q.text === 'string' && q.text.trim();
  const reviews = arr(r.reviews).filter((x) => x && typeof x === 'object' && Number.isFinite(Number(x.id)) && VERDICTS.includes(x.verdict) && TYPES.includes(x.item_type)).map((x) => ({
    id: Number(x.id), type: x.item_type, key: textOf(x.item_key, 80), name: textOf(x.name, 80) || textOf(x.item_key, 80), verdict: x.verdict,
    reasons: arr(x.reasons).map((c) => textOf(c, 60)).slice(0, MAX_REASONS), when: textOf(x.updated_at || x.created_at, 40), reviewer: textOf(x.reviewer, 24),
    quotes: arr(x.excerpts).filter(okQuote).map(quote).slice(0, 3), before: arr(x.context_before).filter(okQuote).map(quote).slice(0, 2),
    level: num(x.engine_level), conf: x.engine_confidence !== undefined && x.engine_confidence !== null ? x.engine_confidence : x.engine_band || null,
    agrees: x.agreement && typeof x.agreement.agrees === 'boolean' ? x.agreement.agrees : null,
  }));
  return { total: Math.max(int(r.total), reviews.length), reviews };
}

/* ---------- the messages of one item, as the server gives them (GET /api/review/context) ---------- */
// Each message has a role ("context": just before the first quote, "evidence": the quote itself) and a kind ("text", "withheld" or "pasted"). The page's own notes
// (the words that stood out) stay with their message number. An older shape put the role in "kind"; that is read too.
export function fromContext(raw, local) {
  const list = arr(raw && raw.messages).filter((m) => m && typeof m.text === 'string' && m.text.trim());
  if (!list.length) return null;
  const notes = new Map(arr(local).filter((m) => m && m.n !== null && m.n !== undefined && m.note).map((m) => [m.n, m.note]));
  const rows = list.map((m) => ({
    n: num(m.n), who: clean(m.who), text: clean(m.text), note: notes.get(num(m.n)) || '',
    role: m.role === 'context' || m.kind === 'context' ? 'context' : 'evidence',
    kind: m.kind === 'withheld' || m.kind === 'pasted' ? m.kind : 'text',
  }));
  return { ctx: rows.filter((m) => m.role === 'context'), msgs: rows.filter((m) => m.role !== 'context') };
}

