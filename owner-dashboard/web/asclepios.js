/* Asclepios practice. Step 1: one message at a time, later messages hidden. Step 2: the whole conversation. The owner also adds chats, picks raters, sets limits and reads agreement. */
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/* The definitions of tension and de-escalation are the approved wording; the other three are the codebook's. */
const CODES = [
  ["tension", "Tension", "The message contains observable signs of interpersonal strain, such as expressed worry about the interaction, hurt, irritation, indirect personal criticism, resentful agreement, dismissiveness or explicit concern about existing tension. The message itself must support the classification, read in the context of earlier messages. Ordinary clarification, operational instructions, task-related concern, brevity, grammatical errors and unfamiliar expressions do not count on their own. An open insult or interpersonal threat alone does not count, because it is assessed under the separate escalation criteria."],
  ["deesc", "De-escalation", "The message contains an observable response to existing interpersonal tension, such as acknowledging another person's concern, validating feelings, apologising, expressing appreciation or reassurance, using non-hostile humour, proposing a pause or constructive next step, or explicitly respecting a request to stop. It qualifies only when tension is evident in the current or earlier messages. Routine politeness does not count. A message that also contains a personal attack does not qualify. Classification does not require evidence that tension later decreased."],
  ["incivility", "Incivility", "The message is rude or disrespectful towards a person, at a low level and without an open insult or threat."],
  ["withdrawal", "Withdrawal", "The message shows an observable reduction in a person's contact with others. The change must be visible in the message itself or in the earlier messages shown."],
  ["scapegoat", "Scapegoating", "The message blames one person or one small group for a shared problem, or for a problem with several causes, without support in the conversation."],
];
const ANS = [["y", "Yes"], ["n", "No"], ["c", "?", "Cannot classify"]];
const MARKS = [["I", "I", "Escalation begins: the first clear attack (personal insult, humiliation, threat, or pressure or punishment after a refusal)"], ["E", "E", "Conflict grows: clear attacks by two people, who attack each other or the same person"], ["B", "B", "Breakdown: threats both ways, three or more people turning on one person with a call to exclude them, or an attack after a request to stop"], ["end", "End", "Episode end: the conflict falls below a clear attack, or the exchange ends"]];
const FIELDS = (L) => [
  ["hostile", "Hostile act", `A dismissive remark to a person, a taunt, a call to exclude, or a clear attack. Quotes, shared jokes and disagreement about work do not count.`, ANS],
  ["repair", "Repair", `How a calming attempt was answered. Accepted: the person addressed replies within ${L.reply} messages without hostility. From an outsider: the next ${L.outsider} messages.`, [["none", "No attempt"], ["accepted", "Accepted"], ["rejected", "Rejected"], ["unanswered", "Unanswered"], ["c", "?", "Cannot classify"]]],
  ["resp", "Response", `The first answer by another person within ${L.reply} messages of the same conversation. Supportive wins over constructive.`, [["supportive", "Supportive"], ["constructive", "Constructive"], ["neutral", "Neutral"], ["hostile", "Hostile"], ["none", "None"], ["c", "?", "Cannot classify"]]],
  ["later", "Calming after", `Within ${L.followed} messages after the response, someone other than the responder calms things.`, ANS],
  ["restored", "Cooperation back", `Within ${L.followed} messages after the response, the people involved each send a task or friendly message to the other, with no hostile act between.`, ANS],
];
const LIMIT_NAMES = { reply: "Messages to reply", outsider: "Messages after an outsider", calm: "Calm messages per stage", silence: "Hours of silence ending an exchange", followed: "Messages for what followed", context: "Earlier messages shown" };
const NAMES = Object.assign(Object.fromEntries(CODES.map((c) => [c[0], c[1]])), { hostile: "Hostile act", repair: "Repair", resp: "Response", later: "Calming after", restored: "Cooperation back" });
const VAL = { y: "Yes", n: "No", c: "?", "-": "–", none: "None", accepted: "Accepted", rejected: "Rejected", unanswered: "Unanswered", supportive: "Supportive", constructive: "Constructive", neutral: "Neutral", hostile: "Hostile", unresolved: "Unresolved" };

const PATHS = { back: "M15 5l-7 7 7 7", next: "M9 5l7 7-7 7", check: "M5 12.500l4.500 4.500L19 7.500", close: "M6 6l12 12M18 6L6 18", trash: "M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13", minus: "M5 12h14", plus: "M12 5v14M5 12h14", lock: "M6 11h12v9H6zM8.500 11V8a3.500 3.500 0 0 1 7 0v3" };
const icon = (n) => `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${PATHS[n]}"/></svg>`;
const btn = (act, label, o = {}) => `<button type="button" class="b${o.on ? " on" : ""}${o.ready ? " ready" : ""}" data-act="${act}"${o.d ? ` data-d="${esc(o.d)}"` : ""}${o.title ? ` title="${esc(o.title)}" aria-label="${esc(o.title)}"` : ""}${o.on === undefined ? "" : ` aria-pressed="${o.on}"`}${o.off ? " disabled" : ""}>${label}</button>`;

const S = { st: null, tab: "rate", item: null, ans: null, chat: null, open: null, info: null, confirm: null, admin: null, res: null, pick: [null, null], form: { title: "", text: "", invented: false, help: false }, err: "" };
const $ = (s) => document.querySelector(s);

async function api(path, body) {
  const r = await fetch("api/asclepios/" + path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  if (r.status === 401) { location.href = "login.html"; throw new Error("Not signed in"); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || "Something went wrong");
  return d;
}

/* ---------- loading ---------- */
function draft(item) {
  S.item = item;
  const a = item && item.answer;
  S.ans = item ? { codes: a ? { ...a.codes } : {}, note: a ? a.note : "", unsure: a ? a.unsure : false } : null;
}
async function loadRate() {
  S.st = await api("state"); S.chat = null; S.open = null; S.confirm = null; S.info = null;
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
function step1HTML() {
  const it = S.item, mc = many(it.messages);
  return `<div class="row bar"><b>Step 1</b><span class="meta">${S.st.done} / ${S.st.total}</span></div>
  <div class="stack">${it.messages.map((m) => `<div class="row line${m.n === it.n ? " now" : ""}">${msgText(m, mc)}</div>`).join("")}</div>
  <div class="stack">${CODES.map(([k, name, def]) => `<div class="row wrap q line"><span>${name}</span>${btn("info", "i", { d: k, title: "What counts", on: S.info === k })}${ANS.map(([v, l, t]) => btn("code", l, { d: k + ":" + v, on: S.ans.codes[k] === v, title: t })).join("")}</div>${S.info === k ? `<p class="def">${esc(def)}</p>` : ""}`).join("")}
  <div class="row">${btn("unsure", "Unsure", { on: S.ans.unsure })}<input type="text" id="note" maxlength="400" placeholder="Words / reason" value="${esc(S.ans.note)}"></div></div>
  <div class="row bar">${btn("back", icon("back"), { title: "Back", off: !S.st.unlocked })}${btn("save1", icon("next"), { title: "Next", ready: !!ready1(), off: !ready1() })}</div>`;
}
function lockHTML() {
  return `<div class="row bar"><b>Step 1</b><span class="meta">${S.st.done} / ${S.st.total}</span></div>
  <div class="row line">${btn("back", icon("back"), { title: "Back" })}<span class="grow">${S.confirm === "lock" ? "Answers stay as they are." : ""}</span>${S.confirm === "lock" ? btn("lock", icon("check"), { title: "Lock", ready: true }) + btn("cancel", icon("close"), { title: "Cancel" }) : btn("ask", icon("lock") + " Lock Step 1", { d: "lock", ready: true })}</div>`;
}

/* ---------- step 2 ---------- */
const row2 = (n) => S.chat.marks.msg[n] || {};
function openNeeds(n) {
  const c = S.chat.codes[n], m = row2(n), tense = c.tension === "y" || m.hostile === "y";
  return (c.deesc === "y" && !m.repair) || (tense && !m.resp) || (tense && m.resp && !["none", "c"].includes(m.resp) && (!m.later || !m.restored))
    || ((m.unsure || ["hostile", "repair", "resp", "later", "restored"].some((f) => m[f] === "c")) && !(m.note || "").trim());
}
function panel(n) {
  const m = row2(n);
  return `<div class="stack"><div class="row wrap">${MARKS.map(([k, l, t]) => btn("mark", l, { d: k, on: S.chat.marks[k].includes(n), title: t })).join("")}</div>
  ${FIELDS(S.st.limits).map(([f, name, def, opts]) => {
    const head = `<span>${name}</span>${btn("info", "i", { d: f, title: "What counts", on: S.info === f })}`, choices = opts.map(([v, l, t]) => btn("field", l, { d: f + ":" + v, on: m[f] === v, title: t })).join("");
    return `${opts.length > 3 ? `<div class="row q">${head}</div><div class="choices">${choices}</div>` : `<div class="row q">${head}${choices}</div>`}${S.info === f ? `<p class="def">${esc(def)}</p>` : ""}`;      // a long set of choices takes a row of its own
  }).join("")}
  <div class="row">${btn("unsure2", "Unsure", { on: !!m.unsure })}<input type="text" id="note2" maxlength="400" placeholder="Words / reason" value="${esc(m.note || "")}"></div></div>`;
}
function chatHTML() {
  const c = S.chat, mc = many(c.messages), left = c.messages.filter((m) => openNeeds(m.n)).length;
  return `<div class="row bar">${btn("list", icon("back"), { title: "Back" })}<b class="grow">${esc(c.title)}</b><span class="meta">${c.done ? "Locked" : left ? left + " open" : ""}</span></div>
  <div class="stack">${c.messages.map((m) => {
    const code = c.codes[m.n], tags = [code.tension === "y" ? "tension" : "", code.deesc === "y" ? "calming" : "", ...MARKS.filter(([k]) => c.marks[k].includes(m.n)).map((x) => x[1])].filter(Boolean);
    return `<div class="line${S.open === m.n ? " open" : ""}"><div class="row" data-act="open" data-d="${m.n}" role="button" tabindex="0" aria-expanded="${S.open === m.n}">${msgText(m, mc)}${tags.map((t) => `<span class="tag">${t}</span>`).join("")}${!c.done && openNeeds(m.n) ? '<span class="tag" title="Answer needed">●</span>' : ""}</div>${S.open === m.n ? panel(m.n) : ""}</div>`;
  }).join("")}</div>
  ${c.done ? "" : `<div class="row bar"><span class="grow meta">${S.confirm === "done" ? "Answers stay as they are." : ""}</span>${S.confirm === "done" ? btn("done", icon("check"), { title: "Lock", ready: true }) + btn("cancel", icon("close"), { title: "Cancel" }) : btn("ask", icon("check"), { d: "done", title: "Done", ready: !left, off: !!left })}</div>`}`;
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
function render() {
  const body = !S.st ? "" : S.tab === "rate" ? rateHTML() : !S.admin ? "" : { chats: chatsHTML, raters: ratersHTML, limits: limitsHTML, results: resultsHTML }[S.tab]();
  const y = window.scrollY;
  $("#app").innerHTML = `<h1>Asclepios practice</h1><main class="stack">${S.st && S.st.owner ? `<nav class="row wrap">${TABS.map(([k, l]) => btn("tab", l, { d: k, on: S.tab === k })).join("")}</nav>` : ""}${S.err ? `<p class="err" role="alert">${esc(S.err)}</p>` : ""}${body}</main>`;
  window.scrollTo(0, y);
}

/* ---------- actions ---------- */
let queue = Promise.resolve();
function saveMarks(done) {
  const body = { chat: S.chat.id, marks: JSON.parse(JSON.stringify(S.chat.marks)), done: !!done };
  queue = queue.catch(() => {}).then(() => api("step2", body));      // saves reach the server in the order they were made
  return queue;
}
function setRow(change) {
  const m = { ...row2(S.open), ...change };
  Object.keys(m).forEach((k) => { if (m[k] === null || m[k] === false || m[k] === "") delete m[k]; });
  S.chat.marks.msg[S.open] = m;
}
const ACT = {
  tab: async (d) => { S.tab = d; S.admin = null; await loadTab(); },
  info: (d) => { S.info = S.info === d ? null : d; },
  ask: (d) => { S.confirm = d; },
  cancel: () => { S.confirm = null; },
  code: (d) => { const [k, v] = d.split(":"); S.ans.codes[k] = v; },
  unsure: () => { S.ans.unsure = !S.ans.unsure; },
  save1: async () => { await api("step1", { chat: S.item.chat, n: S.item.n, ...S.ans }); await loadRate(); window.scrollTo(0, 0); },
  back: async () => { const q = S.item ? `?chat=${S.item.chat}&n=${S.item.n}` : ""; const p = (await api("previous" + q)).item; if (p) { draft(p); S.confirm = null; S.info = null; } },
  lock: async () => { await api("lock", {}); await loadRate(); },
  chat: async (d) => { S.chat = (await api("chat?id=" + d)).chat; S.open = null; S.info = null; },
  list: async () => { await queue.catch(() => {}); await loadRate(); },
  open: (d) => { if (!S.chat.done) S.open = S.open === +d ? null : +d; S.info = null; },
  mark: async (d) => { const l = S.chat.marks[d], i = l.indexOf(S.open); if (i < 0) l.push(S.open); else l.splice(i, 1); l.sort((x, y) => x - y); render(); await saveMarks(); },
  field: async (d) => { const [f, v] = d.split(":"); setRow({ [f]: row2(S.open)[f] === v ? null : v }); render(); await saveMarks(); },
  unsure2: async () => { setRow({ unsure: !row2(S.open).unsure }); render(); await saveMarks(); },
  done: async () => { await saveMarks(true); S.chat.done = true; S.open = null; S.confirm = null; },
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
  if (t.id === "note") { S.ans.note = t.value; go("save1", ready1()); }
  if (t.id === "title") S.form.title = t.value;
  if (t.id === "text") { S.form.text = t.value; go("add", S.form.invented && t.value.trim()); }
  if (t.id === "note2") setRow({ note: t.value });
}

function start() {
  try { const t = localStorage.getItem("teach_theme"); if (t === "dark" || t === "light") document.documentElement.setAttribute("data-theme", t); } catch (e) { /* follows the system */ }
  const app = $("#app");
  app.addEventListener("click", (e) => { const el = e.target.closest("[data-act]"); if (el && !el.disabled) run(el); });
  app.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target.matches('[role="button"]')) { e.preventDefault(); run(e.target); } });
  app.addEventListener("input", onInput);
  app.addEventListener("change", async (e) => { if (e.target.id === "note2") { try { await saveMarks(); } catch (x) { S.err = x.message; } render(); } });
  loadRate().catch((e) => { S.err = e.message; S.st = S.st || { owner: false, total: 0, done: 0, unlocked: 0, step2: [], limits: {} }; }).then(render);
}
if (typeof document !== "undefined") start();
