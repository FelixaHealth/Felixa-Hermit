/* Training Lab, Chats and raters (#data, owner only): one calm page with a section for each job.
   Chats (how many wait, language, order, adding a file), Raters (the list, who sees which chats, invites), Files (training and held-out downloads),
   Shared from the app (contributors, inbox, key for the pull worker) and Outbox (mails that were not sent).
   Every route and every field is the same as before: this file only lays them out again. The server still decides who may do what.
   Loaded before teach.js. It uses S, api, esc, $, render and setHash from teach.js when a function is called. */

/* ---------- add chats: any file the engine reads, two readers, into the queue ---------- */
const bytes = (n) => (n > 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB");
function addSteps(on) { return `<ol class="addsteps" aria-label="Steps">${["Choose a file", "Reading", "Queue"].map((t, i) => `<li${i === on ? ' aria-current="step" class="on"' : ""}><i>${i + 1}</i>${t}</li>`).join("")}</ol>`; }
function addHTML() {
  const A = S.add;
  if (!A.open) return `<button class="btn primary big" type="button" id="addbtn">${UI.icon("plus")} Add chats from a file</button>`;
  const st = A.st;
  if (A.job && st && ["queued", "reading"].includes(st.state)) {
    const total = st.windows || 0, done = Math.min(st.a_done || 0, st.b_done || 0);
    return `<div class="up">${addSteps(1)}<h3>Reading the chats…</h3>
      <p>${esc(A.file.name)} · ${st.messages ? st.messages + " messages · " : ""}${total ? total + " windows" : "reading the file"}</p>
      <progress class="prog wide" max="${Math.max(1, total)}" value="${done}" aria-label="Chats read"></progress>
      <table class="tbl"><tr><td>Reader A (${esc(st.reader_a || "…")})</td><td>${st.a_done || 0} of ${total}</td></tr><tr><td>Reader B (${esc(st.reader_b || "…")})</td><td>${st.b_done || 0} of ${total}</td></tr></table>
      <div class="note">You can leave this page. The queue fills in the background.</div>
      <div class="row"><span class="sp"></span><button class="btn" type="button" id="canceljob">Cancel</button></div></div>`;
  }
  if (A.job && st && st.state === "done") {
    return `<div class="up">${addSteps(2)}<h3>${st.added} ${st.added === 1 ? "chat is" : "chats are"} ready to rate</h3>
      <p>${esc(A.file.name)} · the original file was not kept</p>
      <table class="tbl"><tr><td>Windows read</td><td>${st.windows}</td></tr><tr><td>Where the readers differ</td><td>${st.differ}</td></tr><tr><td>Agreed (10% sample)</td><td>${st.agreed_in_sample}</td></tr><tr><td>Skipped: agreed, not in the sample</td><td>${st.skipped}</td></tr><tr><td>Held out for the check</td><td>${st.held_out}</td></tr></table>
      <div class="note">Held-out chats look like the others, but they are never used for training.</div>
      <div class="row"><button class="btn" type="button" id="addagain">Add another file</button><span class="sp"></span><button class="btn primary" type="button" id="startteach">Start rating</button></div></div>`;
  }
  const msg = A.job && st && st.state === "failed" ? st.error : A.job && st && st.state === "cancelled" ? "Cancelled. Nothing was added." : A.err;
  return `<div class="up">${addSteps(0)}<h3>Add chats to the queue</h3>
    <p>Upload a chat export of any kind the engine reads: WhatsApp, Slack, Teams, Discord, Telegram, Instagram, Messenger, CSV, JSON, text, PDF, Word, Excel, web pages, mail, message databases and archives. People are masked, long chats are cut into windows, and the readers mark them. The file is not kept.</p>
    ${msg ? `<div class="note err" role="alert">${esc(msg)}</div>` : ""}
    <label class="drop${A.file ? " has" : ""}" for="addfile"><b>${A.file ? esc(A.file.name) : "Choose a file"}</b><span>${A.file ? bytes(A.file.size) + " · press to choose another" : "Up to 25 MB. You can also drop it here."}</span></label><input id="addfile" type="file" class="hid">
    <label class="chk" for="addrights"><input type="checkbox" id="addrights" ${A.rights ? "checked" : ""}><span><b>These are real chats and I have the right to use them for teaching.</b><small>People are masked as P1, P2, and the names of the senders and of your roster are replaced inside the messages. Other names, nicknames and misspellings can stay visible to raters.</small></span></label>
    <label class="chk" for="addollama"><input type="checkbox" id="addollama" checked disabled><span><b>Ollama reads them.</b><small>The text goes to your own Ollama only. If Ollama is not running, the word rules stand in.</small></span></label>
    <label class="chk warn" for="addclaude"><input type="checkbox" id="addclaude" ${A.claude ? "checked" : ""}><span><b>Also let Claude read them as a second opinion.</b><small>This sends the masked text to Anthropic through your Claude login. Without it, the second reader is the word rules.</small></span></label>
    <div class="row"><button class="btn" type="button" id="addclose">Close</button><span class="sp"></span><button class="btn primary${A.file && A.rights ? "" : " off"}" type="button" id="addgo" ${A.file && A.rights ? "" : "disabled"}>Add to queue</button></div></div>`;
}
function stopPoll() { if (S.add.timer) { clearInterval(S.add.timer); S.add.timer = null; } }
async function poll() {
  const A = S.add; if (!A.job) return;
  try { A.st = await api("api/teach/upload/" + A.job); } catch (e) { A.err = e.message; stopPoll(); }
  if (A.st && !["queued", "reading"].includes(A.st.state)) { stopPoll(); if (A.st.state === "done") { try { S.progress = (await api("api/teach/next")).progress; } catch (e) { /* the page still works */ } } }
  render();
}
function wireAdd() {
  const A = S.add, $$ = (s) => document.querySelector(s);
  if ($$("#addbtn")) $$("#addbtn").onclick = () => { A.open = true; render(); const f = $$("#addfile") || $$(".up h3"); if (f && f.scrollIntoView) f.scrollIntoView({ block: "nearest" }); };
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
      const r = await fetch(`api/teach/upload?rights=1&claude=${A.claude ? 1 : 0}&engine=${S.engine}`, { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/octet-stream", "X-Filename": A.file.name.slice(0, 120) }, body: A.file });
      if (r.status === 401) { location.href = "login.html"; return; }
      const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || "The file was not accepted");
      A.job = d.job; A.st = { state: "queued" }; stopPoll(); A.timer = setInterval(poll, 1500); render();
    } catch (e) { A.err = e.message; render(); }
  };
  if ($$("#canceljob")) $$("#canceljob").onclick = async () => { try { await api("api/teach/upload/" + A.job + "/cancel", {}); } catch (e) { A.err = e.message; } };
  if ($$("#addagain")) $$("#addagain").onclick = () => { Object.assign(A, { file: null, job: null, st: null, err: "" }); render(); };
  if ($$("#startteach")) $$("#startteach").onclick = async () => { A.open = false; S.view = "play"; setHash("rate"); Object.assign(A, { file: null, job: null, st: null }); await load(); };
}

/* ---------- raters: who is invited and which chats each rater may see (owner only; the server enforces it too) ---------- */
function poolLabel(p) { return p.pool.startsWith("real:") ? `${p.name} (${p.chats} ${p.chats === 1 ? "window" : "windows"})` : `${p.name} (${p.chats})`; }
function poolBoxes(pools, have, attr, idp) {
  return pools.map((p, i) => `<label class="chk pbox" for="${idp}${i}"><input type="checkbox" id="${idp}${i}" ${attr}="${esc(p.pool)}" ${have.includes(p.pool) ? "checked" : ""}><span>${esc(poolLabel(p))}</span></label>`).join("");
}
const INVITE_NOTE = { sent: "Invite e-mailed", outbox: "Invite is in the outbox, not sent", failed: "E-mail failed, the invite is in the outbox" };
const inviteNote = (r) => (r.invite_mail && INVITE_NOTE[r.invite_mail] ? ` · <span class="mnote ${esc(r.invite_mail)}">${INVITE_NOTE[r.invite_mail]}</span>` : "");
const day = (t) => (t ? new Date(t * 1000).toISOString().slice(0, 10) : "");
function ratersHTML(d) {
  const pools = d.pools || [], inv = S.inv || (S.inv = { email: "", pools: ["sample"] });
  const SL = { invited: "Invited, not signed in yet", active: "Active", removed: "Removed, answers kept" };
  const rows = (d.raters || []).filter((r) => r.rater_id !== d.owner_rater_id).map((r, n) => {
    const who = esc(r.email), live = r.status !== "removed";
    return `<li class="rcard" aria-label="Rater ${esc(r.rater_id)}"><div class="rtop"><b class="rid2">${esc(r.rater_id)}</b> <span class="remail">${who}</span> <span class="rstat ${esc(r.status)}">${SL[r.status] || ""}</span></div>
      <div class="rsub">${r.answered} ${r.answered === 1 ? "chat" : "chats"} answered${inviteNote(r)}</div>
      ${live ? `<fieldset class="rpools"><legend>Chats ${who} can see</legend>${poolBoxes(pools, r.pools || [], "data-pool", "rp" + n + "_")}</fieldset>
      <div class="racts"><button class="btn" type="button" data-link="${who}" aria-label="New invite link for ${who}. This also resets their password and authenticator." title="Replaces the old link and resets their password and authenticator">New invite link</button><button class="btn danger" type="button" data-rm="${who}" aria-label="Remove ${who}">Remove</button></div>` : ""}</li>`;
  }).join("");
  const link = S.invite ? `<div class="linkbox" role="status"><label for="invlink">Invite link</label><div class="linkrow"><input id="invlink" class="mono" readonly value="${esc(new URL('.' + S.invite, location.href).href)}"><button class="btn" type="button" id="copylink">Copy</button></div>
      <p class="hint">Send this link to the person. It lets them set their own password and expires in 72 hours.</p></div>` : "";
  const agree = S.me && S.me.contribute ? " Each rater reads and accepts a confidentiality agreement the first time they sign in." : "";
  return `<section class="dcard" aria-labelledby="d-raters"><h2 id="d-raters">${UI.icon("users")} Raters</h2>
    <p class="lead">Each rater has a fixed ID. Answers, agreement and the training file use the ID. E-mail addresses stay on this page and are never exported or shown to other raters. A new rater sees only the practice chats until you tick more.${agree}</p>
    <ul class="raterlist" aria-label="Raters">${rows || '<li class="empty3">No raters yet. Invite the first one below.</li>'}</ul>
    <p class="sub">A new invite link replaces the old one and also resets that person's password and authenticator. Use it when someone is locked out.</p>
    <div class="subsec"><h3>Invite a rater</h3><form id="invform" class="invform" novalidate><label for="inv">E-mail address</label><input id="inv" type="email" placeholder="rater@example.com" maxlength="200" value="${esc(inv.email)}" autocomplete="off">
     <fieldset class="rpools"><legend>Chats this person can see</legend>${poolBoxes(pools, inv.pools, "data-invpool", "ip")}</fieldset>
     <button class="btn primary big" id="invbtn" type="submit">Create invite</button>
     <p class="sub">No password is made for the person and none is put in the link. The link lets them choose their own.</p></form>${link}</div></section>`;
}

/* ---------- contributors and the outbox (owner only; the server answers only while HERMIT_CONTRIBUTE=1) ---------- */
function inboxLine(i) {
  if (!i) return "";
  return `<p class="sub inbox">Inbox: ${i.waiting} waiting, ${i.reading} being read, ${i.failed} failed. Chats are read ${i.mode === "pull" ? "by the pull worker on your own computer. If &ldquo;waiting&rdquo; stays above zero, check that it is running" : "by this program"}.</p>`;
}
function workerKeyHTML(i) {
  if (!i || i.mode !== "pull") return "";
  return `<p class="sub">Key for the pull worker on your computer: <button class="btn small" id="wkshow" type="button">Show key</button> <code id="wkval" class="mono" aria-live="polite"></code> <button class="btn small" id="wkcopy" type="button" hidden>Copy</button> Keep it private. Anyone with it can read the chats waiting here.</p>`;
}
function trainerHTML(t) {
  const s = t && t.status;
  if (!s) return `<section class="dcard" aria-labelledby="d-trainer"><h2 id="d-trainer">Training on your Mac</h2><p class="empty3">No training run reported yet. When the agent on your Mac runs, its steps appear here.</p></section>`;
  const ago = Math.max(0, (t.now || 0) - (s.received || 0)), when = ago < 90 ? "just now" : ago < 5400 ? Math.round(ago / 60) + " min ago" : Math.round(ago / 3600) + " h ago";
  const steps = (s.steps || []).map(x => esc(x.name)).join(" &rarr; ");
  const d = s.dataset && s.dataset.items != null ? ` ${s.dataset.items} chats, ${s.dataset.train} training and ${s.dataset.valid} validation examples.` : "";
  return `<section class="dcard" aria-labelledby="d-trainer"><h2 id="d-trainer">Training on your Mac</h2>
    <p class="lead">Last report ${when}: <b>${esc(s.state)}</b>${s.step ? ", step " + esc(s.step) : ""}.${d}</p>
    ${steps ? `<p class="sub">${steps}</p>` : ""}${s.error ? `<p class="sub">Stopped because: ${esc(s.error)}</p>` : ""}</section>`;
}
function contribHTML(d) {
  if (!S.me || !S.me.contribute || !d.contrib) return "";
  const rows = d.contrib.installs.map((i) => `<tr${i.revoked_at ? ' class="revoked"' : ""}><th scope="row" class="mono">${esc(i.install_id)}</th><td>${day(i.consented_at)}</td><td>${esc(i.terms_version)}</td><td class="n">${i.chats}</td><td class="n">${i.windows}</td><td>${i.revoked_at ? "Revoked " + day(i.revoked_at) : "No"}</td></tr>`).join("");
  return `<section class="dcard" aria-labelledby="d-contrib"><h2 id="d-contrib">${UI.icon("inbox")} Shared from the Hermit app</h2>
    <p class="lead">People who use the Hermit app can share chats with you. Those chats wait in an inbox, the local reader marks them, and they land in the pool &ldquo;Chats shared from the Hermit app by contributors&rdquo;. Tick that pool for a rater to let them see these chats. A revoked install has nothing left in the queue.</p>
    ${rows ? `<div class="tblw ctable"><table><caption class="vh">People who share chats from the app</caption><thead><tr><th scope="col">Install</th><th scope="col">Consented</th><th scope="col">Terms</th><th scope="col" class="n">Chats</th><th scope="col" class="n">Windows</th><th scope="col">Revoked</th></tr></thead><tbody>${rows}</tbody></table></div>` : '<p class="empty3">Nobody has shared a chat yet.</p>'}
    ${inboxLine(d.contrib.inbox)}${workerKeyHTML(d.contrib.inbox)}</section>`;
}
function outboxHTML(d) {
  if (!S.me || !S.me.contribute || !d.contrib) return "";
  const box = d.outbox || [];
  const ST = { outbox: "Not sent", failed: "Sending failed" };
  const items = box.map((m, n) => `<li class="mbox"><div class="mtop"><b>${esc(m.subject)}</b> <span class="rstat ${m.status === "failed" ? "removed" : "invited"}">${ST[m.status] || esc(m.status)}</span></div>
      <div class="rsub">To ${esc(m.to)} · ${esc(m.kind)} · ${day(m.created)}</div>
      <details><summary>Show the message</summary><pre class="mailbody" tabindex="0">${esc(m.body)}</pre></details>
      <div class="racts"><button class="btn" type="button" data-mcopy="${n}:body" aria-label="Copy the message &ldquo;${esc(m.subject)}&rdquo;">Copy message</button><button class="btn" type="button" data-mcopy="${n}:to" aria-label="Copy the address ${esc(m.to)}">Copy address</button><button class="btn" type="button" data-mcopy="${n}:subject" aria-label="Copy the subject">Copy subject</button></div></li>`).join("");
  return `<section class="dcard" aria-labelledby="d-outbox"><h2 id="d-outbox">${UI.icon("mail")} Outbox</h2>
    <p class="lead">With no mail server set (HERMIT_SMTP_HOST), nothing is sent. Each mail waits here so you can copy it. Invite mails hold a sign-in link, so clear them once you have sent them.</p>
    ${box.length ? `<ul class="raterlist" aria-label="Mails waiting in the outbox">${items}</ul><button class="btn danger" type="button" id="outclear">Clear the outbox</button>` : '<p class="empty3">The outbox is empty.</p>'}
    <p><button class="btn" type="button" id="mailtest">Send me a test e-mail</button></p></section>`;
}
function wireOutbox() {
  if ($("#wkshow")) $("#wkshow").onclick = async () => {
    try { const d = await api("api/teach/worker-key"); $("#wkval").textContent = d.key; $("#wkcopy").hidden = false; $("#wkshow").hidden = true;
      $("#wkcopy").onclick = async () => { try { await navigator.clipboard.writeText(d.key); $("#wkcopy").textContent = "Copied"; } catch (e) { $("#wkcopy").textContent = "Select the key and copy it"; } }; }
    catch (e) { $("#wkval").textContent = "The key is not available."; }
  };
  const box = (S.tdata && S.tdata.outbox) || [];
  document.querySelectorAll("[data-mcopy]").forEach((x) => (x.onclick = async () => {
    const [n, f] = x.dataset.mcopy.split(":"), text = (box[+n] || {})[f] || "";
    try { await navigator.clipboard.writeText(text); S.msg = "Copied."; } catch (e) { S.msg = "Could not copy. Open the message and select the text."; }
    const t = document.querySelector(".toast"); if (t) t.textContent = S.msg;
  }));
  if ($("#mailtest")) $("#mailtest").onclick = async () => {
    const W = { sent: "sent", failed: "failed", off: "off (HERMIT_SMTP_HOST, HERMIT_MAIL_FROM or HERMIT_PUBLIC_URL missing)", outbox: "kept in the outbox (no mail server set)" };
    try { const d = await api("api/teach/mail/test", {}); S.msg = "Test e-mails to " + d.to + ". Hermit: " + (W[d.hermit] || d.hermit) + ". Felixa Master: " + (W[d.master] || d.master) + "."; await loadTools(); } catch (e) { S.msg = e.message; render(); }
  };
  if ($("#outclear")) $("#outclear").onclick = async () => { if (!confirm("Clear the outbox? Mails that were not sent are deleted.")) return; try { const d = await api("api/teach/outbox/clear", {}); S.msg = "Cleared " + d.cleared + (d.cleared === 1 ? " mail." : " mails."); await loadTools(); } catch (e) { S.msg = e.message; render(); } };
}

/* ---------- the page ---------- */
function chatsHTML(d) {
  const st = d.stats;
  const row = (h, p, btn) => `<div class="setting"><div><h3>${h}</h3><p>${p}</p></div>${btn}</div>`;
  return `<section class="dcard" aria-labelledby="d-chats"><h2 id="d-chats">${UI.icon("inbox")} Chats</h2>
    <div class="nums"><div><b>${st.items}</b><span>chats in the queue</span><small>${st.sample} sample, ${st.real} real</small></div><div><b>${st.disagreements}</b><span>where the two readers differ</span></div><div><b>${st.held_out}</b><span>held out for the check</span><small>never used for training</small></div><div><b>${st.left_for_others || 0}</b><span>left for someone else</span></div></div>
    <div class="settings">
    ${row("Language", st.english_only ? `English only: ${st.english} chats to rate. ${st.other_languages} in other languages are waiting.` : `All languages, English first: ${st.english} English, ${st.other_languages} other.`, st.english_only ? '<button class="btn" type="button" id="langall">Also rate other languages</button>' : '<button class="btn" type="button" id="langen">English only</button>')}
    ${row("Order", st.real_first ? "Your own chats, added from files, come first." : "Sample chats come first.", st.real_first ? '<button class="btn" type="button" id="rfoff">Sample chats first again</button>' : '<button class="btn" type="button" id="rfon">Show my own chats first</button>')}
    </div>
    <div class="subsec">${addHTML()}</div></section>`;
}
function filesHTML(d) {
  const st = d.stats, sh = st.share || {}, pct = (k) => Math.round(100 * (sh[k] || 0)) + "%";
  return `<section class="dcard" aria-labelledby="d-files"><h2 id="d-files">${UI.icon("file")} Files for the Mac</h2>
    <p class="lead">The training file holds the chats where raters agree. The held-out file is for the check and is never trained on.</p>
    <div class="racts"><a class="btn primary" href="api/teach/export/train" download>Training file</a><a class="btn" href="api/teach/export/heldout" download>Held-out file</a></div>
    <p class="sub">How raters answer so far: reader A ${pct("a")}, reader B ${pct("b")}, own marks ${pct("n")}, none ${pct("z")}.</p></section>`;
}
function planHTML() {
  return `<section class="dcard" aria-labelledby="d-src"><h2 id="d-src">${UI.icon("target")} Where chats come from</h2>
    <p class="lead">Three kinds of chats feed the queue. This is the plan from your 30 November 2026 notes, not a count.</p>
    <ul class="srcs"><li><b>Public corpora.</b> Reddit, Dota and AI dialogue chat. Training only, never testing.</li><li><b>Made-up chats.</b> Written to show clear patterns. A frozen test set and some training.</li><li><b>Your own chats.</b> Real chats you choose, masked and kept on your Mac. Training and the check.</li></ul>
    <p class="note">Real chats are masked as P1, P2 and so on, and are stored only with the consent flag. The original file is not kept.</p></section>`;
}
function dataHTML() {
  const head = UI.head("Chats and raters", "Add chats, invite raters and choose who sees what.");
  const d = S.tdata;
  if (!d) return `${head}<main class="labmain" id="labmain" tabindex="-1"><p class="loading">Loading…</p></main>`;
  const contrib = !!(S.me && S.me.contribute && d.contrib);
  const TABS = [["chats", "Chats"], ["raters", "Raters"], ["train", "Training on your Mac"], ...(contrib ? [["mail", "Shared chats and mail"]] : []), ["plan", "Where chats come from"]];
  const tab = TABS.some(([k]) => k === S.dtab) ? S.dtab : "chats";
  const body = { chats: () => chatsHTML(d), raters: () => ratersHTML(d), train: () => trainerHTML(d.trainer) + filesHTML(d), mail: () => contribHTML(d) + outboxHTML(d), plan: () => planHTML() }[tab]();
  const nav = `<nav class="tabbar" role="tablist" aria-label="Chats and raters sections">${TABS.map(([k, t]) => `<a href="#data" role="tab" data-dtab="${k}"${tab === k ? ' aria-selected="true" aria-current="page" class="on"' : ' aria-selected="false"'}>${t}</a>`).join("")}</nav>`;
  return `${head}<main class="labmain data" id="labmain" tabindex="-1">${nav}${body}</main><div class="toast" role="status" aria-live="polite">${esc(S.msg)}</div>`;
}
async function loadTools() {
  const [stats, t] = await Promise.all([api("api/teach/stats"), api("api/teach/raters")]);
  S.tdata = { stats, teachers: t.teachers, raters: t.raters, pools: t.pools || [], owner_rater_id: t.owner_rater_id };
  try { S.tdata.trainer = await api("api/teach/trainer"); } catch (e) { S.tdata.trainer = null; }
  if (S.me && S.me.contribute) {                       // only when the master has contributions on
    try { const [c, o] = await Promise.all([api("api/teach/contributors"), api("api/teach/outbox")]); S.tdata.contrib = c; S.tdata.outbox = o.messages || []; } catch (e) { S.tdata.contrib = null; S.tdata.outbox = []; }
  }
  render();
}
function wireTools() {
  wireAdd(); wireOutbox();
  document.querySelectorAll("[data-dtab]").forEach((x) => (x.onclick = (ev) => { ev.preventDefault(); S.dtab = x.dataset.dtab; S.msg = ""; render(); const m = document.getElementById("labmain"); if (m) m.focus({ preventScroll: true }); }));
  document.querySelectorAll("[data-rm]").forEach((x) => (x.onclick = async () => { if (!confirm("Remove " + x.dataset.rm + "? Their answers are kept.")) return; try { await api("api/teach/raters/remove", { email: x.dataset.rm }); S.msg = "Removed."; await loadTools(); } catch (e) { S.msg = e.message; render(); } }));
  document.querySelectorAll("[data-link]").forEach((x) => (x.onclick = async () => { try { const d = await api("api/teach/raters/link", { email: x.dataset.link }); S.invite = d.link || ""; S.msg = "New link made for " + x.dataset.link + ". It replaces the old one." + (d.emailed === "sent" ? " It was e-mailed." : d.emailed ? " The mail is in the outbox." : ""); await loadTools(); const b = $("#invlink"); if (b) b.focus(); } catch (e) { S.msg = e.message; render(); } }));
  document.querySelectorAll("[data-pool]").forEach((x) => (x.onchange = async () => {
    const li = x.closest("li"), email = li.querySelector("[data-rm]").dataset.rm, pools = [...li.querySelectorAll("[data-pool]")].filter((c) => c.checked).map((c) => c.dataset.pool);
    try { await api("api/teach/raters/pools", { email, pools }); S.msg = "Saved. " + email + " can now see " + (pools.length || "no") + (pools.length === 1 ? " group of chats." : " groups of chats."); await loadTools(); } catch (e) { S.msg = e.message; await loadTools(); }
  }));
  document.querySelectorAll("[data-invpool]").forEach((x) => (x.onchange = () => { S.inv.pools = [...document.querySelectorAll("[data-invpool]")].filter((c) => c.checked).map((c) => c.dataset.invpool); }));
  if ($("#inv")) $("#inv").oninput = () => { S.inv.email = $("#inv").value; };
  if ($("#copylink")) $("#copylink").onclick = async () => { const f = $("#invlink"); f.select(); try { await navigator.clipboard.writeText(f.value); S.msg = "Link copied."; } catch (e) { document.execCommand && document.execCommand("copy"); S.msg = "Link selected. Copy it now."; } const t = document.querySelector(".toast"); if (t) t.textContent = S.msg; };
  ["rfon", "rfoff"].forEach((id) => { if ($("#" + id)) $("#" + id).onclick = async () => { try { await api("api/teach/settings", { real_first: id === "rfon" }); await loadTools(); S.msg = id === "rfon" ? "Your own chats come first." : "Sample chats come first."; render(); } catch (e) { S.msg = e.message; render(); } }; });
  ["langall", "langen"].forEach((id) => { if ($("#" + id)) $("#" + id).onclick = async () => { try { await api("api/teach/settings", { english_only: id === "langen" }); await loadTools(); S.msg = id === "langen" ? "English only." : "Other languages are in the queue after the English chats."; render(); } catch (e) { S.msg = e.message; render(); } }; });
  if ($("#invform")) $("#invform").onsubmit = async (ev) => {
    ev.preventDefault();
    try {
      const d = await api("api/teach/raters", { email: $("#inv").value.trim(), pools: S.inv.pools });
      S.invite = d.link || ""; S.msg = d.added ? "Added. That person already has an account and signs in as usual. Use New invite link if they need a link." : "Invite created. " + (d.emailed === "sent" ? "The invite was e-mailed. The link is below too." : d.emailed === "outbox" ? "No mail server is set, so the invite is in the outbox below. Copy the link or the mail." : d.emailed === "failed" ? "The e-mail could not be sent. It is in the outbox below." : "Copy the link below.");
      S.inv = { email: "", pools: ["sample"] }; await loadTools(); const b = $("#invlink"); if (b) b.focus();
    } catch (e) { S.msg = e.message; render(); }
  };
}
const TeachData = {
  html: dataHTML,
  wire: wireTools,
  async open() { S.view = "data"; S.tdata = null; render(); try { await loadTools(); } catch (e) { S.msg = e.message; S.view = "lab"; render(); } },
};
