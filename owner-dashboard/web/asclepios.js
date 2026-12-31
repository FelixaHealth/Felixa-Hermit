/* Asclepios practice: one message at a time, later messages hidden. After the lock each chat shows its marks. The owner also adds chats, invites raters, sets limits and reads agreement. */
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/* One question at a time: every message gets the same ten, worded as in the study codebook. The definitions of tension and de-escalation are the approved wording. */

const ANS = [["y", "Yes"], ["n", "No"], ["c", "?", "Cannot tell"]];
const YESNO = ANS.slice(0, 2);
const LIMIT_NAMES = { reply: "Messages to reply", outsider: "Messages after an outsider", calm: "Calm messages per stage", silence: "Hours of silence ending an exchange", followed: "Messages for what followed", context: "Earlier messages shown" };
const NAMES = Object.assign({}, { repair: "Repair", resp: "Response", later: "Calming after", restored: "Cooperation back" });
const VAL = { y: "Yes", n: "No", c: "?", unresolved: "Unresolved" };
const PATHS = { search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM16 16l4 4", list: "M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01", edit: "M4 20h4L19 9l-4-4L4 16z", up: "M5 15l7-7 7 7", down: "M5 9l7 7 7-7", copy: "M9 9h11v11H9zM5 15V4h11", flame: "M12 3c1 4 6 6 6 11a6 6 0 0 1-12 0c0-3 2-4 3-6 1 2 2 2 3 1 1-2 0-4 0-6z", back: "M15 5l-7 7 7 7", next: "M9 5l7 7-7 7", check: "M5 12.500l4.500 4.500L19 7.500", close: "M6 6l12 12M18 6L6 18", calendar: "M5 6h14v14H5zM5 10h14M9 3v5M15 3v5", filter: "M4 6h16M7 12h10M10 18h4", file: "M12 16V4M7 9l5-5 5 5M5 20h14", mail: "M4 6h16v12H4zM4 7l8 6 8-6", send: "M4 12l16-8-6 16-3-7z", trash: "M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13", minus: "M5 12h14", plus: "M12 5v14M5 12h14", lock: "M6 11h12v9H6zM8.500 11V8a3.500 3.500 0 0 1 7 0v3" };
const icon = (n) => `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${PATHS[n]}"/></svg>`;
const btn = (act, label, o = {}) => `<button type="button" class="b${o.on ? " on" : ""}${o.ready ? " ready" : ""}" data-act="${act}"${o.d === undefined || o.d === "" ? "" : ` data-d="${esc(String(o.d))}"`}${o.title ? ` title="${esc(o.title)}" aria-label="${esc(o.title)}"` : ""}${o.on === undefined ? "" : ` aria-pressed="${o.on}"`}${o.off ? " disabled" : ""}>${label}</button>`;

const NOFILTER = () => ({ kind: "", env: "", d0: "", d1: "", t0: "", t1: "", n0: "", n1: "", m0: "", m1: "", s0: "", s1: "" });
const NOFORM = () => ({ title: "", text: "", day: "", kind: "text", env: "", invented: false, help: false });
const TOPICS = ["escalation", "empathy", "signals", "patterns", "other"];
const cap = (s) => s[0].toUpperCase() + s.slice(1);
const topicSelect = (id, v) => `<select id="${id}" aria-label="Topic">${TOPICS.map((t) => `<option value="${t}"${t === v ? " selected" : ""}>${cap(t)}</option>`).join("")}</select>`;
const S = { pane: "files", fine: typeof location !== "undefined" && location.hash === "#finetune", words: "", found: null, busy: "", set: null, qe: null, open: null, setName: "", setTopic: "escalation", training: null, rspace: "", inviting: false, email: "", sent: null, topic: "escalation", project: null, edit: null, f: NOFILTER(), showF: false, adding: false, name: "", cal: null, month: null, day: null, since: 0, st: null, tab: "rate", item: null, ans: null, chat: null, q: 0, info: false, confirm: null, admin: null, res: null, pick: [null, null], form: NOFORM(), err: "" };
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
  S.item = item; S.q = q; S.info = false; S.since = Date.now();
  const a = item && item.answer;
  S.ans = item ? { codes: a ? { ...a.codes } : {}, note: a ? a.note : "", unsure: a ? a.unsure : false } : null;
}
async function loadRate() {
  S.st = await api("state"); S.chat = null; S.confirm = null;
  draft(S.st.done < S.st.total ? (await api("next")).item : null);
}
async function loadTab() {
  if (S.fine) { S.admin = await api("admin"); S.confirm = null; return; }
  if (S.tab === "rate") return loadRate();
  S.admin = await api("admin"); S.confirm = null;
  if (S.tab === "calendar") S.cal = (await api("calendar")).sittings;
  if (S.tab === "results") {
    const rated = S.admin.people.filter((p) => p.rated).map((p) => p.rater_id);
    if (!rated.includes(S.pick[0])) S.pick[0] = rated[0] || null;
    if (!rated.includes(S.pick[1]) || S.pick[1] === S.pick[0]) S.pick[1] = rated.find((x) => x !== S.pick[0]) || null;
    S.res = S.pick[0] && S.pick[1] ? await api(`results?a=${S.pick[0]}&b=${S.pick[1]}&space=${S.rspace}`) : null;
  }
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
/* The question in front of the rater: its definition behind the "i", the choices, the reason, then back and next. */
function askHTML(q, def, opts, value, o) {
  return `<div class="stack ask"><div class="row"><span class="qt">${q}</span>${btn("info", "i", { title: "What counts", on: S.info })}</div>${S.info ? `<p class="def">${esc(def)}</p>` : ""}
  <div class="ans">${opts.map(([v, l, t]) => btn("answer", l, { d: v, on: value === v, title: t })).join("")}</div>
  <div class="row">${btn("unsure", "Not sure", { on: o.unsure })}<input type="text" id="note" maxlength="400" placeholder="Which words? Why?" value="${esc(o.note)}"></div>
  <div class="row bar">${btn("back", icon("back"), { title: "Back", off: o.first })}${btn("next", icon("next"), { title: "Next", ready: o.ready, off: !o.ready })}</div></div>`;
}
const ready1q = () => { const v = S.ans.codes[asked()[S.q][0]]; return !!v && (!(S.ans.unsure || v === "c") || !!S.ans.note.trim()) && (S.q < asked().length - 1 || !!ready1()); };
function step1HTML() {
  const it = S.item, mc = many(it.messages), [k, , q, def] = asked()[S.q];
  return `${playHTML(it.play)}<div class="row bar"><span class="meta">message ${Math.min(S.st.done + 1, S.st.total)} / ${S.st.total} · question ${S.q + 1} / ${asked().length}</span></div>
  <div class="stack">${it.messages.map((m) => `<div class="row line${m.n === it.n ? " now" : ""}">${msgText(m, mc)}</div>`).join("")}</div>
  ${askHTML(q, def, ANS, S.ans.codes[k], { unsure: S.ans.unsure, note: S.ans.note, first: !S.q && !S.st.unlocked, ready: ready1q() })}`;
}
function lockHTML() {
  return `<div class="row bar"><span class="meta">${S.st.done} / ${S.st.total}</span></div>
  <div class="row line">${btn("back", icon("back"), { title: "Back" })}<span class="grow">${S.confirm === "lock" ? "Answers stay as they are." : ""}</span>${S.confirm === "lock" ? btn("lock", icon("check"), { title: "Lock", ready: true }) + btn("cancel", icon("close"), { title: "Cancel" }) : btn("ask", icon("lock") + " Lock answers", { d: "lock", ready: true })}</div>`;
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
const rateHTML = () => (S.chat ? chatHTML() : S.item ? step1HTML() : S.st.unlocked ? lockHTML() : `<div class="stack">${waitingHTML()}${S.st.total || !(S.st.waiting || []).length ? listHTML() : ""}</div>`);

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
function chatRow(c) {
  const meta = [c.day, c.start, c.kind === "voice" ? "Voice" : "Text", c.env, c.n + " msg", c.minutes === null ? "" : c.minutes + " min", c.speakers + " speakers"].filter(Boolean).join(" · ");
  const e = S.edit && S.edit.id === c.id ? S.edit : null;
  const del = S.confirm === "del" + c.id ? `<span class="meta">Delete with its answers?</span>${btn("del", icon("check"), { d: c.id, title: "Delete" })}${btn("cancel", icon("close"), { title: "Cancel" })}` : btn("ask", icon("trash"), { d: "del" + c.id, title: "Delete" });
  return `<div class="row line"><button type="button" class="open grow" data-act="edit" data-d="${c.id}" title="Labels"><b>${esc(c.title)}</b><span class="sub">${esc(meta)}</span></button>${del}</div>${e ? `<div class="row">${field("eday", e.day, { type: "date", label: "Date" })}${kindBtns("ekind", e.kind)}</div>
  <div class="row">${field("eenv", e.env, { label: "Environment", ph: "Environment", list: "envs" })}<select id="eproject" aria-label="Project">${[{ id: 0, name: "No project" }, ...S.admin.projects].map((p) => `<option value="${p.id}"${p.id === e.project ? " selected" : ""}>${esc(p.name)}</option>`).join("")}</select>${btn("save", icon("check"), { title: "Save", ready: true })}</div>` : ""}`;
}
function projectsHTML() {
  if (S.project !== null) return projectHTML();
  const count = (id) => S.admin.chats.filter((c) => c.project === id);
  const rows = [...S.admin.projects.filter((p) => p.kind !== "finetune"), ...(count(0).length ? [{ id: 0, name: "No project" }] : [])];
  return `<div class="stack">${rows.map((p) => `<div class="row line"><span class="grow">${esc(p.name)}</span><span class="meta">${p.topic ? cap(p.topic) + " · " : ""}${sumOf(count(p.id))}</span>${p.id && !count(p.id).length && !p.raters.length ? btn("delproject", icon("trash"), { d: p.id, title: "Delete" }) : ""}${btn("project", icon("next"), { d: p.id, title: "Open" })}</div>`).join("")}
  <div class="row">${field("name", S.name, { label: "Project name", ph: "New project" })}${topicSelect("topic", S.topic)}${btn("addproject", icon("plus"), { title: "Create", off: !S.name.trim(), ready: !!S.name.trim() })}</div>
  ${S.admin.chats.length ? "" : `<div class="row">${btn("practice", "Add practice chats")}</div>`}</div>`;
}
const setSelect = (p) => `<select id="qsel" aria-label="Question set"${p.started ? ' disabled title="Fixed once rating starts"' : ""}>${p.qset < 0 ? `<option value="-1" selected>${cap(p.topic)} · no questions</option>` : ""}${S.admin.sets.filter((x) => x.questions.length || x.id === p.qset).map((x) => `<option value="${x.id}"${x.id === p.qset ? " selected" : ""}>${cap(x.topic)} · ${esc(x.name)}</option>`).join("")}</select>`;
/* The library: sets of questions, one row each; a set opens to one row a question. */
function setsHTML() {
  const set = S.admin.sets.find((x) => x.id === S.set);
  if (set) return setHTML(set);
  const used = new Set(S.admin.projects.map((p) => p.qset));
  const rows = S.admin.sets.map((x) => `<div class="row line"><span class="grow">${esc(x.name)}</span><span class="meta">${cap(x.topic)} · ${x.questions.length}</span>${S.confirm === "set" + x.id
    ? `${btn("delset", icon("check"), { d: x.id, title: "Delete" })}${btn("cancel", icon("close"), { title: "Keep" })}`
    : `${btn("copyset", icon("copy"), { d: x.id, title: "Copy" })}${x.protected || used.has(x.id) ? "" : btn("ask", icon("trash"), { d: "set" + x.id, title: "Delete" })}${btn("openset", icon("next"), { d: x.id, title: "Open" })}`}</div>`).join("");
  return `<div class="stack">${rows}<div class="row">${field("setname", S.setName, { label: "Set name", ph: "New set" })}${topicSelect("settopic", S.setTopic)}${btn("addset", icon("plus"), { title: "Create", off: !S.setName.trim(), ready: !!S.setName.trim() })}</div></div>`;
}
function setHTML(set, inside) {
  const e = S.qe, form = () => `<div class="stack line"><input type="text" id="qq" maxlength="200" value="${esc(e.q)}" placeholder="Question" aria-label="Question">
    <textarea id="qd" maxlength="600" placeholder="Explanation" aria-label="Explanation">${esc(e.def)}</textarea>
    <div class="row">${e.key ? `${btn("moveq", icon("up"), { d: "-1", title: "Move up" })}${btn("moveq", icon("down"), { d: "1", title: "Move down" })}${S.confirm === "q" ? `${btn("delq", icon("check"), { title: "Delete" })}${btn("cancel", icon("close"), { title: "Keep" })}` : btn("ask", icon("trash"), { d: "q", title: "Delete" })}` : ""}<span class="grow"></span>${btn("closeq", "Cancel")}${btn("saveq", icon("check"), { title: "Save", off: !e.q.trim(), ready: !!e.q.trim() })}</div></div>`;
  const rows = set.questions.map(([k, , q, def], i) => (e && e.key === k ? form() : `<div class="row line"><span class="num">${i + 1}</span><span class="grow">${esc(q)}</span>${def ? btn("qinfo", "i", { d: k, title: "What counts", on: S.open === k }) : ""}${set.protected ? "" : btn("editq", icon("edit"), { d: k, title: "Edit" })}</div>${S.open === k ? `<p class="def">${esc(def)}</p>` : ""}`)).join("");
  const act = set.protected ? btn(inside ? "copyuse" : "copyset", "Copy to change", { d: set.id }) : e && !e.key ? "" : btn("newq", "Add question", { off: set.questions.length >= 30 });
  return `<div class="stack">${inside ? (act ? `<div class="row bar">${act}</div>` : "") : `<div class="row bar">${btn("closeset", icon("back"), { title: "Back" })}<b class="grow cut">${esc(set.name)}</b>${act}</div>`}
  ${rows}${e && !e.key ? form() : ""}</div>`;
}
/* Fine-tune: search the library, connect what the licence allows, and open a connected set like any project. */
function fineHTML() {
  if (S.project !== null) return projectHTML();
  const sets = S.admin.projects.filter((p) => p.kind === "finetune");
  const mine = sets.map((p) => `<div class="row line"><span class="grow">${esc(p.name)}</span><span class="meta">${esc(p.licence)} · ${sumOf(S.admin.chats.filter((c) => c.project === p.id))}</span>${S.confirm === "ds" + p.id
    ? `${btn("deldata", icon("check"), { d: p.id, title: "Disconnect" })}${btn("cancel", icon("close"), { title: "Keep" })}`
    : `${btn("ask", icon("trash"), { d: "ds" + p.id, title: "Disconnect" })}${btn("project", icon("next"), { d: p.id, title: "Open" })}`}</div>`).join("");
  const have = new Set(sets.map((p) => p.source));
  const found = (S.found || []).map((x) => `<div class="row line"><span class="grow word">${esc(x.id)}</span><span class="meta">${esc(x.licence || "no licence")}</span>${have.has(x.id) ? `<span class="tag">${icon("check")}</span>` : x.open ? btn("connect", icon("plus"), { d: x.id, title: "Connect", off: !!S.busy }) : `<span class="tag" title="The licence does not allow training a product model">${icon("lock")}</span>`}</div>`).join("");
  return `<div class="stack">${mine}<div class="row">${field("words", S.words, { label: "Search datasets", ph: "Search datasets" })}${btn("find", icon("search"), { title: "Search", off: !S.words.trim() || !!S.busy, ready: !!S.words.trim() })}</div>
  ${S.busy ? `<p class="meta" role="status">${S.busy}</p>` : S.found && !S.found.length ? `<p class="meta">Nothing found</p>` : found}</div>`;
}
function peopleHTML(space) {
  const sent = S.sent && (S.sent.link ? `<div class="row"><span class="meta">E-mail not sent. Pass on this link:</span><input type="text" readonly value="${esc(S.sent.link)}" aria-label="Invitation link"></div>` : `<p class="meta">Invitation sent</p>`);
  const inLab = space.sent ? `${space.sent} in Training Lab` : "";
  const train = S.training === space.id ? `<span class="grow">${space.train ? `Remove ${space.sent} from Training Lab?` : space.kind === "finetune" ? "Licence checked?" : "Everyone consented?"}</span>${btn("trainyes", icon("check"), { title: space.train ? "Remove" : "Confirm" })}${btn("trainno", icon("close"), { title: "Cancel" })}`
    : `<span class="lbl">Training</span>${btn("train", space.train ? "On" : "Off", { on: space.train, title: space.train ? "Switch off" : "Switch on" })}<span class="lbl">Play</span>${btn("play", space.play ? "On" : "Off", { on: space.play, off: space.started, title: space.started ? "Fixed once rating starts" : space.play ? "Switch off" : "Switch on" })}<span class="meta grow">${inLab}</span>`;
  return `<div class="row line">${train}</div>
  <div class="row parts">${[["people", "People", space.raters.length], ["files", "Files", S.admin.chats.filter((c) => c.project === space.id).length], ["qs", "Questions", space.questions]].map(([k, l, n]) => btn("pane", `${l} · ${n}`, { d: k, on: S.pane === k })).join("")}</div>
  ${S.pane === "people" ? `<div class="row">${field("email", S.email, { type: "email", label: "E-mail to invite", ph: "Rater's e-mail" })}${btn("invite", "Invite", { ready: S.email.includes("@"), off: !S.email.includes("@") })}</div>${sent || ""}
  ${space.raters.map((e) => `<div class="row line"><span class="grow meta">${esc(e)}</span>${btn("uninvite", icon("close"), { d: e, title: "Remove access" })}</div>`).join("")}` : ""}
  ${S.pane === "qs" ? questionsHTML(space) : ""}`;
}
/* The questions this project asks. Once rating starts they are shown as they are asked; before that the owner picks a set and changes it here. */
function questionsHTML(space) {
  const pick = `<div class="row">${setSelect(space)}</div>`;
  if (space.started) return pick + space.asked.map(([k, , q, def], i) => `<div class="row line"><span class="num">${i + 1}</span><span class="grow">${esc(q)}</span>${def ? btn("qinfo", "i", { d: k, title: "What counts", on: S.open === k }) : ""}</div>${S.open === k ? `<p class="def">${esc(def)}</p>` : ""}`).join("");
  const set = S.admin.sets.find((x) => x.id === space.qset);
  return pick + (set ? setHTML(set, true) : "");
}
function projectHTML() {
  const f = S.form, space = S.admin.projects.find((p) => p.id === S.project), name = space ? space.name : "No project", list = shownChats(), used = Object.values(S.f).some((v) => v !== "");
  const filters = `<div class="row">${kindBtns("fkind", S.f.kind, true)}${field("f_env", S.f.env, { label: "Environment", ph: "Environment", list: "envs" })}</div>
  ${RANGES.map(([k, l, type]) => `<div class="row"><span class="lbl">${l}</span>${field("f_" + k + "0", S.f[k + "0"], { type, label: l + " from" })}<span class="meta">–</span>${field("f_" + k + "1", S.f[k + "1"], { type, label: l + " to" })}</div>`).join("")}`;
  const add = `<div class="row">${field("title", f.title, { label: "Title", ph: "Title" })}<label class="b" title="Upload a file">Upload file<input type="file" id="file" accept=".txt,.csv,text/plain" hidden></label>${btn("help", "i", { title: "How to write a chat", on: f.help })}</div>
  <div class="row"><span class="lbl">Date</span>${field("day", f.day, { type: "date", label: "Date" })}${kindBtns("kind", f.kind)}</div>
  <div class="row">${field("env", f.env, { label: "Environment", ph: "Environment", list: "envs" })}</div>
  ${f.help ? '<p class="def">One message a line: 14:05 P1: words. Add &gt;3 for a direct reply to message 3, #2 for a second conversation, d2 for day two. People appear as codes. Voice is added as written-out text.</p>' : ""}
  <textarea id="text" placeholder="09:02 P1: …" aria-label="Messages">${esc(f.text)}</textarea>
  <div class="row bar">${btn("invented", "Invented chat", { on: f.invented })}${btn("add", "Add chat", { ready: f.invented && !!f.text.trim(), off: !(f.invented && f.text.trim()) })}</div>`;
  const files = !space || S.pane === "files";
  return `<div class="stack">${envList()}<div class="row">${btn("projects", icon("back"), { title: "Projects" })}<b class="grow cut">${esc(name)}</b>${space ? "" : `<span class="meta" id="sum">${sumOf(list)}</span>`}${files ? btn("filters", icon("filter"), { title: "Filter", on: S.showF || used }) : ""}${files && used ? btn("clear", icon("close"), { title: "Clear filter" }) : ""}</div>
  ${space ? peopleHTML(space) : ""}
  ${files ? `${space ? `<div class="row">${btn("adding", "Add a chat", { on: S.adding })}<span class="meta grow" id="sum">${used ? sumOf(list) : ""}</span></div>` : ""}${S.showF ? filters : ""}${S.adding ? add : ""}<div class="stack" id="list">${list.map(chatRow).join("")}</div>` : ""}</div>`;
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
const spaceSelect = () => `<div class="row"><span class="lbl">Project</span><select id="rspace" aria-label="Project">${[{ id: "", name: "All projects" }, ...S.admin.projects].map((p) => `<option value="${p.id}"${String(p.id) === S.rspace ? " selected" : ""}>${esc(p.name)}</option>`).join("")}</select></div>`;
function resultsHTML() {
  const rated = S.admin.people.filter((p) => p.rated);
  if (rated.length < 2) return `<div class="stack">${spaceSelect()}<p class="meta">Results need two raters.</p></div>`;
  const [a, b] = S.pick, pick = [0, 1].map((i) => `<div class="row wrap">${rated.map((p) => btn("pick", p.rater_id, { d: i + ":" + p.rater_id, on: S.pick[i] === p.rater_id })).join("")}</div>`).join(""), r = S.res;
  if (!r) return spaceSelect() + pick;
  const codes = Object.entries(r.codes).filter(([, v]) => v.n);
  return `<div class="stack">${spaceSelect()}${pick}
  <table><tr><th>Code</th><th>n</th><th>Agree</th><th>κ</th></tr>${codes.map(([k, v]) => `<tr><td>${esc(NAMES[k] || r.labels[k])}</td><td>${v.n}</td><td>${v.pct}%</td><td>${v.kappa ?? "–"}</td></tr>`).join("")}</table>
  <table><tr><th>Mark</th><th>Same message</th><th>Only one</th><th title="${b} minus ${a}, in messages">Apart</th></tr>${Object.entries(r.marks).map(([k, v]) => `<tr><td>${k}</td><td>${v.same} / ${v.n}</td><td>${v.one}</td><td>${v.offsets.map((o) => (o > 0 ? "+" : "") + o).join(", ") || "–"}</td></tr>`).join("")}</table>
  <div class="row bar"><b class="grow">After discussion</b><span class="meta">${r.open} open · ${r.unresolved} unresolved</span></div>
  ${r.diffs.map((d, i) => `<div class="row wrap line"><span class="full"><b>${esc(NAMES[d.code] || r.labels[d.code] || d.code)}</b> <span class="meta">${esc(d.title)}${d.n ? " · " + d.n : ""}</span> ${esc(d.text)}</span>${[["a", a], ["b", b]].map(([side, id]) => btn("agree", `${id.replace("RTR-", "R")}: ${VAL[d[side]] ?? (d[side] === null ? "–" : d[side])}`, { d: i + ":" + side, on: d.agreed === String(d[side]) })).join("")}${btn("agree", "Unresolved", { d: i + ":u", on: d.agreed === "unresolved" })}</div>`).join("")}</div>`;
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

const TABS = [["rate", "Rate"], ["projects", "Projects"], ["sets", "Questions"], ["limits", "Limits"], ["results", "Results"], ["calendar", icon("calendar"), "Calendar"]];
let shown = "";
function render() {
  const body = !S.st ? "" : S.fine ? (S.admin ? fineHTML() : "") : S.tab === "rate" ? rateHTML() : !S.admin ? "" : { projects: projectsHTML, sets: setsHTML, calendar: calendarHTML, limits: limitsHTML, results: resultsHTML }[S.tab]();
  const y = window.scrollY;
  $("#app").innerHTML = `<h1>${S.fine ? "Fine-tune" : "Research Lab"}</h1><main class="stack">${S.st && S.st.owner && !S.fine ? `<nav class="row tabs">${TABS.map(([k, l, t]) => btn("tab", l, { d: k, on: S.tab === k, title: t })).join("")}</nav>` : ""}${S.err ? `<p class="err" role="alert">${esc(S.err)}</p>` : ""}${body}</main>`;
  window.scrollTo(0, y);
  /* A new question is brought into view; opening the "i" or typing leaves the page where it is. */
  const here = S.tab !== "rate" ? "" : S.item ? `${S.item.chat}:${S.item.n}:${S.q}` : "";
  if (here !== shown) { shown = here; const a = $(".ask"); if (a) a.scrollIntoView({ block: "nearest" }); }
}

/* ---------- actions ---------- */
async function step1Forward() {
  S.info = false;
  if (S.q < asked().length - 1) { S.q += 1; return; }
  await api("step1", { chat: S.item.chat, n: S.item.n, ...S.ans, secs: Math.round((Date.now() - S.since) / 1000) }); await loadRate();
}
const ACT = {
  tab: async (d) => { S.tab = d; S.admin = null; S.project = S.day = S.edit = S.set = S.qe = S.open = null; await loadTab(); },
  info: () => { S.info = !S.info; },
  ask: (d) => { S.confirm = d; },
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
  openset: (d) => { S.set = +d; S.qe = S.open = null; },
  closeset: () => { S.set = S.qe = S.open = S.confirm = null; },
  addset: async () => { await api("sets", { name: S.setName, topic: S.setTopic }); S.setName = ""; await loadTab(); },
  copyset: async (d) => { await api("sets", { copy: +d }); S.set = S.qe = S.open = null; await loadTab(); },
  delset: async (d) => { await api("sets/delete", { id: +d }); await loadTab(); },
  pane: (d) => { S.pane = d; S.adding = S.showF = false; S.sent = S.qe = S.open = S.confirm = null; S.set = d === "qs" ? S.admin.projects.find((p) => p.id === S.project).qset : null; },
  copyuse: async (d) => { const { id } = await api("sets", { copy: +d }); await api("projects/set", { id: S.project, set: id }); S.set = id; await loadTab(); },
  qinfo: (d) => { S.open = S.open === d ? null : d; },
  newq: () => { S.qe = { key: "", q: "", def: "" }; S.confirm = null; },
  editq: (d) => { const x = S.admin.sets.find((y) => y.id === S.set).questions.find((y) => y[0] === d); S.qe = { key: d, q: x[2], def: x[3] }; S.confirm = S.open = null; },
  closeq: () => { S.qe = S.confirm = null; },
  saveq: async () => { await api("sets/question", { id: S.set, ...S.qe }); S.qe = null; await loadTab(); },
  moveq: async (d) => { await api("sets/move", { id: S.set, key: S.qe.key, step: +d }); await loadTab(); },
  delq: async () => { await api("sets/question/delete", { id: S.set, key: S.qe.key }); S.qe = null; await loadTab(); },
  find: async () => { S.busy = "Searching…"; render(); try { S.found = (await api("datasets/search?q=" + encodeURIComponent(S.words))).found; } finally { S.busy = ""; } },
  connect: async (d) => { S.busy = "Connecting and preparing…"; render(); try { await api("datasets", { id: d }); await loadTab(); } finally { S.busy = ""; } },
  deldata: async (d) => { await api("datasets/delete", { id: +d }); await loadTab(); },
  addproject: async () => { await api("projects", { name: S.name, topic: S.topic }); S.name = ""; S.topic = "escalation"; await loadTab(); },
  inviting: () => { S.inviting = !S.inviting; S.sent = null; },
  invite: async () => { S.sent = await api("invite", { id: S.project, email: S.email }); S.email = ""; await loadTab(); },
  uninvite: async (d) => { await api("uninvite", { id: S.project, email: d }); await loadTab(); },
  delproject: async (d) => { await api("projects/delete", { id: +d }); await loadTab(); },
  project: (d) => { S.project = +d; S.f = NOFILTER(); S.showF = S.adding = false; S.pane = "files"; S.open = S.qe = null; S.edit = null; S.sent = null; S.email = ""; },
  projects: () => { S.project = null; },
  filters: () => { S.showF = !S.showF; },
  clear: () => { S.f = NOFILTER(); },
  adding: () => { S.adding = !S.adding; },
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
  if (t.id === "note") { S.ans.note = t.value; go("next", ready1q()); }
  if (["title", "day", "env"].includes(t.id)) S.form[t.id] = t.value;
  if (t.id === "name") { S.name = t.value; go("addproject", t.value.trim()); }
  if (t.id === "email") { S.email = t.value; go("invite", t.value.includes("@")); }
  if (t.id === "topic") S.topic = t.value;
  if (t.id === "words") { S.words = t.value; go("find", t.value.trim()); }
  if (t.id === "setname") { S.setName = t.value; go("addset", t.value.trim()); }
  if (t.id === "settopic") S.setTopic = t.value;
  if (t.id === "qq") { S.qe.q = t.value; go("saveq", t.value.trim()); }
  if (t.id === "qd") S.qe.def = t.value;
  if (t.id === "eday") S.edit.day = t.value;
  if (t.id === "eenv") S.edit.env = t.value;
  if (t.id === "eproject") S.edit.project = +t.value;
  if (t.id.startsWith("f_")) { S.f[t.id.slice(2)] = t.value; const list = shownChats(); $("#list").innerHTML = list.map(chatRow).join(""); $("#sum").textContent = sumOf(list); }
  if (t.id === "text") { S.form.text = t.value; go("add", S.form.invented && t.value.trim()); }
}

function start() {
  try { const t = localStorage.getItem("teach_theme"); if (t === "dark" || t === "light") document.documentElement.setAttribute("data-theme", t); } catch (e) { /* follows the system */ }
  const app = $("#app");
  app.addEventListener("click", (e) => { const el = e.target.closest("[data-act]"); if (el && !el.disabled) run(el); });
  app.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target.matches('[role="button"]')) { e.preventDefault(); run(e.target); } });
  app.addEventListener("input", onInput);
  addEventListener("hashchange", () => location.reload());
  app.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.id === "words") document.querySelector('[data-act="find"]').click(); });
  app.addEventListener("change", (e) => {
    if (e.target.id === "rspace") { S.rspace = e.target.value; loadTab().then(render).catch((x) => { S.err = x.message; render(); }); return; }
    if (e.target.id === "qsel") { api("projects/set", { id: S.project, set: +e.target.value }).then(() => { S.set = +e.target.value; S.qe = S.open = null; }).then(loadTab).then(render).catch((x) => { S.err = x.message; render(); }); return; }
    const file = e.target.id === "file" && e.target.files[0];
    if (file) file.text().then((text) => { S.form.text = text; S.form.title ||= file.name.replace(/\.[^.]*$/, ""); render(); });
  });
  (S.fine ? loadRate().then(loadTab) : loadRate()).catch((e) => { S.err = e.message; S.st = S.st || { owner: false, total: 0, done: 0, unlocked: 0, chats: [], limits: {} }; }).then(render);
}
if (typeof document !== "undefined") start();
