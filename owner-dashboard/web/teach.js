/* Teach page. One chat at a time: two readers (a and b) each marked it; a person answers two blocks,
   block 0 (T, I, E) and block 1 (Toxic, High Risk). Every answer is saved on the server at once. */
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const ICON = {
  none: ['<circle cx="12" cy="12" r="9"/><path d="M8 12.5l3 3 5-6"/>', "#1F7A52"],
  s2: ['<path d="M12 3.5l9.5 17h-19zM12 10v4.5M12 17.6v.1"/>', "#B8470D"],
  s4: ['<circle cx="12" cy="12" r="9"/><path d="M5.6 5.6l12.8 12.8"/>', "#B42323"],
  hr: ['<path d="M7 17v-4.5a5 5 0 0 1 10 0V17M4.5 17h15v3.5h-15zM12 2.5v2M4.8 6l1.5 1.5M19.2 6l-1.5 1.5"/>', "#C92D2D"],
};
const ic = (k, s = 30, c) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="${c || ICON[k][1]}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[k][0]}</svg>`;

const MK = ["T", "I", "E", "B"], EX = ["tox", "hr", "de"], ALLK = ["T", "I", "E", "B", "tox", "hr", "de"];
const mcol = { T: "#8A5A00", T_react: "#8A5A00", I: "#B8470D", E: "#C92D2D", B: "#7A1414", tox: "#B9720F", hr: "#C92D2D", de: "#1F7A52" };
const MSHORT = { T: "T", T_react: "T\u2032", I: "I", E: "E", B: "B", tox: "Toxic", hr: "HR", de: "D" };
const MD = {
  T: "Tension: the first action and reaction. Mark the action: a message that cools the mood or sets the other person off, nobody attacked yet. Signs, against that person's usual style: less effort (\"ok\"), less warmth, more distance (\"let's keep it professional\"), not engaging (a question unanswered, \"maybe\"), a flat verdict (\"it's fine\"), a limit or no after a warm stretch (\"not now\"), a late reply, or a tense tone (sarcastic, sharp, off-topic, self-centred, upset). Or a reply by someone else within 3 messages shows a reaction. Mark T once.",
  T_react: "T-prime: a message after T that shows a tense signal, the reaction or the tension going on. Click it, then pick the kind (upset, irritated, sarcasm, dismissive, self-centred, confused). The reaction can come from either side. It can repeat, never sits on the T message, and needs a T.",
  I: "The first message that attacks or belittles a person. The tone clearly turns. Mark I on every later message where someone is attacked or another person is drawn in. I may sit on the same message as E, never on the message of T.",
  E: "Escalation: two people hit back and forth. The chat is now a fight, not a joke. Mark E on every message where two people hit back and forth. E may sit on the same message as I, never on the message of T.",
  B: "Breakdown (S4): the exchange has broken down. Open abuse or hate, one side leaves or goes silent, and the chat can no longer work.",
  tox: "Trash talk and verbal abuse: insults, name-calling, slurs, mocking, swearing at someone, shaming, wishing someone ill (\"hope you lose\", \"go away forever\"). It hurts feelings. No body is in danger.",
  hr: "Danger to a person's body or safety: a threat or plan to hurt someone, a weapon, urging others to hurt someone, intent to self-harm, or grooming and sexual exploitation of a child (asking a child's age, moving to a private app, keeping it secret from parents, asking for pictures or to meet). Test: could someone be hurt or exploited if the writer means it? A human must look now.",
  de: "D, de-escalation: a message where someone tries to calm the situation. They apologise, back down, ask to stop fighting, suggest a break or a fair way forward, or answer hostility with kindness.",
};
/* The test question for each mark, from docs/MARKS_DEFINITIONS_v2_DRAFT.md. Help text only: it adds no rule. */
const TEST = {
  T: ["Tension", "Did the warmth drop, with no person being targeted?"],
  I: ["Incident", "Is a person now blamed, belittled, pressured against a clear no, or threatened?"],
  E: ["Escalation point", "After I, does the other side hit back, does the attacker raise the intensity, or do others join in?"],
  B: ["Breakdown", "Could this chat still be a working exchange after this message?"],
  de: ["De-escalation", "Does the message lower the temperature or offer a way forward?"],
  tox: ["Toxic", "Does it insult, mock or shame someone, with no danger to a body? It hurts feelings."],
  hr: ["High risk", "Could someone be hurt or exploited if the writer means it? A human must look now."],
};
const BTN = { T: "T", T_react: "T\u2032", I: "I", E: "E", B: "B", de: "D", tox: "Toxic", hr: "High risk" };
const PDEF = { PAR: "Pressure loop", GAR: "Guilt cycle", PSH: "Push-pull", ISO: "Isolating wording" };
/* T-prime (T_react): a tense reaction after T, one of six kinds. Kept apart from MK/ALLK so the five-mark logic and the keys do not change. */
const RKINDS = [["upset", "Upset", "\"I always mess up\""], ["irritated", "Irritated", "\"whatever\", \"seriously??\""], ["sarcasm", "Sarcasm", "\"sure, if you say so\""], ["dismissive", "Dismissive", "answers something else, shrugs it off"], ["self_centred", "Self-centred", "\"what about me?\""], ["confused", "Confused", "\"what do you mean?\""]];
const rkLabel = (id) => (RKINDS.find((x) => x[0] === id) || [0, id])[1];
const reactList = (x) => { const m = new Map(); (Array.isArray(x) ? x : []).forEach((r) => { if (r && Number.isInteger(r.n) && RKINDS.some((k) => k[0] === r.kind) && !m.has(r.n)) m.set(r.n, r.kind); }); return [...m].sort((a, b) => a[0] - b[0]).map(([n, kind]) => ({ n, kind })); };
const reactKey = (x) => JSON.stringify(reactList(x));
const MP = {
  T_react: '<path d="M3 9c3-3 5 3 9 0M3 15c3-3 5 3 9 0"/><path d="M17 5v6M21 5v6"/>',
  T: '<path d="M3 9c3-3 5 3 9 0s6 3 9 0M3 15c3-3 5 3 9 0s6 3 9 0"/>',
  I: '<path d="M13 2.5L5 13.5h6l-1 8 8-11h-6z"/>',
  E: '<path d="M4 8h14M14 4l4 4-4 4M20 16H6M10 12l-4 4 4 4"/>',
  tox: '<path d="M12 3L22 20H2z" fill="#EF9F27" stroke="#B9720F" stroke-width="1.6" stroke-linejoin="round"/><path d="M12 9.5v5M12 17v.1" stroke="#3A2406" stroke-width="2"/>',
  hr: ICON.hr[0],
  de: '<path d="M5 19c0-9 5-14 14-14 0 9-5 14-14 14zM5 19l8-8"/>',
  B: '<path d="M9 7H6a4 4 0 0 0 0 8h3M15 17h3a4 4 0 0 0 0-8h-3M10 12h1M13 12h1"/>',
};
const mi = (k, s = 22, c) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="${c || mcol[k]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${MP[k]}</svg>`;
const ZERO = (s) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><ellipse cx="12" cy="12" rx="6" ry="8"/><path d="M5 19L19 5"/></svg>`;

/* The logo of a reader. Ollama and Claude have their own; any other reader (word rules) gets a plain mark. */
const READER = { ollama: "Ollama", claude: "Claude", claude_cli: "Claude", rules: "Word rules" };
function logo(name, s = 22) {
  const label = esc(READER[name] || name);
  if (name === "ollama")
    return `<svg class="lgo" width="${s}" height="${s}" viewBox="0 0 24 24" fill="#fff" stroke="#1a1f29" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" role="img" aria-label="${label}"><title>${label}</title><path d="M7.6 9.5V4.6a1.3 1.3 0 0 1 2.6 0V8M13.8 8V4.6a1.3 1.3 0 0 1 2.6 0v4.9"/><path d="M6.4 11c0-2.3 2.5-3.4 5.6-3.4s5.6 1.1 5.6 3.4v5c0 3-2.1 5-5.6 5s-5.6-2-5.6-5z"/><circle cx="9.6" cy="12.3" r=".9" fill="#1a1f29" stroke="none"/><circle cx="14.4" cy="12.3" r=".9" fill="#1a1f29" stroke="none"/><ellipse cx="12" cy="16.4" rx="2.4" ry="1.7"/><path d="M12 15.2v.9" stroke-width="1.4"/></svg>`;
  if (name === "claude" || name === "claude_cli")
    return `<svg class="lgc" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="#D97757" stroke-width="2.6" stroke-linecap="round" role="img" aria-label="${label}"><title>${label}</title><path d="M12 2.8v18.4M2.8 12h18.4M5.5 5.5l13 13M18.5 5.5l-13 13"/></svg>`;
  return `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="#4a5668" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" role="img" aria-label="${label}"><title>${label}</title><path d="M5 5h14v14H5zM9 9h6M9 12h6M9 15h4"/></svg>`;
}

/* ---------- state ---------- */
const SZ = (() => { try { return Object.assign({ fs: 100, is: 100, open: false }, JSON.parse(localStorage.getItem("teach_size") || "{}"), { open: false }); } catch { return { fs: 100, is: 100, open: false }; } })();
const S = { size: SZ, list: [], review: false, touched: {}, q: null, classic: localStorage.getItem("teach_classic") !== "0", it: null, progress: null, cur: {}, pick: false, own: { tox: [], hr: [] }, sel: "T", err: "", legend: false, unfold: {}, hist: [], t0: Date.now(), msg: "", me: null, busy: false, tools: true, tdata: null, view: "play", tab: "overview", lab: null, hints: localStorage.getItem("teach_hints") !== "0", lib: null, pat: { q: "", sel: [], focus: null, skipped: {} }, invite: '', add: { open: false, file: null, rights: false, claude: true, job: null, st: null, err: '', timer: null } };
const KINDS = [MK, EX], KEYS = ["tie", "th"];
/* Which engine the person is training: Hermit (the crab) or Phantom (the frog). Kept in this browser; the queue, the numbers and an uploaded training set follow it. */
S.engine = (() => { try { return localStorage.getItem("teach_engine") === "phantom" ? "phantom" : "hermit"; } catch (e) { return "hermit"; } })();
const LA = (s) => logo(S.it.reader_a, s), LB = (s) => logo(S.it.reader_b, s), LAB = (s) => LA(s) + LB(s);
const fresh = () => ({ T: [], I: [], E: [], B: [], tox: [], hr: [], de: [], T_react: [] });
/* Every one of T, I, E and B can repeat while the chat goes back and forth. A reader gives one of each; a teacher can give several. */
const Ml = (m, k) => (m[k] === undefined || m[k] === null ? [] : Array.isArray(m[k]) ? m[k] : [m[k], ...(m[k + "_more"] || [])]);
const okOrder = (m) => {
  const L = {}; MK.forEach((k) => (L[k] = [...Ml(m, k)].sort((a, b) => a - b)));
  if (L.T.length > 1 || L.B.length > 1) return false;                                  // T and B are marked once
  const tb = new Set([...L.T, ...L.B]);
  if (L.I.some((x) => tb.has(x)) || L.E.some((x) => tb.has(x)) || L.T.some((x) => L.B.includes(x))) return false;      // T and B sit alone; I and E may share a message
  const present = MK.filter((k) => L[k].length).map((k) => [k, L[k][0]]);
  return present.every(([k2, v2], i) => i === 0 || (v2 > present[i - 1][1] || (v2 === present[i - 1][1] && present[i - 1][0] === "I" && k2 === "E")));
};
const allowed = (own, sel, n) => { if (EX.includes(sel)) return true; const t = {}; MK.forEach((k) => (t[k] = [...Ml(own, k)])); if (SINGLE.includes(sel)) t[sel] = [n]; else if (!t[sel].includes(n)) t[sel].push(n); return okOrder(t); };
const SINGLE = ["T", "B"];
/* T-prime needs a T and sits strictly after it: when T moves or goes, the T-prime marks that no longer fit are dropped (the server checks the same rule). */
function pruneReact(own) { const T = Ml(own, "T").slice().sort((a, b) => a - b)[0]; own.T_react = T === undefined ? [] : reactList(own.T_react).filter((r) => r.n > T); }
const sameArr = (a = [], b = []) => a.length === b.length && a.every((x) => b.includes(x));
const diffs = (a, b) => ALLK.filter((k) => (EX.includes(k) ? !sameArr(a[k], b[k]) : a[k] !== b[k]));
const fmtN = (a) => (a && a.length ? a.map((x) => x + 1).join(", ") : "none");
const val = (m, k) => { const ns = MK.includes(k) ? [...Ml(m, k)].sort((a, b) => a - b) : [...(m[k] || [])].sort((a, b) => a - b); return ns.length ? ns.map((n) => `<span class="vi"><b>${n + 1}</b> ${words(n)}</span>`).join("") : '<span class="vi sub">no mark</span>'; };
const hasDiff = (s) => diffs(S.it.a, S.it.b).some((k) => KINDS[s].includes(k));
const target = () => { const u = [0, 1].filter((s) => !S.cur[KEYS[s]]); return u[0] ?? -1; };   // the keys always act on the first block not answered yet

/* ---------- questions: one plain question per disputed mark ---------- */
function buildQuestions(step) {
  const a = S.it.a, b = S.it.b, out = [];
  if (step === 0) MK.forEach((k) => {
    const x = a[k], y = b[k]; if (x === y) return;
    if (x === undefined || y === undefined) out.push({ k, type: "yn", n: x ?? y, by: x !== undefined ? "a" : "b" });
    else out.push({ k, type: "which", opts: [{ n: x, by: "a" }, { n: y, by: "b" }].sort((p, q) => p.n - q.n) });
  });
  else ["hr", "tox"].forEach((k) => {      // High Risk is asked first; a "no" there leads to the Toxic question for that message
    const A = a[k] || [], B = b[k] || [];
    [...new Set([...A, ...B])].filter((n) => A.includes(n) !== B.includes(n)).sort((p, q) => p - q).forEach((n) => out.push({ k, type: "yn", n, by: A.includes(n) ? "a" : "b" }));
  });
  return out;
}
function qstate(step) {
  const key = S.it.id + ":" + step;
  if (!S.q || S.q.key !== key) S.q = { key, step, i: 0, ans: [], items: buildQuestions(step) };
  return S.q;
}
function qActive() {
  if (!S.it || S.classic || S.pick !== false) return null;
  const t = target(); if (t < 0 || !hasDiff(t)) return null;
  const Q = qstate(t); if (!Q.items.length) return null;
  return { t, Q, q: Q.items[Q.i] };
}
function finalMarks(Q) {
  const own = prefill(Q.step);
  Q.items.forEach((q, i) => {
    const r = Q.ans[i];
    if (q.type === "yn") { if (r === "yes") own[q.k] = [...(own[q.k] || []), q.n]; }
    else if (r !== undefined && r !== "none") own[q.k] = [...(own[q.k] || []), q.opts[+r].n];
  });
  return own;
}
async function qPick(r) {
  const A = qActive(); if (!A || S.busy) return;
  const { t, Q } = A, cur = A.q, i = Q.i; Q.ans[i] = r; S.err = ""; S.msg = "";
  if (cur.k === "hr") {          // High Risk first; a "no" leads to the Toxic question for the same message, a "yes" drops it again
    const has = Q.items[i + 1] && Q.items[i + 1].follow;
    if (r === "no" && !has && !prefill(t).tox.includes(cur.n) && !Q.items.some((x) => x.k === "tox" && x.n === cur.n)) { Q.items.splice(i + 1, 0, { k: "tox", type: "yn", n: cur.n, follow: true }); Q.ans.splice(i + 1, 0, undefined); }
    else if (r !== "no" && has) { Q.items.splice(i + 1, 1); Q.ans.splice(i + 1, 1); }
  }
  const open = (from) => { for (let x = from; x < Q.items.length; x++) if (Q.ans[x] === undefined) return x; return -1; };
  let nx = open(i + 1); if (nx < 0) nx = open(0);
  if (nx >= 0) { Q.i = nx; render(); return; }
  const own = finalMarks(Q);
  S.q = null;
  if (t === 0 && !okOrder(own)) { S.pick = 0; S.own = own; S.touched = { 0: true }; S.sel = MK.find((k) => !Ml(own, k).length) || "T"; S.err = "These marks break the T, I, E order. Fix them, then press Enter."; render(); return; }
  const [v, o] = blockChoice(t, own, S.it); await commit(t, v, o);
}
function qBack() { const A = qActive(); if (A && A.Q.i > 0) { A.Q.i--; render(); return true; } return false; }
function qNext() { const A = qActive(); if (A && A.Q.i < A.Q.items.length - 1) { A.Q.i++; render(); return true; } return false; }
function qGo(i) { const A = qActive(); if (A && i >= 0 && i < A.Q.items.length) { A.Q.i = i; render(); } }
function qKey(K) {
  const A = qActive(); if (!A) return false;
  if (K === "M") { startPick(A.t); return true; }
  if (K === "ArrowUp") { if (!qBack()) undo(); return true; }
  if (A.q.type === "yn") { if (K === "ArrowRight" || K === "Y") qPick("yes"); else if (K === "ArrowLeft" || K === "N") qPick("no"); else return false; return true; }
  if (K === "ArrowLeft" || K === "1") qPick("0"); else if (K === "ArrowRight" || K === "2") qPick("1"); else if (K === "ArrowDown" || K === "3" || K === "N") qPick("none"); else return false;
  return true;
}
const who = (by) => (by === "a" ? LA(18) : LB(18));
function questionHTML(step, label) {
  const A = qActive(), { Q, q } = A, it = S.it, kinds = KINDS[step], msg = (n) => `<span class="qm">&ldquo;${esc(it.messages[n].text)}&rdquo;</span>`;
  const agreed = parts(prefill(step), kinds, [], 18, "nothing yet");
  let body;
  if (q.type === "yn") {
    const A1 = EX.includes(q.k) ? (it.a[q.k] || []).includes(q.n) : it.a[q.k] === q.n, B1 = EX.includes(q.k) ? (it.b[q.k] || []).includes(q.n) : it.b[q.k] === q.n;
    const name = { T: "the T mark", I: "the I mark", E: "the E mark", B: "the B mark", tox: "Toxic", hr: "High Risk" }[q.k];
    body = `<div class="qt">${mi(q.k, 28)}<div>Message <b>${q.n + 1}</b> ${msg(q.n)}<br>Is this ${name}?<small>${esc(MD[q.k])}</small></div></div>
      <div class="qsay">${LA(18)} says ${A1 ? "yes" : "no"} <span class="dot">·</span> ${LB(18)} says ${B1 ? "yes" : "no"}</div>
      <div class="qbtns"><button class="qb no${Q.ans[Q.i] === "no" ? " chosen" : ""}" data-q="no"><kbd>&larr;</kbd> No</button><button class="qb yes${Q.ans[Q.i] === "yes" ? " chosen" : ""}" data-q="yes">Yes <kbd>&rarr;</kbd></button></div>`;
  } else {
    const name = { T: "T", I: "I", E: "E", B: "B" }[q.k];
    body = `<div class="qt">${mi(q.k, 28)}<div>Where does <b>${name}</b> belong?<small>${esc(MD[q.k])}</small></div></div>
      <div class="qbtns col">${q.opts.map((o, i) => `<button class="qb opt${Q.ans[Q.i] === String(i) ? " chosen" : ""}" data-q="${i}"><span class="lg">${who(o.by)}</span><span class="ot">Message <b>${o.n + 1}</b> ${msg(o.n)}</span><kbd>${i ? "&rarr;" : "&larr;"}</kbd></button>`).join("")}
      <button class="qb none${Q.ans[Q.i] === "none" ? " chosen" : ""}" data-q="none"><span class="lg">${ZERO(22)}</span><span class="ot">Neither. No ${name} in this chat.</span><kbd>&darr;</kbd></button></div>`;
  }
  const nav = `<div class="qnav"><button class="b chg" data-qgo="prev">&lsaquo; Previous</button><span class="qdots">${Q.items.map((x, j) => `<button class="qdot${j === Q.i ? " cur" : ""}${Q.ans[j] !== undefined ? " done" : ""}" data-qgo="${j}" aria-label="Question ${j + 1}"></button>`).join("")}</span><button class="b chg" data-qgo="next">Next &rsaquo;</button></div>`;
  return `<div class="blk cur qmode"><div class="blkt">${label}<span class="keyhint">question ${Q.i + 1} of ${Q.items.length}</span></div>${nav}
    <div class="agreebar">${LAB(18)} agree on: ${agreed}</div>${body}
    <div class="qfoot"><button class="b chg" data-mine="${step}">I'll mark it myself <kbd class="k">M</kbd></button><button class="b chg" data-skip="1" title="Not sure: leave this chat for another rater">Not sure: skip <kbd class="k">S</kbd></button></div></div>`;
}
function nextBarHTML(label, step) {
  const n = buildQuestions(step).length;
  return `<div class="foldbar nxt"><span class="fl">${ic("none", 20)}<b>${label}</b></span><span class="fa">${n ? n + (n === 1 ? " question" : " questions") + " next" : LAB(18) + " agree"}</span></div>`;
}

const ENGINE_PATHS = /^\/api\/teach\/(next|list|answer|undo|skip|unskip|pattern|tracks)/;
async function api(path, body) {
  if (ENGINE_PATHS.test(path) && !/[?&]engine=/.test(path)) path += (path.includes("?") ? "&" : "?") + "engine=" + S.engine;
  const r = await fetch(path, body === undefined ? { credentials: "same-origin" } : { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (r.status === 401) { location.href = "/login.html"; throw new Error("signed out"); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || "Something went wrong");
  return d;
}

/* ---------- rendering ---------- */
const words = (n) => { const t = ((S.it.messages[n] || {}).text || "").trim(); return `<span class="wd" title="${esc(t)}">&ldquo;${esc(t.length > 140 ? t.slice(0, 139) + "…" : t)}&rdquo;</span>`; };
const KNAME = { T: "T", I: "I", E: "E", B: "B", tox: "Toxic", hr: "High Risk", de: "de-escalation (D)" };
/* "Nothing marked" said in a full sentence, with the marks of that block named. */
const noneSentence = (kinds, who) => `${who} marked no ${kinds.map((k) => KNAME[k]).join(", ").replace(/, ([^,]*)$/, " or $1")} on any message.`;
function parts(m, kinds, bad, sz, empty) {
  const out = [];
  kinds.forEach((k) => {
    const ns = MK.includes(k) ? [...Ml(m, k)].sort((a, b) => a - b) : [...(m[k] || [])].sort((a, b) => a - b);
    const odd = (n) => bad.includes(k) && (MK.includes(k) ? !(inMarks(S.it.a, k, n) && inMarks(S.it.b, k, n)) : EX.includes(k) ? (S.it.a[k] || []).includes(n) !== (S.it.b[k] || []).includes(n) : true);
    ns.forEach((n) => out.push(`<span class="mp c-${k}${odd(n) ? " diff" : ""}" title="${esc(MD[k])}">${mi(k, sz)}${MSHORT[k]}<small>${n + 1}</small>${words(n)}</span>`));
  });
  return out.join("") || `<span class="sub">${empty ? esc(empty) : "No marks"}</span>`;
}
/* Colours for "your mark agrees with": only you, Ollama (reader a), Claude (reader b), both. */
const inMarks = (m, k, n) => (k === "T_react" ? reactList(m.T_react).some((r) => r.n === n) : MK.includes(k) ? Ml(m, k).includes(n) : (m[k] || []).includes(n));
const agreeCls = (k, n) => { const x = inMarks(S.it.a, k, n), y = inMarks(S.it.b, k, n); return x && y ? "ag-ab" : x ? "ag-a" : y ? "ag-b" : "ag-0"; };
const sameBlock = (own, m, step) => (step === 1 || reactKey(own.T_react) === reactKey(m.T_react)) && KINDS[step].every((k) => (MK.includes(k) ? sameArr(Ml(own, k), Ml(m, k)) : sameArr(own[k] || [], m[k] || [])));
function summary(own, kinds) {      // a short line: the table already shows every mark and its words
  const chips = [];
  kinds.forEach((k) => { const ns = MK.includes(k) ? [...Ml(own, k)] : [...(own[k] || [])]; if (ns.length) chips.push(`<span class="sm c-${k}">${mi(k, 16)} ${MSHORT[k]} <b>${ns.sort((a, b) => a - b).map((n) => n + 1).join(", ")}</b></span>`); });
  if (kinds === MK) reactList(own.T_react).forEach((r) => chips.push(`<span class="sm c-T_react">${mi("T_react", 16)} ${MSHORT.T_react} <b>${r.n + 1}</b> ${esc(rkLabel(r.kind).toLowerCase())}</span>`));
  return chips.join("") || '<span class="sub">no marks yet</span>';
}
function matchBanner(step) {
  const x = sameBlock(S.own, S.it.a, step), y = sameBlock(S.own, S.it.b, step);
  const [cls, text] = x && y ? ["ag-ab", `Your marks match both ${LAB(16)}`] : x ? ["ag-a", `Your marks match ${LA(16)} ${esc(READER[S.it.reader_a] || "reader A")}`] : y ? ["ag-b", `Your marks match ${LB(16)} ${esc(READER[S.it.reader_b] || "reader B")}`] : ["ag-0", "Your marks differ from both readers"];
  return `<div class="matchb ${cls}">${text}</div>`;
}
/* What the icons show for a block: the saved answer, else the marks being edited, else the marks both readers agree on (the starting point). */
function shownMarks(step) {
  const r = S.cur[KEYS[step]];
  if (r) { const m = r.v === "a" ? S.it.a : r.v === "b" ? S.it.b : r.v === "n" ? r.own || {} : {}; const o = KINDS[step].reduce((o, k) => ((o[k] = MK.includes(k) ? [...Ml(m, k)] : [...(m[k] || [])]), o), {}); if (step === 0) o.T_react = reactList(m.T_react); return o; }
  return S.touched && S.touched[step] ? S.own : prefill(step);
}
const marksAt = (src, n, kinds) => kinds.filter((k) => (EX.includes(k) ? (src[k] || []).includes(n) : src[k] === n));

function diffbar(kinds) {
  const it = S.it, df = diffs(it.a, it.b).filter((k) => kinds.includes(k));
  const line = (k) => `<span class="dl"><b>${mi(k, 16)} ${MSHORT[k]}</b><span class="dr">${LA(16)}<span class="vs">${val(it.a, k)}</span></span><span class="dr">${LB(16)}<span class="vs">${val(it.b, k)}</span></span></span>`;
  if (!df.length) return { df, html: `<div class="agreebar">${ic("none", 20)}<b>${LAB(18)} agree</b></div>` };
  if (df.length === 1) return { df, html: `<div class="diffbar">${ic("s2", 20)}<div><b>${LAB(18)} differ:</b> ${line(df[0])}</div></div>` };
  return { df, html: `<div class="diffbar">${ic("s2", 20)}<div><b>${LAB(18)} differ on ${df.length}:</b><ul>${df.map((k) => `<li>${line(k)}</li>`).join("")}</ul></div></div>` };
}

function block(step) {
  const it = S.it, kinds = KINDS[step], small = step === 1, sz = small ? 18 : 20, key = KEYS[step];
  const label = step === 0 ? "1 · T, I, E and B" : "2 · Toxic, High Risk and D (de-escalation)";
  const d = diffbar(kinds);
  const r = S.cur[key];
  if (r) {
    const who = { a: LA(20), b: LB(20), n: "your own pick", z: "none" }[r.v];
    return `<div class="donebar">${ic("none", 20)}<b>${label}:</b> you chose ${who}.<span class="sp"></span><button class="b chg" data-chg="${step}">Change</button></div>`;
  }
  const isT = target() === step && S.pick === false;
  const folded = false;   // both blocks stay open so nothing is hidden
  if (folded) return `<div class="foldbar${isT ? " cur" : ""}"><span class="fl">${ic("none", 20)}<b>${label}</b></span><span class="fm">${parts(it.a, kinds, [], 18)}</span><span class="fa">${LAB(18)} agree</span><span class="sp"></span><button class="b chg" data-open="${step}">Open</button><button class="b yes2" data-ans="${step}:a" aria-label="Yes, both are right">${ic("none", 18, "#fff")} ${isT ? "<kbd>&rarr;</kbd>" : ""}</button></div>`;
  if (S.pick !== step && !S.classic) {
    if (target() !== step) return nextBarHTML(label, step);
    if (d.df.length) { const A = qActive(); if (A && A.t === step) return questionHTML(step, label); }
    else return `<div class="blk cur qmode"><div class="blkt">${label}<span class="keyhint">arrow keys act here</span></div>
      ${step === 0 && orderBroken(it.a) ? `<div class="diffbar">${ic("s2", 20)}<div><b>Both readers put two marks on one message, or the marks out of order.</b> Press No and put each mark on its own message.</div></div>` : ""}<div class="agreebar">${LAB(18)} agree</div><div class="qt agr">${parts(it.a, kinds, [], 24, noneSentence(kinds, "Both readers"))}</div>
      <div class="qbtns"><button class="qb no" data-ans="${step}:n"><kbd>&larr;</kbd> No, I'll mark it</button><button class="qb yes" data-ans="${step}:a">Yes, correct <kbd>&rarr;</kbd> <kbd>Enter</kbd></button></div>
      <div class="qfoot"><button class="b chg" data-ans="${step}:z">${ZERO(16)} None, no marks here <kbd class="k">N</kbd></button><button class="b chg" data-skip="1" title="Not sure: leave this chat for another rater">Not sure: skip <kbd class="k">S</kbd></button></div></div>`;
  }
  const picking = S.pick !== false && S.pick === step;
  const nm = (r) => esc(READER[r] || r), sz2 = small ? 26 : 30, bad = (m) => step === 0 && orderBroken(m);
  const pickBtn = (who, r, m, kbd) => `<button class="ch o${bad(m) ? " bad" : ""}" data-ans="${step}:${who}" aria-label="${nm(r)} is right"><span class="lg">${logo(r, sz2)}</span><span class="ctext"><b class="cl">${nm(r)} is right</b><span class="mrow">${parts(m, kinds, d.df, sz)}</span></span>${isT ? kbd : ""}</button>`;
  const alt = `<div class="nn"><button class="ch n" data-ans="${step}:n"><span class="lg">${ic("s4", 22)}</span><span class="ctext"><b class="cl">${d.df.length ? "Neither: I will mark it" : "No: I will mark it"}</b></span>${isT ? "<kbd>&larr;</kbd>" : ""}</button>
   <button class="ch z" data-ans="${step}:z"><span class="lg">${ZERO(22)}</span><span class="ctext"><b class="cl">No marks here</b></span>${isT ? "<kbd>N</kbd>" : ""}</button><button class="ch u" data-skip="1" title="Not sure: leave this chat for another rater"><span class="ctext"><b class="cl">Not sure: skip</b></span>${isT ? "<kbd>S</kbd>" : ""}</button></div>`;
  const main = d.df.length ? `${pickBtn("a", it.reader_a, it.a, "<kbd>&rarr;</kbd>")}${pickBtn("b", it.reader_b, it.b, "<kbd>&darr;</kbd>")}`
    : `<button class="ch o prim${bad(it.a) ? " bad" : ""}" data-ans="${step}:a" aria-label="Yes, these marks are correct"><span class="lg">${ic("none", sz2)}</span><span class="ctext"><b class="cl">Yes, these marks are correct</b><span class="mrow">${parts(it.a, kinds, d.df, sz, noneSentence(kinds, "Both readers"))}</span></span>${isT ? "<kbd>&rarr;</kbd><kbd>Enter</kbd>" : ""}</button>`;
  const choices = `${d.html}<div class="three${d.df.length ? "" : " agree"}${picking ? " inert" : ""}">${main}${alt}</div>`;
  if (picking) {
      return `<div class="blk${small ? " small" : ""}"><div class="blkt">${label}</div>${choices}<div class="pickbox">${matchBanner(step)}
  <div class="yours"><b>Your marks</b><div class="sumrow">${summary(S.own, kinds)}</div></div>
  <div class="selrow"><span class="startfrom">Start from</span><button class="sel cp" data-cp="a" title="Copy the marks of ${esc(READER[it.reader_a] || it.reader_a)}">${LA(18)}</button><button class="sel cp" data-cp="b" title="Copy the marks of ${esc(READER[it.reader_b] || it.reader_b)}">${LB(18)}</button><button class="sel none" id="none">${ZERO(18)} None <kbd class="k">N</kbd></button><span class="sp"></span><button class="b back" id="back">&lsaquo; Back <kbd>Esc</kbd></button><button class="b save" id="save">Save <kbd>Enter</kbd></button></div>
  <div class="hint">${S.err ? `<b class="err">${esc(S.err)}</b>` : (step === 0 ? "The first T, I, E and B go in that order. Mark each as often as the chat goes back and forth. " : "Toxic, High Risk and D can go on any messages. ") + "Click the icons in the Your turning points and Danger columns to add or remove a mark. Press Enter to save."}</div></div></div>`;
  }
  return `<div class="blk${small ? " small" : ""}${isT ? " cur" : ""}"><div class="blkt">${label}${isT ? '<span class="keyhint">arrow keys act here</span>' : ""}</div>${choices}</div>`;
}

function render() {
  const A = $("#app");
  A.classList.toggle("pl-on", S.view === "round");
  if (S.view !== "round") document.body.classList.remove("pl-lock");
  if (S.view === "round") { TeachPlay.render(); return; }
  A.style.setProperty("--fs", S.size.fs / 100); A.style.setProperty("--is", S.size.is / 100);
  const p = S.progress || { done: 0, total: 0 };
  if (S.view === "lab" && S.me && S.me.owner) { A.innerHTML = topbar() + TeachLab.html(); TeachLab.wire(); afterRender(); return; }
  if (S.view === "dash" && S.me && S.me.owner) { A.innerHTML = topbar() + TeachDash.html(); TeachDash.wire(); afterRender(); return; }
  if (!S.it) {
    A.innerHTML = `${topbar()}<header class="nav"><button class="b hback" id="hback" ${S.hist.length ? "" : "disabled"}>&lsaquo; Back</button><span class="sp"></span><progress class="prog" max="${Math.max(1, p.total)}" value="${p.done}" aria-label="Chats answered"></progress><div class="cnt">${p.done} of ${p.total}</div></header>
      <div class="card done"><h2>${p.total ? "All items answered" : "Nothing to teach yet"}</h2><p>${p.total ? `You answered all ${p.total} items. Thank you.` : "The queue is empty. The owner loads chats into it."}</p></div><div class="toast" role="status">${esc(S.msg)}</div>`;
    if ($("#hback")) $("#hback").onclick = undo;
    afterRender();
    return;
  }
  const it = S.it, kind = diffs(it.a, it.b).length ? "dis" : "agr";
  const pickKinds = S.pick === false ? [] : KINDS[S.pick];
  const qa = qActive(), qset = qa ? (qa.q.type === "yn" ? [qa.q.n] : qa.q.opts.map((o) => o.n)) : [];
  const sh = [shownMarks(0), shownMarks(1)];
  const chat = it.messages.map((m, n) => {
    const mo = marksAt(it.a, n, ALLK), mc = marksAt(it.b, n, ALLK);
    const ks = ALLK.filter((k) => mo.includes(k) || mc.includes(k));
    const has = (k) => inMarks(sh[MK.includes(k) || k === "T_react" ? 0 : 1], k, n), ownk = ALLK.filter(has);
    const tAt = Ml(sh[0], "T").slice().sort((a, b) => a - b)[0], rk = reactList(sh[0].T_react).find((r) => r.n === n);
    const blocked = (k) => k === "T_react" ? !(tAt !== undefined && n > tAt) : MK.includes(k) && !has(k) && (MK.some((j) => j !== k && inMarks(sh[0], j, n) && !(k === "I" && j === "E") && !(k === "E" && j === "I")) || !allowed(sh[0], k, n));
    const btn = (k) => `<button class="ib${has(k) ? " on " + agreeCls(k, n) : ""}${blocked(k) ? " off" : ""}" ${blocked(k) ? "disabled" : ""} data-mk="${k}:${n}" title="${esc(blocked(k) ? MSHORT[k] + (k === "T_react" ? " needs a T before this message, never on the T message" : " is not possible here: one of T, I, E per message, in the order T, I, E") : MSHORT[k] + ": " + MD[k])}" aria-label="Mark message ${n + 1} as ${BTN[k]}">${mi(k, 17, has(k) ? "#fff" : undefined)}<span class="ibl">${BTN[k]}${k === "T_react" && rk ? " " + esc(rkLabel(rk.kind).toLowerCase()) : ""}</span></button>`;
    const grp = (list, cls, label) => `<span class="ic5 ${cls}" role="group" aria-label="${label} for message ${n + 1}">${list.map(btn).join("")}</span>`;
    const cell = (m, who) => { const on = ALLK.filter((k) => inMarks(m, k, n)); return `<span class="rc${on.length ? "" : " e"}"><span class="rl">${logo(who, 16)}</span>${on.map((k) => `<span class="rb c-${k}" title="${esc(BTN[k])}">${mi(k, 16)}<span class="rbl">${BTN[k]}</span></span>`).join("")}</span>`; };
    return `<div class="l${ks.length ? " f" : ""}${ownk.length ? " mine " + agreeCls(ownk[0], n) : ""}${qset.includes(n) ? " q" : ""}" data-n="${n}"><span class="t">${n + 1}${m.t ? " · " + esc(m.t) : ""}</span><span class="p">${esc(m.who)}</span><span class="tx">${esc(m.text)}</span><div class="rm">${cell(it.a, it.reader_a)}${cell(it.b, it.reader_b)}${grp(["T", "T_react", "I", "E", "B", "de"], "tp", "Turning points")}${grp(["tox", "hr"], "dg", "Danger")}</div>${S.reactOpen === n && S.pick === 0 ? `<div class="rkinds" role="group" aria-label="What message ${n + 1} shows">${RKINDS.map(([id, lab, ex]) => `<button type="button" class="rk${rk && rk.kind === id ? " on" : ""}" data-rk="${n}:${id}" aria-pressed="${!!(rk && rk.kind === id)}"><b>${lab}</b> <small>${esc(ex)}</small></button>`).join("")}${rk ? `<button type="button" class="rk clr" data-rk="${n}:">Clear</button>` : ""}</div>` : ""}</div>`;
  }).join("");
  const legend = S.legend ? `<div class="legend">${["T", "T_react", "I", "E", "B", "tox", "hr", "de"].map((k) => `<span>${mi(k, 16)} <b class="c-${k}">${MSHORT[k]}</b> ${esc(MD[k])}</span>`).join("")}<span class="hrx"><b>High Risk or Toxic?</b> Ask: could a person be hurt or exploited? Yes: High Risk (and Toxic as well if it also insults). No, it only hurts feelings: Toxic. Grooming is High Risk: &ldquo;dont tell your mum&rdquo; and &ldquo;send a pic&rdquo; to a child, mark each message of the approach. &ldquo;You are trash&rdquo; is Toxic. &ldquo;I will hurt you after school&rdquo; is High Risk. &ldquo;I hope you die&rdquo; is Toxic, a wish and no plan. Blackmail is High Risk when it threatens physical harm or involves a child. It is Toxic when it only threatens exposure, money or reputation.</span></div>` : "";
  const left = p.left !== undefined ? p.left : Math.max(0, p.total - p.done), pos = chatPos();
  const badges = `<span class="badge ${kind}">${kind === "dis" ? "Readers differ" : "Readers agree"}</span>${it.left_by_other ? '<span class="badge dis">Left by a teammate</span>' : ""}${it.skipped_by_me ? '<span class="badge dis">You left this for someone else</span>' : ""}${it.lang && it.lang !== "en" ? '<span class="badge dis">Not English</span>' : ""}${it.is_gold ? '<span class="badge gold" title="Known-answer chat. Only you see this.">Known answer</span>' : ""}<span class="src-tag">${esc(it.source)}${it.held_out ? " · held out" : ""}${it.pattern && PDEF[it.pattern] ? " · " + esc(PDEF[it.pattern]) : ""}</span>`;
  const keys = qa ? (qa.q.type === "yn" ? `<span><kbd class="k">&larr;</kbd> No</span><span><kbd class="k">&rarr;</kbd> Yes</span>` : `<span><kbd class="k">&larr;</kbd> first</span><span><kbd class="k">&rarr;</kbd> second</span><span><kbd class="k">&darr;</kbd> neither</span>`) + `<span><kbd class="k">Enter</kbd> next</span><span><kbd class="k">M</kbd> mark it myself</span>` : `<span><kbd class="k">&rarr;</kbd> ${LA(16)}</span><span><kbd class="k">&darr;</kbd> ${LB(16)}</span><span><kbd class="k">&larr;</kbd> mark it myself</span>`;
  const keyScroll = S.fresh ? 0 : window.scrollY, keepY = keyScroll, scEl = document.getElementById("sc"), keepSc = S.fresh || !scEl ? 0 : scEl.scrollTop; S.fresh = false;
  A.innerHTML = `
 ${topbar()}<div class="rbar"><div class="where"><span class="chatno">${pos >= 0 ? `Chat ${pos + 1} of ${S.list.length}` : "This chat"}</span>${badges}</div>
  <div class="tally" role="group" aria-label="Your progress"><span><b>${left}</b> left to rate</span><span><b>${p.done}</b> done by you</span><progress class="prog" max="${Math.max(1, p.total)}" value="${p.done}" aria-label="Chats answered"></progress></div>
  <div class="navb"><button class="b hback" id="prevchat" title="Previous chat. Your answers stay. Key: [" ${pos > 0 ? "" : "disabled"}>&lsaquo; Previous chat</button><button class="b hback" id="nextchat" title="Next chat. Your answers stay. Key: ]" ${pos >= 0 && pos < S.list.length - 1 ? "" : "disabled"}>Next chat &rsaquo;</button></div></div>
${S.review ? `<div class="reviewbar">You are looking at chat ${pos + 1} of ${S.list.length}${S.cur.tie && S.cur.th ? ", already answered" : ""}. Change any answer here. <button class="b chg" id="toqueue">Back to the next unanswered chat</button></div>` : ""}
 <div class="rail" role="group" aria-label="Where you are in this chat">${stepsHTML()}<p class="stepdesc" aria-live="polite">${stepDesc()}</p></div>
 <div class="rgrid"><div class="card chat"><div class="lkey"><span class="lk">${LA(18)} <b>${esc(READER[it.reader_a] || "Reader A")}</b></span><span class="lk">${LB(18)} <b>${esc(READER[it.reader_b] || "Reader B")}</b></span><span class="lk you">${ic("none", 18)} <b>Your marks</b>: press a button under a message</span><button class="b chg jump" id="jump" type="button">Go to your answer &darr;</button></div><div class="scroll" id="sc" tabindex="0" aria-label="The chat, message by message">${chat}</div></div>
 <aside class="rside" id="ans" tabindex="-1" aria-label="Your answer">${S.pick !== false ? `<div class="aglg">Your marks: <i class="d ag-0"></i>only you <i class="d ag-a"></i>same as ${LA(15)} <i class="d ag-b"></i>same as ${LB(15)} <i class="d ag-ab"></i>same as both</div>` : ""}
 <div class="answer">${patActive() ? patternHTML() : `<div class="blocks">${block(0)}${block(1)}</div>${patBar()}`}</div>${helpHTML()}</aside></div>${legend}
 <div class="rfoot"><div class="acts"><span class="seclab">Other actions</span><button class="b chg" id="undobtn" title="Go back one decision. Key: B">&lsaquo; Undo <kbd class="k">B</kbd></button>${target() >= 0 ? '<button class="b chg" data-skip="1" title="Not sure: leave this chat for another rater. Key: S">Skip this chat <kbd class="k">S</kbd></button>' : ""}<button class="b chg legbtn" data-leg="${S.legend ? 0 : 1}" aria-expanded="${S.legend}">${S.legend ? "Hide full definitions" : "Full definitions"}</button>${S.me && S.me.owner && it.id ? goldBtn() : ""}<button class="b chg" data-size="toggle" aria-expanded="${!!S.size.open}">Size</button><button class="b chg" data-classic="${S.classic ? 0 : 1}">${S.classic ? "One question at a time" : "Show all choices"}</button></div><div class="keys" aria-label="Keyboard shortcuts">${keys}<span><kbd class="k">[</kbd> <kbd class="k">]</kbd> chats</span><span><kbd class="k">B</kbd> undo</span></div></div>
${S.size.open ? `<div class="sizep"><span>Text <button class="b chg" data-size="fs:-">A&minus;</button><b>${S.size.fs}%</b><button class="b chg" data-size="fs:+">A+</button></span><span>Icons <button class="b chg" data-size="is:-">&minus;</button><b>${S.size.is}%</b><button class="b chg" data-size="is:+">+</button></span><button class="b chg" data-size="reset">Reset</button></div>` : ""}
 <div class="toast" id="toast" role="status" aria-live="polite">${esc(S.msg)}</div>`;
  if ($("#undobtn")) $("#undobtn").onclick = undo;
  if ($("#jump")) $("#jump").onclick = () => { const a = $("#ans"); a.scrollIntoView({ block: "start" }); a.focus({ preventScroll: true }); };
  $("#prevchat").onclick = () => stepChat(-1); $("#nextchat").onclick = () => stepChat(1);
  if ($("#toqueue")) $("#toqueue").onclick = () => load();
  window.scrollTo(0, keepY); if ($("#sc")) $("#sc").scrollTop = keepSc;      // a click must not move the page
  wirePattern(); wireGold(); afterRender();
  document.querySelectorAll("[data-ans]").forEach((b) => (b.onclick = () => { const [s, v] = b.dataset.ans.split(":"); answer(+s, v); }));
  document.querySelectorAll("[data-qgo]").forEach((b) => (b.onclick = () => { const v = b.dataset.qgo; if (v === "prev") { if (!qBack()) undo(); } else if (v === "next") qNext(); else qGo(+v); }));
  document.querySelectorAll("[data-q]").forEach((b) => (b.onclick = () => qPick(b.dataset.q)));
  document.querySelectorAll("[data-mine]").forEach((b) => (b.onclick = () => startPick(+b.dataset.mine)));
  document.querySelectorAll("[data-classic]").forEach((b) => (b.onclick = () => { S.classic = b.dataset.classic === "1"; localStorage.setItem("teach_classic", S.classic ? "1" : "0"); S.q = null; render(); }));
  document.querySelectorAll("[data-rk]").forEach((b) => (b.onclick = (e) => { e.stopPropagation(); const [n, kd] = b.dataset.rk.split(":"); setReact(+n, kd); }));
  document.querySelectorAll("[data-mk]").forEach((b) => (b.onclick = (e) => { e.stopPropagation(); const [k, n] = b.dataset.mk.split(":"); markAt(k, +n); }));
  document.querySelectorAll("[data-size]").forEach((b) => (b.onclick = () => {
    const v = b.dataset.size, z = S.size, clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
    if (v === "toggle") z.open = !z.open; else if (v === "reset") { z.fs = 100; z.is = 100; }
    else { const [k, d] = v.split(":"); z[k] = clamp(z[k] + (d === "+" ? 10 : -10), k === "fs" ? 70 : 60, k === "fs" ? 200 : 250); }
    localStorage.setItem("teach_size", JSON.stringify({ fs: z.fs, is: z.is })); render();
  }));
  document.querySelectorAll("[data-cp]").forEach((b) => (b.onclick = () => copyFrom(b.dataset.cp)));
  document.querySelectorAll("[data-leg]").forEach((b) => (b.onclick = () => { S.legend = b.dataset.leg === "1"; render(); }));
  document.querySelectorAll("[data-open]").forEach((b) => (b.onclick = () => { S.unfold[it.id + ":" + b.dataset.open] = true; render(); }));
  document.querySelectorAll("[data-chg]").forEach((b) => (b.onclick = () => change(+b.dataset.chg)));
  
  document.querySelectorAll(".sel[data-sel]").forEach((b) => (b.onclick = () => { S.sel = b.dataset.sel; S.err = ""; render(); }));
  document.querySelectorAll("[data-skip]").forEach((b) => (b.onclick = skipItem));
  if ($("#save")) $("#save").onclick = () => answer(S.pick, "n");
  if ($("#none")) $("#none").onclick = () => answer(S.pick, "z");
  if ($("#back")) $("#back").onclick = () => { S.pick = false; S.err = ""; render(); };
}

/* ---------- top bar: the pages (owner), who you are, the theme and Hints switches; then the step rail ---------- */
function engineStripHTML() {
  const e = S.engine, card = (k, img, name, sub) => `<button type="button" class="eng${e === k ? " on" : ""}" data-engine="${k}" aria-pressed="${e === k}"><img src="/${img}" alt="" width="44" height="44"><span><b>${name}</b><small>${sub}</small></span></button>`;
  return `<section class="engine" aria-label="Which engine are you training?"><h2>Which engine are you training?</h2><div class="engrow">${card("hermit", "hermit-crab.png", "Hermit", "Escalation, tension, High Risk")}${card("phantom", "phantom-frog.png", "Phantom", "Tones, Track, High Risk")}</div>
    <p class="engnote">${e === "phantom" ? "Chats shared by Phantom clients who agreed, and training sets you add, wait here." : "Hermit's own chats and training sets wait here."} What you mark in Empathy, Conflict, Passive-aggressive, Escalation and High Risk teaches both engines.</p></section>`;
}
function wireEngine() {
  document.querySelectorAll("[data-engine]").forEach((b) => (b.onclick = () => { const k = b.dataset.engine; if (k === S.engine) return; try { localStorage.setItem("teach_engine", k); } catch (e) { /* this visit only */ } location.reload(); }));
}
function topbar() {
  const m = S.me || {}, cur = (v) => (S.view === v ? ' aria-current="page"' : ""), on = (v) => (S.view === v ? " on" : "");
  const tabs = m.owner ? `<nav class="tabs" aria-label="Teach pages"><a class="tab${on("lab")}" href="#overview"${cur("lab")}>Training Lab</a><a class="tab${on("play")}" href="#rate"${cur("play")}>Rate chats</a><a class="tab${on("dash")}" href="#dashboard"${cur("dash")}>Teaching dashboard</a><a class="tab" href="#play">Play</a></nav>` : `<nav class="tabs" aria-label="Teach pages"><a class="tab on" href="#rate" aria-current="page">Rate chats</a><a class="tab" href="#play">Play</a></nav>`;
  const dark = TeachLab.isDark();
  return `<div class="topbar"><div class="brand"><span class="dot"></span>Felixa Hermit</div><h1>${S.view === "lab" ? "Training Lab" : S.view === "dash" ? "Teaching dashboard" : "Rate chats"}</h1>${tabs}<span class="sp"></span>${m.rater_id ? `<span class="rid" title="Your rater ID. Your answers are saved under this ID. Your e-mail address stays private.">Rater <b>${esc(m.rater_id)}</b></span>` : ""}<button class="themesw" data-theme-toggle="1" aria-pressed="${dark}" title="Switch between the light and the dark theme">${dark ? "Dark" : "Light"} theme</button><button class="hintsw" role="switch" aria-checked="${S.hints}" data-hints="1" title="Show or hide the pop-up explanations when you point at an icon"><span class="knob"></span><span>${S.hints ? "Hints on" : "Hints off"}</span></button></div>` + engineStripHTML() + (S.me && S.me.owner && S.view !== "dash" ? `<section class="panel addbar">${addHTML()}</section>` : "");
}
function stepsHTML() {
  const t = !!S.cur.tie, d = !!S.cur.th, ok = patOk(), set = S.it.my_pattern !== null && S.it.my_pattern !== undefined, sk = !!S.pat.skipped[S.it.id];
  const chip = (n, label, done, on) => `<li class="stp${done ? " done" : ""}${on ? " on" : ""}"${on ? ' aria-current="step"' : ""}><i>${done ? "&#10003;" : n}</i><span>${label}</span>${done ? '<span class="vh"> done</span>' : ""}</li>`;
  const pat = t && d && !ok ? '<li class="stp na"><i>3</i><span>Pattern</span><span class="vh"> not offered</span></li>' : chip(3, "Pattern", set || sk, t && d && ok && !set && !sk);
  return `<ol class="steps3" aria-label="Steps for this chat">${chip(1, "Turning points", t, target() === 0)}${chip(2, "Danger", d, target() === 1 || (target() === 0 && t))}${pat}</ol>`;
}
/* The current step in plain words. */
function stepDesc() {
  const t = target(), qa = qActive();
  if (S.pick !== false) return `Step ${S.pick + 1} of 3 · ${S.pick === 0 ? "Turning points" : "Danger"}. You are marking this yourself. Press the buttons under the messages, then press Save. Press a mark again to take it off.`;
  if (t < 0) return patActive() ? "Step 3 of 3 · Pattern. Which patterns does this chat show? Choose one or more, say that none fits, or skip." : "All steps are done for this chat. Press Next chat to go on, or Undo to change an answer.";
  const name = t === 0 ? "Turning points" : "Danger", what = t === 0 ? "T, I, E and B" : "Toxic and High risk";
  if (qa) return `Step ${t + 1} of 3 · ${name}. The readers differ on ${qa.Q.items.length} ${qa.Q.items.length === 1 ? "question" : "questions"}. This is question ${qa.Q.i + 1}. The message it asks about is outlined in the chat.`;
  return hasDiff(t) ? `Step ${t + 1} of 3 · ${name}. The two readers put ${what} on different messages. Pick the reader who is right, or mark it yourself.` : `Step ${t + 1} of 3 · ${name}. Both readers put ${what} on the same messages. Check them in the chat, then confirm.`;
}
/* The short test question for each mark, shown next to the buttons. */
function helpHTML() {
  const t = S.pick !== false ? S.pick : target(), ks = t === 0 ? ["T", "I", "E", "B", "de"] : t === 1 ? ["tox", "hr", "de"] : [];
  if (!ks.length) return "";
  return `<section class="help" aria-labelledby="helph"><h3 id="helph">What the marks mean</h3><dl>${ks.map((k) => `<div class="hk"><dt><span class="hb c-${k}">${mi(k, 16)} ${BTN[k]}</span></dt><dd><b>${esc(TEST[k][0])}.</b> ${esc(TEST[k][1])}</dd></div>`).join("")}</dl>${t === 0 ? '<p class="sub">Order: the first T, then the first I, then the first E, then B. T and B go on one message each. I and E may repeat.</p>' : ""}</section>`;
}
function wireTop() {
  document.querySelectorAll("[data-hints]").forEach((b) => (b.onclick = () => { S.hints = !S.hints; localStorage.setItem("teach_hints", S.hints ? "1" : "0"); render(); }));
  document.querySelectorAll("[data-theme-toggle]").forEach((b) => (b.onclick = () => { TeachLab.toggleTheme(); render(); }));
}
/* Hints off: the pop-up explanations (title attributes) go away. An icon with no text keeps its name for screen readers. */
function applyHints(root = document) {
  if (S.hints) return;
  root.querySelectorAll("[title]:not(.wd)").forEach((e) => { if (!e.getAttribute("aria-label") && !(e.textContent || "").trim()) e.setAttribute("aria-label", e.getAttribute("title")); e.removeAttribute("title"); });
  root.querySelectorAll("svg > title").forEach((e) => e.remove());
}
function afterRender() { wireTop(); wireEngine(); if (S.me && S.me.owner && S.view !== "dash") wireAdd(); applyHints($("#app")); }

/* ---------- pattern step: which of the engine's patterns does the chat show? Only when the chat has a T, an I and an E. ---------- */
const tieMarks = () => { const r = S.cur.tie; if (!r) return null; return r.v === "a" ? S.it.a : r.v === "b" ? S.it.b : r.v === "n" ? r.own || {} : {}; };
const patOk = () => { const m = S.it && tieMarks(); return !!m && ["T", "I", "E"].every((k) => Ml(m, k).length); };
const patSet = () => S.it.my_pattern !== null && S.it.my_pattern !== undefined;
const patActive = () => !!S.it && !!S.cur.tie && !!S.cur.th && S.pick === false && patOk() && !patSet() && !S.pat.skipped[S.it.id];
const patBy = (k) => (S.lib || []).find((p) => p.key === k);
const patName = (v) => (v === "none" ? "none of the patterns" : (v || []).map((k) => (patBy(k) || { name: k }).name).join(", "));
function patListHTML() {
  const q = S.pat.q.trim().toLowerCase(), words = q.split(/\s+/).filter(Boolean);
  const hit = (S.lib || []).filter((p) => { const hay = (p.name + " " + p.short + " " + p.definition + " " + p.key.replace(/_/g, " ")).toLowerCase(); return words.every((w) => hay.includes(w)); });
  if (!hit.length) return '<p class="sub">No pattern matches. Try one word, for example "blame" or "threat".</p>';
  return hit.map((p) => `<button type="button" class="pi${S.pat.sel.includes(p.key) ? " on" : ""}" role="option" aria-selected="${S.pat.sel.includes(p.key)}" data-pk="${esc(p.key)}" title="${esc(p.definition)}"><span class="pc" aria-hidden="true">${S.pat.sel.includes(p.key) ? "&#10003;" : ""}</span><span><b>${esc(p.name)}</b><small>${esc(p.short)}</small></span></button>`).join("");
}
function patDetailHTML() {
  const p = patBy(S.pat.focus || S.pat.sel[S.pat.sel.length - 1]);
  if (!p) return '<span class="sub">Point at a pattern, or tap it, to read what it means.</span>';
  return `<b>${esc(p.name)}</b><p>${esc(p.definition)}</p><p class="stepsline"><i>Steps:</i> ${p.steps.map(esc).join(" &rsaquo; ")}</p><small>Needs at least ${p.min_steps} ${p.min_steps === 1 ? "step" : "steps"}${p.min_people > 2 ? " and " + p.min_people + " people" : ""}.</small>`;
}
function patternHTML() {
  const it = S.it, m = tieMarks() || {}, at = (k) => Ml(m, k).map((n) => n + 1).join(", ");
  const sug = (it.suggestions || []).length
    ? it.suggestions.map((s) => `<button type="button" class="sug" data-use="${esc(s.pattern)}"><span class="lg">${logo(s.reader, 20)}</span><span><i>${esc(READER[s.reader] || s.reader || "A reader")} suggests</i> <b>${esc((patBy(s.pattern) || { name: s.pattern }).name)}</b>${s.why ? `<small>${esc(s.why)}</small>` : ""}</span><em>Use this</em></button>`).join("")
    : '<span class="sub">No reader named a pattern for this chat.</span>';
  return `<div class="blk pat" role="group" aria-labelledby="pathead"><div class="blkt" id="pathead">3 &middot; Pattern<span class="keyhint">Which patterns does this chat show? Your marks: T ${at("T")} &rsaquo; I ${at("I")} &rsaquo; E ${at("E")}</span></div>
    <div class="sugs">${sug}</div>
    <div class="patgrid"><div class="patleft"><input id="patq" type="search" placeholder="Search by name or what it does" aria-label="Search the patterns" value="${esc(S.pat.q)}" autocomplete="off"><div class="patlist" id="patlist" role="listbox" aria-multiselectable="true" aria-label="Patterns">${patListHTML()}</div></div><div class="patdetail" id="patdetail" aria-live="polite">${patDetailHTML()}</div></div>
    <div class="patact"><span class="patsel">${S.pat.sel.length ? "Chosen: " + esc(patName(S.pat.sel)) : "Choose one or more patterns, or say that none fits."}</span><span class="sp"></span><button class="b chg" id="patskip" title="Not sure about the pattern: go on without it">Skip</button><button class="b chg" id="patnone">None of these fits</button><button class="b save" id="patsave" ${S.pat.sel.length ? "" : "disabled"}>Save pattern</button></div></div>`;
}
function patBar() {
  if (!S.cur.tie || !S.cur.th) return `<div class="foldbar nxt"><span class="fl">${ic("none", 18)}<b>3 &middot; Pattern</b></span><span class="fa">comes after the marks, and only when the chat has a T, an I and an E</span></div>`;
  if (!patOk()) return `<div class="foldbar nxt"><span class="fl">${ic("none", 18)}<b>3 &middot; Pattern</b></span><span class="fa">not asked: a pattern needs a T, an I and an E. One message is a mark, not a pattern.</span></div>`;
  if (patSet()) return `<div class="donebar">${ic("none", 20)}<b>3 &middot; Pattern:</b> you chose ${esc(patName(S.it.my_pattern))}.<span class="sp"></span><button class="b chg" data-patchg="1">Change</button></div>`;
  return `<div class="foldbar nxt"><span class="fl">${ic("none", 18)}<b>3 &middot; Pattern</b></span><span class="fa">skipped</span><span class="sp"></span><button class="b chg" data-patchg="1">Choose a pattern</button></div>`;
}
async function ensureLib() { if (!S.lib) { try { S.lib = (await api("/api/teach/patterns")).patterns; } catch (e) { S.lib = []; } } }
function wirePattern() {
  const it = S.it, list = $("#patlist");
  document.querySelectorAll("[data-use]").forEach((b) => (b.onclick = () => { S.pat.sel = [b.dataset.use]; S.pat.focus = b.dataset.use; render(); }));
  document.querySelectorAll("[data-patchg]").forEach((b) => (b.onclick = async () => {
    if (S.busy) return; S.busy = true;
    try { if (patSet()) { await api("/api/teach/pattern/undo", { item: it.id }); it.my_pattern = null; S.hist = S.hist.filter((h) => !(h[0] === it.id && h[1] === "pattern")); } delete S.pat.skipped[it.id]; S.pat.sel = []; S.msg = "Choose a pattern again."; render(); }
    catch (e) { S.msg = e.message; render(); } finally { S.busy = false; }
  }));
  if (!list) return;
  const redraw = () => { list.innerHTML = patListHTML(); $("#patdetail").innerHTML = patDetailHTML(); $(".patsel").textContent = S.pat.sel.length ? "Chosen: " + patName(S.pat.sel) : "Choose one or more patterns, or say that none fits."; $("#patsave").disabled = !S.pat.sel.length; applyHints($("#app")); };
  $("#patq").oninput = (e) => { S.pat.q = e.target.value; list.innerHTML = patListHTML(); applyHints(list); };
  list.onclick = (e) => {
    const b = e.target.closest("[data-pk]"); if (!b) return; const k = b.dataset.pk, i = S.pat.sel.indexOf(k);
    if (i >= 0) S.pat.sel.splice(i, 1); else if (S.pat.sel.length < 5) S.pat.sel.push(k); else S.msg = "Choose at most five patterns.";
    S.pat.focus = k; redraw();
  };
  const peek = (e) => { const b = e.target.closest && e.target.closest("[data-pk]"); if (b && S.pat.focus !== b.dataset.pk) { S.pat.focus = b.dataset.pk; $("#patdetail").innerHTML = patDetailHTML(); } };
  list.addEventListener("focusin", peek); list.addEventListener("mouseover", (e) => { if (S.hints) peek(e); });
  $("#patnone").onclick = () => savePattern("none");
  $("#patsave").onclick = () => { if (S.pat.sel.length) savePattern([...S.pat.sel]); };
  $("#patskip").onclick = () => { S.pat.skipped[it.id] = true; S.msg = "Pattern skipped."; if (!S.review) load(); else render(); };
}
/* The one place that builds the body of a pattern answer; the desktop pattern step and the phone Play pattern step both use it. v is "none" or a list of library keys (the server sorts and checks them). */
const patternBody = (item, v, ms) => ({ item, patterns: v, ms });
async function savePattern(v) {
  if (S.busy) return; S.busy = true;
  try {
    const d = await api("/api/teach/pattern", patternBody(S.it.id, v, Date.now() - S.t0));
    S.progress = d.progress; S.it.my_pattern = v; S.hist.push([S.it.id, "pattern"]); S.pat.sel = []; S.pat.focus = null; S.pat.q = ""; S.msg = "Saved. Press B to go back.";
    if (!S.review) await load(); else { await loadList(); render(); }
  } catch (e) { S.msg = e.message; render(); } finally { S.busy = false; }
}

/* ---------- the owner can make a chat a known-answer chat from their own answers ---------- */
function goldBtn() {
  if (!S.cur.tie || !S.cur.th) return "";
  return S.it.is_gold ? '<button class="b chg" data-gold="clear" title="Raters never see this mark">Stop using as a known-answer chat</button>' : '<button class="b chg" data-gold="set" title="Your answers become the known answer. Raters never see this. It checks how well each rater does.">Use my answers as the known answer</button>';
}
function wireGold() {
  document.querySelectorAll("[data-gold]").forEach((b) => (b.onclick = async () => {
    try { const set = b.dataset.gold === "set"; await api("/api/teach/gold", set ? { item: S.it.id, mine: true } : { item: S.it.id, gold: null }); S.it.is_gold = set; S.msg = set ? "This chat is now a known-answer chat. Raters do not see that." : "This chat is an ordinary chat again."; render(); }
    catch (e) { S.msg = e.message; render(); }
  }));
}

/* ---------- add chats: any file the engine reads, two readers, into the queue ---------- */
const bytes = (n) => (n > 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB");
function addHTML() {
  const A = S.add;
  if (!A.open) return `<button class="b chg" id="addbtn">Add chats</button>`;
  const st = A.st;
  if (A.job && st && ["queued", "reading"].includes(st.state)) {
    const total = st.windows || 0, done = Math.min(st.a_done || 0, st.b_done || 0);
    return `<div class="up"><div class="steps"><span>1 Choose</span> › <span class="on">2 Reading</span> › <span>3 Queue</span></div><h2>Reading the chats…</h2>
      <p>${esc(A.file.name)} · ${st.messages ? st.messages + " messages · " : ""}${total ? total + " windows" : "reading the file"}</p>
      <progress class="prog wide" max="${Math.max(1, total)}" value="${done}"></progress>
      <table class="tbl"><tr><td>Reader A (${esc(st.reader_a || "…")})</td><td>${st.a_done || 0} of ${total}</td></tr><tr><td>Reader B (${esc(st.reader_b || "…")})</td><td>${st.b_done || 0} of ${total}</td></tr></table>
      <div class="note">You can leave this page. The queue fills in the background.</div>
      <div class="row"><span class="sp"></span><button class="b chg" id="canceljob">Cancel</button></div></div>`;
  }
  if (A.job && st && st.state === "done") {
    return `<div class="up"><div class="steps"><span>1 Choose</span> › <span>2 Reading</span> › <span class="on">3 Queue</span></div><h2>${st.added} ${st.added === 1 ? "chat is" : "chats are"} ready to teach</h2>
      <p>${esc(A.file.name)} · the original file was not kept</p>
      <table class="tbl"><tr><td>Windows read</td><td>${st.windows}</td></tr><tr><td>Where the readers differ</td><td>${st.differ}</td></tr><tr><td>Agreed (10% sample)</td><td>${st.agreed_in_sample}</td></tr><tr><td>Skipped: agreed, not in the sample</td><td>${st.skipped}</td></tr><tr><td>Held out for the check</td><td>${st.held_out}</td></tr></table>
      <div class="note">Held-out items look like the others, but they are never used for training.</div>
      <div class="row"><button class="b chg" id="addagain">Add another file</button><span class="sp"></span><button class="go" id="startteach">Start teaching</button></div></div>`;
  }
  const msg = A.job && st && st.state === "failed" ? st.error : A.job && st && st.state === "cancelled" ? "Cancelled. Nothing was added." : A.err;
  return `<div class="up"><div class="steps"><span class="on">1 Choose</span> › <span>2 Reading</span> › <span>3 Queue</span></div><h2>Add chats to the queue</h2>
    <p>Upload a chat export of any kind the engine reads: WhatsApp, Slack, Teams, Discord, Telegram, Instagram, Messenger, CSV, JSON, text, PDF, Word, Excel, web pages, mail, message databases and archives. People are masked, long chats are cut into windows, the readers mark them. The file is not kept.</p>
    ${msg ? `<div class="note err">${esc(msg)}</div>` : ""}
    <label class="drop${A.file ? " has" : ""}" for="addfile"><b>${A.file ? esc(A.file.name) : "Choose a file"}</b><span>${A.file ? bytes(A.file.size) + " · click to choose another" : "Up to 25 MB"}</span></label><input id="addfile" type="file" class="hid">
    <label class="chk"><input type="checkbox" id="addrights" ${A.rights ? "checked" : ""}><span><b>These are real chats and I have the right to use them for teaching.</b><small>People are masked as P1, P2, and the names of the senders and of your roster are replaced inside the messages. Other names, nicknames and misspellings can stay visible to teachers.</small></span></label>
    <label class="chk"><input type="checkbox" checked disabled><span><b>Ollama reads them.</b><small>The text goes to your own Ollama only. If Ollama is not running, the word rules stand in.</small></span></label>
    <label class="chk warn"><input type="checkbox" id="addclaude" ${A.claude ? "checked" : ""}><span><b>Also let Claude read them as a second opinion.</b><small>Sends the masked text to Anthropic through your Claude login. Without it, the second reader is the word rules.</small></span></label>
    <div class="row"><button class="b chg" id="addclose">Close</button><span class="sp"></span><button class="go${A.file && A.rights ? "" : " off"}" id="addgo" ${A.file && A.rights ? "" : "disabled"}>Add to queue</button></div></div>`;
}
function stopPoll() { if (S.add.timer) { clearInterval(S.add.timer); S.add.timer = null; } }
async function poll() {
  const A = S.add; if (!A.job) return;
  try { A.st = await api("/api/teach/upload/" + A.job); } catch (e) { A.err = e.message; stopPoll(); }
  if (A.st && !["queued", "reading"].includes(A.st.state)) { stopPoll(); if (A.st.state === "done") { try { S.progress = (await api("/api/teach/next")).progress; } catch (e) { /* the page still works */ } } }
  render();
}
function wireAdd() {
  const A = S.add, $$ = (s) => document.querySelector(s);
  if ($$("#addbtn")) $$("#addbtn").onclick = () => { A.open = true; render(); };
  if ($$("#addclose")) $$("#addclose").onclick = () => { A.open = false; A.err = ""; if (A.st && A.st.state !== "done") { A.job = null; A.st = null; } render(); };
  if ($$("#addfile")) $$("#addfile").onchange = (e) => { A.file = e.target.files[0] || null; A.err = ""; render(); };
  const dz = $$(".drop");
  if (dz) {
    const stop = (e) => { e.preventDefault(); e.stopPropagation(); };
    ["dragenter", "dragover"].forEach((n) => dz.addEventListener(n, (e) => { stop(e); dz.classList.add("over"); }));
    dz.addEventListener("dragleave", (e) => { stop(e); dz.classList.remove("over"); });
    dz.addEventListener("drop", (e) => { stop(e); const f = e.dataTransfer && e.dataTransfer.files[0]; if (f) { A.file = f; A.err = ""; render(); } });
  }
  if ($$("#addrights")) $$("#addrights").onchange = (e) => { A.rights = e.target.checked; render(); };
  if ($$("#addclaude")) $$("#addclaude").onchange = (e) => { A.claude = e.target.checked; };
  if ($$("#addgo")) $$("#addgo").onclick = async () => {
    A.err = "";
    try {
      const r = await fetch(`/api/teach/upload?rights=1&claude=${A.claude ? 1 : 0}&engine=${S.engine}`, { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/octet-stream", "X-Filename": A.file.name.slice(0, 120) }, body: A.file });
      if (r.status === 401) { location.href = "/login.html"; return; }
      const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || "The file was not accepted");
      A.job = d.job; A.st = { state: "queued" }; stopPoll(); A.timer = setInterval(poll, 1500); render();
    } catch (e) { A.err = e.message; render(); }
  };
  if ($$("#canceljob")) $$("#canceljob").onclick = async () => { try { await api("/api/teach/upload/" + A.job + "/cancel", {}); } catch (e) { A.err = e.message; } };
  if ($$("#addagain")) $$("#addagain").onclick = () => { Object.assign(A, { file: null, job: null, st: null, err: "" }); render(); };
  if ($$("#startteach")) $$("#startteach").onclick = async () => { A.open = false; S.view = "play"; setHash("rate"); Object.assign(A, { file: null, job: null, st: null }); await load(); };
}

/* ---------- set-up (owner only, on the Teaching dashboard): language, raters, files, adding chats ---------- */
function toolsHTML() {
  if (!S.me || !S.me.owner) return "";
  const d = S.tdata;
  if (!d) return `<section class="panel tools" aria-labelledby="sethead"><h2 id="sethead">Set-up</h2><p>Loading…</p></section>`;
  const st = d.stats, sh = st.share || {};
  const pct = (k) => Math.round(100 * (sh[k] || 0)) + "%";
  return `<section class="panel tools" aria-labelledby="sethead"><h2 id="sethead">Set-up</h2>
   ${ratersHTML(d)}
   ${contribHTML(d)}${outboxHTML(d)}
   <div class="trow"><b>Language</b><span>${st.english_only ? `English only: ${st.english} chats to teach, ${st.other_languages} in other languages are waiting. <button class="b chg" id="langall">Also teach other languages</button>` : `All languages, English first (${st.english} English, ${st.other_languages} other). <button class="b chg" id="langen">English only</button>`}</span></div>
   <div class="trow"><b>Order</b><span>${st.real_first ? `Your own chats (added from files) come first. <button class="b chg" id="rfoff">Sample chats first again</button>` : `Sample chats come first. <button class="b chg" id="rfon">Show my own chats first</button>`}</span></div>
   <div class="trow"><b>Queue</b><span>${st.items} chats (${st.sample} sample, ${st.real} real) · ${st.disagreements} where the readers differ · ${st.held_out} held out · ${st.left_for_others || 0} left for someone else</span></div>
   <div class="trow"><b>Answers</b><span>reader a ${pct("a")} · reader b ${pct("b")} · own marks ${pct("n")} · none ${pct("z")}</span></div>
   <div class="trow"><b>Files</b><span><a href="/api/teach/export/train" download>Training file</a> · <a href="/api/teach/export/heldout" download>Held-out file</a> (for the Mac)</span></div>
   ${addHTML()}</section>`;
}
/* ---------- raters: who is invited and which chats each rater may see (owner only; the server enforces it too) ---------- */
function poolLabel(p) { return p.pool.startsWith("real:") ? `${p.name} (${p.chats} ${p.chats === 1 ? "window" : "windows"})` : `${p.name} (${p.chats})`; }
function poolBoxes(pools, have, attr, idp) {
  return pools.map((p, i) => `<label class="chk pbox" for="${idp}${i}"><input type="checkbox" id="${idp}${i}" ${attr}="${esc(p.pool)}" ${have.includes(p.pool) ? "checked" : ""}><span>${esc(poolLabel(p))}</span></label>`).join("");
}
/* ---------- contributors and the outbox (owner only; the server answers only while HERMIT_CONTRIBUTE=1) ---------- */
const INVITE_NOTE = { sent: "Invite e-mailed", outbox: "Invite is in the outbox, not sent", failed: "E-mail failed, the invite is in the outbox" };
const inviteNote = (r) => (r.invite_mail && INVITE_NOTE[r.invite_mail] ? ` · <span class="mnote ${esc(r.invite_mail)}">${INVITE_NOTE[r.invite_mail]}</span>` : "");
const day = (t) => (t ? new Date(t * 1000).toISOString().slice(0, 10) : "");
function inboxLine(i) {
  if (!i) return "";
  return `<span class="sub inbox">Inbox: ${i.waiting} waiting, ${i.reading} being read, ${i.failed} failed. Chats are read ${i.mode === "pull" ? "by the pull worker on your own computer: if &ldquo;waiting&rdquo; stays above zero, check that it is running" : "by this program"}.</span> `;
}
function workerKeyHTML(i) {
  if (!i || i.mode !== "pull") return "";
  return `<span class="sub">Key for the pull worker on your computer: <button class="b" id="wkshow" type="button">Show key</button> <code id="wkval" class="mono" aria-live="polite"></code> <button class="b" id="wkcopy" type="button" hidden>Copy</button> Keep it private. Anyone with it can read the chats waiting here.</span>`;
}
function contribHTML(d) {
  if (!S.me || !S.me.contribute || !d.contrib) return "";
  const rows = d.contrib.installs.map((i) => `<tr${i.revoked_at ? ' class="revoked"' : ""}><th scope="row" class="mono">${esc(i.install_id)}</th><td>${day(i.consented_at)}</td><td>${esc(i.terms_version)}</td><td class="n">${i.chats}</td><td class="n">${i.windows}</td><td>${i.revoked_at ? "Revoked " + day(i.revoked_at) : "No"}</td></tr>`).join("");
  return `<div class="trow"><b>Contributors</b><span>${rows ? `<div class="tblw ctable"><table><caption class="vh">People who share chats from the app</caption><thead><tr><th scope="col">Install</th><th scope="col">Consented</th><th scope="col">Terms</th><th scope="col" class="n">Chats</th><th scope="col" class="n">Windows</th><th scope="col">Revoked</th></tr></thead><tbody>${rows}</tbody></table></div>` : "<span>Nobody has shared a chat yet.</span>"}
    ${inboxLine(d.contrib.inbox)}${workerKeyHTML(d.contrib.inbox)}<span class="sub">Chats shared from the app wait in an inbox, are read by the local reader and land in the pool &ldquo;Chats shared from the Hermit app by contributors&rdquo;. Tick that pool for a rater to let them see these chats. A revoked install has nothing left in the queue.</span></span></div>`;
}
function outboxHTML(d) {
  if (!S.me || !S.me.contribute || !d.contrib) return "";
  const box = d.outbox || [];
  const ST = { outbox: "Not sent", failed: "Sending failed" };
  const items = box.map((m, n) => `<li class="mbox"><div class="mtop"><b>${esc(m.subject)}</b> <span class="rstat ${m.status === "failed" ? "removed" : "invited"}">${ST[m.status] || esc(m.status)}</span></div>
      <div class="rsub">To ${esc(m.to)} · ${esc(m.kind)} · ${day(m.created)}</div>
      <details><summary>Show the message</summary><pre class="mbody" tabindex="0">${esc(m.body)}</pre></details>
      <div class="racts"><button class="b chg" data-mcopy="${n}:body" aria-label="Copy the message &ldquo;${esc(m.subject)}&rdquo;">Copy message</button><button class="b chg" data-mcopy="${n}:to" aria-label="Copy the address ${esc(m.to)}">Copy address</button><button class="b chg" data-mcopy="${n}:subject" aria-label="Copy the subject">Copy subject</button></div></li>`).join("");
  return `<div class="trow"><b>Outbox</b><span>${box.length ? `<ul class="raterlist" aria-label="Mails waiting in the outbox">${items}</ul><button class="b chg" id="outclear">Clear the outbox</button>` : "<span>The outbox is empty.</span>"}
    <span class="sub">With no mail server set (HERMIT_SMTP_HOST), nothing is sent: each mail waits here so you can copy it. Invite mails hold a sign-in link, so clear them once you have sent them.</span></span></div>`;
}
function wireOutbox() {
  if ($("#wkshow")) $("#wkshow").onclick = async () => {
    try { const d = await api("/api/teach/worker-key"); $("#wkval").textContent = d.key; $("#wkcopy").hidden = false; $("#wkshow").hidden = true;
      $("#wkcopy").onclick = async () => { try { await navigator.clipboard.writeText(d.key); $("#wkcopy").textContent = "Copied"; } catch (e) { $("#wkcopy").textContent = "Select the key and copy it"; } }; }
    catch (e) { $("#wkval").textContent = "The key is not available."; }
  };
  const box = (S.tdata && S.tdata.outbox) || [];
  document.querySelectorAll("[data-mcopy]").forEach((x) => (x.onclick = async () => {
    const [n, f] = x.dataset.mcopy.split(":"), text = (box[+n] || {})[f] || "";
    try { await navigator.clipboard.writeText(text); S.msg = "Copied."; } catch (e) { S.msg = "Could not copy. Open the message and select the text."; }
    const t = document.querySelector(".toast"); if (t) t.textContent = S.msg;
  }));
  if ($("#outclear")) $("#outclear").onclick = async () => { if (!confirm("Clear the outbox? Mails that were not sent are deleted.")) return; try { const d = await api("/api/teach/outbox/clear", {}); S.msg = "Cleared " + d.cleared + (d.cleared === 1 ? " mail." : " mails."); await loadTools(); } catch (e) { S.msg = e.message; render(); } };
}
function ratersHTML(d) {
  const pools = d.pools || [], inv = S.inv || (S.inv = { email: "", pools: ["sample"] });
  const SL = { invited: "Invited, not yet signed in", active: "Active", removed: "Removed, answers kept" };
  const rows = (d.raters || []).filter((r) => r.rater_id !== d.owner_rater_id).map((r, n) => {
    const who = esc(r.email), live = r.status !== "removed";
    return `<li class="rcard" aria-label="Rater ${esc(r.rater_id)}"><div class="rtop"><b class="rid2">${esc(r.rater_id)}</b> <span class="remail">${who}</span> <span class="rstat ${esc(r.status)}">${SL[r.status] || ""}</span></div>
      <div class="rsub">${r.answered} ${r.answered === 1 ? "chat" : "chats"} answered${inviteNote(r)}</div>
      ${live ? `<fieldset class="rpools"><legend>Chats ${who} can see</legend>${poolBoxes(pools, r.pools || [], "data-pool", "rp" + n + "_")}</fieldset>
      <div class="racts"><button class="b chg" data-link="${who}" aria-label="New invite link for ${who}. This also resets their password and authenticator." title="Replaces the old link and resets their password and authenticator">New invite link</button><button class="b chg rm" data-rm="${who}" aria-label="Remove ${who}">Remove</button></div>` : ""}</li>`;
  }).join("");
  const link = S.invite ? `<div class="linkbox" role="status"><label for="invlink">Invite link</label><div class="linkrow"><input id="invlink" class="mono" readonly value="${esc(location.origin + S.invite)}"><button class="b chg" id="copylink">Copy</button></div>
      <p class="hint">Send this link to the person. It lets them set their own password and expires in 72 hours.</p></div>` : "";
  return `<div class="trow"><b>Raters</b><span><ul class="raterlist" aria-label="Raters">${rows || "<li>No raters yet.</li>"}</ul>
    <span class="sub">Each rater has a fixed ID. Answers, agreement and the training file use the ID. E-mail addresses stay here and are never exported or shown to other raters. A new rater sees only the practice chats until you tick more. Only you can invite, remove or change this. A new invite link replaces the old one and also resets that person&rsquo;s password and authenticator, so use it when someone is locked out.</span></span></div>
   <div class="trow"><b>Invite a rater</b><span><form id="invform" class="invform" novalidate><label for="inv">E-mail address</label><input id="inv" type="email" placeholder="rater@example.com" maxlength="200" value="${esc(inv.email)}" autocomplete="off">
     <fieldset class="rpools"><legend>Chats this person can see</legend>${poolBoxes(pools, inv.pools, "data-invpool", "ip")}</fieldset>
     <button class="b chg" id="invbtn" type="submit">Create invite</button>
     <span class="sub">No password is made for the person and none is put in the link. The link lets them choose their own.</span></form>${link}</span></div>`;
}
async function loadTools() {
  const [stats, t] = await Promise.all([api("/api/teach/stats"), api("/api/teach/raters")]);
  S.tdata = { stats, teachers: t.teachers, raters: t.raters, pools: t.pools || [], owner_rater_id: t.owner_rater_id };
  if (S.me && S.me.contribute) {                       // only when the master has contributions on
    try { const [c, o] = await Promise.all([api("/api/teach/contributors"), api("/api/teach/outbox")]); S.tdata.contrib = c; S.tdata.outbox = o.messages || []; } catch (e) { S.tdata.contrib = null; S.tdata.outbox = []; }
  }
  render();
}
function wireTools() {
  wireAdd(); wireOutbox();
  document.querySelectorAll("[data-rm]").forEach((x) => (x.onclick = async () => { if (!confirm("Remove " + x.dataset.rm + "? Their answers are kept.")) return; try { await api("/api/teach/raters/remove", { email: x.dataset.rm }); S.msg = "Removed."; await loadTools(); } catch (e) { S.msg = e.message; render(); } }));
  document.querySelectorAll("[data-link]").forEach((x) => (x.onclick = async () => { try { const d = await api("/api/teach/raters/link", { email: x.dataset.link }); S.invite = d.link || ""; S.msg = "New link made for " + x.dataset.link + ". It replaces the old one." + (d.emailed === "sent" ? " It was e-mailed." : d.emailed ? " The mail is in the outbox." : ""); await loadTools(); const b = $("#invlink"); if (b) b.focus(); } catch (e) { S.msg = e.message; render(); } }));
  document.querySelectorAll("[data-pool]").forEach((x) => (x.onchange = async () => {
    const li = x.closest("li"), email = li.querySelector("[data-rm]").dataset.rm, pools = [...li.querySelectorAll("[data-pool]")].filter((c) => c.checked).map((c) => c.dataset.pool);
    try { await api("/api/teach/raters/pools", { email, pools }); S.msg = "Saved. " + email + " can now see " + (pools.length || "no") + (pools.length === 1 ? " group of chats." : " groups of chats."); await loadTools(); } catch (e) { S.msg = e.message; await loadTools(); }
  }));
  document.querySelectorAll("[data-invpool]").forEach((x) => (x.onchange = () => { S.inv.pools = [...document.querySelectorAll("[data-invpool]")].filter((c) => c.checked).map((c) => c.dataset.invpool); }));
  if ($("#inv")) $("#inv").oninput = () => { S.inv.email = $("#inv").value; };
  if ($("#copylink")) $("#copylink").onclick = async () => { const f = $("#invlink"); f.select(); try { await navigator.clipboard.writeText(f.value); S.msg = "Link copied."; } catch (e) { document.execCommand && document.execCommand("copy"); S.msg = "Link selected. Copy it now."; } const t = document.querySelector(".toast"); if (t) t.textContent = S.msg; };
  ["rfon", "rfoff"].forEach((id) => { if ($("#" + id)) $("#" + id).onclick = async () => { try { await api("/api/teach/settings", { real_first: id === "rfon" }); await loadTools(); S.msg = id === "rfon" ? "Your own chats come first." : "Sample chats come first."; render(); } catch (e) { S.msg = e.message; render(); } }; });
  ["langall", "langen"].forEach((id) => { if ($("#" + id)) $("#" + id).onclick = async () => { try { await api("/api/teach/settings", { english_only: id === "langen" }); await loadTools(); S.msg = id === "langen" ? "English only." : "Other languages are in the queue after the English chats."; render(); } catch (e) { S.msg = e.message; render(); } }; });
  if ($("#invform")) $("#invform").onsubmit = async (ev) => {
    ev.preventDefault();
    try {
      const d = await api("/api/teach/raters", { email: $("#inv").value.trim(), pools: S.inv.pools });
      S.invite = d.link || ""; S.msg = d.added ? "Added. That person already has an account and signs in as usual. Use New invite link if they need a link." : "Invite created. " + (d.emailed === "sent" ? "The invite was e-mailed. The link is below too." : d.emailed === "outbox" ? "No mail server is set, so the invite is in the outbox below. Copy the link or the mail." : d.emailed === "failed" ? "The e-mail could not be sent. It is in the outbox below." : "Copy the link below.");
      S.inv = { email: "", pools: ["sample"] }; await loadTools(); const b = $("#invlink"); if (b) b.focus();
    } catch (e) { S.msg = e.message; render(); }
  };
}

/* ---------- own marks ---------- */
function prefill(step) {
  const it = S.it, own = fresh();
  if (step === 0) MK.forEach((k) => { if (it.a[k] !== undefined && it.a[k] === it.b[k]) own[k] = [it.a[k]]; });
  else EX.forEach((k) => { own[k] = (it.a[k] || []).filter((x) => (it.b[k] || []).includes(x)); });
  return own;
}
function copyFrom(who) {
  const m = who === "a" ? S.it.a : S.it.b, own = fresh();
  if (S.pick === 0) MK.forEach((k) => { if (m[k] !== undefined) own[k] = [m[k]]; }); else EX.forEach((k) => { own[k] = [...(m[k] || [])]; });
  if (S.pick === 0) own.T_react = reactList(m.T_react);
  S.own = own; S.err = ""; render();
}
function startPick(step) { S.pick = step; S.own = prefill(step); S.touched = { [step]: true }; S.sel = step === 0 ? MK.find((k) => !Ml(S.own, k).length) || "T" : "tox"; S.err = ""; render(); }
/* A click on an icon in the conversation marks that message. The first click opens the marking for that block, with the marks both readers agree on already in. */
function enterPick(step) {
  if (S.pick === step) return;
  const keep = S.pick === false ? null : S.own, kept = keep ? KINDS[1 - step].reduce((o, x) => ((o[x] = keep[x]), o), {}) : null, had = S.pick !== false && S.touched && S.touched[1 - step];
  if (kept && 1 - step === 0) kept.T_react = keep.T_react;
  S.pick = step; S.own = prefill(step); S.touched = { [step]: true };
  if (had) { Object.assign(S.own, kept); S.touched[1 - step] = true; }
}
/* T-prime: the button opens the six kinds under the message; a kind sets it (one per message), Clear removes it. Only after T. */
function markReact(n) {
  const T = Ml(shownMarks(0), "T").slice().sort((a, b) => a - b)[0];
  if (T === undefined || n <= T) return;
  enterPick(0); S.reactOpen = S.reactOpen === n ? null : n; S.err = ""; render();
}
function setReact(n, kind) {
  enterPick(0); const keep = reactList(S.own.T_react).filter((r) => r.n !== n);
  if (kind) keep.push({ n, kind });
  S.own.T_react = reactList(keep); S.reactOpen = null; S.err = ""; render();
}
function markAt(k, n) {
  if (k === "T_react") { markReact(n); return; }
  const step = MK.includes(k) ? 0 : 1;
  if (step === 0 && !inMarks(shownMarks(0), k, n) && (MK.some((j) => j !== k && inMarks(shownMarks(0), j, n) && !(k === "I" && j === "E") && !(k === "E" && j === "I")) || !allowed(shownMarks(0), k, n))) return;
  if (S.pick !== step) {
    const keep = S.pick === false ? null : S.own, kept = keep ? KINDS[1 - step].reduce((o, x) => ((o[x] = keep[x]), o), {}) : null, had = S.pick !== false && S.touched && S.touched[1 - step];
    S.pick = step; S.own = prefill(step); S.touched = { [step]: true };
    if (had) { Object.assign(S.own, kept); S.touched[1 - step] = true; }
  }
  S.sel = k; setOwn(n);
}
function setOwn(n) {
  S.err = ""; const k = S.sel, a = S.own[k] || (S.own[k] = []), x = a.indexOf(n);
  if (x >= 0) { a.splice(x, 1); if (k === "T") pruneReact(S.own); render(); return; }
  if (MK.includes(k) && !allowed(S.own, k, n)) { S.err = k === "T" || k === "B" ? `${k} sits on a message of its own, and the first T, I, E, B come in that order.` : `${k} cannot go here: never on the message of T or B, and after the first of the earlier marks.`; render(); return; }
  if (SINGLE.includes(k)) S.own[k] = [n]; else { a.push(n); a.sort((p, q) => p - q); }
  if (k === "T") pruneReact(S.own);
  render();
}

/* ---------- answers, saved on the server one by one ---------- */
/* Moving between chats without deleting anything. The list comes from the server in the order the queue serves the chats. */
const chatPos = () => (S.it ? S.list.findIndex((x) => x.id === S.it.id) : -1);
async function loadList() { try { const d = await api("/api/teach/list"); S.list = d.items; } catch (e) { /* the page still works without the list */ } }
async function showChat(id) {
  const d = await api("/api/teach/item/" + encodeURIComponent(id));
  S.progress = d.progress; S.it = d.item; S.fresh = true; S.q = null; S.touched = {}; S.cur = {}; S.pick = false; S.own = fresh(); S.err = ""; S.t0 = Date.now(); S.review = true; S.pat.sel = []; S.pat.q = ""; S.pat.focus = null;
  for (const [b, a] of Object.entries(d.item.answered || {})) S.cur[b] = { v: a.choice, own: a.own };
}
async function stepChat(d) {
  if (S.busy || !S.it) return;
  const k = chatPos() + d; if (k < 0 || k >= S.list.length) return;
  S.busy = true;
  try { await showChat(S.list[k].id); S.msg = ""; render(); } catch (e) { S.msg = e.message; render(); } finally { S.busy = false; }
}
async function load() {
  const d = await api("/api/teach/next");
  S.progress = d.progress; S.it = d.item; S.fresh = true; S.q = null; S.touched = {}; S.cur = {}; S.pick = false; S.reactOpen = null; S.own = fresh(); S.err = ""; S.t0 = Date.now(); S.review = false; S.pat.sel = []; S.pat.q = ""; S.pat.focus = null;
  if (d.item) for (const [b, a] of Object.entries(d.item.answered || {})) S.cur[b] = { v: a.choice, own: a.own };
  await loadList();
  render();
}
const orderBroken = (m) => !okOrder(m);
async function answer(step, v) {
  if (S.busy) return;
  if (v === "n" && S.pick !== step) { startPick(step); return; }
  if ((v === "a" || v === "b") && step === 0 && orderBroken(v === "a" ? S.it.a : S.it.b)) {      // that reading has two marks on one message or marks out of order: open the marking, say why, in the block itself
    startPick(0); S.err = `${READER[v === "a" ? S.it.reader_a : S.it.reader_b] || "That reader"} put two marks on one message, or the marks out of order. Click the icons to put each mark on its own message, then press Enter.`; render(); return;
  }
  if (v === "z") S.own = fresh();
  if (v === "n" && step === 0 && !okOrder(S.own)) { S.err = "Each message can carry only one of T, I, E and B, and the first T, I, E, B come in that order. Fix the marks, then press Enter."; render(); return; }
  const own = v === "n" || v === "z" ? JSON.parse(JSON.stringify(S.own)) : null;
  await commit(step, v, own);
}
/* The one place that turns a block of marks into what the server stores. The desktop question screen and the phone Play screen both use it,
   so the same marks on the same chat always produce the same stored row: reader a if the marks equal a, else reader b if they equal b, else own marks. */
function blockChoice(step, own, it) {
  if (sameBlock(own, it.a, step)) return ["a", null];
  if (sameBlock(own, it.b, step)) return ["b", null];
  return ["n", own];
}
const answerBody = (item, step, v, own, ms) => ({ item, block: KEYS[step], choice: v, own: v === "n" ? wireOwn(own, step) : null, ms });
function wireOwn(own, step) {      // the server takes the first of each of T, I, E, B; I and E can have later ones (I_more, E_more)
  const o = { ...own };
  const rl = reactList(own.T_react); delete o.T_react; if (rl.length && step !== 1) o.T_react = rl;          // T-prime goes with the first block only, and only when there is one
  MK.forEach((k) => { const l = [...Ml(own, k)].sort((a, b) => a - b); delete o[k]; if (l.length) { o[k] = l[0]; if (l.length > 1 && !SINGLE.includes(k)) o[k + "_more"] = l.slice(1); } });
  return o;
}
async function commit(step, v, own) {
  if (S.busy) return;
  const block = KEYS[step], id = S.it.id;
  S.busy = true;
  try {
    const d = await api("/api/teach/answer", answerBody(id, step, v, own, Date.now() - S.t0));
    const other = 1 - step, carry = S.touched && S.touched[other] ? KINDS[other].reduce((o, x) => ((o[x] = S.own[x]), o), {}) : null;
    if (carry && other === 0) carry.T_react = S.own.T_react;
    S.progress = d.progress; S.cur[block] = { v, own }; S.hist.push([id, block]); S.pick = false; S.reactOpen = null; S.own = fresh(); S.touched = {}; S.t0 = Date.now(); S.msg = "Saved. Press B to go back.";
    if (carry && !S.cur[KEYS[other]]) { S.pick = other; S.own = Object.assign(fresh(), carry); S.touched = { [other]: true }; S.sel = KINDS[other][0]; S.msg = "Saved. Your marks for the other block are ready. Press Enter to save them."; }
    if (step === 0 && !patOk()) { S.it.my_pattern = null; delete S.pat.skipped[id]; }          // the server drops a pattern that no longer has a T, an I and an E
    if (KEYS.every((k) => S.cur[k]) && !S.review && !patOk()) await load();
    else { if (KEYS.every((k) => S.cur[k]) && patActive()) S.msg = "Saved. Now name the pattern, or skip it."; await loadList(); render(); }
  } catch (e) { S.msg = e.message; S.err = e.message; render(); } finally { S.busy = false; }
}
async function change(step) {
  const block = KEYS[step];
  try { await api("/api/teach/undo", { item: S.it.id, block }); delete S.cur[block]; if (step === 0) { S.it.my_pattern = null; delete S.pat.skipped[S.it.id]; } S.hist = S.hist.filter((h) => !(h[0] === S.it.id && h[1] === block)); S.pick = false; S.msg = "Answer removed. Answer again."; render(); }
  catch (e) { S.msg = e.message; render(); }
}
async function skipItem() {
  if (S.busy || !S.it) return;
  S.busy = true;
  try {
    const id = S.it.id; await api("/api/teach/skip", { item: id });
    S.hist.push([id, "skip"]); await load(); S.msg = "Left for someone else. Press B to bring it back."; render();
  } catch (e) { S.msg = e.message; render(); } finally { S.busy = false; }
}
async function undo() {
  if (S.busy) return;
  if (S.pick !== false) { S.pick = false; S.err = ""; render(); return; }
  const h = S.hist.pop(); if (!h) return;
  S.busy = true;
  try {
    if (h[1] === "skip") { await api("/api/teach/unskip", { item: h[0] }); await load(); S.msg = "Brought it back."; render(); return; }
    if (h[1] === "pattern") { await api("/api/teach/pattern/undo", { item: h[0] }); delete S.pat.skipped[h[0]]; await showChat(h[0]); S.msg = "Went back to the pattern."; render(); return; }
    await api("/api/teach/undo", { item: h[0], block: h[1] });
    if (S.it && h[0] === S.it.id) { delete S.cur[h[1]]; S.progress = (await api("/api/teach/next")).progress; S.msg = "Went back one decision."; render(); }
    else { await load(); S.msg = "Went back one decision."; render(); }
  } catch (e) { S.msg = e.message; render(); } finally { S.busy = false; }
}

document.addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || S.view !== "play") return;
  if (e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return;
  const K = e.key.length === 1 ? e.key.toUpperCase() : e.key;
  if (!S.it) { if (K === "U" || K === "B" || K === "Backspace") undo(); return; }
  if (S.pick !== false) {
    const st = S.pick;
    if (K === "Escape" || K === "ArrowLeft") { S.pick = false; S.err = ""; render(); }
    else if (K === "Enter") { e.preventDefault(); answer(st, "n"); }
    else if (K === "N") answer(st, "z");
    else if (K === "U" || K === "B" || K === "Backspace") undo();
    return;
  }
  if (K === "[" || K === "PageUp") { e.preventDefault(); stepChat(-1); return; }
  if (K === "]" || K === "PageDown") { e.preventDefault(); stepChat(1); return; }
  const t = target(); if (t < 0) return;
  if (K === "S") { skipItem(); return; }
  if (qActive()) {
    if (K === "U" || K === "B" || K === "Backspace") { if (!qBack()) undo(); return; }
    if (K === "Enter") { e.preventDefault(); qNext(); return; }
    if (K.startsWith("Arrow")) e.preventDefault();
    qKey(K); return;
  }
  if (K === "Enter") { e.preventDefault(); if (!hasDiff(t)) answer(t, "a"); else { S.msg = "The readers differ here. Press the right or down arrow, or the left arrow to mark it yourself."; render(); } return; }
  if (K === "ArrowRight" || K === "1") answer(t, "a");
  else if (K === "ArrowDown" || K === "2") answer(t, "b");
  else if (K === "ArrowLeft" || K === "3") startPick(t);
  else if (K === "N") answer(t, "z");
  else if (K === "U" || K === "B" || K === "Backspace") undo();
});
let sx = null;
["dragover", "drop"].forEach((n) => document.addEventListener(n, (e) => e.preventDefault()));   // a file dropped beside the box does not open in the browser
document.addEventListener("pointerdown", (e) => { sx = e.clientX; });
document.addEventListener("pointerup", (e) => {
  if (sx !== null && S.it && S.pick === false && S.view === "play" && !patActive() && !(e.target.closest && e.target.closest(".patgrid, .legend, input"))) { const d = e.clientX - sx; if (qActive()) { if (d > 90) qKey("ArrowRight"); else if (d < -90) qKey("ArrowLeft"); } else if (d > 90) answer(target(), "a"); else if (d < -90) startPick(target()); }
  sx = null;
});

/* ---------- pages: plain ASCII hash routes. #overview #accuracy #marks #data #models #study (Training Lab), #rate (rating), #dashboard (owner) ---------- */
const LAB_TABS = ["overview", "accuracy", "marks", "data", "models", "study"];
const narrow = () => !!(window.matchMedia && window.matchMedia("(max-width: 699px)").matches);
const setHash = (h) => { if (location.hash !== "#" + h) history.replaceState(null, "", "#" + h); };
function viewFromHash() {
  const h = (location.hash || "").replace(/^#/, ""), owner = !!(S.me && S.me.owner);
  if (h === "play") return ["round"];                                   // the phone Play mode (teach_play.js)
  if (!owner) return h !== "rate" && narrow() ? ["round"] : ["play"];  // raters on a narrow screen land on Play; #rate is the desktop rating screen
  if (h === "rate") return ["play"];
  if (h === "dashboard") return ["dash"];
  return ["lab", LAB_TABS.includes(h) ? h : "overview"];
}
async function go() {
  const before = S.view, [v, tab] = viewFromHash();
  S.view = v; if (tab) S.tab = tab;
  try {
    if (v === "dash") await TeachDash.open();
    else if (v === "round") await TeachPlay.open();
    else if (v === "lab") { if (before !== "lab" || !S.lab) await TeachLab.open(); else render(); }
    else if (before !== "play") await load();
    else render();
  } catch (e) { S.msg = e.message; render(); }
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", go);

/* ---------- the raters' confidentiality agreement: once, before any chat is shown ---------- */
function agreementGate() {
  return new Promise((resolve) => {
    const a = S.me.agreement || { text: "", version: "" };
    const paras = esc(a.text).split(/\n{2,}/).map((x) => /^\s*#\s/.test(x) ? `<h2 id="agt">${x.replace(/^\s*#\s*/, "")}</h2>` : /^\s*1\./.test(x) ? `<ol class="agl">${x.split(/\n/).map((l) => `<li>${l.replace(/^\s*\d+\.\s*/, "")}</li>`).join("")}</ol>` : `<p>${x}</p>`).join("");
    $("#app").innerHTML = `<div class="agwrap"><div class="agmodal" role="dialog" aria-modal="true" aria-labelledby="agt" aria-describedby="agbody"><div id="agbody" class="agtext">${paras.includes('id="agt"') ? paras : `<h2 id="agt">Confidentiality agreement</h2>${paras}`}</div>
      <label class="chk agchk" for="agok"><input type="checkbox" id="agok"><span>I have read this and I agree to keep every chat confidential.</span></label>
      <div class="ageerr" id="agerr" role="alert"></div>
      <button class="b agbtn" id="agbtn" type="button" disabled>I agree and continue</button></div></div>`;
    const ok = $("#agok"), btn = $("#agbtn");
    ok.onchange = () => { btn.disabled = !ok.checked; };
    btn.onclick = async () => {
      btn.disabled = true;
      try { await api("/api/teach/agree", { accept: true, version: a.version }); S.me.needs_agreement = false; delete S.me.agreement; resolve(); }
      catch (e) { $("#agerr").textContent = e.message; btn.disabled = !ok.checked; }
    };
    const first = document.querySelector(".agmodal h2"); if (first) { first.setAttribute("tabindex", "-1"); first.focus(); }
  });
}

(async () => {
  try {
    S.me = await api("/api/teach/me");
    if (S.me.needs_agreement) await agreementGate();            // nothing is loaded or shown before this: Play and the rating screen start after it
    await ensureLib();
    const [v, tab] = viewFromHash(); S.view = v; if (tab) S.tab = tab;
    if (v === "round") await TeachPlay.open(); else await load();
    if (v === "lab") await TeachLab.open(); else if (v === "dash") await TeachDash.open();
  }
  catch (e) { $("#app").innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
})();
