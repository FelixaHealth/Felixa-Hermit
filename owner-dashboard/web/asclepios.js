/* Research Lab: one message at a time, later messages hidden. After the lock each chat shows its marks. The owner plans projects (scenario, signals, chats,
   raters), reads results and connects datasets for fine-tuning. */
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/* One question at a time: every message gets the same ten, worded as in the study codebook. The definitions of tension and de-escalation are the approved wording. */

const ANS = [["y", "Yes"], ["n", "No"], ["c", "?", "Cannot tell"]];
const YESNO = ANS.slice(0, 2);
const LIMIT_NAMES = { reply: "Messages to reply", outsider: "Messages after an outsider", silence: "Hours of silence ending an exchange", followed: "Messages for what followed", context: "Earlier messages shown" };
const NAMES = Object.assign({}, { repair: "Repair", resp: "Response", later: "Calming after", restored: "Cooperation back" });
const VAL = { y: "Yes", n: "No", c: "?", unresolved: "Unresolved" };
const PATHS = { addto: "M3 6h6l2 2h10v11H3zM12 11v5M9.5 13.5h5", upload: "M12 16V4M7 9l5-5 5 5M5 20h14", scene: "M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2zM9 4v14M15 6v14", eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7-10-7-10-7zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z", unlock: "M6 11h12v9H6zM8 11V8a4 4 0 0 1 7.5-2", save: "M12 4v11M7 10l5 5 5-5M5 20h14", people: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21a7 7 0 0 1 14 0M16 11a3 3 0 1 0 0-6M18 14a6 6 0 0 1 4 6", search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM16 16l4 4", list: "M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01", edit: "M4 20h4L19 9l-4-4L4 16z", up: "M5 15l7-7 7 7", down: "M5 9l7 7 7-7", copy: "M9 9h11v11H9zM5 15V4h11", flame: "M12 3c1 4 6 6 6 11a6 6 0 0 1-12 0c0-3 2-4 3-6 1 2 2 2 3 1 1-2 0-4 0-6z", back: "M15 5l-7 7 7 7", next: "M9 5l7 7-7 7", check: "M5 12.500l4.500 4.500L19 7.500", close: "M6 6l12 12M18 6L6 18", calendar: "M5 6h14v14H5zM5 10h14M9 3v5M15 3v5", chart: "M5 20V11M12 20V5M19 20v-6", db: "M12 3c4 0 7 1 7 3s-3 3-7 3-7-1-7-3 3-3 7-3zM5 6v12c0 2 3 3 7 3s7-1 7-3V6M5 12c0 2 3 3 7 3s7-1 7-3", sliders: "M4 7h10M18 7h2M4 17h2M10 17h10M16 5v4M8 15v4", paste: "M7 3h7l4 4v14H7zM14 3v4h4", grip: "M9 6h.01M15 6h.01M9 12h.01M15 12h.01M9 18h.01M15 18h.01", play: "M8 5l11 7-11 7z", brain: "M12 5a3 3 0 0 0-6 1 3 3 0 0 0-2 5 3 3 0 0 0 2 5 3 3 0 0 0 6 1zM12 5a3 3 0 0 1 6 1 3 3 0 0 1 2 5 3 3 0 0 1-2 5 3 3 0 0 1-6 1z", filter: "M4 6h16M7 12h10M10 18h4", file: "M12 16V4M7 9l5-5 5 5M5 20h14", mail: "M4 6h16v12H4zM4 7l8 6 8-6", send: "M4 12l16-8-6 16-3-7z", trash: "M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13", minus: "M5 12h14", plus: "M12 5v14M5 12h14", lock: "M6 11h12v9H6zM8.500 11V8a3.500 3.500 0 0 1 7 0v3" };
const icon = (n) => `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${PATHS[n]}"/></svg>`;
const btn = (act, label, o = {}) => `<button type="button" class="b${o.on ? " on" : ""}${o.ready ? " ready" : ""}" data-act="${act}"${o.d === undefined || o.d === "" ? "" : ` data-d="${esc(String(o.d))}"`}${o.title ? ` title="${esc(o.title)}" aria-label="${esc(o.title)}"` : ""}${o.on === undefined ? "" : ` aria-pressed="${o.on}"`}${o.off ? " disabled" : ""}>${label}</button>`;

const NOFILTER = () => ({ kind: "", env: "", d0: "", d1: "", t0: "", t1: "", n0: "", n1: "", m0: "", m1: "", s0: "", s1: "" });
const NOFORM = () => ({ title: "", text: "", day: "", kind: "text", env: "", invented: false, help: false });
const cap = (s) => s[0].toUpperCase() + s.slice(1);
const S = { view: "home", fold: null, person: null, people: [], pname: "", chosen: [], scope: "", scen: "", newq: null, pane: "scenario", fine: typeof location !== "undefined" && location.hash === "#finetune", words: "", found: null, busy: "", set: null, qe: null, open: null, setName: "", setTopic: "escalation", training: null, rspace: "", inviting: false, email: "", sent: null, topic: "escalation", project: null, edit: null, f: NOFILTER(), showF: false, adding: false, name: "", cal: null, month: null, day: null, since: 0, st: null, tab: "rate", item: null, ans: null, chat: null, q: 0, info: false, confirm: null, admin: null, res: null, pick: [null, null], form: NOFORM(), err: "" };
const $ = (s) => document.querySelector(s);

async function api(path, body, whole) {
  const r = await fetch(whole ? path : "api/asclepios/" + path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  if (r.status === 401) { location.href = "login.html"; throw new Error("Not signed in"); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || "Something went wrong");
  return d;
}

/* ---------- loading ---------- */
function draft(item, q = 0) {
  S.item = item; S.q = q; S.info = false; S.since = Date.now();
  const a = item && item.answer;
  S.told = null;
  S.ans = item && item.demo ? {} : item && (item.cluster || item.seal) ? { pattern: "", note: "" } : item ? { codes: a ? { ...a.codes } : {}, note: a ? a.note : "", unsure: a ? a.unsure : false } : null;
}
async function loadRate() {
  S.st = await api("state"); S.chat = null; S.confirm = null;
  const here = S.view === "project" && S.project !== null ? "?project=" + S.project : "";
  draft(S.st.done < S.st.total || S.st.clusters ? (await api("next" + here)).item : null);
}
/* A collaborator: not the owner, on at least one project's team. */
const team = () => !!(S.st && !S.st.owner && Object.keys(S.st.team || {}).length);
const rating = () => !S.st || (!S.st.owner && (!team() || S.view === "rate")) || S.view === "rate" || (S.view === "project" && S.pane === "rate");
async function loadResults() {
  const rated = S.admin.people.filter((p) => p.rated).map((p) => p.rater_id);
  if (!rated.includes(S.pick[0])) S.pick[0] = rated[0] || null;
  if (!rated.includes(S.pick[1]) || S.pick[1] === S.pick[0]) S.pick[1] = rated.find((x) => x !== S.pick[0]) || null;
  S.res = null; S.bars = [];
  if (!(S.pick[0] && S.pick[1])) return;
  const get = (space) => api(`results?a=${S.pick[0]}&b=${S.pick[1]}&space=${space}`);
  const scope = S.view === "project" ? String(S.project) : S.scope;
  S.res = await get(scope);
  if (scope === "") S.bars = await Promise.all(S.admin.projects.filter((p) => p.kind !== "finetune").map(async (p) => ({ name: p.name, v: headline(await get(p.id)) })));
}
async function loadTab() {
  if (!S.st) S.st = await api("state");
  if (rating()) await loadRate();
  if (!S.st.owner && !team()) return;
  if (team() && S.view === "rate") return;
  S.admin = await api("admin"); S.confirm = null;
  const results = S.view === "results" || (S.view === "project" && S.pane === "results");
  if ((S.view === "home" && !S.fine) || results) S.cal = (await api("calendar")).sittings;
  if (results) await loadResults();
  if (S.view === "home" && S.fine) [S.mac, S.dash] = await Promise.all(["api/teach/trainer", "api/teach/dashboard"].map((u) => api(u, undefined, true).catch(() => null)));
  if (S.view === "raters" || (S.view === "project" && S.pane === "raters")) S.people = (await api("raters?space=" + (S.view === "project" ? S.project : S.scope))).people;
}
/* ---------- rating ---------- */
const clock = (at) => (at === null || at === undefined ? "" : `${at >= 1440 ? "d" + (Math.floor(at / 1440) + 1) + " " : ""}${String(Math.floor((at % 1440) / 60)).padStart(2, "0")}:${String(at % 60).padStart(2, "0")}`);
function msgText(m, manyConv) {
  const meta = [clock(m.at), m.reply ? "to " + m.reply : "", manyConv ? "#" + m.conv : ""].filter(Boolean).join(" · ");
  return `<span class="num">${m.n}</span><span class="who">${esc(m.who)}</span><span class="grow">${esc(m.text)}</span><span class="meta">${esc(meta)}</span>`;
}
const many = (msgs) => new Set(msgs.map((m) => m.conv)).size > 1;
const asked = () => S.item.questions;
const ready1 = () => asked().every(([k]) => S.ans.codes[k]) && (!(S.ans.unsure || Object.values(S.ans.codes).includes("c")) || S.ans.note.trim());
/* Play: the rater's own steady progress. No speed reward, no other rater, nothing about which answer is right. */
const GOAL = 20;
function playHTML(play) {
  if (!play) return "";
  const day = (d) => d.toDateString(), days = new Set(play.done.map((t) => day(new Date(t * 1000)))), today = play.done.filter((t) => day(new Date(t * 1000)) === day(new Date())).length;
  const d = new Date(); if (!days.has(day(d))) d.setDate(d.getDate() - 1);
  let streak = 0; while (days.has(day(d))) { streak++; d.setDate(d.getDate() - 1); }
  return `<div class="row line play"><span class="streak" title="Days in a row">${icon("flame")}<b>${streak}</b></span><progress max="${GOAL}" value="${Math.min(today, GOAL)}" aria-label="Today's goal"></progress>
  <span class="meta">${today < GOAL ? `${today} / ${GOAL}` : "Goal done. Good place to stop."}</span></div>`;
}
/* Gamify: every finished chat is marked the same way, whatever was answered. */
function party() {
  const el = document.createElement("div");
  el.className = "party"; el.setAttribute("role", "status");
  el.innerHTML = `${"<i></i>".repeat(18)}<b>Chat done</b>`;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 1800);
}
/* A definition as short points: the owner's own lines, or one point a sentence. The words stay as written. */
const points = (text) => String(text || "").split(/\n+|(?<=[.!?;])\s+(?=[A-Z])/).map((x) => x.trim()).filter(Boolean);
/* Examples after "such as" are highlighted, and a point about what does not count is set apart. */
const lit = (x) => {
  const m = /^(.*?\b(?:such as|including) )(.*?)([.;]?)$/.exec(x);
  return m ? `${esc(m[1])}${m[2].split(/(, | or )/).map((p, i) => (i % 2 || !p ? esc(p) : `<mark>${esc(p)}</mark>`)).join("")}${m[3]}` : esc(x);
};
const bullets = (text) => `<ul class="def">${points(text).map((x) => `<li${/\b(do|does) not (count|qualify)\b/i.test(x) ? ' class="not"' : ""}>${lit(x)}</li>`).join("")}</ul>`;
/* Under the "i": the short everyday version first, then the full definition. */
const explain = (def, plain) => (plain ? `<div class="plain"><p><b>Yes if</b>${esc(plain[0])}</p>${plain[1] ? `<p class="not"><b>No if</b>${esc(plain[1])}</p>` : ""}</div><span class="meta">Full definition</span>` : "") + bullets(def);
/* The question in front of the rater: its definition behind the "i", the choices, the reason, then back and next. */
function askHTML(q, def, opts, value, o) {
  return `<div class="stack ask">${o.name ? `<span class="signal">${esc(o.name)}</span>` : ""}<div class="row"><span class="qt">${q}</span>${btn("info", "i", { title: "What counts", on: S.info })}</div>${S.info ? explain(def, o.plain) : ""}
  <div class="ans">${opts.map(([v, l, t]) => btn("answer", l, { d: v, on: value === v, title: t })).join("")}</div>
  <div class="row">${btn("unsure", "Not sure", { on: o.unsure })}<input type="text" id="note" maxlength="400" placeholder="Which words? Why?" value="${esc(o.note)}"></div>
  <div class="row bar">${btn("back", icon("back"), { title: "Back", off: o.first })}${btn("next", icon("next"), { title: "Next", ready: o.ready, off: !o.ready })}</div></div>`;
}
const ready1q = () => { const v = S.ans.codes[asked()[S.q][0]]; return !!v && (!(S.ans.unsure || v === "c") || !!S.ans.note.trim()) && (S.q < asked().length - 1 || !!ready1()); };
function step1HTML() {
  const it = S.item, mc = many(it.messages), [k, , q, def] = asked()[S.q];
  return `${playHTML(it.play)}<div class="row bar"><span class="meta">message ${Math.min(S.st.done + 1, S.st.total)} / ${S.st.total} · question ${S.q + 1} / ${asked().length}</span></div>
  <div class="stack">${it.messages.map((m) => `<div class="row line${m.n === it.n ? " now" : ""}">${msgText(m, mc)}</div>`).join("")}</div>
  ${askHTML(q, def, ANS, S.ans.codes[k], { name: asked()[S.q][1], plain: (S.item.plain || {})[asked()[S.q][0]], unsure: S.ans.unsure, note: S.ans.note, first: !S.q && !S.st.unlocked, ready: ready1q() })}`;
}
function lockHTML() {
  return `<div class="row bar"><span class="meta">${S.st.done} / ${S.st.total}</span></div>
  <div class="row line">${btn("back", icon("back"), { title: "Back" })}<span class="grow">${S.confirm === "lock" ? "Answers stay as they are." : ""}</span>${S.confirm === "lock" ? btn("lock", icon("check"), { title: "Lock", ready: true }) + btn("cancel", icon("close"), { title: "Cancel" }) : btn("ask", icon("lock") + " Lock answers", { d: "lock", ready: true })}</div>`;
}

/* The cluster step: the message answers lock, then a group of messages is read together and its pattern named. */
const OTHER = "Something else";
const readyCl = () => !!S.ans.pattern && (S.ans.pattern !== OTHER || !!S.ans.note.trim());
function demoHTML() {
  const it = S.item, t = S.told;
  return `<div class="row bar"><span class="signal">Practice ${it.n} of ${it.of}</span><span class="meta">Examples only</span></div>
  <div class="stack">${it.lines.map((x) => `<div class="row line">${esc(x)}</div>`).join("")}</div>
  <div class="stack ask"><span class="signal">${esc(it.name)}</span><div class="row"><span class="qt">${esc(it.question)}</span>${btn("info", "i", { title: "What counts", on: S.info })}</div>${S.info ? explain(it.def, it.plain) : ""}
  <div class="ans">${ANS.slice(0, 2).map(([v, l]) => btn("demo", l, { d: v, on: S.ans.value === v })).join("")}</div>
  ${t ? `<p class="told ${t.ok ? "ok" : "no"}" role="status"><b>${t.ok ? "Right." : "Look again."}</b> ${esc(t.why)}</p><div class="row bar"><span class="grow"></span>${btn("demonext", icon("next"), { title: t.ok ? "Next" : "Try again", ready: true })}</div>` : ""}</div>`;
}
function sealHTML() {
  return `<div class="row line">${btn("back", icon("back"), { title: "Back" })}<span class="grow">Your message answers stay as they are.</span>${btn("seal", "Continue", { ready: true })}</div>`;
}
function clusterHTML() {
  const it = S.item, mc = many(it.messages);
  return `${playHTML(it.play)}<div class="row bar"><span class="meta">messages ${it.first}–${it.last} · ${it.left} to go</span></div>
  <div class="stack">${it.messages.map((m) => `<div class="row line">${msgText(m, mc)}</div>`).join("")}</div>
  <div class="stack ask"><div class="row"><span class="qt">${esc(it.question)}</span>${it.help.length ? btn("info", "i", { title: "What each pattern means", on: S.info }) : ""}</div>${S.info ? it.help.map((x) => `<div class="def"><b>${esc(x.split(":")[0])}</b>${bullets(x.slice(x.indexOf(":") + 1))}</div>`).join("") : ""}<div class="ans">${it.patterns.map((x) => btn("pattern", esc(x), { d: esc(x), on: S.ans.pattern === x })).join("")}</div>
  <div class="row"><input type="text" id="cnote" maxlength="400" placeholder="Which words? Why?" value="${esc(S.ans.note)}">${btn("cnext", icon("next"), { title: "Next", ready: readyCl(), off: !readyCl() })}</div></div>`;
}

/* ---------- locked chats ---------- */
const MARK_NAMES = [["T", "T", "Tension"], ["T'", "T′", "Continuation"], ["I", "I", "Incident"], ["E", "E", "Escalation"], ["B", "B", "Breakdown"], ["D", "D", "De-escalation"]];
const tagsOf = (n) => MARK_NAMES.filter(([k]) => S.chat.auto[k].includes(n)).map(([, t, name]) => `<span class="tag" title="${name}">${t}</span>`).join("");
function chatHTML() {
  const c = S.chat, mc = many(c.messages);
  return `<div class="row bar">${btn("list", icon("back"), { title: "Back to chats" })}<b class="grow">${esc(c.title)}</b></div>
  <div class="stack">${c.messages.map((m) => `<div class="row line">${msgText(m, mc)}${tagsOf(m.n)}</div>`).join("")}</div>`;
}
function listHTML() {
  if (!S.st.total) return `<p class="meta">No chats yet.</p>`;
  return `<div class="stack">${S.st.chats.map((c) => `<div class="row line"><span class="grow">${esc(c.title)}</span>${btn("chat", icon("next"), { d: c.id, title: "Open" })}</div>`).join("")}</div>`;
}
const waitingHTML = () => (S.st.waiting || []).map((t) => `<div class="row line"><span class="grow">${cap(t)} questions</span><span class="meta">Placeholder</span></div>`).join("");
const rateHTML = () => (S.chat ? chatHTML() : S.item ? (S.item.demo ? demoHTML() : S.item.seal ? sealHTML() : S.item.cluster ? clusterHTML() : step1HTML()) : S.st.unlocked && S.st.done >= S.st.total ? lockHTML() : `<div class="stack">${waitingHTML()}${S.st.total || !(S.st.waiting || []).length ? listHTML() : ""}</div>`);

/* ---------- owner ---------- */
const field = (id, v, o = {}) => `<input type="${o.type || "text"}" id="${id}" value="${esc(v)}" aria-label="${o.label}" title="${o.label}"${o.type ? "" : ' maxlength="60"'}${o.ph ? ` placeholder="${o.ph}"` : ""}${o.list ? ` list="${o.list}"` : ""}>`;
const envList = () => `<datalist id="envs">${[...new Set(S.admin.chats.map((c) => c.env).filter(Boolean))].map((e) => `<option value="${esc(e)}">`).join("")}</datalist>`;
const kindBtns = (act, v, all) => [...(all ? [["", "All"]] : []), ["text", "Text"], ["voice", "Voice"]].map(([k, l]) => btn(act, l, { d: k || "all", on: v === k })).join("");
const RANGES = [["d", "Date", "date"], ["t", "Time", "time"], ["n", "Messages", "number"], ["m", "Minutes", "number"], ["s", "Speakers", "number"]];
/* A chat passes when each filled limit holds; a chat without the label fails a limit on it. */
function passes(c, f) {
  const within = (v, lo, hi, num) => (lo === "" && hi === "") || (v !== "" && v !== null && (lo === "" || (num ? v >= +lo : v >= lo)) && (hi === "" || (num ? v <= +hi : v <= hi)));
  return (!f.kind || c.kind === f.kind) && (!f.env || c.env.toLowerCase().includes(f.env.toLowerCase())) && within(c.day, f.d0, f.d1) && within(c.start, f.t0, f.t1)
    && within(c.n, f.n0, f.n1, true) && within(c.minutes, f.m0, f.m1, true) && within(c.speakers, f.s0, f.s1, true);
}
const shownChats = () => S.admin.chats.filter((c) => c.project === S.project && passes(c, S.f));
const sumOf = (list) => `${list.length} chat${list.length === 1 ? "" : "s"} · ${list.reduce((a, c) => a + c.n, 0)} msg`;
/* One thing, one row: drag it by the dots, swipe it left for the trash, which asks once in the same row. */
function row(o) {
  const del = o.del ? (S.confirm === o.del.key
    ? `<span class="ask2"><span class="meta">${o.del.ask || "Delete?"}</span>${btn(o.del.act, icon("check"), { d: o.del.d, title: "Delete" })}${btn("cancel", icon("close"), { title: "Keep" })}</span>`
    : "") : "";
  return `<div class="sw${o.cls ? " " + o.cls : ""}" data-id="${esc(String(o.id ?? ""))}">${o.del && !del ? `<button type="button" class="trash" data-act="ask" data-d="${esc(o.del.key)}" aria-label="Delete" title="Delete">${icon("trash")}</button>` : ""}<div class="face${o.del && !del ? " slides" : ""}">${o.drag ? `<span class="grip" aria-hidden="true">${icon("grip")}</span>` : ""}${o.body}${del || o.right || ""}</div></div>`;
}
const list = (name, html) => `<div class="stack" data-list="${name}">${html}</div>`;
const FAM = ["TEM · Insults", "TEM · Harassment", "TEM · Hate", "TEM · Gaming", "Positive", "Tense", "Negative", "Empathy", "Scam", "High Risk", "Conflict", "Disagreement", "Passive-aggressive", "Patterns", "Individual person"];
/* Each family keeps its own colour, whatever the owner drags or deletes. */
const famClass = (set) => "f" + (set.id === 0 ? 0 : FAM.indexOf(set.name) >= 0 ? FAM.indexOf(set.name) + 1 : 16 + (set.id % 4));
const STAGE = { tension: ["T", "s1"], incident: ["I", "s2"], escalation: ["E", "s3"], breakdown: ["B", "s4"], deesc: ["D", "sd"], kind: ["S", "sd"], helpful: ["C", "sd"] };
const chip = (text, cls) => `<span class="chip ${cls}" aria-hidden="true">${esc(text)}</span>`;
const famName = (set) => (set.id === 0 ? "FEM · Escalation" : set.name);
const qChip = (set, q) => { const st = STAGE[q[0]]; return st ? chip(st[0], st[1]) : chip((q[1] || q[2]).slice(0, 1).toUpperCase(), famClass(set)); };
const pColor = (p) => "p" + (p.id % 5);
const initial = (name) => (name.trim()[0] || "•").toUpperCase();

/* Bars with a top and a side, drawn without any styling in the page. */
function bars(data) {
  if (!data.length) return '<p class="meta">Nothing yet</p>';
  const max = Math.max(...data.map((d) => d.v || 0), 0.0001), w = Math.max(data.length * 70, 210);
  const body = data.map((d, i) => {
    const h = Math.max(3, Math.round(((d.v || 0) / max) * 72)), x = i * (w / data.length) + w / data.length / 2 - 13, y = 92 - h;
    return `<g class="bar3 ${d.cls || "p" + (i % 5)}"><path class="front" d="M${x} ${y}h20v${h}h-20z"/><path class="top" d="M${x} ${y}l6 -6h20l-6 6z"/><path class="side" d="M${x + 20} ${y}l6 -6v${h}l-6 6z"/><text x="${x + 10}" y="108">${esc(String(d.name).slice(0, 10))}</text></g>`;
  }).join("");
  return `<svg class="bars" viewBox="0 0 ${w} 112" role="img" aria-label="${esc(data.map((d) => `${d.name} ${d.label ?? d.v ?? "none"}`).join(", "))}">${body}</svg>`;
}
/* The mean of the kappas that are defined, over the questions. */
function headline(res) {
  const k = Object.values((res && res.codes) || {}).map((v) => v.kappa).filter((v) => v !== null && v !== undefined);
  return k.length ? Math.round((100 * k.reduce((a, b) => a + b, 0)) / k.length) / 100 : null;
}

const countOf = (id) => S.admin.chats.filter((c) => c.project === id);
const research = () => S.admin.projects.filter((p) => p.kind !== "finetune");
const datasets = () => S.admin.projects.filter((p) => p.kind === "finetune");
const header = () => `<div class="row head">${btn("mode", "Research", { d: "research", on: !S.fine && S.view !== "db" })}${btn("mode", "Training", { d: "training", on: S.fine && S.view !== "db" })}${btn("view", icon("db"), { d: "db", title: "Database", on: S.view === "db" })}<span class="grow"></span>${btn("view", icon("check"), { d: "rate", title: "Rate" })}${btn("view", icon("people"), { d: "raters", title: "Raters" })}${btn("view", icon("chart"), { d: "results", title: "Results" })}</div>`;
const back = (title, right = "") => `<div class="row head">${btn("view", icon("back"), { d: "home", title: "Back" })}<h2 class="grow cut">${esc(title)}</h2>${right}</div>`;

function cardsHTML() {
  const ps = research(), n = S.admin.counts || {}, sum = (k) => ps.reduce((a, p) => a + ((n[p.id] || {})[k] || 0), 0);
  const month = new Date().getMonth(), days = new Set((S.cal || []).map((x) => new Date(x.start * 1000)).filter((d) => d.getMonth() === month).map((d) => d.getDate()));
  const last = new Date(new Date().getFullYear(), month + 1, 0).getDate();
  const card = (title, body) => `<section class="panel"><h3>${title}</h3>${body}</section>`;
  return `<div class="deck">${card("Messages rated", bars(ps.map((p) => ({ name: p.name, v: (n[p.id] || {}).rated || 0, cls: pColor(p) }))))}
    ${card("Raters this month", `<button type="button" class="mini" data-act="view" data-d="results" aria-label="Open the rating calendar" title="Open the rating calendar">${Array.from({ length: last }, (_, i) => `<span class="${days.has(i + 1) ? "hit" : ""}">${i + 1}</span>`).join("")}</button>`)}
    ${card("Signals found", bars([["T", "tension", "s1"], ["I", "incident", "s2"], ["E", "escalation", "s3"], ["B", "breakdown", "s4"], ["D", "deesc", "sd"]].map(([name, k, cls]) => ({ name, v: sum(k), cls }))))}</div>`;
}
/* Where a chat can be filed: every project that is not a training-only store. */
const targets = () => S.admin.projects.filter((p) => p.source !== "real" && p.source !== "apps");
/* One tile a project, and one for "no project": drop a chat on it, or tap it under the chat. */
function targetTiles(c, act) {
  const all = [...targets().map((p) => ({ id: p.id, name: p.name, mark: chip(initial(p.name), pColor(p)) })), { id: 0, name: "No project", mark: icon("db") }];
  return all.map((p) => act ? `<button type="button" class="b target${c.project === p.id ? " on" : ""}" data-act="${act}" data-d="${c.id}:${p.id}">${p.mark}<span>${esc(p.name)}</span></button>`
    : `<div class="target" data-drop="${p.id}">${p.mark}<span>${esc(p.name)}</span></div>`).join("");
}
function chatRow(c, move, q) {
  const found = q && !c.title.toLowerCase().includes(q) ? c.peek.toLowerCase().indexOf(q) : -1;
  const meta = [c.day, c.start, c.kind === "voice" ? "Voice" : "Text", c.env, c.n + " msg", c.minutes === null ? "" : c.minutes + " min", c.speakers + " speakers"].filter(Boolean).join(" · ");
  const e = S.edit && S.edit.id === c.id ? S.edit : null;
  const agreed = c.app && ((S.admin.shared || {}).consent || {})[c.id];
  const movable = move && !c.app && targets().some((p) => p.id === c.project || !c.project);
  const right = agreed ? btn("about", "i", { d: String(c.id), title: "When the sharer agreed", on: S.about === String(c.id) }) : movable ? btn("filing", icon("addto"), { d: c.id, title: "Add to project", on: S.filing === c.id }) : "";
  return row({ id: c.id, cls: c.app ? "shared" : "own", drag: movable, del: { key: "del" + c.id, act: "del", d: c.id, ask: "Delete with its answers?" }, right,
    body: `<button type="button" class="open grow" data-act="edit" data-d="${c.id}" title="Labels"><b>${marked(c.title, q)}</b><span class="sub">${esc(meta)}</span>${found < 0 ? "" : `<span class="sub">…${marked(c.peek.slice(Math.max(0, found - 20), found + 60), q)}…</span>`}</button>` }) + (movable && S.filing === c.id ? `<div class="row targets">${targetTiles(c, "file")}</div>` : "") + (agreed && S.about === String(c.id) ? `<p class="def">Agreed to share for training on ${new Date(agreed.at * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" })}, terms ${esc(agreed.terms)}. Taking the chat back removes it here.</p>` : "") + (e ? `<div class="row">${field("eday", e.day, { type: "date", label: "Date" })}${kindBtns("ekind", e.kind)}</div>
  <div class="row">${field("eenv", e.env, { label: "Environment", ph: "Environment", list: "envs" })}<select id="eproject" aria-label="Project">${[{ id: 0, name: "No project" }, ...S.admin.projects].map((p) => `<option value="${p.id}"${p.id === e.project ? " selected" : ""}>${esc(p.name)}</option>`).join("")}</select>${btn("save", icon("check"), { title: "Save", ready: true })}</div>` : "");
}
const addForm = () => { const f = S.form; return `<div class="row">${field("title", f.title, { label: "Title", ph: "Title" })}<label class="b" title="Upload a file">${icon("file")}<input type="file" id="file" accept=".txt,.csv,text/plain" hidden></label>${btn("help", "i", { title: "How to write a chat", on: f.help })}</div>
  <div class="row"><span class="lbl">Date</span>${field("day", f.day, { type: "date", label: "Date" })}${kindBtns("kind", f.kind)}</div>
  <div class="row">${field("env", f.env, { label: "Environment", ph: "Environment", list: "envs" })}</div>
  ${f.help ? '<p class="def">One message a line: 14:05 P1: words. Add &gt;3 for a direct reply to message 3, #2 for a second conversation, d2 for day two. People appear as codes. Voice is added as written-out text.</p>' : ""}
  <textarea id="text" placeholder="09:02 P1: …" aria-label="Messages">${esc(f.text)}</textarea>
  <div class="row bar">${btn("invented", "Invented chat", { on: f.invented })}${btn("add", "Add chat", { ready: f.invented && !!f.text.trim(), off: !(f.invented && f.text.trim()) })}</div>`; };
/* One row takes files: drop one anywhere on the page, or tap the arrow. The pencil writes a chat by hand. */
const addTools = () => `${btn("adding", icon("edit"), { title: "Write a chat", on: S.adding })}<label class="b on" title="Add a file" aria-label="Add a file">${icon("upload")}<input type="file" id="file2" hidden></label>`;
const addRow = () => `<div class="row addbox"><span class="meta grow">Drop a file</span>${addTools()}</div>${pickHTML()}${S.adding ? addForm() : ""}`;
/* Home: the two stores behind a study, each one row and one tap away. */
const tile = (view, mark, name, sub, right) => `<div class="row store${view === "db" ? " addbox" : ""}"><span class="mark">${icon(mark)}</span><button type="button" class="open grow" data-act="view" data-d="${view}"><b>${name}</b><span class="sub">${sub}</span></button>${right}</div>`;
const stores = () => `${tile("db", "db", "Files", sumOf(S.admin.chats), addTools())}${pickHTML()}${S.adding ? addForm() : ""}
  ${tile("scen", "scene", "Scenarios", S.admin.scenarios.length, btn("view", icon("next"), { d: "scen", title: "Open" }))}`;
/* A chosen or dropped file asks one thing, in one row: which kind of chat it holds. */
const pickHTML = () => (S.busyFile ? `<p class="meta" role="status">${S.busyFile}</p>` : S.dropped ? `<div class="row line"><span class="grow cut">${esc(S.dropped.name)}</span>${btn("pickinv", "Invented", { title: "Invented chats, for research" })}${btn("pickreal", "Real, mine", { title: "Real chats you have the right to use: names are coded and they train the model only" })}${btn("pickno", icon("close"), { title: "Cancel" })}</div>` : S.added ? `<p class="meta" role="status">${esc(S.added)}</p>` : "");
async function bring(real) {
  const file = S.dropped;
  S.dropped = null; S.busyFile = "Reading the file…"; render();
  try {
    const r = await fetch("api/asclepios/file?real=" + (real ? 1 : 0), { method: "POST", headers: { "Content-Type": "application/octet-stream", "X-Filename": encodeURIComponent(file.name) }, body: file });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || "Something went wrong");
    S.added = `${d.added} chat${d.added === 1 ? "" : "s"} added${real ? " to Real chats, under Training" : ""}`;
    await loadTab();
  } finally { S.busyFile = ""; }
}

/* Chats waiting for a study (drag one onto it by the dots), then the chats people shared from Hermit, which train the model only. */
const marked = (text, q) => { const i = q ? text.toLowerCase().indexOf(q) : -1; return i < 0 ? esc(text) : `${esc(text.slice(0, i))}<mark>${esc(text.slice(i, i + q.length))}</mark>${esc(text.slice(i + q.length))}`; };
function chatBox() {
  const q = (S.cq || "").trim().toLowerCase(), hit = (c) => !q || [c.title, c.env, c.day, c.peek].some((x) => String(x).toLowerCase().includes(q));
  const loose = countOf(0).filter(hit), shared = S.admin.chats.filter((c) => c.app && hit(c));
  const fresh = S.admin.apps ? row({ body: `<span class="grow">New from Hermit</span><span class="meta">${S.admin.apps}</span>`, right: btn("appsin", icon("plus"), { title: "Bring them in" }) }) : "";
  const sh = S.admin.shared || {}, box = sh.inbox || {}, waits = (box.waiting || 0) + (box.reading || 0);
  const status = waits || box.failed ? row({ body: `<span class="grow">Being read</span><span class="meta">${waits} waiting${box.failed ? " · " + box.failed + " failed" : ""}</span>`, right: sh.key ? btn("workerkey", icon(S.keyed ? "check" : "copy"), { title: "Copy the key for the computer that reads them" }) : "" }) : "";
  const filed = S.admin.projects.map((p) => [p, countOf(p.id).filter((c) => !c.app && hit(c))]).filter((x) => x[1].length);
  return `${list("chats", [...loose, ...filed.flatMap((x) => x[1])].length ? loose.map((c) => chatRow(c, true, q)).join("")+ filed.map(([p, cs]) => `<h3 class="cap">${esc(p.name)}</h3>${cs.map((c) => chatRow(c, true, q)).join("")}`).join("") : "")}
  ${shared.length || fresh || status ? `<h3 class="cap">From Hermit · training only</h3>${status}${fresh}${shared.map((c) => chatRow(c, false, q)).join("")}` : ""}
  ${q && !loose.length && !filed.length && !shared.length ? `<p class="meta">Nothing found</p>` : ""}`;
}
function homeHTML() {
  const rows = research().map((p) => row({ id: p.id, drag: true, del: { key: "pr" + p.id, act: "delproject", d: p.id },
    body: `${chip(initial(p.name), pColor(p))}<button type="button" class="open grow" data-act="project" data-d="${p.id}"><b>${esc(p.name)}</b><span class="sub">${sumOf(countOf(p.id))}</span></button>`,
    right: btn("project", icon("next"), { d: p.id, title: "Open" }) })).join("");
  return `${header()}${cardsHTML()}<h3 class="cap">Projects</h3>${list("projects", rows)}
  <div class="row">${field("name", S.name, { label: "Project name", ph: "New project" })}${btn("addproject", icon("plus"), { title: "Create", off: !S.name.trim(), ready: !!S.name.trim() })}</div>
  ${stores()}`;
}
/* The Mac: what its training agent last reported, and the two files it learns from and is checked on. */
function macHTML() {
  const t = S.mac, s = t && t.status;
  if (!t) return "";
  const ago = s ? Math.max(0, (t.now || 0) - (s.received || 0)) : 0, when = ago < 90 ? "just now" : ago < 5400 ? Math.round(ago / 60) + " min ago" : ago < 172800 ? Math.round(ago / 3600) + " h ago" : Math.round(ago / 86400) + " days ago";
  const meta = s ? [s.state, s.step, when].filter(Boolean).join(" · ") : "No run yet";
  const d = s && s.dataset && s.dataset.items != null ? `${s.dataset.items} chats · ${s.dataset.train} training · ${s.dataset.valid} validation` : "";
  const more = s ? [(s.steps || []).map((x) => x.name).join(" → "), d, s.error ? "Stopped because: " + s.error : ""].filter(Boolean) : [];
  const open = S.open === "mac" && more.length;
  return row({ body: `<button type="button" class="open grow" data-act="qinfo" data-d="mac"${more.length ? ` aria-expanded="${!!open}"` : " disabled"}><b>Your Mac</b><span class="sub">${esc(meta)}</span></button>`, right: more.length ? `<span class="fold${open ? " up" : ""}">${icon("down")}</span>` : "" })
    + (open ? more.map((x) => `<p class="def">${esc(x)}</p>`).join("") : "");
}
/* Scores of the newest training run: each part on held-out chats, beside the same chats before training. */
const score = (hit, fa, missed) => (2 * hit + fa + missed ? Math.round((200 * hit) / (2 * hit + fa + missed)) + "%" : "–");
const MEASURES = { T_exact: "Tension, right message", I_exact: "Incident, right message", E_exact: "Escalation, right message", toxic_f1: "Toxic", high_risk_recall: "High Risk found" };
function scoresHTML() {
  if (!S.dash) return "";
  const runs = [...((S.dash.models || {}).models || [])].sort((a, b) => b.date.localeCompare(a.date) || b.version.localeCompare(a.version, undefined, { numeric: true })), m = runs[0];
  const pairs = (S.dash.pairs || []).flatMap((p) => [p.tie, p.danger]).filter(Boolean), shared = pairs.reduce((n, p) => n + (p.shared || 0), 0);
  const answers = (S.dash.raters || []).reduce((n, r) => n + (r.answers || 0), 0);
  const chats = answers ? row({ body: `<span class="grow">Chat ratings</span><span class="meta">${answers} answers</span><b class="num">${shared ? Math.round((100 * pairs.reduce((n, p) => n + (p.agree || 0), 0)) / shared) + "% agree" : ""}</b>` }) : "";
  if (!m) return row({ body: `<b class="grow">Model scores</b><span class="meta">No run yet</span>` }) + chats;
  const stateOf = (x) => (x.live ? "Live" : x.gate === "pass" ? "Passed" : x.gate === "fail" ? "Not passed" : "Untested");
  const older = runs.slice(1).map((x) => row({ body: `<span class="grow">${esc(x.date)}</span><span class="meta">${x.n_train_chats} chats · ${stateOf(x)}</span>` })).join("");
  const line = (name, now, was) => row({ body: `<span class="grow">${esc(name)}</span>${was ? `<span class="meta">before ${was}</span>` : ""}<b class="num">${now}</b>` });
  const parts = Object.entries(m.parts || {}).map(([name, p]) => line(name, score(p.hit, p.false_alarm, p.missed), p.before_hit === undefined ? "" : score(p.before_hit, p.before_false_alarm, p.before_missed))).join("");
  const marks = Object.entries(MEASURES).filter(([k]) => (m.report || {})[k] !== undefined).map(([k, name]) => line(name, Math.round(m.report[k]) + "%")).join("");
  return `<div class="row"><h3 class="cap grow nowrap">Model scores</h3><span class="meta">${esc(m.date)} · ${stateOf(m)}</span>${btn("qinfo", "i", { d: "score", title: "What the score means", on: S.open === "score" })}</div>
  ${S.open === "score" ? `<p class="def">100% means the model found every case and raised no false alarm, on chats it never learned from.</p>` : ""}${parts}${marks}${older ? btn("qinfo", "Earlier runs", { d: "runs", on: S.open === "runs" }) : ""}${S.open === "runs" ? older : ""}${chats}`;
}
const fileLink = (set, name) => `<span class="grow filen">${name}</span><a class="b" href="api/teach/export/${set}" download title="Download the ${name.toLowerCase()} file" aria-label="Download the ${name.toLowerCase()} file">${icon("save")}</a>`;
const filesHTML = () => `<div class="sw"><div class="face">${fileLink("train", "Training")}<span class="rule"></span>${fileLink("heldout", "Held-out")}</div></div>`;
/* Training: find a dataset, connect what the licence allows, and see what is ready. */
function trainingHTML() {
  const ready = S.admin.projects.reduce((a, p) => a + (p.sent || 0), 0);
  const mine = datasets().map((p) => row({ id: p.id, del: { key: "ds" + p.id, act: "deldata", d: p.id, ask: "Disconnect?" },
    body: `${chip(initial(p.name), pColor(p))}<button type="button" class="open grow" data-act="project" data-d="${p.id}"><b>${esc(p.name)}</b><span class="sub">${esc(p.licence)} · ${sumOf(countOf(p.id))}</span></button>`,
    right: btn("project", icon("next"), { d: p.id, title: "Open" }) })).join("");
  const have = new Set(datasets().map((p) => p.source));
  const apps = S.admin.apps ? row({ body: `<span class="grow">Shared from apps</span><span class="meta">${S.admin.apps} new</span>`, right: btn("appsin", icon("plus"), { title: "Add to the lab" }) }) : "";
  const found = (S.found || []).filter((x) => !have.has(x.id)).map((x) => `<div class="row line"><span class="grow word">${esc(x.id)}</span><span class="meta">${esc(x.licence || "no licence")}</span>${x.open ? btn("connect", icon("plus"), { d: x.id, title: "Connect", off: !!S.busy }) : `<span class="tag" title="The licence does not allow training a product model">${icon("lock")}</span>`}</div>`).join("");
  return `${header()}<h3 class="cap">Datasets</h3><div class="row">${field("words", S.words, { label: "Search datasets", ph: "Search datasets" })}${btn("find", icon("search"), { title: "Search", off: !S.words.trim() || !!S.busy, ready: !!S.words.trim() })}</div>
  ${S.busy ? `<p class="meta" role="status">${S.busy}</p>` : S.found && !S.found.length ? `<p class="meta">Nothing found</p>` : found}${mine}${apps}
  <section class="panel total"><h3>Research rows ready</h3><b>${ready}</b></section>${macHTML()}${scoresHTML()}${filesHTML()}`;
}
const dbHTML = () => `${header()}${envList()}${addRow()}<div class="row targets drops">${targetTiles(null)}</div>
  <div class="row">${field("chatq", S.cq || "", { type: "search", label: "Search chats", ph: "Search chats" })}</div><div id="chatbox" class="stack">${chatBox()}</div>
  ${S.admin.chats.length ? "" : `<div class="row">${btn("practice", "Add practice chats")}</div>`}`;

/* The library: one form writes a question; a changed wording is a new question. */
function qForm() {
  const e = S.qe;
  return `<div class="stack line"><input type="text" id="qn" maxlength="60" value="${esc(e.name)}" placeholder="Signal name" aria-label="Signal name">
    <textarea id="qd" maxlength="1500" placeholder="Definition" aria-label="Definition">${esc(e.def)}</textarea>
    <input type="text" id="qq" maxlength="200" value="${esc(e.q)}" placeholder="Question for raters" aria-label="Question for raters">
    <div class="row"><span class="grow"></span>${btn("closeq", "Cancel")}${btn("saveq", icon("check"), { title: "Save", off: !e.q.trim(), ready: !!e.q.trim() })}</div></div>`;
}
const isLocked = (key) => S.admin.locks.includes(key);
const editing = (set, key) => S.qe && S.qe.set === set.id && S.qe.key === key;
const lockBtn = (key) => btn("lockq", icon(isLocked(key) ? "lock" : "unlock"), { d: key, on: isLocked(key), title: isLocked(key) ? "Unlock" : "Lock" });
const delOf = (set, key) => (isLocked(key) ? null : { key: "q" + key, act: "delq", d: set.id + ":" + key });
function familyHTML(set, space) {
  const used = space.signals.includes(set.id), open = S.fold === set.id, busy = space.locked;
  const tick = `<button type="button" class="tick${used ? " on" : ""}" data-act="signal" data-d="${set.id}" aria-pressed="${used}" aria-label="Ask ${esc(famName(set))}" title="${busy ? "Locked" : used ? "Asked" : "Ask"}"${busy ? " disabled" : ""}>${icon("check")}</button>`;
  const kept = set.id === 0 || S.admin.projects.some((p) => p.signals.includes(set.id)) || set.questions.some((q) => isLocked(q[0]));
  const head = row({ id: set.id, drag: true, cls: "fhead", del: kept ? null : { key: "set" + set.id, act: "delset", d: set.id },
    body: `<button type="button" class="open grow row" data-act="fold" data-d="${set.id}" aria-expanded="${open}">${chip(initial(famName(set).replace("TEM · ", "")), famClass(set))}<b class="grow cut">${esc(famName(set))}</b><span class="meta">${set.questions.length}</span><span class="fold${open ? " up" : ""}">${icon("down")}</span></button>`,
    right: tick });
  if (!open) return `<div class="family ${famClass(set)}" data-id="${set.id}">${head}</div>`;
  const qs = set.questions.map((q) => (editing(set, q[0]) ? qForm() : row({ id: q[0], drag: true, del: delOf(set, q[0]),
    body: `${qChip(set, q)}<button type="button" class="open grow" data-act="${isLocked(q[0]) ? "qinfo" : "editq"}" data-d="${set.id}:${q[0]}"><b>${esc(q[1])}</b>${q[2].startsWith(q[1]) ? "" : `<span class="sub">${esc(q[2])}</span>`}</button>` }) + (S.open === `${set.id}:${q[0]}` ? `<p class="def">${esc(q[3])}</p>` : ""))).join("");
  const foot = S.qe && S.qe.set === set.id && !S.qe.key ? qForm() : `<div class="row">${btn("newq", icon("plus"), { d: set.id, title: "Add a signal", off: set.questions.length >= 60 })}${set.id === 0 ? btn("copyset", icon("copy"), { d: set.id, title: "Copy the set" }) : ""}</div>`;
  return `<div class="family ${famClass(set)} open-f" data-id="${set.id}">${head}${list("q:" + set.id, qs)}${foot}</div>`;
}
/* Definitions: what each signal means, for the raters and for training. The signals of this project, each with its own lock. */
function definitionsHTML(space) {
  const groups = S.admin.sets.filter((x) => space.signals.includes(x.id)).map((set) => {
    const rows = set.questions.map((q) => (editing(set, q[0]) ? qForm() : row({ id: q[0], del: delOf(set, q[0]), right: lockBtn(q[0]),
      body: `${qChip(set, q)}<button type="button" class="open grow" data-act="${isLocked(q[0]) ? "qinfo" : "editq"}" data-d="${set.id}:${q[0]}"><b>${esc(q[1])}</b><span class="sub clip">${esc(q[3] || "No definition")}</span></button>` }) + (S.open === `${set.id}:${q[0]}` ? `<p class="def">${esc(q[3])}</p>` : ""))).join("");
    const foot = S.qe && S.qe.set === set.id && !S.qe.key ? qForm() : `<div class="row">${btn("newq", icon("plus"), { d: set.id, title: "Add a signal", off: set.questions.length >= 60 })}</div>`;
    return `<div class="family ${famClass(set)}"><span class="label ${famClass(set)}">${esc(famName(set))}</span>${rows}${foot}</div>`;
  }).join("");
  return groups || `<p class="meta">Tick a group under Signals</p>`;
}
const askedCount = (space) => `<p class="meta">${space.questions} question${space.questions === 1 ? "" : "s"} a message${space.locked ? " · locked" : ""}</p>`;
const signalsHTML = (space) => `${toggle("plock", "Lock questions", "lock", space.locked, false, space.locked ? "Unlock" : "Lock")}${askedCount(space)}${list("sets", S.admin.sets.map((x) => familyHTML(x, space)).join(""))}
  <div class="row">${field("setname", S.setName, { label: "Signal name", ph: "New signal group" })}${btn("addset", icon("plus"), { title: "Create", off: !S.setName.trim(), ready: !!S.setName.trim() })}</div>`;
/* The questions as a rater meets them, under the family each comes from. */
function questionsHTML(space) {
  const left = new Map(space.asked.map((q) => [q[0], q]));
  const groups = S.admin.sets.filter((x) => space.signals.includes(x.id) || (space.locked && x.questions.some((q) => left.has(q[0])))).map((set) => {
    const rows = set.questions.filter((q) => left.has(q[0])).map((q) => { left.delete(q[0]); return row({ id: q[0], body: `${qChip(set, q)}<button type="button" class="open grow" data-act="qinfo" data-d="${q[0]}">${esc(q[2])}</button>` }) + (S.open === q[0] && q[3] ? `<p class="def">${esc(q[3])}</p>` : ""); }).join("");
    return rows ? `<div class="family ${famClass(set)}"><span class="label ${famClass(set)}">${esc(famName(set))}</span>${rows}</div>` : "";
  }).join("");
  const rest = [...left.values()].map((q, i) => row({ id: q[0], body: `<span class="num">${i + 1}</span><span class="grow">${esc(q[2])}</span>` })).join("");
  return askedCount(space) + groups + rest;
}
const toggle = (act, name, ic, on, off, title) => `<div class="sw"><div class="face">${icon(ic)}<b class="grow">${name}</b><button type="button" class="switch${on ? " on" : ""}" data-act="${act}" role="switch" aria-checked="${on}" aria-label="${name}" title="${title}"${off ? " disabled" : ""}><i></i></button></div></div>`;
/* The scenarios, in a window of their own: one tap chooses and goes back to the project. */
function scenesHTML() {
  const space = S.admin.projects.find((p) => p.id === S.project);
  const note = (n) => (S.note && S.note.name === n
    ? `<div class="stack line"><textarea id="sn" maxlength="1500" placeholder="Description" aria-label="Description of ${esc(n)}">${esc(S.note.text)}</textarea><div class="row"><span class="grow"></span>${btn("closenote", "Cancel")}${btn("savenote", icon("check"), { title: "Save" })}</div></div>`
    : "");
  const rows = list("scenarios", S.admin.scenarios.map((n, i) => row({ id: n, drag: true, del: { key: "sc" + i, act: "delscen", d: n },
    body: `${chip(initial(n), "p" + (i % 5))}<button type="button" class="open grow" data-act="note" data-d="${esc(n)}" title="Edit the description"><b>${esc(n)}</b>${S.admin.notes[n] ? `<span class="sub clip">${esc(S.admin.notes[n])}</span>` : ""}</button>`,
    right: !space ? "" : `<button type="button" class="tick${space.scenario === n ? " on" : ""}" data-act="scenario" data-d="${esc(n)}" aria-pressed="${space.scenario === n}" aria-label="Choose ${esc(n)}" title="Choose">${icon("check")}</button>` }) + note(n)).join(""))
    + `<div class="row">${field("scen", S.scen, { label: "Your own scenario", ph: "Your own scenario" })}${btn("addscen", icon("plus"), { title: "Create", off: !S.scen.trim(), ready: !!S.scen.trim() })}</div>`;
  const mine = team() && space ? S.st.team[space.id] : "";
  return `<div class="row head">${space ? btn("backp", icon("back"), { title: "Back" }) : btn("view", icon("back"), { d: "home", title: "Back" })}<h2 class="grow cut">Scenarios</h2></div><div class="stack${mine ? " collab " + mine : ""}">${mine === "view" ? `<fieldset class="ro" disabled>${rows}</fieldset>` : rows}</div>`;
}
function scenarioHTML(space) {
  const fine = space.kind === "finetune";
  const train = S.training === space.id
    ? `<div class="row line"><span class="grow">${space.train ? `Remove ${space.sent} from training?` : fine ? "Licence checked?" : "Everyone consented?"}</span>${btn("trainyes", icon("check"), { title: space.train ? "Remove" : "Confirm" })}${btn("trainno", icon("close"), { title: "Cancel" })}</div>`
    : toggle("train", "Finetune", "brain", space.train, false, space.train ? "Switch off" : "Switch on") + (space.train ? `<div class="row wrap"><span class="lbl">Trains</span>${S.admin.sets.filter((x) => space.signals.includes(x.id)).map((x) => btn("part", esc(famName(x)), { d: x.id, on: !space.skip.includes(x.id) })).join("")}</div>` : "") + (space.sent ? `<p class="meta">${space.sent} rows ready for training</p>` : "");
  return `${fine ? "" : toggle("play", "Gamify", "play", space.play, space.started, space.started ? "Fixed once rating starts" : space.play ? "Switch off" : "Switch on")}${team() ? "" : train}`;
}
function chatsHTML(space) {
  const f = S.f, used = Object.values(S.f).some((v) => v !== ""), chats = shownChats();
  const filters = `<div class="row">${kindBtns("fkind", f.kind, true)}${field("f_env", f.env, { label: "Environment", ph: "Environment", list: "envs" })}</div>
  ${RANGES.map(([k, l, type]) => `<div class="row"><span class="lbl">${l}</span>${field("f_" + k + "0", f[k + "0"], { type, label: l + " from" })}<span class="meta">–</span>${field("f_" + k + "1", f[k + "1"], { type, label: l + " to" })}</div>`).join("")}`;
  return `${envList()}${space ? addRow() : ""}<div class="row"><span class="meta grow" id="sum">${sumOf(chats)}</span>${btn("filters", icon("filter"), { title: "Filter", on: S.showF || used })}${used ? btn("clear", icon("close"), { title: "Clear filter" }) : ""}</div>${S.showF ? filters : ""}<div class="stack" id="list">${chats.map((c) => chatRow(c)).join("")}</div>`;
}
/* Raters: add by name and e-mail, as members are added in Hermit; then who rated, when, how much, with Play or without, and what they wrote. */
const when = (t) => `${new Date(t * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "short" })} ${hm(t)}`;
const inviteText = (x) => `Hello${x.name ? " " + x.name : ""},\n\nYou are invited to rate chats in ${x.project}. Open this link to join:\n${x.link}\n\nKeep every chat confidential.`;
function sentHTML() {
  const x = S.sent;
  if (!x) return "";
  if (!x.link) return `<p class="meta" role="status">${x.mail && x.mail !== "sent" ? `The e-mail to ${esc(x.email)} did not go. The owner can send it.` : `Invitation sent to ${esc(x.email)}`}</p>`;
  return `<div class="stack line"><b>Invitation for ${esc(x.name || x.email)}</b><span class="sub">The e-mail did not go. Send this message yourself.</span><textarea readonly aria-label="The invitation message">${esc(inviteText(x))}</textarea>
  <div class="row"><a class="b" title="Open in my e-mail app" aria-label="Open in my e-mail app" href="mailto:${encodeURIComponent(x.email).replace(/%40/g, "@")}?subject=${encodeURIComponent("Your invitation to rate")}&amp;body=${encodeURIComponent(inviteText(x))}">${icon("mail")}</a>${btn("copytext", icon("copy"), { title: "Copy the message" })}<span class="grow"></span>${btn("sentdone", icon("check"), { title: "Done" })}</div></div>`;
}
const canAdd = () => S.email.includes("@") && (S.view === "project" || S.chosen.length > 0);
function ratersHTML(space) {
  const spaces = S.admin.projects, name = (id) => (spaces.find((p) => p.id === id) || {}).name || "";
  const add = `<div class="row">${field("pname", S.pname, { label: "Name", ph: "Name" })}</div>
  <div class="row">${field("email", S.email, { type: "email", label: "E-mail (the invitation goes here)", ph: "E-mail" })}${btn("invite", icon("check"), { title: "Add the rater", ready: canAdd(), off: !canAdd() })}</div>
  ${space ? "" : `<div class="row wrap">${spaces.filter((p) => !["apps", "real"].includes(p.source)).map((p) => btn("choose", esc(p.name), { d: p.id, on: S.chosen.includes(p.id) })).join("")}</div>`}`;
  const total = (k) => S.people.reduce((a, x) => a + k(x), 0);
  const stats = `<div class="row stats"><span><b>${S.people.length}</b>raters</span><span><b>${total((x) => x.rated)}</b>messages</span><span><b>${dur(total((x) => x.secs))}</b>time</span></div>`;
  const rows = S.people.map((x, i) => {
    const open = S.person === x.email, last = x.sittings[0];
    const meta = [x.rated + " msg", x.answered ? x.answered + " earlier chats" : "", x.secs ? dur(x.secs) : "", last ? when(last.start) + "–" + hm(last.end) : "Not started", x.play.length ? "Gamified" : "Plain", x.notes.length ? x.notes.length + " notes" : ""].filter(Boolean).join(" · ");
    const head = row({ id: x.email, del: space && space.raters.includes(x.email) ? { key: "un" + i, act: "uninvite", d: x.email, ask: "Remove access?" } : !space && x.old && !x.projects.length ? { key: "un" + i, act: "oldoff", d: x.email, ask: "Remove access?" } : null,
      body: `${chip(initial(x.name || x.email), "p" + (i % 5))}<button type="button" class="open grow" data-act="person" data-d="${esc(x.email)}" aria-expanded="${open}" title="${esc(x.email)}"><b>${esc(x.name || x.email)}</b><span class="sub">${esc(meta)}</span></button>`,
      right: `${x.unsent ? btn("unsent", icon(S.copied === x.email ? "check" : "mail"), { d: x.email, title: "Invitation not sent: copy it" }) : ""}${(x.projects.length || x.old ? btn("newlink", icon("send"), { d: x.email, title: "Send a new sign-in link" }) : "")}<span class="fold${open ? " up" : ""}">${icon("down")}</span>` });
    if (!open) return head;
    return head + `<div class="stack line"><span class="sub">${esc([x.email, x.rater_id, ...(space ? [] : x.projects.map((id) => name(id) + (x.play.includes(id) ? " (gamified)" : "")))].join(" · "))}</span>
    ${x.sittings.length ? `<table><tr><th>In</th><th>Out</th><th>Time</th><th>Msg</th></tr>${x.sittings.map((t) => `<tr><td>${when(t.start)}</td><td>${hm(t.end)}</td><td>${dur(t.secs)}</td><td>${t.messages}</td></tr>`).join("")}</table>` : ""}
    ${x.notes.map((n) => `<p class="def"><b>${n.kind} · ${esc(n.title)} ${n.n || ""}</b> ${esc(n.text)}</p>`).join("")}</div>`;
  }).join("");
  return `${team() && S.st.team[space.id] !== "full" ? "" : add + sentHTML()}${stats}${rows}${space ? "" : `<div class="row"><span class="meta grow">${esc(S.mailed || "")}</span>${btn("testmail", icon("mail"), { title: "Send me a test e-mail" })}</div>`}`;
}
/* The owner's examples for the practice check. */
const demoCards = (pid) => { const p = S.admin.projects.find((x) => x.id === pid), keys = new Set(p.asked.map((q) => q[0])); return (p.demo || S.admin.demoStandard).filter((x) => keys.has(x.key)); };
const saveDemo = (cards) => api("projects/demo", { id: S.project, cards });
function practiceHTML(space) {
  const cards = demoCards(space.id), name = (k) => (space.asked.find((q) => q[0] === k) || [])[1] || k;
  if (!S.mc || !space.asked.some((q) => q[0] === S.mc.key)) S.mc = { text: "", key: (space.asked[0] || [""])[0], answer: "y", why: "" };
  const m = S.mc;
  return `${cards.map((x, i) => row({ id: i, del: { key: "md" + i, act: "mdel", d: i }, body: `<span class="grow"><b>${esc(name(x.key))} · ${x.answer === "y" ? "Yes" : "No"}</b><span class="sub">${x.text.split("\n").map(esc).join("<br>")}</span></span>` })).join("") || `<p class="meta">No check. Raters start rating at once.</p>`}
  <div class="row">${space.demo ? btn("mstd", "Standard examples") : ""}<span class="grow"></span>${cards.length ? btn("moff", "Switch off") : ""}</div>
  <h3 class="cap">New example</h3><textarea id="mt" placeholder="P1: ...&#10;P2: ..." aria-label="Example messages">${esc(m.text)}</textarea>
  <select id="mk" aria-label="Signal">${space.asked.map((q) => `<option value="${esc(q[0])}"${q[0] === m.key ? " selected" : ""}>${esc(q[1])}</option>`).join("")}</select>
  <div class="row parts">${ANS.slice(0, 2).map(([v, l]) => btn("mcard", l, { d: v, on: m.answer === v })).join("")}</div>
  <div class="row">${field("mw", m.why, { label: "Why this is the answer", ph: "Why" })}${btn("madd", icon("plus"), { title: "Add the example" })}</div>`;
}
/* The owner's setup of the cluster step. Raters see none of it. */
const RULE_NAMES = [["every", "Every N"], ["flagged", "Around flags"], ["chat", "Whole chat"], ["hand", "By hand"]];
function clustersHTML(space) {
  if (!space.cluster) return `<div class="row line"><span class="grow">Cluster step</span>${btn("clon", "Switch on")}</div>`;
  if (!S.cl || S.cl.id !== space.id) S.cl = { id: space.id, ...space.cluster, patterns: space.cluster.patterns.join("\n") };
  const e = S.cl, fixed = space.patterned, chats = S.admin.chats.filter((c) => c.project === space.id);
  const setup = fixed ? `<p class="meta">Raters have started, so the setup stays as it is.</p>` : `<div class="row parts">${RULE_NAMES.map(([k, l]) => btn("crule", l, { d: k, on: e.rule === k })).join("")}</div>
  ${e.rule === "every" || e.rule === "flagged" ? `<div class="row"><span class="lbl">Messages</span>${field("csize", e.size, { type: "number", label: "Messages in a cluster" })}</div>` : ""}
  <input type="text" id="cq" maxlength="200" value="${esc(e.question)}" placeholder="Question" aria-label="Question">
  <textarea id="cp" placeholder="Name: what it looks like; another sign" aria-label="Patterns, one a line">${esc(e.patterns)}</textarea>
  <div class="row">${S.confirm === "cloff" ? `<span class="grow">Switch off?</span>${btn("cloff", icon("check"), { title: "Switch off" })}${btn("cancel", icon("close"), { title: "Cancel" })}` : `${btn("ask", "Switch off", { d: "cloff" })}<span class="grow"></span>${btn("clsave", "Save")}`}</div>
  ${e.rule === "hand" ? "" : S.confirm === "clmake" ? `<div class="row"><span class="grow">Replace the clusters?</span>${btn("clmake", icon("check"), { title: "Replace" })}${btn("cancel", icon("close"), { title: "Cancel" })}</div>` : `<div class="row">${chats.some((c) => c.clusters) ? btn("ask", "Make clusters", { d: "clmake" }) : btn("clmake", "Make clusters", { ready: true })}</div>`}`;
  return `${setup}${chats.map((c) => `<div class="row line"><span class="grow cut">${esc(c.title)}</span><span class="meta">${c.n} msg</span><input type="text" class="crange" data-chat="${c.id}" value="${esc(c.clusters)}" placeholder="1-8, 9-15" aria-label="Clusters of ${esc(c.title)}"${fixed ? " disabled" : ""}></div>`).join("")}`;
}
const PANES = [["scenario", "Setup"], ["signals", "Signals"], ["definitions", "Definitions"], ["questions", "Questions"], ["clusters", "Clusters"], ["practice", "Practice"], ["chats", "Chats"], ["raters", "Raters"], ["rate", "Rate"], ["results", "Results"], ["team", "Team"]];
function projectHTML() {
  const space = S.admin.projects.find((p) => p.id === S.project);
  if (!space) return back("No project") + chatsHTML(null);
  const body = { scenario: scenarioHTML, signals: signalsHTML, definitions: definitionsHTML, questions: questionsHTML, clusters: clustersHTML, practice: practiceHTML, chats: chatsHTML, rate: rateHTML, results: resultsHTML, raters: ratersHTML, team: teamHTML }[S.pane](space);
  const mine = team() ? S.st.team[space.id] : "";
  const panes = team() ? PANES.filter(([k]) => k !== "rate") : PANES;
  /* A collaborator who views changes nothing; one with full access changes this project, never the shared library. */
  const shown_ = mine === "view" && !["team", "results", "raters"].includes(S.pane) ? `<fieldset class="ro" disabled>${body}</fieldset>` : body;
  return `${back(space.name, space.kind === "finetune" ? "" : btn("scenes", icon("scene"), { title: space.scenario || "Scenario", on: !!space.scenario }))}<nav class="row tabs">${panes.map(([k, l]) => btn("pane", l, { d: k, on: S.pane === k })).join("")}</nav><div class="stack${mine ? " collab " + mine : ""}">${shown_}</div>`;
}
const LIMIT_HELP = {
  reply: "A tense message counts as the start of tension when another person answers it with tension within this many messages.",
  outsider: "After someone outside a conflict tries to calm it, these next messages decide whether it worked.",
  silence: "A silence longer than this starts a new exchange. This sets where one exchange ends.",
  followed: "How far ahead the results look for calming and restored cooperation.",
  context: "How many earlier messages a rater sees above the one they answer.",
};
function limitsHTML() {
  return `<div class="stack">${Object.entries(LIMIT_NAMES).map(([k, name]) => `<div class="row line"><span class="grow">${name}</span>${LIMIT_HELP[k] ? btn("qinfo", "i", { d: k, title: "What it does", on: S.open === k }) : ""}${btn("limit", icon("minus"), { d: k + ":-1", title: "Less", off: S.admin.limits[k] <= S.admin.ranges[k][0] })}<b class="num">${S.admin.limits[k]}</b>${btn("limit", icon("plus"), { d: k + ":1", title: "More", off: S.admin.limits[k] >= S.admin.ranges[k][1] })}</div>${S.open === k ? `<p class="def">${LIMIT_HELP[k]}</p>` : ""}`).join("")}</div>`;
}
const scopeRow = () => `<nav class="row tabs">${[{ id: "", name: "Overall" }, ...research()].map((p) => btn("scope", esc(p.name), { d: p.id === "" ? "all" : p.id, on: S.scope === String(p.id) })).join("")}</nav>`;
function resultsHTML(space) {
  const rated = S.admin.people.filter((p) => p.rated), scope = space ? String(space.id) : S.scope, n = S.admin.counts || {};
  const found = (k) => research().filter((p) => scope === "" || String(p.id) === scope).reduce((a, p) => a + ((n[p.id] || {})[k] || 0), 0);
  const stats = `<div class="row stats">${[["T", "tension"], ["I", "incident"], ["E", "escalation"]].map(([l, k]) => `<span><b>${found(k)}</b>${l}</span>`).join("")}</div>`;
  const cal = scope === "" ? calendarHTML() : "";
  if (rated.length < 2) return `${stats}<p class="meta">Agreement needs two raters.</p>${cal}`;
  const pick = [0, 1].map((i) => `<div class="row wrap">${rated.map((p) => btn("pick", p.rater_id, { d: i + ":" + p.rater_id, on: S.pick[i] === p.rater_id })).join("")}</div>`).join(""), r = S.res;
  if (!r) return pick + stats + cal;
  const [a, b] = S.pick, codes = Object.entries(r.codes).filter(([, v]) => v.n), top = headline(r);
  const chartData = scope === "" ? S.bars.map((x) => ({ name: x.name, v: x.v === null ? 0 : Math.max(0, x.v), label: x.v ?? "none" })) : codes.filter(([k]) => STAGE[k]).map(([k, v]) => ({ name: STAGE[k][0], v: Math.max(0, v.kappa || 0), label: v.kappa ?? "none", cls: STAGE[k][1] }));
  return `<section class="panel"><h3>Agreement between raters (κ)</h3><b class="big">${top ?? "–"}</b>${bars(chartData)}</section>${stats}${pick}
  ${codes.length ? `<table><tr><th>Code</th><th>n</th><th>Agree</th><th>κ</th></tr>${codes.map(([k, v]) => `<tr><td>${esc(NAMES[k] || r.labels[k])}</td><td>${v.n}</td><td>${v.pct}%</td><td>${v.kappa ?? "–"}</td></tr>`).join("")}</table>
  ${r.pattern && r.pattern.n ? `<div class="row line"><span class="grow">Patterns in clusters</span><span class="meta">${r.pattern.n} clusters · ${r.pattern.pct}% agree</span><b class="num">κ ${r.pattern.kappa ?? "–"}</b></div>` : ""}
  <table><tr><th>Mark</th><th>Same message</th><th>Only one</th><th title="${b} minus ${a}, in messages">Apart</th></tr>${Object.entries(r.marks).map(([k, v]) => `<tr><td>${k}</td><td>${v.same} / ${v.n}</td><td>${v.one}</td><td>${v.offsets.map((o) => (o > 0 ? "+" : "") + o).join(", ") || "–"}</td></tr>`).join("")}</table>
  <div class="row bar"><b class="grow">After discussion</b><span class="meta">${r.open} open · ${r.unresolved} unresolved</span></div>
  ${r.diffs.map((d, i) => `<div class="row wrap line"><span class="full"><b>${esc(NAMES[d.code] || r.labels[d.code] || d.code)}</b> <span class="meta">${esc(d.title)}${d.n ? " · " + d.n : ""}</span> ${esc(d.text)}</span>${[["a", a], ["b", b]].map(([side, id]) => btn("agree", `${id.replace("RTR-", "R")}: ${VAL[d[side]] ?? (d[side] === null ? "–" : d[side])}`, { d: i + ":" + side, on: d.agreed === String(d[side]) })).join("")}${btn("agree", "Unresolved", { d: i + ":u", on: d.agreed === "unresolved" })}</div>`).join("")}` : ""}${cal}`;
}

const dayKey = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const hm = (t) => new Date(t * 1000).toTimeString().slice(0, 5);
const dur = (secs) => (secs < 3600 ? Math.max(1, Math.round(secs / 60)) + " min" : Math.floor(secs / 3600) + " h " + Math.round((secs % 3600) / 60) + " min");
const total = (list) => `${list.length} sitting${list.length === 1 ? "" : "s"} · ${dur(list.reduce((a, x) => a + x.secs, 0))} · ${list.reduce((a, x) => a + x.messages, 0)} msg`;
function calendarHTML() {
  if (!S.cal) return "";
  const m = S.month || (S.month = new Date(new Date().getFullYear(), new Date().getMonth(), 1));
  const inMonth = S.cal.filter((x) => { const d = new Date(x.start * 1000); return d.getFullYear() === m.getFullYear() && d.getMonth() === m.getMonth(); });
  const by = {};
  inMonth.forEach((x) => (by[dayKey(new Date(x.start * 1000))] ||= []).push(x));
  const lead = (m.getDay() + 6) % 7, days = new Date(m.getFullYear(), m.getMonth() + 1, 0).getDate();
  const cells = ["M", "T", "W", "T", "F", "S", "S"].map((d) => `<span class="wd">${d}</span>`).join("") + "<span></span>".repeat(lead) + Array.from({ length: days }, (_, i) => {
    const key = dayKey(new Date(m.getFullYear(), m.getMonth(), i + 1)), hit = by[key];
    return `<button type="button" class="day${hit ? " has" : ""}${S.day === key ? " sel" : ""}" data-act="day" data-d="${key}"${hit ? ` title="${total(hit)}"` : " disabled"}>${i + 1}${hit ? `<i>${dur(hit.reduce((a, x) => a + x.secs, 0))}</i>` : ""}</button>`;
  }).join("");
  const list = S.day && by[S.day] ? by[S.day] : inMonth;
  return `<div class="stack"><div class="row bar">${btn("month", icon("back"), { d: "-1", title: "Month before" })}<b>${m.toLocaleDateString("en-GB", { month: "long", year: "numeric" })}</b>${btn("month", icon("next"), { d: "1", title: "Month after" })}</div>
  <div class="cal">${cells}</div><div class="row bar"><span class="meta">${total(list)}</span></div>
  ${list.map((x) => `<div class="row line"><span class="who" title="${esc(x.email)}">${esc(x.rater_id)}</span><span class="grow">${new Date(x.start * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "short" })} · ${hm(x.start)}–${hm(x.end)}</span><span class="meta">${dur(x.secs)} · ${x.messages} msg</span></div>`).join("")}</div>`;
}

/* A collaborator's home: their projects, each marked with a pencil for full access or an eye for view. */
function teamHomeHTML() {
  const rows = S.admin.projects.map((p) => row({ id: p.id,
    body: `${chip(initial(p.name), pColor(p))}<button type="button" class="open grow" data-act="project" data-d="${p.id}"><b>${esc(p.name)}</b><span class="sub">${sumOf(countOf(p.id))}</span></button>`,
    right: `<span class="meta" title="${S.st.team[p.id] === "full" ? "Full access" : "View"}">${icon(S.st.team[p.id] === "full" ? "edit" : "eye")}</span>` })).join("");
  return `<div class="row head"><h1 class="grow">Research Lab</h1>${S.st.total ? btn("view", icon("check"), { d: "rate", title: "Rate" }) : ""}</div>${rows}`;
}
/* The team: who works on the project with the owner, and everyone's notes. */
function teamHTML(space) {
  const t = space.team || { members: [], notes: [] }, owner = S.st.owner;
  const people = !owner ? "" : `${t.members.map((m, i) => row({ id: m.email, del: { key: "tm" + i, act: "tmdel", d: m.email, ask: "Remove access?" },
    body: `${chip(initial(m.name || m.email), "p" + (i % 5))}<span class="grow" title="${esc(m.email)}"><b>${esc(m.name || m.email)}</b></span>`,
    right: btn("tmrole", icon(m.role === "full" ? "edit" : "eye"), { d: (m.role === "full" ? "view:" : "full:") + m.email, title: m.role === "full" ? "Full access: switch to view" : "View: switch to full access" }) })).join("")}
  <div class="row">${field("tmname", S.tmname || "", { label: "Name", ph: "Name" })}</div>
  <div class="row">${field("tmemail", S.tmemail || "", { type: "email", label: "E-mail (the invitation goes here)", ph: "E-mail" })}${btn("tmadd", icon("eye"), { d: "view", title: "Invite to view" })}${btn("tmadd", icon("edit"), { d: "full", title: "Invite with full access" })}</div>${sentHTML()}`;
  const notes = t.notes.map((n) => row({ id: n.id, del: n.mine || owner ? { key: "nt" + n.id, act: "ntdel", d: n.id } : null,
    body: `<span class="grow"><b>${esc(n.by)}</b> <span class="meta">${when(n.ts)}</span><span class="sub note">${esc(n.text)}</span></span>`,
    right: owner && n.mine ? btn("ntshare", icon("eye"), { d: n.id, on: n.shared, title: n.shared ? "Shared with collaborators: tap to hide" : "Only you: tap to share" }) : "" })).join("");
  return `${people}<div class="row"><textarea id="ntext" rows="2" maxlength="2000" placeholder="Note" aria-label="Note">${esc(S.ntext || "")}</textarea>${btn("ntadd", icon("plus"), { title: "Add the note" })}</div>${notes}`;
}
function screen() {
  if (!S.st) return "";
  if (team() && S.view === "rate") return back("Rate") + rateHTML();
  if (!S.st.owner && !team()) return `<h1>Research Lab</h1>${rateHTML()}`;
  if (!S.admin) return "";
  if (team() && S.view !== "project" && S.view !== "scen") return teamHomeHTML();
  if (S.view === "project") return projectHTML();
  if (S.view === "results") return back("Results") + scopeRow() + resultsHTML(null);
  if (S.view === "db") return dbHTML();
  if (S.view === "scen") return scenesHTML();
  if (S.view === "raters") return back("Raters") + scopeRow() + ratersHTML(S.admin.projects.find((p) => String(p.id) === S.scope));
  if (S.view === "limits") return back("Limits") + limitsHTML();
  if (S.view === "rate") return back("Rate", btn("view", icon("sliders"), { d: "limits", title: "Limits" })) + rateHTML();
  return S.fine ? trainingHTML() : homeHTML();
}
let shown = "";
function render() {
  const y = window.scrollY;
  $("#app").innerHTML = `<main class="stack">${S.err ? `<p class="err" role="alert">${esc(S.err)}</p>` : ""}${screen()}</main>`;
  window.scrollTo(0, y);
  /* A new question is brought into view; opening the "i" or typing leaves the page where it is. */
  const here = rating() && S.item ? `${S.item.chat}:${S.item.n}:${S.q}` : "";
  if (here !== shown) { shown = here; const a = $(".ask"); if (a) a.scrollIntoView({ block: "nearest" }); }
}
/* ---------- actions ---------- */
async function step1Forward() {
  S.info = false;
  if (S.q < asked().length - 1) { S.q += 1; return; }
  const done = S.item;
  await api("step1", { chat: done.chat, n: done.n, ...S.ans, secs: Math.round((Date.now() - S.since) / 1000) }); await loadRate();
  if (done.play && (!S.item || S.item.chat !== done.chat)) party();
}
const saveCluster = () => api("projects/cluster", { id: S.cl.id, setup: { rule: S.cl.rule, size: +S.cl.size, question: S.cl.question, patterns: S.cl.patterns.split("\n") } });
const ACT = {
  view: async (d) => { S.view = d; S.project = S.day = S.edit = S.set = S.qe = S.open = S.fold = S.item = S.chat = null; S.adding = S.showF = false; await loadTab(); window.scrollTo(0, 0); },
  mode: async (d) => { S.view = "home"; S.fine = d === "training"; history.replaceState(null, "", S.fine ? "#finetune" : location.pathname + location.search); await loadTab(); },
  scope: async (d) => { S.scope = d === "all" ? "" : d; S.day = null; await loadTab(); },
  fold: (d) => { S.fold = S.fold === +d ? null : +d; S.set = S.fold; S.qe = S.open = S.confirm = null; },
  signal: async (d) => { const p = S.admin.projects.find((x) => x.id === S.project), id = +d; await api("projects/signals", { id: p.id, ids: p.signals.includes(id) ? p.signals.filter((x) => x !== id) : [...p.signals, id] }); await loadTab(); },
  scenes: () => { S.view = "scen"; S.confirm = S.note = null; window.scrollTo(0, 0); },
  backp: async () => { S.view = "project"; S.confirm = S.note = null; await loadTab(); },
  scenario: async (d) => { const p = S.admin.projects.find((x) => x.id === S.project), name = p.scenario === d ? "" : d; await api("projects/scenario", { id: p.id, name }); if (name) { S.view = "project"; S.note = null; } await loadTab(); },
  addscen: async () => { await api("scenarios", { names: [...S.admin.scenarios, S.scen] }); S.scen = ""; await loadTab(); },
  note: (d) => { S.note = S.note && S.note.name === d ? null : { name: d, text: S.admin.notes[d] || "" }; S.confirm = null; },
  closenote: () => { S.note = null; },
  savenote: async () => { await api("scenarios/describe", S.note); S.note = null; await loadTab(); },
  delscen: async (d) => { await api("scenarios", { names: S.admin.scenarios.filter((x) => x !== d) }); await loadTab(); },
  info: () => { S.info = !S.info; },
  ask: (d) => { S.confirm = d; },
  demo: async (v) => { S.ans.value = v; S.told = await api("demo", { project: S.item.project, card: S.item.card, value: v }); },
  demonext: async () => { S.info = false; if (S.told.ok) await loadRate(); else { S.told = null; S.ans = {}; } },
  mcard: (d) => { S.mc.answer = d; },
  madd: async () => { await saveDemo([...demoCards(S.project), S.mc]); S.mc = null; await loadTab(); },
  mdel: async (d) => { await saveDemo(demoCards(S.project).filter((_, i) => i !== +d)); await loadTab(); },
  mstd: async () => { await saveDemo(null); await loadTab(); },
  moff: async () => { await saveDemo([]); await loadTab(); },
  seal: async () => { await api("step2/open", { chat: S.item.chat }); await loadRate(); },
  pattern: (d) => { S.ans.pattern = d; },
  cnext: async () => {
    const done = S.item;
    await api("step2", { chat: done.chat, first: done.first, last: done.last, ...S.ans, secs: Math.round((Date.now() - S.since) / 1000) }); await loadRate();
    if (done.play && (!S.item || S.item.chat !== done.chat)) party();
  },
  clon: async () => { await api("projects/cluster", { id: S.project, setup: S.admin.clusterDefault }); S.cl = null; await loadTab(); },
  cloff: async () => { await api("projects/cluster", { id: S.project, setup: null }); S.cl = null; await loadTab(); },
  crule: (d) => { S.cl.rule = d; },
  clsave: async () => { await saveCluster(); await loadTab(); },
  clmake: async () => { await saveCluster(); await api("clusters/make", { id: S.project }); await loadTab(); },
  cancel: () => { S.confirm = null; },
  answer: async (v) => { S.ans.codes[asked()[S.q][0]] = v; if (ready1q()) await step1Forward(); },
  next: async () => { await step1Forward(); },
  unsure: () => { S.ans.unsure = !S.ans.unsure; },
  back: async () => {
    S.info = false; S.confirm = null;
    if (S.item && S.q > 0) { S.q -= 1; return; }
    const q = S.item ? `?chat=${S.item.chat}&n=${S.item.n}` : "", p = (await api("previous" + q)).item;
    if (p) draft(p, p.questions.length - 1);
  },
  lock: async () => { await api("lock", {}); await loadRate(); },
  chat: async (d) => { S.chat = (await api("chat?id=" + d)).chat; },
  list: async () => { await loadRate(); },
  help: () => { S.form.help = !S.form.help; },
  invented: () => { S.form.invented = !S.form.invented; },
  add: async () => { await api("chats", { ...S.form, project: S.project }); S.form = NOFORM(); S.adding = false; await loadTab(); },
  play: async () => { const p = S.admin.projects.find((x) => x.id === S.project); await api("projects/play", { id: p.id, on: !p.play }); await loadTab(); },
  train: async () => {
    const p = S.admin.projects.find((x) => x.id === S.project);
    if (p.train && !p.sent) { await api("projects/train", { id: p.id, on: false }); await loadTab(); } else S.training = p.id;
  },
  trainyes: async () => { const p = S.admin.projects.find((x) => x.id === S.project); await api("projects/train", { id: p.id, on: !p.train, consent: !p.train }); S.training = null; await loadTab(); },
  trainno: async () => { S.training = null; },
  addset: async () => { const { id } = await api("sets", { name: S.setName, topic: "signals" }); S.setName = ""; S.fold = S.set = id; await loadTab(); },
  copyset: async (d) => { const { id } = await api("sets", { copy: +d }); S.fold = S.set = id; S.qe = S.open = null; await loadTab(); },
  delset: async (d) => { await api("sets/delete", { id: +d }); await loadTab(); },
  pane: async (d) => { S.pane = d; S.adding = S.showF = false; S.sent = S.qe = S.open = S.confirm = S.fold = S.item = S.chat = null; await loadTab(); },
  qinfo: (d) => { S.open = S.open === d ? null : d; },
  newq: (d) => { S.qe = { set: +d, key: "", name: "", q: "", def: "" }; S.confirm = null; },
  lockq: async (d) => { await api("sets/lock", { key: d, on: !S.admin.locks.includes(d) }); S.qe = null; await loadTab(); },
  part: async (d) => { const p = S.admin.projects.find((x) => x.id === S.project); await api("projects/part", { id: p.id, set: +d, on: p.skip.includes(+d) }); await loadTab(); },
  plock: async () => { const p = S.admin.projects.find((x) => x.id === S.project); await api("projects/lock", { id: p.id, on: !p.locked }); await loadTab(); },
  editq: (d) => { const [sid, key] = d.split(":"), x = S.admin.sets.find((y) => y.id === +sid).questions.find((y) => y[0] === key); S.qe = { set: +sid, key, name: x[2].startsWith(x[1]) ? "" : x[1], q: x[2], def: x[3] }; S.confirm = S.open = null; },
  closeq: () => { S.qe = S.confirm = null; },
  saveq: async () => { await api("sets/question", { ...S.qe, id: S.qe.set }); S.qe = null; await loadTab(); },
  delq: async (d) => { const [sid, key] = d.split(":"); await api("sets/question/delete", { id: +sid, key }); S.qe = null; await loadTab(); },
  find: async () => { S.busy = "Searching…"; render(); try { S.found = (await api("datasets/search?q=" + encodeURIComponent(S.words))).found; } finally { S.busy = ""; } },
  connect: async (d) => { S.busy = "Connecting and preparing…"; render(); try { await api("datasets", { id: d }); await loadTab(); } finally { S.busy = ""; } },
  appsin: async () => { await api("apps", {}); await loadTab(); },
  deldata: async (d) => { await api("datasets/delete", { id: +d }); await loadTab(); },
  addproject: async () => { await api("projects", { name: S.name }); S.name = ""; await loadTab(); },
  invite: async () => {
    const email = S.email.trim(), name = S.pname.trim(), ids = S.view === "project" ? [S.project] : S.chosen;
    for (const id of ids) { const out = await api("invite", { id, email, name }); S.sent = { email, name, link: out.link, mail: out.mail, project: S.admin.projects.find((p) => p.id === id).name }; if (out.link) break; }
    S.email = S.pname = ""; S.chosen = []; await loadTab();
  },
  choose: (d) => { S.chosen = S.chosen.includes(+d) ? S.chosen.filter((x) => x !== +d) : [...S.chosen, +d]; },
  person: (d) => { S.person = S.person === d ? null : d; },
  copytext: async () => { await navigator.clipboard.writeText(inviteText(S.sent)); },
  sentdone: () => { S.sent = null; },
  uninvite: async (d) => { await api("uninvite", { id: S.project !== null && S.view === "project" ? S.project : +S.scope, email: d }); await loadTab(); },
  delproject: async (d) => { await api("projects/delete", { id: +d }); await loadTab(); },
  project: async (d) => { S.view = "project"; S.project = +d; S.f = NOFILTER(); S.showF = S.adding = false; S.pane = "scenario"; S.open = S.qe = S.fold = S.item = S.chat = S.edit = S.sent = null; S.email = ""; await loadTab(); window.scrollTo(0, 0); },
  filters: () => { S.showF = !S.showF; },
  clear: () => { S.f = NOFILTER(); },
  adding: () => { S.adding = !S.adding; },
  filing: (d) => { S.filing = S.filing === +d ? null : +d; },
  file: async (d) => { const [cid, pid] = d.split(":").map(Number); await fileChat(cid, pid); },
  tmadd: async (d) => {
    const email = (S.tmemail || "").trim(), name = (S.tmname || "").trim(), p = S.admin.projects.find((x) => x.id === S.project);
    const out = await api("team/add", { id: S.project, email, name, role: d });
    S.sent = { email, name, link: out.link, project: p.name }; S.tmemail = S.tmname = ""; await loadTab();
  },
  tmrole: async (d) => { const i = d.indexOf(":"); await api("team/role", { id: S.project, email: d.slice(i + 1), role: d.slice(0, i) }); await loadTab(); },
  tmdel: async (d) => { await api("team/remove", { id: S.project, email: d }); await loadTab(); },
  ntadd: async () => { await api("note", { project: S.project, text: S.ntext }); S.ntext = ""; await loadTab(); },
  ntshare: async (d) => { const n = S.admin.projects.find((x) => x.id === S.project).team.notes.find((x) => x.id === +d); await api("note/share", { project: S.project, id: +d, on: !n.shared }); await loadTab(); },
  ntdel: async (d) => { await api("note/delete", { project: S.project, id: +d }); await loadTab(); },
  pickinv: async () => {
    const f = S.dropped;
    if (/\.(txt|csv)$/i.test(f.name) && /^\s*(d\d+\s+)?(\d{1,2}:\d\d\s+)?[A-Z]{1,6}\d{0,2}(\s+[>#]\d+)*\s*:/.test(await f.text())) { S.dropped = null; S.adding = true; S.form.text = await f.text(); S.form.title = f.name.replace(/\.[^.]*$/, "").slice(0, 60); }
    else await bring(false);
  },
  pickreal: async () => { await bring(true); },
  pickno: () => { S.dropped = null; },
  about: (d) => { S.about = S.about === d ? null : d; },
  newlink: async (d) => { const out = await api("raters/link", { email: d }); const x = S.people.find((p) => p.email === d); S.sent = { email: d, name: x.name, link: out.link, project: "Felixa Research Lab" }; await loadTab(); },
  unsent: async (d) => { await navigator.clipboard.writeText(S.people.find((p) => p.email === d).unsent); S.copied = d; },
  oldoff: async (d) => { await api("api/teach/raters/remove", { email: d }, true); await loadTab(); },
  testmail: async () => { const d = await api("api/teach/mail/test", {}, true); S.mailed = `Test e-mail to ${d.to}: ${d.master === "sent" ? "sent" : "not sent"}`; },
  workerkey: async () => { const d = await api("api/teach/worker-key", undefined, true); await navigator.clipboard.writeText(d.key); S.keyed = true; },
  fkind: (d) => { S.f.kind = d === "all" ? "" : d; },
  kind: (d) => { S.form.kind = d; },
  ekind: (d) => { S.edit.kind = d; },
  edit: (d) => { S.edit = S.edit && S.edit.id === +d ? null : { ...S.admin.chats.find((c) => c.id === +d) }; },
  save: async () => { await api("chats/labels", S.edit); S.edit = null; await loadTab(); },
  month: (d) => { S.month = new Date(S.month.getFullYear(), S.month.getMonth() + +d, 1); S.day = null; },
  day: (d) => { S.day = S.day === d ? null : d; },
  practice: async () => { await api("chats/practice", {}); await loadTab(); },
  del: async (d) => { await api("chats/delete", { id: +d }); await loadTab(); },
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
  if (t.id === "tmname") S.tmname = t.value;
  if (t.id === "tmemail") S.tmemail = t.value;
  if (t.id === "ntext") S.ntext = t.value;
  if (t.id === "mt") S.mc.text = t.value;
  if (t.id === "mk") S.mc.key = t.value;
  if (t.id === "mw") S.mc.why = t.value;
  if (t.id === "chatq") { S.cq = t.value; $("#chatbox").innerHTML = chatBox(); }
  if (t.id === "cnote") { S.ans.note = t.value; go("cnext", readyCl()); }
  if (t.id === "csize") S.cl.size = t.value;
  if (t.id === "cq") S.cl.question = t.value;
  if (t.id === "cp") S.cl.patterns = t.value;
  if (t.id === "note") { S.ans.note = t.value; go("next", ready1q()); }
  if (["title", "day", "env"].includes(t.id)) S.form[t.id] = t.value;
  if (t.id === "name") { S.name = t.value; go("addproject", t.value.trim()); }
  if (t.id === "pname") S.pname = t.value;
  if (t.id === "email") { S.email = t.value; go("invite", canAdd()); }
  if (t.id === "sn") S.note.text = t.value;
  if (t.id === "scen") { S.scen = t.value; go("addscen", t.value.trim()); }
  if (t.id === "words") { S.words = t.value; go("find", t.value.trim()); }
  if (t.id === "setname") { S.setName = t.value; go("addset", t.value.trim()); }
  if (t.id === "qq") { S.qe.q = t.value; go("saveq", t.value.trim()); }
  if (t.id === "qd") S.qe.def = t.value;
  if (t.id === "qn") S.qe.name = t.value;
  if (t.id === "eday") S.edit.day = t.value;
  if (t.id === "eenv") S.edit.env = t.value;
  if (t.id === "eproject") S.edit.project = +t.value;
  if (t.id.startsWith("f_")) { S.f[t.id.slice(2)] = t.value; const chats = shownChats(); $("#list").innerHTML = chats.map((c) => chatRow(c)).join(""); $("#sum").textContent = sumOf(chats); }
  if (t.id === "text") { S.form.text = t.value; go("add", S.form.invented && t.value.trim()); }
}

async function fileChat(cid, pid) {
  const c = S.admin.chats.find((x) => x.id === cid);
  S.filing = null;
  if (c.project !== pid) { await api("chats/labels", { ...c, project: pid }); await loadTab(); }
}
/* Swipe a row left for its trash; drag it by the dots to move it. */
async function reorder(name, ids) {
  if (name === "projects") await api("order", { list: "projects", ids: ids.map(Number) });
  else if (name === "sets") await api("order", { list: "sets", ids: ids.map(Number) });
  else if (name === "scenarios") await api("scenarios", { names: ids });
  else await api("sets/order", { id: +name.slice(2), keys: ids });
}
function gestures(app) {
  let g = null;
  const itemsOf = (box) => [...box.children].filter((x) => x.dataset.id !== undefined);
  app.addEventListener("pointerdown", (e) => {
    const grip = e.target.closest(".grip");
    if (grip) {
      const box = grip.closest("[data-list]"); if (!box) return;
      const item = [...box.children].find((x) => x.contains(grip));
      g = { drag: item, box, x: e.clientX, y: e.clientY, over: null }; item.classList.add("lifted"); grip.setPointerCapture(e.pointerId); e.preventDefault(); return;
    }
    const face = e.target.closest(".face.slides");
    if (face && !e.target.closest("select,input")) g = { face, x: e.clientX, y: e.clientY };
  });
  app.addEventListener("pointermove", (e) => {
    if (!g) return;
    if (g.drag && g.box.dataset.list === "chats") {          // a chat is carried onto a project tile
      g.drag.style.transform = `translate(${e.clientX - g.x}px, ${e.clientY - g.y}px)`;
      const over = document.elementsFromPoint(e.clientX, e.clientY).find((x) => x.dataset.drop !== undefined) || null;
      if (g.over !== over) { g.over?.classList.remove("over"); over?.classList.add("over"); g.over = over; }
      return;
    }
    if (g.drag) {
      const after = itemsOf(g.box).find((x) => x !== g.drag && e.clientY < x.getBoundingClientRect().top + x.getBoundingClientRect().height / 2);
      if (after) g.box.insertBefore(g.drag, after); else g.box.appendChild(g.drag);
      return;
    }
    const dx = e.clientX - g.x;
    if (Math.abs(dx) > 30 && Math.abs(dx) > Math.abs(e.clientY - g.y)) { g.face.parentElement.classList.toggle("swiped", dx < 0); g.swiped = true; }
  });
  const end = async () => {
    const done = g; g = null;
    if (!done) return;
    if (done.swiped) { const stop = (ev) => { ev.stopPropagation(); ev.preventDefault(); }; app.addEventListener("click", stop, { capture: true, once: true }); setTimeout(() => app.removeEventListener("click", stop, { capture: true }), 60); }
    if (!done.drag) return;
    done.drag.classList.remove("lifted");
    S.err = "";
    if (done.box.dataset.list === "chats") {
      done.drag.style.transform = "";
      done.over?.classList.remove("over");
      if (done.over) { try { await fileChat(+done.drag.dataset.id, +done.over.dataset.drop); } catch (e) { S.err = e.message; } render(); }
      return;
    }
    try { await reorder(done.box.dataset.list, itemsOf(done.box).map((x) => x.dataset.id)); await loadTab(); } catch (e) { S.err = e.message; }
    render();
  };
  const box = (e) => e.dataTransfer && [...e.dataTransfer.types].includes("Files") && app.querySelector(".addbox");
  const lit = (on) => app.querySelector(".addbox")?.classList.toggle("over", on);
  app.addEventListener("dragover", (e) => { if (box(e)) { e.preventDefault(); lit(true); } });
  app.addEventListener("dragleave", (e) => { if (!app.contains(e.relatedTarget)) lit(false); });
  app.addEventListener("drop", (e) => { if (!box(e)) return; e.preventDefault(); S.dropped = e.dataTransfer.files[0]; S.added = ""; S.adding = false; render(); });
  app.addEventListener("pointerup", end);
  app.addEventListener("pointercancel", end);
}
function start() {
  try { const t = localStorage.getItem("teach_theme"); if (t === "dark" || t === "light") document.documentElement.setAttribute("data-theme", t); } catch (e) { /* follows the system */ }
  const app = $("#app");
  app.addEventListener("click", (e) => { const el = e.target.closest("[data-act]"); if (el && !el.disabled) run(el); });
  app.addEventListener("input", onInput);
  addEventListener("hashchange", () => location.reload());
  app.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.id === "words") document.querySelector('[data-act="find"]').click(); });
  app.addEventListener("change", (e) => {
    const again = (work) => work.then(loadTab).then(render).catch((x) => { S.err = x.message; render(); });
    if (e.target.classList.contains("crange")) { again(api("clusters/chat", { chat: +e.target.dataset.chat, ranges: e.target.value })); return; }
    if (e.target.id === "file2" && e.target.files[0]) { S.dropped = e.target.files[0]; S.added = ""; S.adding = false; render(); return; }
    const file = (e.target.id === "file") && e.target.files[0];
    if (file) file.text().then((text) => { S.form.text = text; S.form.title ||= file.name.replace(/\.[^.]*$/, ""); S.adding = true; render(); });
  });
  gestures(app);
  api("state").then((st) => { S.st = st; return loadTab(); }).catch((e) => { S.err = e.message; S.st = S.st || { owner: false, total: 0, done: 0, unlocked: 0, chats: [], limits: {} }; }).then(render);
}
if (typeof document !== "undefined") start();
