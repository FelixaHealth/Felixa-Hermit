/* Training Lab Home (#overview): who you are, one big Play card, two quiet cards, and three plain numbers about how Ollama is learning.
   The numbers come from /api/teach/play: the same route the Play screen uses, so a rater and the owner see the same kind of numbers. Where nothing is measured yet the page says so.
   It also holds the theme switch (kept in this browser) and the pure number helpers, which the tests load with node.
   Loaded after teach_dash.js and before teach.js. It uses S, api, esc, render, UI and playStats from the other files when called. */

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
    { name: "Collect", text: "Public corpora and your own chats, masked.", live: n.queue ? `${n.queue} chats in the queue` : "The queue is empty", tone: n.queue ? "good" : "warn", pill: n.queue ? "Working" : "Waiting" },
    { name: "Label", text: "Models label first. People label next. Several raters per chat.", live: n.answers ? `${n.answers} answers from ${n.raters} ${n.raters === 1 ? "rater" : "raters"}` : "No answers yet", tone: n.answers ? "acc" : "warn", pill: n.answers ? "In progress" : "Waiting for raters" },
    { name: "Train", text: "A local model on the Mac. The Mac writes the results after each run.", live: n.models ? `${n.models} ${n.models === 1 ? "model result" : "model results"} recorded` : "Not measured yet", tone: n.models ? "good" : "info", pill: n.models ? "Working" : "Not measured yet" },
    { name: "Test", text: "Held-out chats the model never trains on.", live: n.heldOut ? `${n.heldOut} chats held out` : "No held-out chats yet", tone: n.heldOut ? "good" : "warn", pill: n.heldOut ? "Working" : "Waiting" },
    { name: "Promote", text: "The gate passes a model only if no mark gets worse.", live: passed ? "Last model passed the gate" : failed ? "Last model did not pass the gate" : "No gate result yet", tone: passed ? "good" : failed ? "warn" : "info", pill: passed ? "Passed" : failed ? "Blocked" : "Not measured yet" },
  ];
}
/* The path of milestones for "chats where raters agree". Only a count to aim at: nothing here says what a milestone proves. */
const LAB_MILES = [10, 25, 50, 100, 250, 500, 1000, 2500];
function labMilestone(n) {
  n = Math.max(0, Math.floor(n || 0));
  const next = LAB_MILES.find((m) => m > n) || null, passed = LAB_MILES.filter((m) => m <= n), prev = passed.length ? passed[passed.length - 1] : 0;
  const shown = [...passed.slice(-1), ...LAB_MILES.filter((m) => m > n).slice(0, 3)];
  return { n, next, prev, shown, left: next === null ? 0 : next - n, pct: next === null ? 100 : Math.round((100 * (n - prev)) / (next - prev)) };
}
/* The greeting by the hour on the person's own clock. */
function labGreeting(hour) { return hour < 5 ? "Hello" : hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening"; }
if (typeof module !== "undefined" && module.exports) module.exports = { labNumbers, loopStatus, labMilestone, labGreeting };

const TeachLab = (() => {
  if (typeof document === "undefined") return {};
  /* ---- theme: follows the system until the person picks one ---- */
  const root = document.documentElement;
  const saved = () => { try { return localStorage.getItem("teach_theme"); } catch { return null; } };
  const apply = () => { const t = saved(); if (t === "dark" || t === "light") root.setAttribute("data-theme", t); else root.removeAttribute("data-theme"); };
  const isDark = () => (saved() ? saved() === "dark" : !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches));
  const toggleTheme = () => { try { localStorage.setItem("teach_theme", isDark() ? "light" : "dark"); } catch { /* no storage: the theme stays */ } apply(); };
  apply();

  const nm = '<span class="nm">not measured yet</span>';
  function numbers() {
    const t = (S.home && S.home.teaching) || null, m = t && t.ollama_match;
    return { mine: t ? t.mine : null, agree: t ? t.agreeing_chats : null, agreeMin: t ? t.agree_min : 2, pct: m && m.pct !== null ? m.pct : null, same: m ? m.same : 0, blocks: m ? m.blocks : 0 };
  }
  function hero(st, left) {
    const owner = !!(S.me && S.me.owner), id = S.me && S.me.rater_id;
    const hi = labGreeting(new Date().getHours());
    const eyebrow = owner ? hi : `${hi}${id ? ", " + esc(id) : ""}`;
    const title = owner ? "Play a round yourself" : "Ready to teach Ollama?";
    const lead = owner ? "Rate a chat the way the raters do. It takes about a minute." : "Read a short chat, tap the messages that matter, then see how Ollama read it. It takes about a minute.";
    const done = left === 0;
    return `<section class="hero" aria-labelledby="hero-h"><div class="hero-main">${UI.mascot(84, "hop")}<div class="hero-text"><p class="eyebrow">${eyebrow}</p><h2 id="hero-h">${title}</h2><p>${lead}</p></div></div>
      <ul class="hero-stats" aria-label="Your progress">
        <li class="hs-ring">${UI.ring(st.today, st.goal, 64)}<span class="hs-t"><b>${st.today > st.goal ? st.today : st.today + " of " + st.goal}</b>chats today</span></li>
        <li class="hs-flame">${UI.flame(st.streak, st.today > 0, 40)}<span class="hs-t"><b>${st.streak}</b>${st.streak === 1 ? "day streak" : "day streak"}</span></li>
        <li class="hs-xp">${UI.badge(st.level, 40)}<span class="hs-t"><b>${st.xp} XP</b>Level ${st.level}, ${esc(st.levelName)}</span></li>
      </ul>
      ${UI.xpBar(st)}
      ${done ? `<p class="hero-done">${UI.icon("check")} You rated every chat you can see. Thank you.</p>` : `<a class="btn gold big" href="#play">${UI.icon("play", "ico-fill")} Play</a><p class="hero-left">${left} ${left === 1 ? "chat is" : "chats are"} waiting for you.</p>`}</section>`;
  }
  function quiet() {
    const owner = !!(S.me && S.me.owner);
    const card = (ic, h, p, href, label) => `<article class="qcard"><span class="qc-ic">${UI.icon(ic)}</span><div><h3>${h}</h3><p>${p}</p></div><a class="btn" href="${href}">${label}</a></article>`;
    return `<div class="quiet">${card("screen", "Rate on a bigger screen", "See every message and every mark side by side. Good for careful work on a laptop.", "#rate", "Open Rate chats")}${owner ? card("inbox", "Add chats and invite raters", "Upload chat files, invite people to rate, and see who has joined.", "#data", "Open Chats and raters") : ""}</div>`;
  }
  function learning() {
    const n = numbers(), ms = labMilestone(n.agree || 0);
    const big = (num, label, note) => `<div class="lnum"><div class="bn">${num}</div><div class="bl">${label}</div><div class="bt">${note}</div></div>`;
    const match = n.pct === null ? nm : `${n.pct}%`;
    const matchNote = n.pct === null ? "Needs a few of your answers on chats that Ollama read." : n.blocks < 30 ? `${n.same} of ${n.blocks} answers. Too few to trust yet.` : `${n.same} of ${n.blocks} answers.`;
    const path = n.agree === null ? "" : `<div class="path"><p class="path-h">${ms.next === null ? "You are past every stop on the path." : `${ms.left} more ${ms.left === 1 ? "chat" : "chats"} to the next stop, at ${ms.next}.`}</p>
      <ol class="stops" aria-label="Path of chats where raters agree">${ms.shown.map((m, i) => `<li class="${m <= ms.n ? "done" : m === ms.next ? "now" : ""}"><i>${m <= ms.n ? UI.icon("check", "", 3) : ""}</i><span>${m}</span></li>`).join("")}</ol>
      <progress class="path-bar" max="100" value="${ms.pct}" aria-label="Progress to the next stop">${ms.pct}%</progress></div>`;
    return `<section class="learn" aria-labelledby="learn-h"><h2 id="learn-h">How Ollama is learning</h2>
      <div class="bigs">${big(n.mine === null ? nm : n.mine, "Chats you rated", "Each one is a lesson for Ollama.")}${big(n.agree === null ? nm : n.agree, "Chats where raters agree", `At least ${n.agreeMin} people marked the same turning points.`)}${big(match, "How often Ollama matched you", matchNote)}</div>
      ${path}
      <p class="learn-says">${UI.icon("spark")} A chat where raters agree is a solid lesson. These go into the next training file first.</p></section>`;
  }
  /* The owner's overall results: one card a subject, swiped left and right. A tap opens the page behind it. */
  function overall(o) {
    const n = labNumbers(o.stats, o.dash, {}, []), me = numbers(), ms = labMilestone(me.agree || 0), r = o.research || {};
    const projects = (r.projects || []).filter((p) => p.kind !== "finetune"), sent = projects.reduce((t, p) => t + (p.sent || 0), 0);
    const card = (href, h, num, lines) => `<a class="ocard" href="${href}"><h3>${h}</h3><div class="bn">${num}</div>${lines.map((l) => `<p>${l}</p>`).join("")}</a>`;
    return `<section class="deck" aria-label="Overall results">
      ${card("#data", "Chats", n.queue, [`${n.real} real · ${n.sample} sample`, `${n.heldOut} held for testing`])}
      ${card("#data", "Raters", n.raters, [`${n.answers} answers`, `${n.gold} known-answer chats`])}
      ${card("#dashboard", "Raters agree", n.agreePct === null ? "–" : n.agreePct + "%", [`${me.agree || 0} chats agreed`, ms.next === null ? "Every stop passed" : `Next stop ${ms.next}`])}
      ${card("#dashboard", "Ollama matches you", me.pct === null ? "–" : me.pct + "%", [`${me.mine || 0} chats you rated`, `${n.models} model ${n.models === 1 ? "result" : "results"}`])}
      ${card("research.html", "Research", projects.length, [`${(r.chats || []).length} chats · ${(r.people || []).length} ${(r.people || []).length === 1 ? "rater" : "raters"}`, `${sent} in training`])}
    </section>`;
  }
  function html() {
    const owner = !!(S.me && S.me.owner), H = S.home;
    const head = UI.head("Home", owner ? "Play a round, then see how Ollama is learning." : "Start here. Play a round and help Ollama learn.");
    if (!H) return `${head}<main class="labmain" id="labmain" tabindex="-1"><p class="loading">Loading…</p></main>`;
    const st = playStats(H.finished || [], Math.floor(Date.now() / 1000)), p = H.progress || S.progress || {};
    const left = p.left !== undefined ? p.left : Math.max(0, (p.total || 0) - (p.done || 0));
    return `${head}<main class="labmain home" id="labmain" tabindex="-1">${owner ? `<nav class="paths" aria-label="Pipelines"><a class="path-go" href="research.html">Research</a><a class="path-go" href="research.html#finetune">Fine-tune</a></nav>` : ""}${owner && H.overall ? overall(H.overall) : ""}${hero(st, left)}${quiet()}${owner ? "" : learning()}</main><div class="toast" role="status" aria-live="polite">${esc(S.msg)}</div>`;
  }
  function wire() { UI.animateRings(); }
  async function open() {
    S.view = "lab"; render();
    try { S.home = await api("api/teach/play"); if (S.home.progress) S.progress = S.home.progress; } catch (e) { S.msg = e.message; S.home = S.home || { finished: [], teaching: null, progress: S.progress }; }
    if (S.me && S.me.owner) {
      const [stats, dash, research] = await Promise.all(["api/teach/stats", "api/teach/dashboard", "api/asclepios/admin"].map((u) => api(u).catch(() => null)));
      S.home.overall = { stats, dash, research };
    }
    render();
  }
  return { html, wire, open, isDark, toggleTheme };
})();
