/* Asclepios practice. Step 1: one message at a time, later messages hidden. Step 2: the whole conversation. The owner also adds chats, picks raters, sets limits and reads agreement. */
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/* One question at a time: every message gets the same five. The definitions behind "i" are the escalation model's. */
const CODES = [
  ["tension", "Tension", "Does the mood get colder or more tense here?", "Shorter, less friendly, annoyed, sarcastic, vague, hurt, ignoring someone or saying no, while nobody is attacked."],
  ["incident", "Incident", "Is a person blamed, put down, threatened, or pushed after saying no?", "A person becomes the target: blamed, belittled, threatened or pressed against a clear no."],
  ["escalation", "Escalation", "Does an attack get worse here: someone hits back, the attack gets stronger, or another person joins?", "After an attack, the exchange goes two ways or widens: the other side hits back, the first attacker raises the intensity, or other people join in."],
  ["breakdown", "Breakdown", "Does the chat stop working here?", "Open abuse or hate, one side leaving after a fight, or a final “do it or else”."],
  ["deesc", "De-escalation", "Does this message try to calm things down or offer a way forward?", "An apology, backing down, asking to stop, suggesting a break, a fair offer, or kindness in reply to hostility."],
];
const ANS = [["y", "Yes"], ["n", "No"], ["c", "?", "Cannot tell"]];
const YESNO = ANS.slice(0, 2);
/* Step 2: key -> [question, definition, choices]: how people answered a calming or tense message. */
const QUESTIONS = (L) => ({
  repair: ["Someone tried to make peace. How did the other person take it?", `Accepted: the person addressed replies within ${L.reply} messages without hostility. From an outsider: the next ${L.outsider} messages.`, [["none", "No peace offer"], ["accepted", "Accepted"], ["rejected", "Refused"], ["unanswered", "No answer"], ["c", "?", "Cannot tell"]]],
  resp: ["How does the next person reply?", `The first answer by another person within ${L.reply} messages of the same conversation. Supportive wins over constructive.`, [["supportive", "Kind"], ["constructive", "Helpful"], ["neutral", "Just facts"], ["hostile", "Attacking"], ["none", "No reply"], ["c", "?", "Cannot tell"]]],
  later: ["After that reply, does someone else calm things down?", `Within ${L.followed} messages after the answer, someone other than the person answering calms things.`, ANS],
  restored: ["After that reply, do they work together again?", `Within ${L.followed} messages after the answer, the people involved each send a task or friendly message to the other, with no hostile act between.`, ANS],
});
const LIMIT_NAMES = { reply: "Messages to reply", outsider: "Messages after an outsider", calm: "Calm messages per stage", silence: "Hours of silence ending an exchange", followed: "Messages for what followed", context: "Earlier messages shown" };
const NAMES = Object.assign(Object.fromEntries(CODES.map((c) => [c[0], c[1]])), { repair: "Repair", resp: "Response", later: "Calming after", restored: "Cooperation back" });
const VAL = { y: "Yes", n: "No", c: "?", "-": "–", none: "None", accepted: "Accepted", rejected: "Refused", unanswered: "No answer", supportive: "Kind", constructive: "Helpful", neutral: "Just facts", hostile: "Attacking", unresolved: "Unresolved" };

const PATHS = { back: "M15 5l-7 7 7 7", next: "M9 5l7 7-7 7", check: "M5 12.500l4.500 4.500L19 7.500", close: "M6 6l12 12M18 6L6 18", trash: "M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13", minus: "M5 12h14", plus: "M12 5v14M5 12h14", lock: "M6 11h12v9H6zM8.500 11V8a3.500 3.500 0 0 1 7 0v3" };
const icon = (n) => `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${PATHS[n]}"/></svg>`;
const btn = (act, label, o = {}) => `<button type="button" class="b${o.on ? " on" : ""}${o.ready ? " ready" : ""}" data-act="${act}"${o.d ? ` data-d="${esc(o.d)}"` : ""}${o.title ? ` title="${esc(o.title)}" aria-label="${esc(o.title)}"` : ""}${o.on === undefined ? "" : ` aria-pressed="${o.on}"`}${o.off ? " disabled" : ""}>${label}</button>`;

const S = { st: null, tab: "rate", item: null, ans: null, chat: null, open: null, q: 0, at: null, info: false, confirm: null, admin: null, res: null, pick: [null, null], form: { title: "", text: "", invented: false, help: false }, err: "" };
const $ = (s) => document.querySelector(s);

async function api(path, body) {
  const r = await fetch("api/asclepios/" + path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  if (r.status === 401) { location.href = "login.html"; throw new Error("Not signed in"); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || "Something went wrong");
  return d;
}

/* ---------- loading ---------- */
function draft(item, q = 0) {
  S.item = item; S.q = q; S.info = false;
  const a = item && item.answer;
  S.ans = item ? { codes: a ? { ...a.codes } : {}, note: a ? a.note : "", unsure: a ? a.unsure : false } : null;
}
async function loadRate() {
  S.st = await api("state"); S.chat = null; S.confirm = null;
  draft(S.st.done < S.st.total ? (await api("next")).item : null);
}
async function loadTab() {
  if (S.tab === "rate") return loadRate();
  S.admin = await api("admin"); S.confirm = null;
  if (S.tab === "results") {
    const rated = S.admin.people.filter((p) => p.rated).map((p) => p.rater_id);
    if (!rated.includes(S.pick[0])) S.pick[0] = rated[0] || null;
    if (!rated.includes(S.pick[1]) || S.pick[1] === S.pick[0]) S.pick[1] = rated.find((x) => x !== S.pick[0]) || null;
    S.res = S.pick[0] && S.pick[1] ? await api(`results?a=${S.pick[0]}&b=${S.pick[1]}`) : null;
  }
}

/* ---------- step 1 ---------- */
const clock = (at) => (at === null || at === undefined ? "" : `${at >= 1440 ? "d" + (Math.floor(at / 1440) + 1) + " " : ""}${String(Math.floor((at % 1440) / 60)).padStart(2, "0")}:${String(at % 60).padStart(2, "0")}`);
function msgText(m, manyConv) {
  const meta = [clock(m.at), m.reply ? "to " + m.reply : "", manyConv ? "#" + m.conv : ""].filter(Boolean).join(" · ");
  return `<span class="num">${m.n}</span><span class="who">${esc(m.who)}</span><span class="grow">${esc(m.text)}</span><span class="meta">${esc(meta)}</span>`;
}
const many = (msgs) => new Set(msgs.map((m) => m.conv)).size > 1;
const ready1 = () => CODES.every(([k]) => S.ans.codes[k]) && (!(S.ans.unsure || Object.values(S.ans.codes).includes("c")) || S.ans.note.trim());
/* The question in front of the rater: its definition behind the "i", the choices, the reason, then back and next. */
function askHTML(q, def, opts, value, o) {
  return `<div class="stack ask"><div class="row"><span class="qt">${q}</span>${btn("info", "i", { title: "What counts", on: S.info })}</div>${S.info ? `<p class="def">${esc(def)}</p>` : ""}
  <div class="ans">${opts.map(([v, l, t]) => btn("answer", l, { d: v, on: value === v, title: t })).join("")}</div>
  <div class="row">${btn("unsure", "Not sure", { on: o.unsure })}<input type="text" id="note" maxlength="400" placeholder="Which words? Why?" value="${esc(o.note)}"></div>
  <div class="row bar">${btn("back", icon("back"), { title: "Back", off: o.first })}${btn("next", icon("next"), { title: "Next", ready: o.ready, off: !o.ready })}</div></div>`;
}
const ready1q = () => { const v = S.ans.codes[CODES[S.q][0]]; return !!v && (!(S.ans.unsure || v === "c") || !!S.ans.note.trim()) && (S.q < CODES.length - 1 || !!ready1()); };
function step1HTML() {
  const it = S.item, mc = many(it.messages), [k, , q, def] = CODES[S.q];
  return `<div class="row bar"><b>Step 1</b><span class="meta">message ${Math.min(S.st.done + 1, S.st.total)} / ${S.st.total} · question ${S.q + 1} / ${CODES.length}</span></div>
  <div class="stack">${it.messages.map((m) => `<div class="row line${m.n === it.n ? " now" : ""}">${msgText(m, mc)}</div>`).join("")}</div>
  ${askHTML(q, def, ANS, S.ans.codes[k], { unsure: S.ans.unsure, note: S.ans.note, first: !S.q && !S.st.unlocked, ready: ready1q() })}`;
}
function lockHTML() {
  return `<div class="row bar"><b>Step 1</b><span class="meta">${S.st.done} / ${S.st.total}</span></div>
  <div class="row line">${btn("back", icon("back"), { title: "Back" })}<span class="grow">${S.confirm === "lock" ? "Answers stay as they are." : ""}</span>${S.confirm === "lock" ? btn("lock", icon("check"), { title: "Lock", ready: true }) + btn("cancel", icon("close"), { title: "Cancel" }) : btn("ask", icon("lock") + " Lock Step 1", { d: "lock", ready: true })}</div>`;
}

/* ---------- step 2 ---------- */
const row2 = (n) => S.chat.marks.msg[n] || {};
const tense = (n) => ["tension", "incident", "escalation"].some((k) => S.chat.codes[n][k] === "y");
/* The questions one message needs, in order: none for a message that is neither tense nor calming. */
function needs(n) {
  const c = S.chat.codes[n], m = row2(n), q = [];
  if (c.deesc === "y") q.push("repair");
  if (tense(n)) {
    q.push("resp");
    if (m.resp && !["none", "c"].includes(m.resp)) q.push("later", "restored");
  }
  return q;
}
function openNeeds(n) {
  const m = row2(n), q = needs(n);
  return q.some((k) => !m[k]) || ((m.unsure || q.some((k) => m[k] === "c")) && !(m.note || "").trim());
}
const asked = () => S.chat.messages.map((m) => m.n).filter((n) => needs(n).length);
const NEEDS_NOTE = (m, v) => (m.unsure || v === "c") && !(m.note || "").trim();
function panel(n) {
  const q = needs(n), at = Math.min(S.q, q.length - 1), key = q[at], [text, def, opts] = QUESTIONS(S.st.limits)[key], m = row2(n), v = m[key];
  return askHTML(text, def, opts, v, { unsure: !!m.unsure, note: m.note || "", first: n === asked()[0] && at === 0, ready: !!v && !NEEDS_NOTE(m, v) });
}
const MARK_NAMES = [["T", "T", "Tension"], ["T'", "T′", "Continuation"], ["I", "I", "Incident"], ["E", "E", "Escalation"], ["B", "B", "Breakdown"], ["D", "D", "De-escalation"]];
const tagsOf = (n) => MARK_NAMES.filter(([k]) => S.chat.auto[k].includes(n)).map(([, t, name]) => [t, name]);
function chatHTML() {
  const c = S.chat, mc = many(c.messages), left = c.messages.filter((m) => openNeeds(m.n)).length;
  return `<div class="row bar">${btn("list", icon("back"), { title: "Back to chats" })}<b class="grow">${esc(c.title)}</b><span class="meta">${c.done ? "Locked" : S.at ? `message ${S.at} / ${c.messages.length}` : left ? left + " open" : ""}</span></div>
  <div class="stack">${c.messages.map((m) => `<div class="stack"><div class="row line${S.at === m.n ? " now" : ""}"${c.done || !needs(m.n).length ? "" : ` data-act="open" data-d="${m.n}" role="button" tabindex="0"`}>${msgText(m, mc)}${tagsOf(m.n).map(([t, name]) => `<span class="tag" title="${name}">${t}</span>`).join("")}</div>${S.at === m.n ? panel(m.n) : ""}</div>`).join("")}</div>
  ${c.done || S.at ? "" : `<div class="row bar ask">${btn("back", icon("back"), { title: "Back", off: !asked().length })}<span class="grow meta">${S.confirm === "done" ? "Answers stay as they are." : ""}</span>${S.confirm === "done" ? btn("done", icon("check"), { title: "Lock", ready: true }) + btn("cancel", icon("close"), { title: "Cancel" }) : btn("ask", icon("check"), { d: "done", title: "Done", ready: !left, off: !!left })}</div>`}`;
}
function listHTML() {
  if (!S.st.total) return `<p class="meta">No chats yet.</p>`;
  return `<div class="row bar"><b>Step 2</b></div><div class="stack">${S.st.step2.map((c) => `<div class="row line"><span class="grow">${esc(c.title)}</span>${c.done ? '<span class="tag">Done</span>' : ""}${btn("chat", icon("next"), { d: c.id, title: "Open" })}</div>`).join("")}</div>`;
}
const rateHTML = () => (S.chat ? chatHTML() : S.item ? step1HTML() : S.st.unlocked ? lockHTML() : listHTML());

/* ---------- owner ---------- */
function chatsHTML() {
  const f = S.form;
  return `<div class="stack">${S.admin.chats.map((c) => `<div class="row line"><span class="grow">${esc(c.title)}</span><span class="meta">${c.n} messages</span>${S.confirm === "del" + c.id ? `<span class="meta">Delete with its answers?</span>${btn("del", icon("check"), { d: c.id, title: "Delete" })}${btn("cancel", icon("close"), { title: "Cancel" })}` : btn("ask", icon("trash"), { d: "del" + c.id, title: "Delete" })}</div>`).join("")}
  ${S.admin.chats.length ? "" : `<div class="row">${btn("practice", "Add practice chats")}</div>`}
  <div class="row"><input type="text" id="title" maxlength="60" placeholder="Title" value="${esc(f.title)}">${btn("help", "i", { title: "How to write a chat", on: f.help })}</div>
  ${f.help ? '<p class="def">One message a line: 14:05 P1: words. Add &gt;3 for a direct reply to message 3, #2 for a second conversation, d2 for day two. People appear as codes.</p>' : ""}
  <textarea id="text" placeholder="09:02 P1: …" aria-label="Messages">${esc(f.text)}</textarea>
  <div class="row bar">${btn("invented", "Invented chat", { on: f.invented })}${btn("add", icon("plus"), { title: "Add chat", ready: f.invented && !!f.text.trim(), off: !(f.invented && f.text.trim()) })}</div></div>`;
}
function ratersHTML() {
  return `<div class="stack">${S.admin.people.map((p) => `<div class="row line"><span class="who">${p.rater_id}</span><span class="grow meta">${esc(p.email)}</span>${p.owner ? '<span class="tag">Owner</span>' : btn("rater", icon("check"), { d: p.email, on: p.on, title: p.on ? "Rates" : "Does not rate" })}</div>`).join("") || '<p class="meta"><a href="teach.html#data">Invite raters</a></p>'}</div>`;
}
function limitsHTML() {
  return `<div class="stack">${Object.entries(LIMIT_NAMES).map(([k, name]) => `<div class="row line"><span class="grow">${name}</span>${btn("limit", icon("minus"), { d: k + ":-1", title: "Less", off: S.admin.limits[k] <= S.admin.ranges[k][0] })}<b class="num">${S.admin.limits[k]}</b>${btn("limit", icon("plus"), { d: k + ":1", title: "More", off: S.admin.limits[k] >= S.admin.ranges[k][1] })}</div>`).join("")}</div>`;
}
function resultsHTML() {
  const rated = S.admin.people.filter((p) => p.rated);
  if (rated.length < 2) return `<p class="meta">Results need two raters.</p>`;
  const [a, b] = S.pick, pick = [0, 1].map((i) => `<div class="row wrap">${rated.map((p) => btn("pick", p.rater_id, { d: i + ":" + p.rater_id, on: S.pick[i] === p.rater_id })).join("")}</div>`).join(""), r = S.res;
  if (!r) return pick;
  const codes = Object.entries(r.codes).filter(([, v]) => v.n);
  return `<div class="stack">${pick}
  <table><tr><th>Code</th><th>n</th><th>Agree</th><th>κ</th></tr>${codes.map(([k, v]) => `<tr><td>${NAMES[k]}</td><td>${v.n}</td><td>${v.pct}%</td><td>${v.kappa ?? "–"}</td></tr>`).join("")}</table>
  <table><tr><th>Mark</th><th>Same message</th><th>Only one</th><th title="${b} minus ${a}, in messages">Apart</th></tr>${Object.entries(r.marks).map(([k, v]) => `<tr><td>${k}</td><td>${v.same} / ${v.n}</td><td>${v.one}</td><td>${v.offsets.map((o) => (o > 0 ? "+" : "") + o).join(", ") || "–"}</td></tr>`).join("")}</table>
  <div class="row bar"><b class="grow">After discussion</b><span class="meta">${r.open} open · ${r.unresolved} unresolved</span></div>
  ${r.diffs.map((d, i) => `<div class="row wrap line"><span class="full"><b>${NAMES[d.code] || d.code}</b> <span class="meta">${esc(d.title)}${d.n ? " · " + d.n : ""}</span> ${esc(d.text)}</span>${[["a", a], ["b", b]].map(([side, id]) => btn("agree", `${id.replace("RTR-", "R")}: ${VAL[d[side]] ?? (d[side] === null ? "–" : d[side])}`, { d: i + ":" + side, on: d.agreed === String(d[side]) })).join("")}${btn("agree", "Unresolved", { d: i + ":u", on: d.agreed === "unresolved" })}</div>`).join("")}</div>`;
}

const TABS = [["rate", "Rate"], ["chats", "Chats"], ["raters", "Raters"], ["limits", "Limits"], ["results", "Results"]];
let shown = "";
function render() {
  const body = !S.st ? "" : S.tab === "rate" ? rateHTML() : !S.admin ? "" : { chats: chatsHTML, raters: ratersHTML, limits: limitsHTML, results: resultsHTML }[S.tab]();
  const y = window.scrollY;
  $("#app").innerHTML = `<h1>Asclepios practice</h1><main class="stack">${S.st && S.st.owner ? `<nav class="row wrap">${TABS.map(([k, l]) => btn("tab", l, { d: k, on: S.tab === k })).join("")}</nav>` : ""}${S.err ? `<p class="err" role="alert">${esc(S.err)}</p>` : ""}${body}</main>`;
  window.scrollTo(0, y);
  /* A new question is brought into view; opening the "i" or typing leaves the page where it is. */
  const here = S.tab !== "rate" ? "" : S.chat ? `${S.chat.id}:${S.at}:${S.q}` : S.item ? `${S.item.chat}:${S.item.n}:${S.q}` : "";
  if (here !== shown) { shown = here; const a = $(".ask"); if (a) a.scrollIntoView({ block: "nearest" }); }
}

/* ---------- actions ---------- */
let queue = Promise.resolve();
function saveMarks(done) {
  const body = { chat: S.chat.id, marks: JSON.parse(JSON.stringify(S.chat.marks)), done: !!done };
  queue = queue.catch(() => {}).then(() => api("step2", body));      // saves reach the server in the order they were made
  return queue;
}
function setRow(n, change) {
  const m = { ...row2(n), ...change };
  Object.keys(m).forEach((k) => { if (m[k] === null || m[k] === false || m[k] === "") delete m[k]; });
  S.chat.marks.msg[n] = m;
}
/* Puts a step 2 answer in place and drops any later answer that no longer applies. */
function put(n, key, v) {
  setRow(n, { [key]: v });
  if (key === "resp" && ["none", "c"].includes(v)) setRow(n, { later: null, restored: null });
}
async function step1Forward() {
  S.info = false;
  if (S.q < CODES.length - 1) { S.q += 1; return; }
  await api("step1", { chat: S.item.chat, n: S.item.n, ...S.ans }); await loadRate();
}
function step2Forward() {
  S.info = false;
  if (S.q < needs(S.at).length - 1) { S.q += 1; return; }
  S.q = 0; S.at = asked().find((n) => n > S.at) || null;
}
const ACT = {
  tab: async (d) => { S.tab = d; S.admin = null; await loadTab(); },
  info: () => { S.info = !S.info; },
  ask: (d) => { S.confirm = d; },
  cancel: () => { S.confirm = null; },
  answer: async (v) => {
    if (S.chat) {
      const n = S.at, key = needs(n)[Math.min(S.q, needs(n).length - 1)];
      put(n, key, v);
      if (!NEEDS_NOTE(row2(n), v)) step2Forward();
      render(); await saveMarks();
    } else {
      S.ans.codes[CODES[S.q][0]] = v;
      if (ready1q()) await step1Forward();
    }
  },
  next: async () => { if (S.chat) { const n = S.at, key = needs(n)[S.q]; put(n, key, row2(n)[key]); step2Forward(); render(); await saveMarks(); } else await step1Forward(); },
  unsure: async () => {
    if (!S.chat) { S.ans.unsure = !S.ans.unsure; return; }
    setRow(S.at, { unsure: !row2(S.at).unsure }); render(); await saveMarks();
  },
  back: async () => {
    S.info = false; S.confirm = null;
    if (S.chat) {
      if (S.at && S.q > 0) S.q -= 1;
      else { S.at = asked().filter((n) => !S.at || n < S.at).pop() || null; S.q = S.at ? needs(S.at).length - 1 : 0; }
    } else if (S.item && S.q > 0) S.q -= 1;
    else { const q = S.item ? `?chat=${S.item.chat}&n=${S.item.n}` : ""; const p = (await api("previous" + q)).item; if (p) draft(p, CODES.length - 1); }
  },
  lock: async () => { await api("lock", {}); await loadRate(); },
  chat: async (d) => {
    S.chat = (await api("chat?id=" + d)).chat; S.q = 0; S.info = false;
    const open = S.chat.messages.find((m) => openNeeds(m.n));
    S.at = S.chat.done || !open ? null : open.n;
  },
  list: async () => { await queue.catch(() => {}); await loadRate(); },
  open: (d) => { S.at = +d; S.q = 0; S.info = false; S.confirm = null; },
  done: async () => { await saveMarks(true); S.chat.done = true; S.at = null; S.confirm = null; },
  help: () => { S.form.help = !S.form.help; },
  invented: () => { S.form.invented = !S.form.invented; },
  add: async () => { await api("chats", { title: S.form.title, text: S.form.text, invented: S.form.invented }); S.form = { title: "", text: "", invented: false, help: false }; await loadTab(); },
  practice: async () => { await api("chats/practice", {}); await loadTab(); },
  del: async (d) => { await api("chats/delete", { id: +d }); await loadTab(); },
  rater: async (d) => { await api("raters", { email: d, on: !S.admin.people.find((p) => p.email === d).on }); await loadTab(); },
  limit: async (d) => { const [k, step] = d.split(":"); await api("limits", { key: k, value: S.admin.limits[k] + +step }); await loadTab(); S.st = await api("state"); },
  pick: async (d) => { const [i, id] = d.split(":"); const other = 1 - +i; if (S.pick[other] === id) S.pick[other] = S.pick[+i]; S.pick[+i] = id; await loadTab(); },
  agree: async (d) => {
    const [i, side] = d.split(":"), x = S.res.diffs[+i], want = side === "u" ? "unresolved" : String(x[side]);
    await api("agreed", { a: S.pick[0], b: S.pick[1], chat: x.chat, n: x.n, code: x.code, value: x.agreed === want ? "" : want }); await loadTab();
  },
};
async function run(el) {
  S.err = "";
  try { await ACT[el.dataset.act](el.dataset.d); } catch (e) { S.err = e.message; }
  render();
}
/* Typing keeps its place: only the button that waits for the text is switched on, the page is not redrawn. */
function onInput(e) {
  const t = e.target, go = (act, ok) => { const b = document.querySelector(`[data-act="${act}"]`); if (b) { b.disabled = !ok; b.classList.toggle("ready", !!ok); } };
  if (t.id === "note" && !S.chat) { S.ans.note = t.value; go("next", ready1q()); }
  if (t.id === "note" && S.chat) { setRow(S.at, { note: t.value }); const v = row2(S.at)[needs(S.at)[S.q]]; go("next", !!v && !NEEDS_NOTE(row2(S.at), v)); }
  if (t.id === "title") S.form.title = t.value;
  if (t.id === "text") { S.form.text = t.value; go("add", S.form.invented && t.value.trim()); }
}

function start() {
  try { const t = localStorage.getItem("teach_theme"); if (t === "dark" || t === "light") document.documentElement.setAttribute("data-theme", t); } catch (e) { /* follows the system */ }
  const app = $("#app");
  app.addEventListener("click", (e) => { const el = e.target.closest("[data-act]"); if (el && !el.disabled) run(el); });
  app.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target.matches('[role="button"]')) { e.preventDefault(); run(e.target); } });
  app.addEventListener("input", onInput);
  app.addEventListener("change", async (e) => { if (e.target.id === "note" && S.chat) { try { await saveMarks(); } catch (x) { S.err = x.message; render(); } } });
  loadRate().catch((e) => { S.err = e.message; S.st = S.st || { owner: false, total: 0, done: 0, unlocked: 0, step2: [], limits: {} }; }).then(render);
}
if (typeof document !== "undefined") start();
