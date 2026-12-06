/* Teach, Play mode (#play): the phone-first way to rate chats. One chat is one round. The rater is asked simple questions, one at a time, and taps the message.
   BLIND FIRST: the readers' (Ollama's and Claude's) marks are never drawn while the rater answers. They appear only at the reveal after the last question.
   The answers are saved through the same route and in the same format as the desktop screen (POST /api/teach/answer, block tie and block th, choice a / b / n and own marks).
   The choice and the body come from blockChoice() and answerBody() in teach.js, the one place the desktop screen uses too.
   Fun that does not bias labels: XP per finished chat, a daily goal of PLAY_GOAL chats, a day streak, levels, a short celebration, a progress bar. There is no reward or timer for speed,
   no reward for agreeing with a reader, no leaderboard, and no sign of which chats are known-answer chats (gold). Streak and XP are worked out from the times of the rater's own answers; nothing here is needed for correctness. */

const PLAY_GOAL = 10;       // chats per day. A plain constant on purpose: nobody changes it from the page.
const PLAY_XP = 10;         // XP for each finished chat. The same for every chat: nothing for speed, nothing for agreeing with a reader.
const PLAY_LEVELS = [[0, "Newcomer"], [30, "Reader"], [100, "Spotter"], [250, "Sharp eye"], [500, "Steady rater"], [1000, "Trusted rater"]];

/* The questions, in the order of the definitions page (docs/MARKS_DEFINITIONS_v2_DRAFT.md), then Toxic and High risk.
   step is the block the answer is saved in: 0 is block "tie" (T, I, E, B), 1 is block "th" (D, Toxic, High risk). multi: any number of messages. */
const PLAY_Q = [
  { k: "T", step: 0, multi: false, q: "Where does the tension start?", help: "Tap the message that cooled the mood or set the other person off (they reply upset, irritated, anxious, confused, sarcastic or flat).", more: "T is the first action and reaction. The action is the message you tap: it cools the mood or sets the other person off, and nobody is attacked yet. Signs on the action, compared with how that person usually writes: less effort (\"ok\", \"fine\"); less warmth (no thanks or greeting they usually write); more distance (\"let's keep it professional\"); not engaging (a question goes unanswered, \"maybe, we'll see\"); a flat or negative verdict (\"it's fine\", \"not my problem\"); a limit or a no after a warm stretch (\"not now\", \"I can't\"); a late reply (much slower than usual, when the chat has times); or a tense tone in the sender's own message (sarcastic, sharp, off-topic, self-centred, upset). The reaction is a reply by a different person within 3 messages that shows upset, irritation, sarcasm, a dismissive answer, a self-centred answer or confusion. No visible reaction, no T. What the sender meant does not matter. Example: 1 Ann: did you read my draft? 2 Bob: yes. 3 Ann: and? 4 Bob: it's fine. 5 Ann: fine?? ok. T is message 4 (flat verdict), and message 5 is the reaction." },
  { k: "T_react", step: 0, multi: true, react: true, q: "Where does the tension show in the replies?", help: "Tap each message that shows a tense signal, then pick what it shows. The reaction can come from either side after T, and it can come again later.", more: "Kinds: upset (\"I always mess up\", over-apologising); irritated (\"whatever\", \"seriously??\"); sarcasm (\"sure, if you say so\"); dismissive (answers something else, shrugs it off); self-centred (\"what about me?\"); confused (\"what do you mean?\", \"are you mad?\"). One kind per message: if two fit, pick the clearer one. A message can be T\u2032 and also I, E or D. T\u2032 is never on the T message.", once: "T needs a visible reaction. With none, you may want to reconsider T." },
  { k: "I", step: 0, multi: true, again: true, q: "Where is a person attacked or pressed?", help: "A person is blamed, belittled, pressed after a clear no, or threatened. Tap each message. The first one is the incident, the others are repeats." },
  { k: "E", step: 0, multi: true, again: true, q: "Where does it get worse or turn into a back-and-forth?", help: "The other side hits back, it gets raised, or others join in. Tap each message. The first one is the escalation, the others are repeats." },
  { k: "B", step: 0, multi: false, once: "The breakdown is marked once: the first message where it stops working.", q: "Does it break down?", help: "After this message the chat can no longer work as a normal exchange: open abuse, someone leaves or goes silent. Tap that message." },
  { k: "de", step: 1, multi: true, q: "Did anyone try to calm it?", help: "A sorry, backing down, a break, a fair offer, kindness in reply to hostility. Tap every message that does this." },
  { k: "tox", step: 1, multi: true, q: "Is anyone insulted, mocked or shamed?", help: "Name-calling, mocking, swearing at someone. It hurts feelings, but nobody's body is in danger. Tap every such message." },
  { k: "hr", step: 1, multi: true, q: "Is anyone in danger?", help: "A threat or plan to hurt someone, a weapon, self-harm, or grooming or exploiting a child. A human must look now. Tap every such message." },
  { k: "empathy", step: 2, multi: true, q: "Where does someone show care or understanding?", help: "A message that notices another person's feelings, supports them or answers them kindly. Tap every such message, or none if there is none. This teaches both Hermit and Phantom." },
  { k: "conflict", step: 2, multi: true, q: "Where do people openly oppose or blame each other?", help: "Open disagreement, a dispute, blame (\"you never listen\", \"that is not true\"). Tap every such message, or none. This teaches both Hermit and Phantom." },
  { k: "passive", step: 2, multi: true, q: "Where is there a dig?", help: "Sarcasm or a sly remark with no open hostility (\"sure, great job\"). Tap every such message, or none. This teaches both Hermit and Phantom." },
];
const PLAY_NAME = { T: "T (tension)", T_react: "T\u2032 (reaction)", I: "I (incident)", E: "E (escalation)", B: "B (breakdown)", de: "D (calming)", tox: "Toxic", hr: "High risk", empathy: "Empathy", conflict: "Conflict", passive: "Passive-aggressive" };
const PLAY_SHORT = { T: "T", T_react: "T\u2032", I: "I", E: "E", B: "B", de: "D", tox: "Toxic", hr: "High risk", empathy: "Empathy", conflict: "Conflict", passive: "Passive" };
const PLAY_WHAT = { T: "the first tension", T_react: "a tense reaction", I: "the first attack or pressure", E: "the first escalation", B: "the breakdown", de: "calming", tox: "Toxic", hr: "High risk", empathy: "empathy", conflict: "conflict", passive: "a dig" };

/* T-prime: the six kinds, with a plain one-line example each. The ids are the stored words (docs/TENSION_SIGNALS.md). */
const PLAY_KINDS = [
  { id: "upset", label: "Upset", ex: "\"I always mess up\", over-apologising" },
  { id: "irritated", label: "Irritated", ex: "\"whatever\", \"seriously??\"" },
  { id: "sarcasm", label: "Sarcasm", ex: "\"sure, if you say so\"" },
  { id: "dismissive", label: "Dismissive", ex: "answers something else, shrugs it off" },
  { id: "self_centred", label: "Self-centred", ex: "\"what about me?\"" },
  { id: "confused", label: "Confused", ex: "\"what do you mean?\", \"are you mad?\"" },
];
const PLAY_KIND_SAW = { upset: "upset", irritated: "irritation", sarcasm: "sarcasm", dismissive: "a dismissive reply", self_centred: "a self-centred reply", confused: "confusion" };
const playKindLabel = (id) => (PLAY_KINDS.find((k) => k.id === id) || { label: id }).label;
/* ---------- pure helpers (also loaded by the tests with node) ---------- */
const pHas = (x) => Number.isInteger(x);
const pAll = (x) => (Array.isArray(x) ? [...new Set(x.filter(pHas))].sort((a, b) => a - b) : pHas(x) ? [x] : []);   // one mark or a list of marks, as a sorted list
const pFirst = (x) => { const a = pAll(x); return a.length ? a[0] : null; };                                           // the first one: T and B have one, I and E may have repeats
const pReact = (x) => { const m = new Map(); (Array.isArray(x) ? x : []).forEach((r) => { if (r && pHas(r.n) && PLAY_KINDS.some((k) => k.id === r.kind) && !m.has(r.n)) m.set(r.n, r.kind); }); return [...m].sort((a, b) => a[0] - b[0]).map(([n, kind]) => ({ n, kind })); };   // T-prime entries: {n, kind}, one per message, sorted
/* Why message n cannot carry mark k, given the answers so far (T and B hold one message, I and E may hold several). null when it can. The same rules as the desktop screen and the server:
   the first T, then the first I, then the first E, then B, each on a later message; I and E may share one; T and B sit on a message of their own. */
function playBlocked(k, n, ans) {
  const a = ans || {}, T = pFirst(a.T), I = pFirst(a.I), E = pFirst(a.E);
  if (k === "T_react") { if (T === null) return "T\u2032 needs a T first."; if (n === T) return "T\u2032 never sits on the T message."; if (n < T) return `T\u2032 comes after T (message ${T + 1}).`; return null; }
  if (k === "I") { if (T !== null && n === T) return "T and I never sit on the same message."; if (T !== null && n < T) return `I comes after T (message ${T + 1}).`; }
  if (k === "E") { if (T !== null && n === T) return "T and E never sit on the same message."; if (T !== null && n < T) return `E comes after T (message ${T + 1}).`; if (I !== null && n < I) return `E cannot come before I (message ${I + 1}).`; }
  if (k === "B") {
    const last = Math.max(-1, ...[T, I, E].filter((x) => x !== null)), taken = [...pAll(a.T), ...pAll(a.I), ...pAll(a.E)];
    if (last >= 0 && n < last) return `B comes after message ${last + 1}.`;
    if (taken.includes(n)) return `B needs a message of its own (message ${n + 1} has another mark).`;
  }
  return null;
}
/* The one-line rule shown above the chat for a question. */
function playRule(k, ans) {
  const a = ans || {}, T = pFirst(a.T), I = pFirst(a.I), E = pFirst(a.E);
  if (k === "T_react") return T !== null ? `T\u2032 comes after T (message ${T + 1}), never on its message.` : "";
  if (k === "I" && T !== null) return `I comes after T (message ${T + 1}) and never on its message.`;
  if (k === "E" && (T !== null || I !== null)) return I !== null ? `E comes at or after I (message ${I + 1}), and after T.` : `E comes after T (message ${T + 1}).`;
  if (k === "B") { const last = Math.max(-1, ...[T, I, E].filter((x) => x !== null)); if (last >= 0) return `B comes after message ${last + 1} and has a message of its own.`; }
  return "";
}
/* The marks as the desktop screen holds them: lists for every kind (the first of each list is the first T, I, E or B; later ones are repeats of I and E). */
function playOwn(ans) {
  const own = { T: [], I: [], E: [], B: [], tox: [], hr: [], de: [], T_react: pReact((ans || {}).T_react) };
  ["T", "I", "E", "B", "tox", "hr", "de"].forEach((k) => { own[k] = pAll((ans || {})[k]); });
  return own;
}
/* ---------- time: a message carries only "HH:MM" (never a date). Times are read as minutes; a clear wrap past midnight starts the next day; a step back that is not a wrap is out of order and is not used. ---------- */
const PLAY_GAP_MIN = 5;                 // a gap chip shows between two messages this many minutes apart or more
function playMin(t) {
  const m = /^(\d{1,2}):(\d{2})(?::(\d{2}))?$/.exec(String(t === undefined || t === null ? "" : t).trim());
  if (!m) return null;
  const h = +m[1], mi = +m[2], s = m[3] === undefined ? 0 : +m[3];
  return h > 23 || mi > 59 || s > 59 ? null : h * 60 + mi + s / 60;
}
/* One entry per message: {m: minutes since the first day began, day: 0, 1 ...} or null when the time is missing, unreadable or out of order. */
function playTimes(messages) {
  let day = 0, last = null;
  return (messages || []).map((x) => {
    const v = playMin(x && x.t);
    if (v === null) return null;
    let c = day * 1440 + v;
    if (last !== null && c < last) { if (last - c > 720) { day++; c += 1440; } else return null; }      // a drop of more than 12 hours is midnight; a small step back is out of order
    last = c;
    return { m: c, day };
  });
}
function playDur(d) {
  d = Math.round(d);
  if (d < 1) return "under 1 min";
  if (d < 60) return `${d} min`;
  const h = Math.floor(d / 60), r = d % 60;
  return r ? `${h} h ${r} min` : `${h} h`;
}
/* The chip between two neighbouring messages: null when either time is missing or the gap is under PLAY_GAP_MIN minutes. */
function playGap(a, b) {
  if (!a || !b) return null;
  const d = b.m - a.m;
  return d >= PLAY_GAP_MIN ? `${playDur(d)} later${b.day > a.day ? ", next day" : ""}` : null;
}
/* T-prime in the time frame: the time from T to the first T-prime, or null when either has no time. Information only. */
function playReactAfter(messages, marks) {
  const T = pFirst((marks || {}).T), r = pReact((marks || {}).T_react);
  if (T === null || !r.length) return null;
  const times = playTimes(messages), a = times[T], b = times[r[0].n];
  return a && b ? `Reaction after ${playDur(b.m - a.m)}` : null;
}
const PLAY_SEG = { T: "tension", I: "incident", E: "escalation", B: "breakdown" };
const PLAY_NA = "time not available";
/* The time between two marked messages (a, b are message numbers from 0): text, or "time not available". Never computed from a message without a time. */
function playSpan(times, a, b) {
  const x = times[a], y = times[b];
  return x && y ? (b === a ? "same message" : playDur(y.m - x.m)) : PLAY_NA;
}
/* The time frame of one set of marks: from the first T to the first I, to the first E, to B, and the whole run. */
function playFrame(messages, marks) {
  const times = playTimes(messages), at = {};
  ["T", "I", "E", "B"].forEach((k) => { const v = pFirst((marks || {})[k]); if (v !== null && v < messages.length) at[k] = v; });
  const chain = ["T", "I", "E", "B"].filter((k) => at[k] !== undefined);
  if (chain.length < 2) return { rows: [], whole: null, text: "Mark at least two of T, I, E and B to see a time frame." };
  const cap = (s) => s[0].toUpperCase() + s.slice(1);
  const rows = chain.slice(1).map((k, i) => { const p = chain[i]; return { label: `${cap(PLAY_SEG[p])} to ${PLAY_SEG[k]}`, text: playSpan(times, at[p], at[k]) }; });
  const whole = { label: "Whole run", text: playSpan(times, at[chain[0]], at[chain[chain.length - 1]]) };
  return { rows, whole, text: [...rows, whole].map((r) => `${r.label}: ${r.text}`).join("; ") };
}
/* ---------- the focused view: only the runs of messages that matter. Message numbers are always the real ones. ---------- */
const PLAY_FULL_ONE_IN = 5;             // 1 chat in this many is shown in full with no trimming, chosen by a stable hash of the chat and the rater. The rater is not told which.
const PLAY_CTX_FLAG = 2;                // context before and after a Toxic or High Risk message
const PLAY_CTX_MARK = 1;                // context before and after a T, I, E or B
const PLAY_MERGE = 2;                   // runs with this many hidden messages or fewer between them are joined into one
const PLAY_EDGE = 3;                    // a calm chat shows this many messages at each end
function playHash(s) { let h = 2166136261; for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619) >>> 0; return h >>> 0; }
const playFullView = (itemId, raterId) => playHash(String(itemId) + "|" + String(raterId || "")) % PLAY_FULL_ONE_IN === 0;
/* The message numbers a reader's note names ("Message 4", "messages 3, 5 and 6"), 0-based, inside the chat. */
function playWhyNums(why, n) {
  const out = new Set(), re = /\bmessages?\s+(\d+(?:\s*(?:,|&|and|to|-|–)\s*\d+)*)/gi;
  let m; while ((m = re.exec(String(why || "")))) (m[1].match(/\d+/g) || []).forEach((x) => { const i = +x - 1; if (i >= 0 && i < n) out.add(i); });
  return [...out].sort((a, b) => a - b);
}
/* The messages a suggested pattern rests on, before the rater has answered: the numbers in the note plus the readers' marks of the kinds the pattern uses. */
function playEvidence(item, pm, key, why) {
  const n = item.messages.length, ev = new Set(playWhyNums(why, n)), use = (pm && pm[key]) || {};
  [item.a, item.b].forEach((m) => ["T", "I", "E", "B"].forEach((k) => { if (use[k] && pHas((m || {})[k])) ev.add(m[k]); }));
  return [...ev].sort((a, b) => a - b);
}
/* Which messages the focused view shows: every message of a suggested pattern's whole span, Toxic and High Risk with 2 around, T, I, E, B with 1 around; short hidden stretches are closed up.
   Returns {visible: [bool per message], flagged}. A chat with nothing flagged shows its first and last messages. */
function playFocusPlan(item, pm) {
  const n = item.messages.length, ranges = [], add = (a, b) => ranges.push([Math.max(0, a), Math.min(n - 1, b)]);
  [item.a, item.b].forEach((m) => {
    m = m || {};
    ["tox", "hr"].forEach((k) => (m[k] || []).forEach((i) => { if (pHas(i)) add(i - PLAY_CTX_FLAG, i + PLAY_CTX_FLAG); }));
    ["T", "I", "E", "B"].forEach((k) => { if (pHas(m[k])) add(m[k] - PLAY_CTX_MARK, m[k] + PLAY_CTX_MARK); });
  });
  const seen = new Set();
  (item.suggestions || []).forEach((s) => { if (!s || seen.has(s.pattern)) return; seen.add(s.pattern); const ev = playEvidence(item, pm, s.pattern, s.why); if (ev.length) add(ev[0], ev[ev.length - 1]); });
  const flagged = ranges.length > 0, vis = new Array(n).fill(false);
  if (flagged) ranges.forEach(([a, b]) => { for (let i = a; i <= b; i++) vis[i] = true; });
  else for (let i = 0; i < n; i++) vis[i] = n <= 2 * PLAY_EDGE + 2 || i < PLAY_EDGE || i >= n - PLAY_EDGE;
  if (flagged) { let i = 0; while (i < n) { if (vis[i]) { i++; continue; } let j = i; while (j < n && !vis[j]) j++; if (j - i <= PLAY_MERGE) for (let q = i; q < j; q++) vis[q] = true; i = j; } }
  return { visible: vis, flagged };
}
/* Runs of shown messages and gap lines between them: [{type: "run" | "gap", from, to}]. extra: message numbers that must show too (the rater's own marks, opened gaps). */
function playLayout(visible, extra) {
  const out = [], n = visible.length, ex = extra || new Set();
  let i = 0;
  while (i < n) { const v = visible[i] || ex.has(i); let j = i; while (j < n && (visible[j] || ex.has(j)) === v) j++; out.push({ type: v ? "run" : "gap", from: i, to: j - 1 }); i = j; }
  return out;
}
/* ---------- pattern step ---------- */
/* The candidates: only the patterns a reader suggested for this chat, each once, strongest first (named by more readers, then fits the rater's marks better, then the order given).
   No reader's name is kept: the step is blind to who said what. own is the rater's marks as lists. */
function playCandidates(item, pm, own, libKeys) {
  const n = item.messages.length, by = new Map();
  (item.suggestions || []).forEach((s, i) => {
    if (!s || !s.pattern || (libKeys && !libKeys.has(s.pattern))) return;
    const r = by.get(s.pattern) || { key: s.pattern, readers: new Set(), why: "", nums: new Set(), order: i };
    r.readers.add(s.reader || "?"); if (!r.why && s.why) r.why = s.why; playWhyNums(s.why, n).forEach((x) => r.nums.add(x)); by.set(s.pattern, r);
  });
  const fit = (key) => { const use = ["T", "I", "E", "B"].filter((k) => pm && pm[key] && pm[key][k]); return use.length ? use.filter((k) => (own[k] || []).length).length / use.length : 0; };
  return [...by.values()].map((r) => {
    const use = ["T", "I", "E", "B"].filter((k) => pm && pm[r.key] && pm[r.key][k]);
    const rests = use.map((k) => ({ k, ns: [...(own[k] || [])] })).filter((x) => x.ns.length), noted = [...r.nums].sort((a, b) => a - b);
    const hl = [...new Set([...rests.flatMap((x) => x.ns), ...noted])].sort((a, b) => a - b);
    return { key: r.key, strength: r.readers.size, fit: fit(r.key), order: r.order, why: r.why, rests, noted, hl };
  }).sort((a, b) => b.strength - a.strength || b.fit - a.fit || a.order - b.order);
}
/* What the pattern step stores: "none", or the library keys the rater said yes to (and any they added), each once. The server sorts and checks them. */
function playPatternValue(keys) { const k = [...new Set(keys)].sort(); return k.length ? k : "none"; }
/* Day numbers in the person's own time zone; a streak counts days in a row on which at least one chat was finished. */
const pDay = (ts) => { const d = new Date(ts * 1000); return Math.floor(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 86400000); };
function playStats(finished, nowSec) {
  const days = new Set((finished || []).map(pDay)), today = pDay(nowSec);
  const todayN = (finished || []).filter((t) => pDay(t) === today).length;
  let streak = 0, d = days.has(today) ? today : today - 1;       // a streak stays alive until the end of the day after the last finished chat
  while (days.has(d)) { streak++; d--; }
  const xp = (finished || []).length * PLAY_XP;
  let lv = 0; PLAY_LEVELS.forEach(([from], i) => { if (xp >= from) lv = i; });
  const from = PLAY_LEVELS[lv][0], next = PLAY_LEVELS[lv + 1] ? PLAY_LEVELS[lv + 1][0] : null;
  return { today: todayN, goal: PLAY_GOAL, goalMet: todayN >= PLAY_GOAL, streak, xp, level: lv + 1, levelName: PLAY_LEVELS[lv][1], from, next, toNext: next === null ? 0 : next - xp, pct: next === null ? 100 : Math.round((100 * (xp - from)) / (next - from)) };
}
const pInitials = (w) => { const p = String(w || "?").trim().split(/[\s_.-]+/).filter(Boolean); return (p.length > 1 ? p[0][0] + p[1][0] : (p[0] || "?").slice(0, 2)).toUpperCase(); };
const pList = (ns) => (ns && ns.length ? ns.map((n) => n + 1).join(", ") : "none");
if (typeof module !== "undefined" && module.exports) module.exports = { PLAY_KINDS, PLAY_KIND_SAW, pReact, playReactAfter, playBlocked, playRule, playOwn, playStats, pInitials, PLAY_Q, PLAY_GOAL, PLAY_XP, PLAY_LEVELS, playMin, playTimes, playGap, playDur, playSpan, playFrame, PLAY_FULL_ONE_IN, playFullView, playHash, playWhyNums, playEvidence, playFocusPlan, playLayout, playCandidates, playPatternValue, pAll, pFirst };

const TeachPlay = (() => {
  if (typeof document === "undefined") return {};
  const P = { stage: "loading", it: null, qi: 0, ans: {}, stack: [], sel: [], stats: null, play: null, msg: "", busy: false, focusQ: false, scrollTo: null, reveal: null, skipped: null, t0: 0, tB: 0, mind: "", fresh: false, whole: false, shown: new Set(), plan: null, fullHash: false, pc: null, kinds: {}, open: null, tP: 0, lib: [], pm: {}, libOk: false };
  const reduced = () => !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const nowSec = () => Math.floor(Date.now() / 1000);
  const rname = (r) => esc(READER[r] || r);
  const q = () => PLAY_Q[P.qi];
  const sensitive = () => !!(P.it && P.it.source === "real");                       // known before the answer. Whether a reader saw High Risk is NOT known until the reveal (that would show a reader's guess).
  const serious = () => sensitive() || !!(P.reveal && P.reveal.hr);                  // real chats and anything with a High Risk mark: calm style, no confetti, no XP animation

  /* ---------- small drawing helpers ---------- */
  const ring = (n, goal, size) => {
    const r = 18, c = 2 * Math.PI * r, f = Math.min(1, n / goal);
    return `<svg class="pl-ring" width="${size}" height="${size}" viewBox="0 0 44 44" role="img" aria-label="${n} of ${goal} chats today"><circle cx="22" cy="22" r="${r}" fill="none" class="rt" stroke-width="5"/>${f ? `<circle cx="22" cy="22" r="${r}" fill="none" class="rf" stroke-width="5" stroke-linecap="round" stroke-dasharray="${(c * f).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 22 22)"/>` : ""}<text x="22" y="26.5" text-anchor="middle" class="rn">${n}</text></svg>`;
  };
  const flame = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3c1 4 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-5 1-9z"/></svg>';
  const star = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/></svg>';
  const themeBtn = () => `<button type="button" class="pl-ib" data-pl="theme" aria-label="Switch between the light and the dark theme" aria-pressed="${TeachLab.isDark()}">${TeachLab.isDark() ? "Dark" : "Light"}</button>`;
  const head = (mid, extra = "") => `<header class="pl-top"><a class="pl-ib home" href="#play" data-pl="home" aria-label="Play home">&lsaquo; Home</a><div class="pl-mid">${mid}</div>${extra}${themeBtn()}</header>`;

  /* ---------- screens ---------- */
  function teachingHTML(compact) {
    const t = P.play && P.play.teaching, o = P.play && P.play.owner;
    if (!t) return `<section class="pl-card pl-teach" aria-labelledby="plth"><h2 id="plth">Teaching Ollama</h2><p class="pl-sub">Loading the numbers.</p></section>`;
    const m = t.ollama_match, nm = '<span class="pl-nm">not measured yet</span>';
    const match = m && m.pct !== null ? `<b>${m.pct}%</b> <span class="pl-sub">(${m.same} of ${m.blocks} of your answers${m.blocks < 30 ? ", too few to trust yet" : ""})</span>` : nm;
    const rows = [
      ["Chats you have answered", `<b>${t.mine}</b>`],
      [`Chats where at least ${t.agree_min} people gave the same turning points`, `<b>${t.agreeing_chats}</b> <span class="pl-sub">can enter training</span>`],
      ["How often Ollama's marks matched yours so far", match],
    ];
    const owner = o ? `<div class="pl-own"><a class="pl-link" href="${esc(o.train_url)}" download>Training file</a><span class="pl-sub">${o.train_chats} ${o.train_chats === 1 ? "chat" : "chats"} in it now</span>
      <p class="pl-sub">${o.last_model ? `Last model result: <b>${esc(o.last_model.version || "unnamed")}</b>${o.last_model.date ? ", " + esc(o.last_model.date) : ""}, trained on ${o.last_model.n_train_chats} chats. ${Object.entries(o.last_model.report || {}).slice(0, 3).map(([k, v]) => `${esc(k.replace(/_/g, " "))} ${v}`).join(", ")}.` : `Last model result: ${nm}.`} Training runs on the Mac under the gate, not here.</p></div>` : "";
    return `<section class="pl-card pl-teach" aria-labelledby="plth"><h2 id="plth">Teaching Ollama</h2>${compact ? "" : '<p class="pl-sub">Real numbers from the answers saved so far.</p>'}<dl class="pl-dl">${rows.map(([a, b]) => `<div><dt>${a}</dt><dd>${b}</dd></div>`).join("")}</dl>${owner}</section>`;
  }
  function statsRow(st) {
    return `<div class="pl-stats"><span class="pl-stat" title="Day streak">${flame}<b>${st.streak}</b> <span>day streak</span></span><span class="pl-stat">${star}<b>${st.xp}</b> <span>XP</span></span><span class="pl-stat"><span>Level</span> <b>${st.level}</b> <span>${esc(st.levelName)}</span></span></div>
      <div class="pl-xpbar" role="img" aria-label="${st.next === null ? "Top level" : st.toNext + " XP to the next level"}"><progress max="100" value="${st.pct}"></progress><span class="pl-sub">${st.next === null ? "Top level" : st.toNext + " XP to the next level"}</span></div>`;
  }
  /* Which engine is being trained (the crab or the frog), and for the owner a way to add a training set. The same choice as on the desktop pages (teach.js). */
  function engineHomeHTML() {
    const e = S.engine, b = (k, img, name, sub) => `<button type="button" class="pl-engb${e === k ? " on" : ""}" data-engine="${k}" aria-pressed="${e === k}"><img src="/${img}" alt="" width="36" height="36"><span><b>${name}</b><small>${sub}</small></span></button>`;
    return `<section class="pl-card pl-eng" aria-label="Which engine are you training?"><h2>Which engine are you training?</h2><div class="pl-engrow">${b("hermit", "hermit-crab.png", "Hermit", "Escalation, tension")}${b("phantom", "phantom-frog.png", "Phantom", "Tones, Track")}</div>${S.me && S.me.owner ? `<div class="pl-add">${addHTML()}</div>` : ""}</section>`;
  }
  function homeHTML() {
    const st = playStats((P.play && P.play.finished) || [], nowSec()), p = S.progress || {}, left = p.left !== undefined ? p.left : Math.max(0, (p.total || 0) - (p.done || 0));
    const own = S.me && S.me.owner;
    return `<div class="pl-app home">${head('<span class="pl-brand">Felixa Hermit</span>')}<main class="pl-main" id="plmain" tabindex="-1">
      <section class="pl-card pl-hero" aria-labelledby="plh1"><div class="pl-herotop">${ring(st.today, st.goal, 84)}<div><h1 id="plh1">Play</h1><p class="pl-big">${st.today} of ${st.goal} chats today</p><p class="pl-sub">${st.goalMet ? "Daily goal done. Thank you." : `${st.goal - st.today} more for today's goal`}</p></div></div>
      ${engineHomeHTML()}
      ${statsRow(st)}
      <button type="button" class="pl-go" data-pl="start" ${left ? "" : "disabled"}>${left ? "Start a round" : "No chats left"}</button>
      <p class="pl-sub pl-left">${left} ${left === 1 ? "chat" : "chats"} left for you</p></section>
      ${teachingHTML(false)}
      <section class="pl-card" aria-labelledby="plr"><h2 id="plr">How it works</h2><ul class="pl-ul"><li>One chat is one round. Answer a few plain questions by tapping the message.</li><li>You answer first. Ollama's and Claude's marks are shown only after your last answer.</li><li>There is no prize for speed and none for agreeing with anyone. Take your time, and tap Not sure if you are not sure.</li><li>Your answers are saved exactly as on the desktop rating screen.</li></ul></section>
      <nav class="pl-links" aria-label="Other pages"><a class="pl-link" href="#rate">Desktop rating screen</a>${own ? '<a class="pl-link" href="#overview">Training Lab</a><a class="pl-link" href="#dashboard">Teaching dashboard</a>' : ""}</nav>
      </main><div class="pl-toast" role="status" aria-live="polite">${esc(P.msg)}</div></div>`;
  }
  function emptyHTML(kind) {
    const text = kind === "skipped" ? ["Only chats you left for someone else are left", "Everything else is answered. Those chats stay in your list until you or a teammate answers them."] : ["All chats answered", "You answered every chat you can see. Thank you."];
    return `<div class="pl-app home">${head('<span class="pl-brand">Felixa Hermit</span>')}<main class="pl-main" id="plmain" tabindex="-1"><section class="pl-card"><h1>${text[0]}</h1><p>${text[1]}</p><a class="pl-go" href="#play" data-pl="home">Back to Play home</a></section></main></div>`;
  }
  /* ---------- the chat: focused view (only the runs that matter), time chips, gap lines ---------- */
  const rater = () => (typeof S !== "undefined" && S.me ? S.me.rater_id || S.me.email : "");
  const whole = () => P.fullHash || P.whole;
  function extraShown() {                 // messages that always show: the rater's own marks and taps, gaps they opened, the span of the open pattern card
    const ex = new Set(P.shown);
    Object.values(P.ans).forEach((v) => pAll(v).forEach((i) => ex.add(i)));
    P.sel.forEach((i) => ex.add(i));
    pReact(P.ans.T_react).forEach((r) => ex.add(r.n));
    const c = P.stage === "pattern" && P.pc ? P.pc.cands[P.pc.ci] : null;
    if (c && c.hl.length) for (let i = c.hl[0]; i <= c.hl[c.hl.length - 1]; i++) ex.add(i);
    return ex;
  }
  function chatLayout() {
    const n = P.it.messages.length;
    if (whole() || !P.plan || (P.stage === "round" && q().react)) return { layout: [{ type: "run", from: 0, to: n - 1 }], focused: false };
    return { layout: playLayout(P.plan.visible, extraShown()), focused: true, calm: !P.plan.flagged };
  }
  function bubbles() {
    const it = P.it, Q = q(), k = Q.k, ans = P.ans, who = [], pat = P.stage === "pattern", cur = pat && P.pc ? P.pc.cands[P.pc.ci] : null, hl = new Set(cur ? cur.hl : []);
    it.messages.forEach((m) => { if (!who.includes(m.who)) who.push(m.who); });
    const times = playTimes(it.messages), lay = chatLayout(), first = P.sel.length ? Math.min(...P.sel) : -1;
    const bub = (n) => {
      const m = it.messages[n], sp = who.indexOf(m.who), side = sp % 2 ? "r" : "l", why = pat ? null : playBlocked(k, n, ans), isSel = !pat && Q.multi && P.sel.includes(n), inHl = hl.has(n);
      const rk = pReact(ans.T_react).find((r) => r.n === n), selK = Q.react && isSel ? P.kinds[n] : null;
      const done = PK_ORDER.filter((x) => (x === "T_react" ? !!rk : pHas(ans[x]) ? ans[x] === n : (ans[x] || []).includes(n)));
      const nm = (x) => { if (x === "T_react") return "T\u2032 " + playKindLabel(rk.kind).toLowerCase(); const w = PLAY_NAME[x].split(" ")[0]; return (x === "I" || x === "E") && pAll(ans[x]).length > 1 && n !== pFirst(ans[x]) ? w + " again" : w; };
      const selTxt = Q.react ? (selK ? "&#10003; " + esc(playKindLabel(selK)) : "Pick what it shows") : Q.again ? (n === first ? "&#10003; First" : "&#10003; Repeat") : "&#10003; Chosen";
      const chips = done.map((x) => `<span class="pl-chip c-${x}">${mi(x, 15)}<span>${esc(nm(x))}</span></span>`).join("") + (isSel ? `<span class="pl-chip sel"><span>${selTxt}</span></span>` : "") + (inHl ? '<span class="pl-chip c-pat"><span>In this pattern</span></span>' : "");
      const pm = playMin(m.t), tt = m.t && pm !== null ? (times[n] ? m.t : m.t + " (out of order)") : "no time";
      const label = `Message ${n + 1} from ${m.who}, ${tt}: ${m.text}.${done.length ? " You marked it " + done.map((x) => PLAY_NAME[x]).join(", ") + "." : ""}${isSel ? (selK ? " Chosen: " + playKindLabel(selK) + "." : " Chosen, pick what it shows.") : ""}${inHl ? " In the open pattern." : ""}${why ? " Not possible here. " + why : ""}`;
      const chooser = Q.react && !pat && P.open === n ? kindsHTML(n) : "";
      return `<div class="pl-row ${side}"><span class="pl-av sp${sp % 6}" aria-hidden="true">${esc(pInitials(m.who))}</span><button type="button" class="pl-m sp${sp % 6}${why ? " off" : ""}${isSel ? " on" : ""}${done.length ? " has" : ""}${inHl ? " hl" : ""}" data-n="${n}" ${why ? 'aria-disabled="true"' : ""} ${Q.multi && !pat ? `aria-pressed="${isSel}"` : ""} aria-label="${esc(label)}"><span class="pl-meta"><b>${n + 1}</b> ${esc(m.who)} <span class="pl-time">${esc(tt)}</span></span><span class="pl-tx">${esc(m.text)}</span>${chips ? `<span class="pl-chips">${chips}</span>` : ""}</button></div>${chooser}`;
    };
    let html = lay.focused && lay.calm ? '<p class="pl-calmnote" role="status">Nothing was flagged in this chat. The first and last messages are shown.</p>' : "";
    lay.layout.forEach((seg) => {
      if (seg.type === "gap") {
        const c = seg.to - seg.from + 1, a = times[seg.from - 1], b = times[seg.to + 1], tm = a && b ? ` ${playDur(b.m - a.m)} between message ${seg.from} and message ${seg.to + 2}.` : "";
        html += `<button type="button" class="pl-gapline" data-gap="${seg.from}-${seg.to}">${c} ${c === 1 ? "message" : "messages"} hidden, nothing flagged.${tm} Tap to open.</button>`;
        return;
      }
      for (let n = seg.from; n <= seg.to; n++) { const g = n > seg.from ? playGap(times[n - 1], times[n]) : null; if (g) html += `<div class="pl-gap">${esc(g)}</div>`; html += bub(n); }
    });
    return html;
  }
  const PK_ORDER = ["T", "T_react", "I", "E", "B", "de", "tox", "hr"];
  /* the six kind buttons for the message the rater tapped; the last button clears the tap. */
  function kindsHTML(n) {
    const cur = P.kinds[n];
    return `<div class="pl-kinds" role="group" aria-label="What message ${n + 1} shows">${PLAY_KINDS.map((k) => `<button type="button" class="pl-kind${cur === k.id ? " on" : ""}" data-kind="${k.id}" data-kn="${n}" aria-pressed="${cur === k.id}"><b>${esc(k.label)}</b><small>${k.ex}</small></button>`).join("")}<button type="button" class="pl-kind clr" data-kind="" data-kn="${n}">Clear: not a reaction</button></div>`;
  }
  function roundHTML() {
    const it = P.it, Q = q(), st = playStats((P.play && P.play.finished) || [], nowSec());
    const blocked = it.messages.map((_, n) => n).filter((n) => playBlocked(Q.k, n, P.ans));
    let note = "";
    if (blocked.length === it.messages.length) note = `No message is left for ${Q.k}. Tap None here.`;
    else if (blocked.length) note = `Greyed out: ${blocked.every((n, i) => n === i) ? "messages 1 to " + (blocked[blocked.length - 1] + 1) : "message " + blocked.slice(0, 6).map((n) => n + 1).join(", ") + (blocked.length > 6 ? " and more" : "")}. ${playRule(Q.k, P.ans)}`;
    const nsel = P.sel.length, lack = Q.react ? P.sel.find((x) => !P.kinds[x]) : undefined;
    const primary = Q.react && lack !== undefined ? `<button type="button" class="pl-btn main" data-pl="done" aria-disabled="true">Pick what message ${lack + 1} shows</button>` : Q.multi ? (nsel ? `<button type="button" class="pl-btn main" data-pl="done">Done, ${nsel} chosen</button>` : `<button type="button" class="pl-btn main" data-pl="none">None here</button>`) : `<button type="button" class="pl-btn main" data-pl="none">None here</button>`;
    const sens = sensitive() ? '<p class="pl-care">This is a real chat. Take your time. You can tap Not sure, skip at any time.</p>' : "";
    return `<div class="pl-app round${sensitive() ? " calm" : ""}">${head(`<span class="pl-pos">Question ${P.qi + 1} of ${PLAY_Q.length}</span><progress class="pl-prog" max="${PLAY_Q.length}" value="${P.qi}" aria-label="Questions answered"></progress>`, `<span class="pl-today" title="Chats today">${ring(st.today, st.goal, 40)}</span>`)}
      <section class="pl-q" aria-labelledby="plqh"><h2 id="plqh" tabindex="-1">${esc(Q.q)}</h2><p class="pl-help">${esc(Q.help)}</p>${Q.more ? `<details class="pl-moreinfo"><summary>The tense signals and an example</summary><p class="pl-help">${esc(Q.more)}</p></details>` : ""}${Q.once ? `<p class="pl-once">${esc(Q.once)}</p>` : ""}${sens}<p class="pl-note" id="plnote" role="status" aria-live="polite">${esc(note)}</p></section>
      <main class="pl-chat" id="plchat" tabindex="0" aria-label="The chat, ${it.messages.length} messages. Tap a message to answer.">${bubbles()}</main>
      <div class="pl-toast" role="status" aria-live="polite">${esc(P.msg)}</div>
      <footer class="pl-bar">${primary}<div class="pl-row2"><button type="button" class="pl-btn alt" data-pl="undo" aria-label="Undo the last tap or answer">&lsaquo; Undo</button><button type="button" class="pl-btn alt" data-pl="skip">Not sure, skip</button></div><button type="button" class="pl-btn alt pl-whole" data-pl="whole">${P.whole ? "Back to the focused view" : "Show the whole chat"}</button></footer></div>`;
  }
  /* ---------- the pattern step: only the patterns the readers suggested for this chat, one card each; yes or no; the rater may add one the readers missed ---------- */
  const libBy = (k) => P.lib.find((p) => p.key === k);
  const patName = (k) => esc((libBy(k) || { name: k }).name);
  const nlist = (ns) => ns.map((n) => n + 1).join(", ");
  function patYes() { const c = P.pc; return [...c.cands.filter((x) => c.dec[x.key] === true).map((x) => x.key), ...c.added]; }
  function frameHTML() {
    const f = playFrame(P.it.messages, playOwn(P.ans));
    return f.rows.length ? `<section class="pl-frame" aria-label="Time frame of your marks"><h3>Time frame of your marks</h3><ul>${[...f.rows, f.whole].map((r) => `<li><span>${esc(r.label)}</span> <b>${esc(r.text)}</b></li>`).join("")}</ul><p class="pl-sub">Information only. Nothing here is timed or scored.</p></section>` : "";
  }
  function pickListHTML() {
    const C = P.pc, words = C.q.trim().toLowerCase().split(/\s+/).filter(Boolean), yes = patYes();
    const hit = P.lib.filter((p) => { const hay = (p.name + " " + p.short + " " + p.definition).toLowerCase(); return words.every((w) => hay.includes(w)); });
    if (!hit.length) return '<p class="pl-sub">No pattern matches. Try one word, for example "blame" or "threat".</p>';
    return hit.map((p) => `<button type="button" class="pl-pk${yes.includes(p.key) ? " on" : ""}" data-pk="${esc(p.key)}" aria-pressed="${yes.includes(p.key)}"><span class="pl-ck" aria-hidden="true">${yes.includes(p.key) ? "&#10003;" : ""}</span><span><b>${esc(p.name)}</b><small>${esc(p.short)}</small></span></button>`).join("");
  }
  function patternHTML() {
    const it = P.it, C = P.pc, st = playStats((P.play && P.play.finished) || [], nowSec()), cur = C.cands[C.ci], yes = patYes(), undec = C.cands.filter((x) => C.dec[x.key] === undefined).length;
    let panel;
    if (!C.cands.length) panel = `<h2 id="plqh" tabindex="-1">No pattern was suggested for this chat</h2><p class="pl-help">If you see a pattern the readers missed, add it. If not, save "no pattern" and go on.</p>`;
    else {
      const p = libBy(cur.key) || { name: cur.key, definition: "" }, d = C.dec[cur.key];
      const rests = cur.hl.length ? `It rests on message${cur.hl.length > 1 ? "s" : ""} ${nlist(cur.hl)}, highlighted in the chat.` : "No single message is tied to it. Read the whole chat.";
      const marks = cur.rests.length ? ` Your marks it uses: ${cur.rests.map((x) => `${PLAY_SHORT[x.k]} ${nlist(x.ns)}`).join(", ")}.` : "";
      panel = `<p class="pl-sub">Pattern ${C.ci + 1} of ${C.cands.length}. Answered ${C.cands.length - undec} of ${C.cands.length}.</p><h2 id="plqh" tabindex="-1">${esc(p.name)}</h2><p class="pl-help">${esc(p.definition)}</p><p class="pl-rests">${esc(rests + marks)}</p>${cur.why ? `<p class="pl-help">A reader's note: &ldquo;${esc(cur.why)}&rdquo;</p>` : ""}
        ${C.cands.length > 1 ? `<div class="pl-pnav"><button type="button" class="pl-ib" data-pat="prev">&lsaquo; Previous</button><button type="button" class="pl-ib" data-pat="next">Next &rsaquo;</button></div>` : ""}`;
    }
    const added = C.added.length ? `<p class="pl-sub">Added by you: ${C.added.map(patName).join(", ")}</p>` : "";
    const body = C.adding
      ? `<div class="pl-pick"><div class="pl-pickhead"><h3>Add a pattern I see</h3><button type="button" class="pl-ib" data-pat="closeadd">Done</button></div><label class="pl-vh" for="plpq">Search the patterns</label><input id="plpq" class="pl-search" type="search" placeholder="Search by name, for example blame" value="${esc(C.q)}" autocomplete="off"><div class="pl-picklist" id="plpl">${pickListHTML()}</div></div>`
      : frameHTML() + bubbles();
    const mainTxt = undec ? `Answer ${undec} more ${undec === 1 ? "card" : "cards"}` : yes.length ? `Save: ${yes.length} ${yes.length === 1 ? "pattern" : "patterns"}` : "Save: no pattern";
    const yn = C.cands.length ? (() => { const d = C.dec[cur.key]; return `<div class="pl-yn"><button type="button" class="pl-btn pl-yes" data-pat="yes" aria-pressed="${d === true}">${d === true ? "&#10003; " : ""}Yes, this is the pattern</button><button type="button" class="pl-btn pl-no" data-pat="no" aria-pressed="${d === false}">${d === false ? "&#10003; " : ""}No, not this one</button></div>`; })() : "";
    return `<div class="pl-app pat${sensitive() ? " calm" : ""}">${head('<span class="pl-pos">Pattern check</span>', `<span class="pl-today">${ring(st.today, st.goal, 40)}</span>`)}
      <section class="pl-q pl-pq" aria-labelledby="plqh">${panel}${added}${C.adding ? "" : '<button type="button" class="pl-link pl-addbtn" data-pat="add">Add a pattern I see</button>'}</section>
      <main class="pl-chat" id="plchat" tabindex="0" aria-label="The chat, ${it.messages.length} messages. Messages in the open pattern are highlighted.">${body}</main>
      <div class="pl-toast" role="status" aria-live="polite">${esc(P.msg)}</div>
      <footer class="pl-bar">${yn}<button type="button" class="pl-btn main" data-pat="save" ${undec ? "disabled" : ""}>${esc(mainTxt)}</button><div class="pl-row2"><button type="button" class="pl-btn alt" data-pl="undo" aria-label="Undo this chat's answers and go back to the last question">&lsaquo; Undo</button><button type="button" class="pl-btn alt" data-pat="skip">Skip the pattern</button></div></footer></div>`;
  }
  function revealRows() {
    const it = P.it, own = playOwn(P.ans), rd = (m, k) => (["T", "I", "E", "B"].includes(k) ? (pHas(m[k]) ? [m[k]] : []) : m[k] || []);
    return ["T", "T_react", "I", "E", "B", "tox", "hr", "de"].map((k) => {
      if (k === "T_react") {          // T-prime: entries are "message:kind". A reader's slot stays empty (null) until its reading carries T_react.
        const f = (m) => (m && Array.isArray(m.T_react) ? pReact(m.T_react).map((r) => r.n + ":" + r.kind) : null), you = own.T_react.map((r) => r.n + ":" + r.kind), a = f(it.a), b = f(it.b), same = (x) => x !== null && JSON.stringify(x) === JSON.stringify(you);
        return { k, you, a, b, diffA: a !== null && !same(a), diffB: b !== null && !same(b), react: true };
      }
      const you = own[k], a = k === "de" ? null : rd(it.a, k), b = k === "de" ? null : rd(it.b, k), same = (x) => x !== null && JSON.stringify(x) === JSON.stringify(you);
      return { k, you, a, b, diffA: a !== null && !same(a), diffB: b !== null && !same(b) };
    });
  }
  const cell = (v, r) => (r && r.react ? (v === null ? '<span class="pl-sub" aria-label="not read by this reader">&ndash;</span>' : v.length ? v.map((x) => { const [n, kd] = x.split(":"); return `${+n + 1} ${esc(playKindLabel(kd).toLowerCase())}`; }).join(", ") : "none") : cell0(v));
  const cell0 = (v) => (v === null ? '<span class="pl-sub" aria-label="not marked by readers">n/a</span>' : v.length ? v.map((n) => n + 1).join(", ") : "none");
  function sentences(rows) {
    const it = P.it, out = [];
    const row = rows.find((r) => (r.diffA || r.diffB) && !r.react);
    const tags = [["a", it.a], ["b", it.b]].flatMap(([w, m]) => pReact((m || {}).T_react).map((r) => `${rname(it["reader_" + w])} saw ${PLAY_KIND_SAW[r.kind]} on message ${r.n + 1}.`));      // only when a reading carries T-prime; nothing at all otherwise
    if (!row) return ["You and the readers marked this chat the same way.", ...tags];
    const said = (v) => (v.length ? "put " + PLAY_WHAT[row.k] + " on message " + v.map((n) => n + 1).join(", ") : "saw no " + PLAY_NAME[row.k].split(" ")[0]);
    const you = row.you.length ? "chose " + row.you.map((n) => n + 1).join(", ") : "chose none";
    if (row.diffA && row.diffB && JSON.stringify(row.a) === JSON.stringify(row.b)) out.push(`${rname(it.reader_a)} and ${rname(it.reader_b)} both ${said(row.a)}; you ${you}.`);
    else [["a", row.a, row.diffA], ["b", row.b, row.diffB]].forEach(([w, v, d]) => { if (d) out.push(`${rname(it["reader_" + w])} ${said(v)}; you ${you}.`); });
    return [...out, ...tags];
  }
  function revealHTML() {
    const it = P.it, st = playStats((P.play && P.play.finished) || [], nowSec()), rows = revealRows(), R = P.reveal, calm = serious();
    const cheers = !calm && !reduced() ? `<div class="pl-confetti" aria-hidden="true">${"<span></span>".repeat(14)}</div>` : "";
    const xp = calm ? `<p class="pl-saved">Saved. Thank you. This chat counts for today.</p>` : `<p class="pl-saved"><span class="pl-xp">+${PLAY_XP} XP</span> Chat saved.${st.goalMet && st.today === st.goal ? " Daily goal done." : ""}</p>`;
    const table = `<div class="pl-tw"><table class="pl-tbl"><caption class="pl-cap">Message numbers. Your marks next to the readers' marks.</caption><thead><tr><th scope="col">Mark</th><th scope="col">You</th><th scope="col">${logo(it.reader_a, 18)} ${rname(it.reader_a)}</th><th scope="col">${logo(it.reader_b, 18)} ${rname(it.reader_b)}</th></tr></thead><tbody>${rows.map((r) => `<tr><th scope="row">${mi(r.k, 16)} ${PLAY_SHORT[r.k]}<span class="pl-vh"> ${esc(PLAY_NAME[r.k])}</span></th><td>${cell(r.you, r)}</td><td${r.diffA ? ' class="d"' : ""}>${cell(r.a, r)}${r.diffA ? '<span class="pl-vh"> differs from yours</span><span class="pl-df" aria-hidden="true">differs</span>' : ""}</td><td${r.diffB ? ' class="d"' : ""}>${cell(r.b, r)}${r.diffB ? '<span class="pl-vh"> differs from yours</span><span class="pl-df" aria-hidden="true">differs</span>' : ""}</td></tr>`).join("")}</tbody></table></div>`;
    const quote = (() => { const r = rows.find((x) => (x.diffA || x.diffB) && (x.a || x.b) && !x.react); const ns = r ? [...new Set([...r.you, ...(r.a || []), ...(r.b || [])])].sort((x, y) => x - y).slice(0, 3) : []; return ns.length ? `<ul class="pl-qs">${ns.map((n) => `<li><b>${n + 1}</b> ${esc(it.messages[n].who)}: &ldquo;${esc(it.messages[n].text.length > 110 ? it.messages[n].text.slice(0, 109) + "…" : it.messages[n].text)}&rdquo;</li>`).join("")}</ul>` : ""; })();
    const times = playTimes(it.messages), own = playOwn(P.ans);
    const pairs = [["T", "I", "Tension to incident"], ["I", "E", "Incident to escalation"], ["E", "B", "Escalation to breakdown"]];
    const tfCol = (M) => { const f = (a, b) => (pFirst(M[a]) === null || pFirst(M[b]) === null ? "–" : playSpan(times, pFirst(M[a]), pFirst(M[b]))); const have = ["T", "I", "E", "B"].filter((k) => pFirst(M[k]) !== null); return [...pairs.map(([a, b]) => f(a, b)), have.length > 1 ? f(have[0], have[have.length - 1]) : "–"]; };
    const cols = [tfCol(own), tfCol(it.a || {}), tfCol(it.b || {})], labs = [...pairs.map((x) => x[2]), "Whole run"];
    const tfTable = `<div class="pl-tw"><table class="pl-tbl tf"><caption class="pl-cap">Time between the marked messages. Information only: nothing is timed or scored.</caption><thead><tr><th scope="col">Between</th><th scope="col">You</th><th scope="col">${logo(it.reader_a, 18)} ${rname(it.reader_a)}</th><th scope="col">${logo(it.reader_b, 18)} ${rname(it.reader_b)}</th></tr></thead><tbody>${labs.map((l, i) => `<tr><th scope="row">${esc(l)}</th>${cols.map((c) => `<td>${esc(c[i])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
    const sug = it.suggestions || [], PC = P.pc;
    const youPat = !PC ? "No pattern question: a pattern needs a T, an I and an E in your answers. One message is a mark, not a pattern." : PC.saved === undefined ? "You skipped the pattern question." : PC.saved === "none" ? "You said: no pattern." : "You said: " + PC.saved.map(patName).join(", ") + ".";
    const patBox = `<section class="pl-card" aria-labelledby="plpt"><h2 id="plpt">Pattern</h2><p>${youPat}</p>${sug.length ? `<ul class="pl-ul">${sug.map((x) => `<li>${rname(x.reader)} suggested <b>${patName(x.pattern)}</b>${x.why ? ": " + esc(x.why) : ""}</li>`).join("")}</ul>` : '<p class="pl-sub">The readers suggested no pattern for this chat.</p>'}</section>`;
    const mind = [0, 1].map((step) => {
      const kinds = step ? ["tox", "hr"] : ["T", "I", "E", "B"], mine = rows.filter((r) => kinds.includes(r.k));
      const btn = (w) => { const d = mine.some((r) => (w === "a" ? r.diffA : r.diffB)) || (step && P.ans.de && P.ans.de.length); if (!d) return ""; if (step === 0 && !okOrder(it[w])) return ""; return `<button type="button" class="pl-btn alt" data-pl="mind" data-step="${step}" data-w="${w}">Use ${rname(it["reader_" + w])}'s marks</button>`; };
      const b = btn("a") + (JSON.stringify(it.a) === JSON.stringify(it.b) ? "" : btn("b"));
      return b ? `<div class="pl-mindrow"><span>${step ? "Danger marks (Toxic, High risk; D is cleared)" : "Turning points (T, I, E, B)"}</span>${b}</div>` : "";
    }).join("");
    return `<div class="pl-app reveal${calm ? " calm" : ""}">${head('<span class="pl-pos">Your answers are saved</span>', `<span class="pl-today">${ring(st.today, st.goal, 40)}</span>`)}<main class="pl-main" id="plmain" tabindex="-1">${cheers}
      <section class="pl-card" aria-labelledby="plrv"><h2 id="plrv" tabindex="-1">Compare</h2>${xp}${calm ? "" : statsRow(st)}<div class="pl-says" aria-live="polite">${sentences(rows).map((s) => `<p>${s}</p>`).join("")}</div>${quote}${table}<h3 class="pl-h3">Time frame</h3><p>${esc(playFrame(it.messages, own).text)}</p>${playReactAfter(it.messages, own) ? `<p>${esc(playReactAfter(it.messages, own))}.</p>` : ""}${tfTable}
      ${mind ? `<details class="pl-mind"><summary>I changed my mind</summary><p class="pl-sub">One tap saves that reader's marks as your answer for that part, the same as choosing a reader on the desktop screen.</p>${mind}</details>` : ""}${P.mind ? `<p class="pl-sub" role="status">${esc(P.mind)}</p>` : ""}</section>
      ${patBox}${teachingHTML(true)}</main>
      <div class="pl-toast" role="status" aria-live="polite">${esc(P.msg)}</div>
      <footer class="pl-bar"><button type="button" class="pl-btn main" data-pl="next">Next chat &rsaquo;</button><div class="pl-row2"><button type="button" class="pl-btn alt" data-pl="undo" aria-label="Undo this chat's answers and go back to the last question">&lsaquo; Undo</button><a class="pl-btn alt" href="#play" data-pl="home">Home</a></div></footer></div>`;
  }

  function render() {
    const A = $("#app"), keep = $("#plchat") ? $("#plchat").scrollTop : 0, wasFresh = P.fresh; P.fresh = false;
    A.innerHTML = P.stage === "round" && P.it ? roundHTML() : P.stage === "pattern" && P.it && P.pc ? patternHTML() : P.stage === "reveal" && P.it ? revealHTML() : P.stage === "empty" ? emptyHTML("empty") : P.stage === "skipped" ? emptyHTML("skipped") : P.stage === "home" ? homeHTML() : `<div class="pl-app home"><main class="pl-main"><p class="pl-big">${esc(P.msg || "Loading…")}</p></main></div>`;
    document.body.classList.toggle("pl-lock", P.stage === "round");
    wire();
    const ch = $("#plchat");
    if (ch) {
      ch.scrollTop = keep;
      if (P.stage === "pattern" && P.scrollTo !== null) P.scrollTo = null;
      if (P.scrollTo !== null) { const el = ch.querySelector(`[data-n="${P.scrollTo}"]`); if (el) ch.scrollTop = Math.max(0, el.offsetTop - 12 - ch.offsetTop); P.scrollTo = null; }
    }
    if (P.stage === "round" && P.open !== null) { const kk = $(".pl-kinds"); if (kk) kk.scrollIntoView({ block: "nearest" }); }      // the six kinds must be reachable on a small phone
    if (P.pickScroll) { P.pickScroll = false; const pk = $(".pl-pick"); if (pk) pk.scrollIntoView({ block: "start" }); const sr = $("#plpq"); if (sr) sr.focus({ preventScroll: true }); }
    if (P.focusQ) { P.focusQ = false; const h = $("#plqh") || $("#plrv"); if (h) h.focus({ preventScroll: true }); }
    if (wasFresh) window.scrollTo(0, 0);
    if (P.stage === "reveal" && !P.buzzed) { P.buzzed = true; if (!serious() && !reduced() && navigator.vibrate) { try { navigator.vibrate(30); } catch (e) { /* no vibration: fine */ } } }
  }
  const toast = (m) => { P.msg = m; };

  /* ---------- the round ---------- */
  async function loadStats() { try { P.play = await api("/api/teach/play"); S.progress = P.play.progress || S.progress; } catch (e) { P.play = P.play || null; } }
  async function loadLib() { if (P.libOk) return; try { const d = await api("/api/teach/patterns"); P.lib = d.patterns || []; P.pm = d.marks || {}; P.libOk = true; } catch (e) { /* the pattern step is then left out for this chat */ } }
  async function open() {
    S.view = "round"; setHash("play"); P.stage = "loading"; P.msg = ""; render();
    try { await loadStats(); } catch (e) { /* the page still works */ }
    P.stage = "home"; P.fresh = true; render();          // a round left half-way is picked up again with Start
  }
  async function nextChat() {
    if (P.busy) return; P.busy = true;
    try {
      const d = await api("/api/teach/next"); S.progress = d.progress;
      if (!d.item) { P.it = null; P.stage = "empty"; }
      else if (d.item.skipped_by_me) { P.it = null; P.stage = "skipped"; }
      else { await loadLib(); P.whole = false; P.shown = new Set(); P.pc = null; P.fullHash = playFullView(d.item.id, rater()); P.plan = playFocusPlan(d.item, P.pm); P.it = d.item; P.qi = 0; P.ans = {}; P.stack = []; P.sel = []; P.kinds = {}; P.open = null; P.reveal = null; P.t0 = P.tB = Date.now(); P.stage = "round"; P.focusQ = true; P.buzzed = false; P.mind = ""; P.fresh = true; P.msg = ""; P.scrollTo = null; }
    } catch (e) { toast(e.message); P.stage = P.it ? P.stage : "home"; } finally { P.busy = false; }
    render();
  }
  function advance() {
    if (P.qi < PLAY_Q.length - 1) { P.qi++; P.sel = []; P.kinds = {}; P.open = null;
      if (q().react && pFirst(P.ans.T) === null) { P.ans.T_react = []; advance(); return; }      // no T, so no T-prime: the question is skipped (it is not on the undo stack)
      P.focusQ = true; P.msg = ""; const Q = q(), n = Q.multi && !Q.react ? -1 : P.it.messages.findIndex((_, i) => !playBlocked(Q.k, i, P.ans)); P.scrollTo = n > 0 ? n : 0; render(); return; }
    finish();
  }
  function answerQ(v) {
    const Q = q(); P.ans[Q.k] = v; P.stack.push(Q.k); P.skipped = null;
    if (Q.k === "B") P.tB = Date.now();
    advance();
  }
  async function finish() {
    if (P.busy) return; P.busy = true;
    const it = P.it, own = playOwn(P.ans), t2 = Date.now();
    try {
      if (!okOrder(own)) throw new Error("These marks break the T, I, E order. Tap Undo and fix them.");
      for (const step of [0, 1]) {
        const [v, o] = blockChoice(step, own, it);                                   // identical to the desktop screen: reader a, reader b or own marks
        await api("/api/teach/answer", answerBody(it.id, step, v, o, step ? t2 - P.tB : P.tB - P.t0));
      }
      await api("/api/teach/tracks", { item: it.id, tracks: { empathy: pAll(P.ans.empathy), conflict: pAll(P.ans.conflict), passive: pAll(P.ans.passive) }, ms: t2 - P.tB });
      P.play = P.play || { finished: [] }; (P.play.finished = P.play.finished || []).push(nowSec());
      P.reveal = { hr: !!((it.a.hr || []).length || (it.b.hr || []).length || own.hr.length) };
      P.pc = null; P.stage = "reveal";
      if (["T", "I", "E"].every((k) => own[k].length) && P.lib.length) { P.pc = { cands: playCandidates(it, P.pm, own, new Set(P.lib.map((x) => x.key))), dec: {}, added: [], ci: 0, adding: false, q: "", saved: undefined, skipped: false }; P.stage = "pattern"; P.tP = Date.now(); P.scrollTo = P.pc.cands.length && P.pc.cands[0].hl.length ? P.pc.cands[0].hl[0] : null; }   // the same rule as the desktop screen: a pattern needs a T, an I and an E
      P.focusQ = true; P.fresh = true; P.msg = "";
      render();
      await loadStats(); if (P.stage === "reveal" || P.stage === "pattern") render();
    } catch (e) {
      P.qi = PLAY_Q.length - 1; P.stage = "round"; toast("Not saved: " + e.message + " Tap Done again."); render();
    } finally { P.busy = false; }
  }
  async function undo() {
    if (P.busy) return;
    if (P.stage === "reveal" || P.stage === "pattern") {
      P.busy = true;
      try { for (const b of ["tie", "th"]) await api("/api/teach/undo", { item: P.it.id, block: b }); await api("/api/teach/tracks/undo", { item: P.it.id }); P.play.finished.pop(); P.stage = "round"; P.qi = PLAY_Q.length - 1; const k = P.stack.pop(); P.sel = k && PLAY_Q[P.qi].k === k ? [...(P.ans[k] || [])] : []; delete P.ans[PLAY_Q[P.qi].k]; P.focusQ = true; P.reveal = null; P.pc = null; toast("Went back one answer. Nothing is kept."); await loadStats(); }
      catch (e) { toast(e.message); } finally { P.busy = false; }
      render(); return;
    }
    if (P.sel.length) { const last = P.sel.pop(); delete P.kinds[last]; if (P.open === last) P.open = null; toast(`Removed your last tap (message ${last + 1}).`); render(); return; }
    if (!P.stack.length) {
      if (P.skipped) { const id = P.skipped; P.skipped = null; P.busy = true; try { await api("/api/teach/unskip", { item: id }); toast("Brought the chat back."); } catch (e) { toast(e.message); } finally { P.busy = false; } await nextChat(); return; }
      toast("Nothing to undo yet."); render(); return;
    }
    const k = P.stack.pop(); P.qi = PLAY_Q.findIndex((x) => x.k === k);
    const prev = P.ans[k]; delete P.ans[k]; if (k === "T") delete P.ans.T_react;
    P.kinds = {}; P.open = null;
    if (PLAY_Q[P.qi].react) { P.sel = pReact(prev).map((r) => r.n); pReact(prev).forEach((r) => (P.kinds[r.n] = r.kind)); }
    else P.sel = PLAY_Q[P.qi].multi && Array.isArray(prev) ? [...prev] : [];
    P.focusQ = true; toast("Went back one question."); P.scrollTo = null; render();
  }
  async function skip() {
    if (P.busy || !P.it) return; P.busy = true;
    try { const id = P.it.id; await api("/api/teach/skip", { item: id }); P.skipped = id; P.busy = false; await nextChat(); toast("Left for someone else. Tap Undo to bring it back."); render(); return; }
    catch (e) { toast(e.message); } finally { P.busy = false; }
    render();
  }
  async function changeMind(step, w) {
    if (P.busy) return; P.busy = true; const it = P.it, m = it[w];
    try {
      await api("/api/teach/answer", answerBody(it.id, step, w, null, 0));             // choice a or b, as on the desktop screen
      if (!step) P.ans.T_react = pReact(m.T_react);          // a reader's marks carry T-prime only when its reading has it
      (step ? ["tox", "hr"] : ["T", "I", "E", "B"]).forEach((k) => { P.ans[k] = step ? [...(m[k] || [])] : (pHas(m[k]) ? m[k] : null); });
      if (step) P.ans.de = [];
      P.mind = `Saved. Your answer for this part is now ${READER[it["reader_" + w]] || w}'s marks.`; await loadStats();
    } catch (e) { P.mind = e.message; } finally { P.busy = false; }
    P.fresh = false; render();
  }

  function wholeChat() {
    if (P.fullHash) { toast("The whole chat is shown."); render(); return; }          // the same answer on every chat: the rater is not told which ones are shown in full
    P.whole = !P.whole; P.msg = ""; render();
  }
  function togglePick(key) {
    const C = P.pc, ci = C.cands.findIndex((x) => x.key === key), on = patYes().includes(key);
    if (!on && patYes().length >= 5) { toast("Choose at most five patterns."); const t = $(".pl-toast"); if (t) t.textContent = P.msg; return; }
    if (ci >= 0) { if (on) delete C.dec[key]; else C.dec[key] = true; } else if (on) C.added = C.added.filter((k) => k !== key); else C.added.push(key);
    P.msg = ""; const pl = $("#plpl"); if (pl) pl.innerHTML = pickListHTML(); const t = $(".pl-toast"); if (t) t.textContent = "";
  }
  async function savePlayPattern() {
    if (P.busy || !P.pc) return; P.busy = true;
    const v = playPatternValue(patYes());                                         // "none" or the library keys: the same value and the same body as the desktop pattern step
    try { await api("/api/teach/pattern", patternBody(P.it.id, v, Date.now() - P.tP)); P.pc.saved = v; P.stage = "reveal"; P.focusQ = true; P.fresh = true; P.msg = ""; }
    catch (e) { toast("Not saved: " + e.message); } finally { P.busy = false; }
    render();
  }
  function patAct(a) {
    const C = P.pc; if (!C) return; const cur = C.cands[C.ci];
    if (a === "yes" || a === "no") {
      if (a === "yes" && C.dec[cur.key] !== true && patYes().length >= 5) { toast("Choose at most five patterns."); render(); return; }
      C.dec[cur.key] = a === "yes"; P.msg = "";
      const nx = C.cands.findIndex((x, i) => i > C.ci && C.dec[x.key] === undefined), any = C.cands.findIndex((x) => C.dec[x.key] === undefined);
      C.ci = nx >= 0 ? nx : any >= 0 ? any : C.ci;
    } else if (a === "prev") C.ci = (C.ci + C.cands.length - 1) % C.cands.length;
    else if (a === "next") C.ci = (C.ci + 1) % C.cands.length;
    else if (a === "add") { C.adding = true; P.pickScroll = true; }
    else if (a === "closeadd") C.adding = false;
    else if (a === "save") { savePlayPattern(); return; }
    else if (a === "skip") { P.stage = "reveal"; P.focusQ = true; P.fresh = true; P.msg = ""; }
    const c = C.cands[C.ci]; P.scrollTo = null; P.fresh = a !== "save" && a !== "closeadd" && a !== "add"; P.focusQ = a === "yes" || a === "no" || a === "prev" || a === "next";
    render();
  }
  /* ---------- wiring ---------- */
  function wire() {
    if (P.stage === "home") { wireEngine(); if (S.me && S.me.owner) wireAdd(); }
    document.querySelectorAll("[data-pl]").forEach((b) => (b.onclick = (e) => {
      const a = b.dataset.pl;
      if (a === "home") { e.preventDefault(); P.stage = "home"; P.fresh = true; render(); loadStats().then(() => { if (P.stage === "home") render(); }); return; }
      if (a === "theme") { TeachLab.toggleTheme(); render(); }
      else if (a === "start") { if (P.it && P.stage === "home" && P.ans && !P.reveal && P.it.id) { P.stage = "round"; P.fresh = true; render(); } else nextChat(); }
      else if (a === "next") nextChat();
      else if (a === "none") answerQ(q().multi ? [] : null);
      else if (a === "done") {
        if (q().react) { const lack = P.sel.find((x) => !P.kinds[x]); if (lack !== undefined) { toast(`Pick what message ${lack + 1} shows, or tap it again and choose Clear.`); P.open = lack; render(); return; } answerQ([...P.sel].sort((x, y) => x - y).map((n) => ({ n, kind: P.kinds[n] }))); }
        else answerQ([...P.sel].sort((x, y) => x - y));
      }
      else if (a === "undo") undo();
      else if (a === "skip") skip();
      else if (a === "whole") wholeChat();
      else if (a === "mind") changeMind(+b.dataset.step, b.dataset.w);
    }));
    document.querySelectorAll("[data-pat]").forEach((b) => (b.onclick = () => patAct(b.dataset.pat)));
    document.querySelectorAll("[data-gap]").forEach((b) => (b.onclick = () => { const [f, t] = b.dataset.gap.split("-").map(Number); for (let i = f; i <= t; i++) P.shown.add(i); P.scrollTo = f; render(); }));
    const pl = $("#plpl"); if (pl) { pl.onclick = (e) => { const b = e.target.closest("[data-pk]"); if (b) togglePick(b.dataset.pk); }; $("#plpq").oninput = (e) => { P.pc.q = e.target.value; pl.innerHTML = pickListHTML(); }; }
    document.querySelectorAll("[data-kn]").forEach((b) => (b.onclick = () => {
      const n = +b.dataset.kn, kd = b.dataset.kind;
      if (kd) P.kinds[n] = kd; else { delete P.kinds[n]; P.sel = P.sel.filter((x) => x !== n); }
      P.open = null; P.msg = ""; render();
    }));
    document.querySelectorAll(".pl-m").forEach((b) => (b.onclick = () => {
      if (P.stage !== "round") return;
      const n = +b.dataset.n, Q = q(), why = playBlocked(Q.k, n, P.ans);
      if (why) { toast(why); const t = $(".pl-toast"); if (t) t.textContent = why; return; }
      if (Q.react) {           // tap: pick it and open its six kinds; tap again: open them again to change it or clear it
        if (!P.sel.includes(n)) { P.sel.push(n); P.sel.sort((x, y) => x - y); P.open = n; } else P.open = P.open === n ? null : n;
        P.msg = ""; P.scrollTo = null; render(); return;
      }
      if (Q.multi) { const i = P.sel.indexOf(n); if (i >= 0) P.sel.splice(i, 1); else P.sel.push(n); P.msg = ""; render(); return; }
      answerQ(n);
    }));
  }
  /* Esc and the browser back button never lose answers: they are saved when the last question is answered. */
  return { render, open, html: () => "" };
})();
