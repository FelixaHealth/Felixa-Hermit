/* Training Lab: the landing page of Teach (owner). Six tabs, one hash route each: #overview #accuracy #marks #data #models #study.
   Live numbers come from the existing owner APIs (/api/teach/stats, /api/teach/dashboard, /api/teach/list and the rater's own progress).
   Where nothing is measured yet the page says so; static text and example numbers are marked "Example". Nothing here is invented.
   Loaded after teach_dash.js and before teach.js. It uses S, api, esc, $, render, TeachDash and toolsHTML/wireTools from the other files when called. */

/* ---- pure helpers (also loaded by the tests with node) ---- */
function labNumbers(st, dash, prog, list) {
  st = st || {}; dash = dash || {}; prog = prog || {}; list = list || [];
  const raters = dash.raters || [], pairs = dash.pairs || [], models = (dash.models && dash.models.models) || [];
  let shared = 0, agree = 0;
  pairs.forEach((p) => ["tie", "danger"].forEach((k) => { shared += (p[k] && p[k].shared) || 0; agree += (p[k] && p[k].agree) || 0; }));
  const total = prog.total || 0, done = prog.done || 0;
  return {
    queue: st.items || 0, sample: st.sample || 0, real: st.real || 0, heldOut: st.held_out || 0, differ: st.disagreements || 0,
    english: st.english || 0, otherLanguages: st.other_languages || 0,
    total, done, left: prog.left !== undefined ? prog.left : Math.max(0, total - done),
    skippedByMe: list.filter((x) => x.skipped).length, leftForOthers: st.left_for_others || 0,
    gold: dash.gold_items || 0, raters: raters.length, answers: raters.reduce((n, r) => n + (r.answers || 0), 0),
    sharedAnswers: shared, agreePct: shared ? Math.round((100 * agree) / shared) : null, lowN: shared > 0 && shared < (dash.low_n || 30),
    models: models.length, lastModel: models.length ? models[models.length - 1] : null,
  };
}
/* The five-step loop with a live status where the dashboard knows one. */
function loopStatus(n) {
  const gate = n.lastModel ? n.lastModel.gate : null, passed = gate === true || (gate && gate.passed === true), failed = gate === false || (gate && gate.passed === false);
  return [
    { name: "Collect", text: "Public corpora and your own chats, masked and kept on the Mac.", live: n.queue ? `${n.queue} chats in the queue` : "The queue is empty", tone: n.queue ? "good" : "warn", pill: n.queue ? "Working" : "Waiting" },
    { name: "Label", text: "Models label first. People label next. Several raters per chat.", live: n.answers ? `${n.answers} answers from ${n.raters} ${n.raters === 1 ? "rater" : "raters"}` : "No answers yet", tone: n.answers ? "acc" : "warn", pill: n.answers ? "In progress" : "Waiting for raters" },
    { name: "Train", text: "A local model on the Mac. The Mac writes the results after each run.", live: n.models ? `${n.models} ${n.models === 1 ? "model result" : "model results"} recorded` : "Not measured yet", tone: n.models ? "good" : "info", pill: n.models ? "Working" : "Not measured yet" },
    { name: "Test", text: "Held-out chats the model never trains on.", live: n.heldOut ? `${n.heldOut} chats held out` : "No held-out chats yet", tone: n.heldOut ? "good" : "warn", pill: n.heldOut ? "Working" : "Waiting" },
    { name: "Promote", text: "The gate passes a model only if no mark gets worse.", live: passed ? "Last model passed the gate" : failed ? "Last model did not pass the gate" : "No gate result yet", tone: passed ? "good" : failed ? "warn" : "info", pill: passed ? "Passed" : failed ? "Blocked" : "Not measured yet" },
  ];
}
if (typeof module !== "undefined" && module.exports) module.exports = { labNumbers, loopStatus };

const TeachLab = (() => {
  if (typeof document === "undefined") return {};
  /* ---- theme: follows the system until the person picks one ---- */
  const root = document.documentElement;
  const saved = () => { try { return localStorage.getItem("teach_theme"); } catch { return null; } };
  const apply = () => { const t = saved(); if (t === "dark" || t === "light") root.setAttribute("data-theme", t); else root.removeAttribute("data-theme"); };
  const isDark = () => (saved() ? saved() === "dark" : !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches));
  const toggleTheme = () => { try { localStorage.setItem("teach_theme", isDark() ? "light" : "dark"); } catch { /* no storage: the theme stays */ } apply(); };
  apply();

  const TABS = [["overview", "Overview"], ["accuracy", "Accuracy"], ["marks", "Escalation marks"], ["data", "Data"], ["models", "Models"], ["study", "Study"]];
  const MARKS = [["T", "Tension", "The mood cools and nobody is attacked.", "Did the warmth drop, with no person targeted?"],
    ["I", "Incident", "A person is blamed, belittled, threatened or pressed against a clear no.", "Is a person now the target?"],
    ["E", "Escalation point", "The other side hits back, it gets raised, or others join.", "Is it worse than the incident and still going?"],
    ["B", "Breakdown", "The exchange stops working.", "Could this still be a working chat after this message?"],
    ["D", "De-escalation", "Someone tries to calm it.", "Does it lower the temperature or offer a way forward?"]];
  const pill = (tone, text) => `<span class="pill p-${tone}">${esc(text)}</span>`;
  const EX = '<span class="pill p-info exm">Example</span>';
  const exBanner = (text) => `<div class="callout exb"><b>Example, not live.</b> ${text}</div>`;
  const tile = (num, lab, note, tag) => `<div class="card tile"><div class="num">${num}</div><div class="tl">${lab}${tag ? " " + tag : ""}</div><div class="tn">${note}</div></div>`;
  const nomeas = (what) => `<span class="nm">not measured yet</span><span class="vh"> ${esc(what)}</span>`;
  const bars = (rows) => {      // [[label, [[class, count, name], ...]], ...]: stacked bars; the width is set from data-flex after drawing
    return rows.map(([who, segs]) => { const tot = segs.reduce((a, s) => a + s[1], 0); return `<div class="brow"><div class="bwho">${esc(who)}</div><div class="sbar" role="img" aria-label="${esc(who)}: ${segs.map((s) => s[1] + " " + s[2]).join(", ")}">${segs.filter((s) => s[1] > 0).map((s) => `<span class="${s[0]}" data-flex="${s[1]}">${s[1]}</span>`).join("")}</div><div class="tot">${tot} chats</div></div>`; }).join("");
  };

  /* ---- tabs ---- */
  function overview(n) {
    const loop = loopStatus(n);
    const cta = `<div class="card cta-card"><div><h2>Rate chats</h2><p class="muted">${n.left ? `${n.left} ${n.left === 1 ? "chat is" : "chats are"} waiting for you. You have done ${n.done} of ${n.total}.` : n.total ? `You have answered all ${n.total} chats. You can still look back at any of them.` : "The queue is empty. Add chats on the Data tab."}</p></div><div class="ctas"><a class="cta play" href="#play">Play</a><a class="cta alt" href="#rate">Start rating</a></div></div>`;
    return `<section aria-labelledby="t-ov"><h2 id="t-ov">Where we stand</h2>
      <p>Hermit shows patterns and early signs well enough to help a person decide. Finding the exact turning point of a chat is the weak part, and the numbers below say how much people have confirmed so far.</p>
      ${cta}
      <h3 class="sec">Live from the Training Lab queue</h3>
      <div class="grid g4">
        ${tile(n.queue, "Chats in the queue", `${n.sample} sample, ${n.real} real, ${n.heldOut} held out`)}
        ${tile(`${n.done} <small>of ${n.total}</small>`, "Answered by you", `${n.left} left to rate`)}
        ${tile(n.skippedByMe, "Left for someone else by you", `${n.leftForOthers} left by all raters`)}
        ${tile(n.gold, "Known-answer chats", "Only the owner sees which chats these are")}
        ${tile(n.raters, "Raters with answers", `${n.answers} answers saved`)}
        ${tile(n.differ, "Chats where the two readers differ", "These are always in the queue")}
        ${tile(n.agreePct === null ? nomeas("rater agreement") : n.agreePct + "%", "Raters agree with each other", n.agreePct === null ? "Needs two raters on the same chats" : `${n.sharedAnswers} shared answers${n.lowN ? " (low n: read with care)" : ""}`)}
        ${tile(n.models ? n.models : nomeas("model results"), "Model results recorded", n.models ? "From models.json, written by the Mac" : "The Mac writes them after each training run")}
      </div>
      <h2 class="sec2">The loop</h2>
      <p>Every improvement goes through the same five steps. The gate at the end stops a model that is not better from replacing the one in use.</p>
      <ol class="loop">${loop.map((s, i) => `<li class="step ${s.tone === "good" ? "done" : s.tone === "warn" ? "wait" : s.tone === "acc" ? "now" : ""}"><p class="pl">${pill(s.tone, s.pill)}</p><h3>${i + 1}. ${s.name}</h3><p>${esc(s.text)}</p><p class="livel"><b>${esc(s.live)}</b></p></li>`).join("")}</ol>
      <div class="callout warn"><b>Ready today:</b> a signal for a person to review in games or work chat. <b>Not ready:</b> any automatic action based on escalation points, and anything that relies on High Risk. ${EX}</div>
      <h3 class="sec">Example numbers from the test notes</h3>
      ${exBanner("These four figures are from the 30 November 2026 test run on 41 made-up chats. They do not come from this dashboard.")}
      <div class="grid g4">${tile("93%", "Patterns shown that are correct", "Local 14B model and Claude, default level", EX)}${tile("83%", "Flags shown that are correct (local 14B)", "Claude: 98%", EX)}${tile("0 of 3", "Escalation points found exactly", "Only 3 of 40 test chats contain one", EX)}${tile("0", "Chats rated by people when the notes were written", `Live now: ${n.answers} answers`, EX)}</div></section>`;
  }
  function accuracy(n, st) {
    const sh = (st && st.share) || {}, has = st && Object.keys(sh).length, p = (k) => Math.round(100 * (sh[k] || 0));
    const segs = [["k-exact", "reader A", "a"], ["k-off", "reader B", "b"], ["k-wrong", "own marks", "n"], ["k-miss", "none", "z"]];
    const live = has ? `<div class="card"><h3>How raters answer</h3><p class="muted">Each answer picks reader A, reader B, the rater's own marks, or none. Share of all answers.</p><div class="brow wide"><div class="bwho">All raters</div><div class="sbar" role="img" aria-label="${segs.map((x) => p(x[2]) + "% " + x[1]).join(", ")}">${segs.filter((x) => p(x[2]) > 0).map((x) => `<span class="${x[0]}" data-flex="${p(x[2])}">${p(x[2])}%</span>`).join("")}</div></div><div class="key2">${segs.map((x) => `<span><i class="${x[0]}"></i>${x[1]}</span>`).join("")}</div></div>` : `<div class="callout">${nomeas("rater answers")} No rater has answered yet.</div>`;
    return `<section aria-labelledby="t-ac"><h2 id="t-ac">Accuracy</h2>
      <h3 class="sec">Live: do people agree?</h3>
      <div class="grid g2">${tile(n.agreePct === null ? nomeas("rater agreement") : n.agreePct + "%", "Raters agree with each other", n.agreePct === null ? "Needs two raters on the same chats" : `${n.sharedAnswers} shared answers${n.lowN ? ". Low n: read with care." : ""}`)}${tile(n.differ, "Chats where the readers differ", "Counted from the queue")}</div>
      <div class="gap">${live}</div>
      <p class="sub">Per-rater numbers, known-answer scores and the list of disagreements are on the <a href="#dashboard">Teaching dashboard</a>.</p>
      <h3 class="sec">What Hermit shows</h3>
      ${exBanner("The table is from the 30 November 2026 test run on 41 made-up chats, 22 of them harmless. It is not read from this dashboard.")}
      <div class="tblw"><table><caption class="vh">Example: what Hermit shows, local 14B model against Claude</caption><thead><tr><th scope="col">Measure</th><th scope="col" class="n">Local 14B</th><th scope="col" class="n">Claude</th><th scope="col">What it means</th></tr></thead><tbody>
        <tr><th scope="row">Patterns shown that are correct</th><td class="n">93%</td><td class="n">93%</td><td>Strongest part of the system.</td></tr>
        <tr><th scope="row">Real patterns found</th><td class="n">94%</td><td class="n">100%</td><td>Almost nothing is missed.</td></tr>
        <tr><th scope="row">Flags shown that are correct</th><td class="n">83%</td><td class="n">98%</td><td>Checks lifted the local model from 61%.</td></tr>
        <tr><th scope="row">Real flags found</th><td class="n">53%</td><td class="n">47%</td><td>Both miss about half.</td></tr>
        <tr><th scope="row">Harmless chats that show something</th><td class="n">1 of 22</td><td class="n">0 of 22</td><td>False alarms are mostly gone.</td></tr></tbody></table></div>
      <details><summary>How to read these numbers</summary><p>The chats are made up, so the numbers say how the system behaves, not how it agrees with people. With 41 chats, a difference of a few points is noise. High Risk has no test chats.</p></details></section>`;
  }
  function marks(n) {
    const miss = [["Mark T", [["Qwen 14B (base)", [["k-exact", 9, "exact"], ["k-off", 2, "off by one"], ["k-wrong", 2, "wrong message"], ["k-miss", 1, "missed"], ["k-extra", 6, "extra"]]], ["14B tuned (v1)", [["k-exact", 9, "exact"], ["k-off", 1, "off by one"], ["k-wrong", 3, "wrong message"], ["k-miss", 1, "missed"], ["k-extra", 3, "extra"]]]]],
      ["Mark I", [["Qwen 14B (base)", [["k-exact", 6, "exact"], ["k-off", 1, "off by one"], ["k-wrong", 4, "wrong message"], ["k-extra", 6, "extra"]]], ["14B tuned (v1)", [["k-exact", 7, "exact"], ["k-wrong", 2, "wrong message"], ["k-miss", 2, "missed"], ["k-extra", 5, "extra"]]]]],
      ["Mark E", [["Qwen 14B (base)", [["k-off", 1, "off by one"], ["k-miss", 2, "missed"], ["k-extra", 5, "extra"]]], ["14B tuned (v1)", [["k-miss", 3, "missed"], ["k-extra", 2, "extra"]]]]]];
    return `<section aria-labelledby="t-mk"><h2 id="t-mk">Escalation marks</h2>
      <p>The model reads a chat and names the messages where it turns: T tension, I incident, E escalation point, B breakdown, and D where someone calms it. People rate the same marks on the Rate chats screen.</p>
      <div class="callout">${n.differ ? `<b>${n.differ}</b> chats in the queue have marks where the two readers differ.` : "No chat in the queue has marks where the readers differ."} <a href="#rate">Rate them</a></div>
      <div class="marks">${MARKS.map(([l, h, p, q]) => `<div class="mk"><div class="ml">${l}</div><h3>${h}</h3><p>${p}</p><div class="qq">${q}</div></div>`).join("")}</div>
      <p class="sub">Order: first T, then first I, then first E, then B. T never shares a message with I or E. A chat can lack any mark. Source: docs/MARKS_DEFINITIONS_v2_DRAFT.md (a draft the owner has not confirmed).</p>
      <h3 class="sec">Reader scores</h3>${exBanner("40 made-up chats labelled by Claude. Not read from this dashboard.")}
      <div class="tblw"><table><caption class="vh">Example: reader scores</caption><thead><tr><th scope="col">Reader</th><th scope="col" class="n">T within 1</th><th scope="col" class="n">I exact</th><th scope="col" class="n">E exact</th><th scope="col" class="n">Toxic precision</th><th scope="col" class="n">Toxic recall</th></tr></thead><tbody>
        <tr><th scope="row">Word rules</th><td class="n">0.00</td><td class="n">0.09</td><td class="n">0.00</td><td class="n">0.67</td><td class="n">0.19</td></tr>
        <tr><th scope="row">Qwen 7B</th><td class="n">0.79</td><td class="n">0.36</td><td class="n">0.00</td><td class="n">0.60</td><td class="n">0.43</td></tr>
        <tr><th scope="row">Qwen 14B (base)</th><td class="n">0.79</td><td class="n">0.55</td><td class="n">0.00</td><td class="n">0.50</td><td class="n">0.76</td></tr>
        <tr class="hl"><th scope="row">14B tuned on Claude labels (v1)</th><td class="n">0.71</td><td class="n">0.64</td><td class="n">0.00</td><td class="n">0.64</td><td class="n">0.67</td></tr></tbody></table></div>
      <h3 class="sec">How the 14B models miss</h3><p class="muted">Each bar counts the chats where the model or the answer had a mark. Chats where both have none are left out. ${EX}</p>
      <div class="key2"><span><i class="k-exact"></i>Exact</span><span><i class="k-off"></i>Off by one message</span><span><i class="k-wrong"></i>Wrong message</span><span><i class="k-miss"></i>Missed</span><span><i class="k-extra"></i>Extra mark where the answer has none</span></div>
      ${miss.map(([m, rows]) => `<div class="card gap"><h3>${m}</h3>${bars(rows)}</div>`).join("")}</section>`;
  }
  function data(n, st) {
    const raters = ((st && st.teachers) || []).filter((t) => t.rater_id);
    const rows = raters.length ? `<div class="tblw"><table><caption class="vh">Answers per rater</caption><thead><tr><th scope="col">Rater</th><th scope="col" class="n">Answers</th><th scope="col" class="n">Chats</th></tr></thead><tbody>${raters.map((t) => `<tr><th scope="row">${esc(t.rater_id)}</th><td class="n">${t.answers}</td><td class="n">${t.items}</td></tr>`).join("")}</tbody></table></div>` : `<div class="callout">${nomeas("answers")} No rater has answered yet.</div>`;
    return `<section aria-labelledby="t-da"><h2 id="t-da">Data</h2><p>Where the examples come from and how much of each kind is ready. The numbers below are live.</p>
      <div class="grid g3">${tile(n.queue, "Chats in the queue", `${n.sample} sample, ${n.real} real`)}${tile(n.heldOut, "Held out for the check", "Never used for training")}${tile(n.english + n.otherLanguages ? `${n.english} <small>English</small>` : "0", "Language", `${n.otherLanguages} in other languages`)}</div>
      <h3 class="sec">Answers so far</h3>${rows}
      <h3 class="sec">Where chats come from</h3>${exBanner("This table is the owner's plan from the 30 November 2026 notes. Statuses are not read from the dashboard.")}
      <div class="tblw"><table><caption class="vh">Example: data sources</caption><thead><tr><th scope="col">Source</th><th scope="col">What it is</th><th scope="col">Use</th><th scope="col">Status</th></tr></thead><tbody>
        <tr><th scope="row">Public corpora</th><td>Reddit, Dota and AI dialogue chat</td><td>Training only, never testing</td><td>${pill("info", "Example")}</td></tr>
        <tr><th scope="row">Made-up chats</th><td>Written to show clear patterns</td><td>Frozen test set and some training</td><td>${pill("info", "Example")}</td></tr>
        <tr><th scope="row">Your own chats</th><td>Real chats you choose, masked, kept on your Mac</td><td>Training and the accuracy check</td><td>${pill("info", "Example")}</td></tr></tbody></table></div>
      <div class="callout"><b>Privacy:</b> real chats are masked as P1, P2 and so on, and are stored only with the consent flag. The original file is not kept.</div>
      <h3 class="sec">Add chats, raters and files</h3>${toolsHTML()}</section>`;
  }
  function models(n, d) {
    return `<section aria-labelledby="t-mo"><h2 id="t-mo">Models</h2><p>Only a model that passes the gate replaces the one in use. The gate rule: no mark may get worse.</p>
      <h3 class="sec">Live: results from the Mac</h3><div class="card">${TeachDash.modelsHTML(d && d.models)}</div>
      <h3 class="sec">Candidates</h3>${exBanner("These cards are from the 30 November 2026 notes. They are not read from the dashboard.")}
      <div class="grid g3"><div class="card"><span class="pill p-good">In use</span><h3>Claude</h3><p class="muted">Best reader. Needs the consent tick, because text goes to Anthropic.</p></div><div class="card"><span class="pill p-acc">Local candidate</span><h3>Qwen 14B</h3><p class="muted">Runs on your Mac with no cloud. Close to Claude on patterns, weaker on flags and escalation points.</p></div><div class="card"><span class="pill p-warn">Not promoted</span><h3>hermit-14b-v1</h3><p class="muted">First tuned model. No clear gain over the base model on the small test set.</p></div></div>
      <h3 class="sec">How to raise I and E</h3>${plan([["Find how the model misses", "Extra marks and wrong messages dominate.", "good", "Done"], ["Sharper definitions of T, I, E, B, D", "Drafted with test questions and an evidence check. Needs the owner to confirm.", "warn", "Needs you"], ["Split the task in two", "The model tags each message. Code works out I and E from the order rules.", "info", "Next"], ["More chats with a clear E", "Made-up chats built from the pattern table, where marks are known by design.", "info", "Next"], ["Human labels", "The only way to a real accuracy number for any mark.", "warn", "Needs raters"]])}</section>`;
  }
  const plan = (items) => `<ol class="plan">${items.map(([h, p, tone, t], i) => `<li><span class="no">${i + 1}</span><div><h3>${h}</h3><p>${p}</p></div>${pill(tone, t)}</li>`).join("")}</ol>`;
  function study(n) {
    return `<section aria-labelledby="t-st"><h2 id="t-st">Study: do people and AI agree?</h2>
      <p>The goal is to show that people, the local model and other AI agree on where escalation happens. That agreement is what makes the numbers worth quoting.</p>
      <div class="grid g3">${tile(`${n.raters} <small>of 3</small>`, "Raters with answers", "The plan starts with three raters")}${tile(n.answers, "Answers saved", "Both blocks count")}${tile(n.agreePct === null ? nomeas("rater agreement") : n.agreePct + "%", "Raters agree with each other", n.agreePct === null ? "Needs two raters on the same chats" : `${n.sharedAnswers} shared answers`)}</div>
      <h3 class="sec">The five marks, in plain words</h3>
      <div class="marks">${MARKS.map(([l, h, p, q]) => `<div class="mk"><div class="ml">${l}</div><h3>${h}</h3><p>${p}</p><div class="qq">${q}</div></div>`).join("")}</div>
      <h3 class="sec">Plan</h3>${plan([["Three raters, 20 chats", "They mark T, I, E and B using only the definitions. Where they disagree, tighten the wording.", n.raters >= 3 ? "good" : "warn", n.raters >= 3 ? "Raters ready" : "Needs raters"], ["Pilot with 60 chats", "Measure how much raters agree with each other first, then with Hermit.", "info", "After step 1"], ["Retrain on human labels", "Promote a model only through the gate.", "info", "After step 2"]])}
      <details><summary>Questions waiting for the owner</summary><ul><li>Does asking again after a clear no count as I? The evidence says yes when the no was clear.</li><li>May a chat start at I with no T? The evidence says yes.</li><li>Does silence alone count as B? The evidence says only after a fight.</li><li>Does rough talk between friends who keep laughing count as banter? Yes, when it is reciprocal, shows rapport and aims at play, not at a person.</li></ul></details>
      <p class="sub"><a href="#rate">Open the rating screen</a>. The plan and questions are from docs/MARKS_DEFINITIONS_v2_DRAFT.md.</p></section>`;
  }

  /* ---- shell ---- */
  const tabnav = () => `<nav class="labnav" aria-label="Training Lab sections">${TABS.map(([k, t]) => `<a href="#${k}"${S.tab === k ? ' aria-current="page" class="on"' : ""}>${t}</a>`).join("")}</nav>`;
  function html() {
    const head = `<div class="labhead"><p class="sub">Where Hermit learns, where we test it, and what has to happen before the local model can be trusted. Live numbers are read from the Training Lab queue; anything marked Example is static text.</p></div>${tabnav()}`;
    const L = S.lab;
    if (!L) return `${head}<main class="labmain"><p>Loading…</p></main><div class="toast" role="status" aria-live="polite">${esc(S.msg)}</div>`;
    const n = labNumbers(L.stats, L.dash, S.progress, S.list);
    const body = { overview: () => overview(n), accuracy: () => accuracy(n, L.stats), marks: () => marks(n), data: () => data(n, L.stats), models: () => models(n, L.dash), study: () => study(n) }[S.tab] || (() => overview(n));
    return `${head}<main class="labmain" id="labmain" tabindex="-1">${body()}</main><div class="toast" role="status" aria-live="polite">${esc(S.msg)}</div>`;
  }
  function wire() {
    document.querySelectorAll("[data-flex]").forEach((e) => e.style.setProperty("flex", e.dataset.flex + " 1 0"));
    if (S.tab === "data") wireTools();
    const cur = document.querySelector(".labnav a.on"); if (cur && cur.scrollIntoView && window.innerWidth < 700) cur.scrollIntoView({ inline: "center", block: "nearest" });
  }
  async function open() {
    S.view = "lab"; render();
    try {
      const [stats, dash] = await Promise.all([api("/api/teach/stats"), api("/api/teach/dashboard")]);
      S.lab = { stats, dash }; await Promise.all([loadTools(), loadList()]);
    } catch (e) { S.msg = e.message; }
    render();
  }
  return { html, wire, open, isDark, toggleTheme };
})();
