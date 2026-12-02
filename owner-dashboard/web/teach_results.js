/* Training Lab Results (owner): one page, five inner tabs. Each tab has its own hash route so old links keep working:
   #dashboard (Teaching dashboard), #accuracy, #marks (Escalation marks), #models, #study.
   Live numbers come from /api/teach/stats and /api/teach/dashboard. Where nothing is measured yet the page says "not measured yet".
   Anything that is static text or a number from the owner's test notes sits in a fold-out marked "Example, not live", closed until opened.
   Loaded after teach_lab.js. It uses S, api, esc, render, TeachDash, UI, labNumbers and loopStatus from the other files when called. */
const TeachResults = (() => {
  if (typeof document === "undefined") return {};
  const TABS = [["dashboard", "Teaching dashboard"], ["accuracy", "Accuracy"], ["marks", "Escalation marks"], ["models", "Models"], ["study", "Study"]];
  /* The five marks in plain words. The first line is the plain name; the letter stays next to it. */
  const MARKS = [["T", "Mood cools", "A message cools the mood and nobody is attacked yet.", "Did the warmth drop, with no person targeted?"],
    ["I", "Someone is targeted", "A person is blamed, belittled, threatened or pressed after a clear no.", "Is a person now the target?"],
    ["E", "Hits back or widens", "The other side hits back, it gets raised, or others join in.", "Is it worse than the first attack and still going?"],
    ["B", "Breakdown", "The exchange stops working.", "Could this still be a working chat after this message?"],
    ["D", "Calming", "Someone tries to calm it down.", "Does it lower the temperature or offer a way forward?"]];
  const pill = (tone, text) => `<span class="pill p-${tone}">${esc(text)}</span>`;
  const nomeas = (what) => `<span class="nm">not measured yet</span><span class="vh"> ${esc(what)}</span>`;
  const tile = (num, lab, note) => `<div class="tile"><div class="num">${num}</div><div class="tl">${lab}</div><div class="tn">${note}</div></div>`;
  /* A fold-out for text that does not come from this dashboard. Closed until the owner opens it. */
  const example = (title, note, body) => `<details class="ex"><summary><span class="pill p-info">Example, not live</span> ${esc(title)}</summary><p class="exnote">${esc(note)}</p>${body}</details>`;
  const bars = (rows) => rows.map(([who, segs]) => { const tot = segs.reduce((a, s) => a + s[1], 0); return `<div class="brow"><div class="bwho">${esc(who)}</div><div class="sbar" role="img" aria-label="${esc(who)}: ${segs.map((s) => s[1] + " " + s[2]).join(", ")}">${segs.filter((s) => s[1] > 0).map((s) => `<span class="${s[0]}" data-flex="${s[1]}">${s[1]}</span>`).join("")}</div><div class="tot">${tot} chats</div></div>`; }).join("");
  const plan = (items) => `<ol class="plan">${items.map(([h, p, tone, t], i) => `<li><span class="no">${i + 1}</span><div><h3>${h}</h3><p>${p}</p></div>${pill(tone, t)}</li>`).join("")}</ol>`;
  const marksGrid = () => `<div class="marks">${MARKS.map(([l, h, p, q]) => `<div class="mk"><div class="ml">${l}</div><h3>${h}</h3><p>${p}</p><div class="qq">${q}</div></div>`).join("")}</div>`;
  const agreeTile = (n) => tile(n.agreePct === null ? nomeas("rater agreement") : n.agreePct + "%", "Raters agree with each other", n.agreePct === null ? "Needs two raters on the same chats." : `${n.sharedAnswers} shared answers${n.lowN ? ". Few answers, so read it with care." : "."}`);

  /* ---- tabs ---- */
  function dashboard(n) {
    const D = S.lab.dash;
    return `<div class="grid g4">${tile(n.queue, "Chats in the queue", `${n.sample} sample, ${n.real} real, ${n.heldOut} held out`)}${tile(n.answers, "Answers saved", `${n.raters} ${n.raters === 1 ? "rater" : "raters"} so far`)}${agreeTile(n)}${tile(n.models ? n.models : nomeas("model results"), "Model results recorded", n.models ? "Written by the Mac after each training run." : "The Mac writes them after each training run.")}</div>
      ${TeachDash.body(D)}`;
  }
  function accuracy(n, st) {
    const sh = (st && st.share) || {}, has = st && Object.keys(sh).length, p = (k) => Math.round(100 * (sh[k] || 0));
    const segs = [["k-exact", "reader A", "a"], ["k-off", "reader B", "b"], ["k-wrong", "own marks", "n"], ["k-miss", "none", "z"]];
    const live = has ? `<div class="card"><h3>How raters answer</h3><p class="muted">Each answer picks reader A, reader B, the rater's own marks, or none. Share of all answers.</p><div class="brow wide"><div class="bwho">All raters</div><div class="sbar" role="img" aria-label="${segs.map((x) => p(x[2]) + "% " + x[1]).join(", ")}">${segs.filter((x) => p(x[2]) > 0).map((x) => `<span class="${x[0]}" data-flex="${p(x[2])}">${p(x[2])}%</span>`).join("")}</div></div><div class="key2">${segs.map((x) => `<span><i class="${x[0]}"></i>${x[1]}</span>`).join("")}</div></div>` : `<div class="callout">${nomeas("rater answers")} No rater has answered yet.</div>`;
    const tbl = `<div class="tblw"><table><caption class="vh">Example: what Hermit shows, local 14B model against Claude</caption><thead><tr><th scope="col">Measure</th><th scope="col" class="n">Local 14B</th><th scope="col" class="n">Claude</th><th scope="col">What it means</th></tr></thead><tbody>
        <tr><th scope="row">Patterns shown that are correct</th><td class="n">93%</td><td class="n">93%</td><td>The strongest part of the system.</td></tr>
        <tr><th scope="row">Real patterns found</th><td class="n">94%</td><td class="n">100%</td><td>Almost nothing is missed.</td></tr>
        <tr><th scope="row">Flags shown that are correct</th><td class="n">83%</td><td class="n">98%</td><td>Checks lifted the local model from 61%.</td></tr>
        <tr><th scope="row">Real flags found</th><td class="n">53%</td><td class="n">47%</td><td>Both miss about half.</td></tr>
        <tr><th scope="row">Harmless chats that show something</th><td class="n">1 of 22</td><td class="n">0 of 22</td><td>False alarms are mostly gone.</td></tr></tbody></table></div>
      <p class="sub">The chats are made up, so the numbers say how the system behaves, not how it agrees with people. With 41 chats, a gap of a few points is noise. High Risk has no test chats.</p>`;
    return `<h2 class="sec">Do people agree?</h2>
      <div class="grid g2">${agreeTile(n)}${tile(n.differ, "Chats where the two readers differ", "Counted from the queue.")}</div>
      <div class="gap">${live}</div>
      <p class="sub">Numbers for each rater, the known-answer scores and the list of disagreements are on the <a href="#dashboard">Teaching dashboard</a>.</p>
      <h2 class="sec">What Hermit shows</h2>
      ${example("Local 14B model against Claude", "From the 30 November 2026 test run on 41 made-up chats, 22 of them harmless. Not read from this dashboard.", tbl)}`;
  }
  function marks(n) {
    const miss = [["Mark T", [["Qwen 14B (base)", [["k-exact", 9, "exact"], ["k-off", 2, "off by one"], ["k-wrong", 2, "wrong message"], ["k-miss", 1, "missed"], ["k-extra", 6, "extra"]]], ["14B tuned (v1)", [["k-exact", 9, "exact"], ["k-off", 1, "off by one"], ["k-wrong", 3, "wrong message"], ["k-miss", 1, "missed"], ["k-extra", 3, "extra"]]]]],
      ["Mark I", [["Qwen 14B (base)", [["k-exact", 6, "exact"], ["k-off", 1, "off by one"], ["k-wrong", 4, "wrong message"], ["k-extra", 6, "extra"]]], ["14B tuned (v1)", [["k-exact", 7, "exact"], ["k-wrong", 2, "wrong message"], ["k-miss", 2, "missed"], ["k-extra", 5, "extra"]]]]],
      ["Mark E", [["Qwen 14B (base)", [["k-off", 1, "off by one"], ["k-miss", 2, "missed"], ["k-extra", 5, "extra"]]], ["14B tuned (v1)", [["k-miss", 3, "missed"], ["k-extra", 2, "extra"]]]]]];
    const scores = `<div class="tblw"><table><caption class="vh">Example: reader scores</caption><thead><tr><th scope="col">Reader</th><th scope="col" class="n">T within 1</th><th scope="col" class="n">I exact</th><th scope="col" class="n">E exact</th><th scope="col" class="n">Toxic precision</th><th scope="col" class="n">Toxic recall</th></tr></thead><tbody>
        <tr><th scope="row">Word rules</th><td class="n">0.00</td><td class="n">0.09</td><td class="n">0.00</td><td class="n">0.67</td><td class="n">0.19</td></tr>
        <tr><th scope="row">Qwen 7B</th><td class="n">0.79</td><td class="n">0.36</td><td class="n">0.00</td><td class="n">0.60</td><td class="n">0.43</td></tr>
        <tr><th scope="row">Qwen 14B (base)</th><td class="n">0.79</td><td class="n">0.55</td><td class="n">0.00</td><td class="n">0.50</td><td class="n">0.76</td></tr>
        <tr class="hl"><th scope="row">14B tuned on Claude labels (v1)</th><td class="n">0.71</td><td class="n">0.64</td><td class="n">0.00</td><td class="n">0.64</td><td class="n">0.67</td></tr></tbody></table></div>`;
    const missBody = `<p class="muted">Each bar counts the chats where the model or the answer had a mark. Chats where both have none are left out.</p>
      <div class="key2"><span><i class="k-exact"></i>Exact</span><span><i class="k-off"></i>Off by one message</span><span><i class="k-wrong"></i>Wrong message</span><span><i class="k-miss"></i>Missed</span><span><i class="k-extra"></i>Extra mark where the answer has none</span></div>
      ${miss.map(([m, rows]) => `<div class="card gap"><h3>${m}</h3>${bars(rows)}</div>`).join("")}`;
    return `<p class="lead">The model reads a chat and names the messages where it turns. People rate the same marks on the Rate chats screen.</p>
      <div class="callout">${n.differ ? `<b>${n.differ}</b> ${n.differ === 1 ? "chat in the queue has" : "chats in the queue have"} marks where the two readers differ.` : "No chat in the queue has marks where the two readers differ."} <a href="#rate">Rate them</a></div>
      ${marksGrid()}
      <p class="sub">Order: the first T, then the first I, then the first E, then B. T never shares a message with I or E. A chat can lack any mark. Source: docs/MARKS_DEFINITIONS_v2_DRAFT.md, a draft you have not confirmed yet.</p>
      <h2 class="sec">How the models score</h2>
      ${example("Reader scores", "40 made-up chats labelled by Claude. Not read from this dashboard.", scores)}
      ${example("How the 14B models miss", "Same 40 made-up chats. Not read from this dashboard.", missBody)}`;
  }
  function models(n, d) {
    const loop = loopStatus(n);
    const cands = `<div class="grid g3"><div class="card"><span class="pill p-good">In use</span><h3>Claude</h3><p class="muted">The best reader. It needs the consent tick, because the text goes to Anthropic.</p></div><div class="card"><span class="pill p-acc">Local candidate</span><h3>Qwen 14B</h3><p class="muted">Runs on your Mac with no cloud. Close to Claude on patterns, weaker on flags and escalation points.</p></div><div class="card"><span class="pill p-warn">Not promoted</span><h3>hermit-14b-v1</h3><p class="muted">The first tuned model. No clear gain over the base model on the small test set.</p></div></div>`;
    const steps = plan([["Find how the model misses", "Extra marks and wrong messages dominate.", "good", "Done"], ["Sharper definitions of T, I, E, B, D", "Drafted with test questions and an evidence check. Needs you to confirm.", "warn", "Needs you"], ["Split the task in two", "The model tags each message. Code works out I and E from the order rules.", "info", "Next"], ["More chats with a clear E", "Made-up chats built from the pattern table, where the marks are known by design.", "info", "Next"], ["Rater labels", "The only way to a real number for any mark.", "warn", "Needs raters"]]);
    return `<h2 class="sec">The loop</h2><p class="lead">Every improvement goes through the same five steps. The gate at the end stops a model that is not better from replacing the one in use.</p>
      <ol class="loop">${loop.map((s, i) => `<li class="step ${s.tone === "good" ? "done" : s.tone === "warn" ? "wait" : s.tone === "acc" ? "now" : ""}"><p class="pl">${pill(s.tone, s.pill)}</p><h3>${i + 1}. ${s.name}</h3><p>${esc(s.text)}</p><p class="livel"><b>${esc(s.live)}</b></p></li>`).join("")}</ol>
      <h2 class="sec">Results from the Mac</h2><div class="card">${TeachDash.modelsHTML(d && d.models)}</div>
      <h2 class="sec">Notes</h2>
      ${example("Candidate models", "From the 30 November 2026 notes. Not read from the dashboard.", cands)}
      ${example("How to raise I and E", "The plan from the 30 November 2026 notes. The statuses are not read from the dashboard.", steps)}`;
  }
  function study(n) {
    const steps = plan([["Three raters, 20 chats", "They mark T, I, E and B using only the definitions. Where they disagree, tighten the wording.", n.raters >= 3 ? "good" : "warn", n.raters >= 3 ? "Raters ready" : "Needs raters"], ["Pilot with 60 chats", "Measure how much raters agree with each other first, then with Hermit.", "info", "After step 1"], ["Retrain on rater labels", "Promote a model only through the gate.", "info", "After step 2"]]);
    return `<p class="lead">The goal is to show that people, the local model and other AI agree on where escalation happens. That agreement is what makes the numbers worth quoting.</p>
      <div class="grid g3">${tile(`${n.raters} <small>of 3</small>`, "Raters with answers", "The plan starts with three raters.")}${tile(n.answers, "Answers saved", "Both blocks count.")}${agreeTile(n)}</div>
      <h2 class="sec">The five marks, in plain words</h2>${marksGrid()}
      <h2 class="sec">Plan</h2>${steps}
      <details class="fold"><summary>Questions waiting for you</summary><ul><li>Does asking again after a clear no count as I? The evidence says yes when the no was clear.</li><li>May a chat start at I with no T? The evidence says yes.</li><li>Does silence alone count as B? The evidence says only after a fight.</li><li>Does rough talk between friends who keep laughing count as banter? Yes, when it is mutual, shows rapport and aims at play, not at a person.</li></ul></details>
      <p class="sub"><a href="#rate">Open the rating screen</a>. The plan and the questions come from docs/MARKS_DEFINITIONS_v2_DRAFT.md.</p>`;
  }

  /* ---- shell ---- */
  const tabnav = () => `<nav class="tabbar" aria-label="Results sections">${TABS.map(([k, t]) => `<a href="#${k}"${S.tab === k ? ' aria-current="page" class="on"' : ""}>${t}</a>`).join("")}</nav>`;
  function html() {
    const head = UI.head("Results", "How Ollama is learning and how the raters answer. Live numbers say so; notes from the test runs sit in fold-outs marked Example.");
    const L = S.lab;
    if (!L) return `${head}${tabnav()}<main class="labmain" id="labmain" tabindex="-1"><p class="loading">Loading…</p></main>`;
    const n = labNumbers(L.stats, L.dash, S.progress, S.list);
    const body = { dashboard: () => dashboard(n), accuracy: () => accuracy(n, L.stats), marks: () => marks(n), models: () => models(n, L.dash), study: () => study(n) }[S.tab] || (() => dashboard(n));
    return `${head}${tabnav()}<main class="labmain results" id="labmain" tabindex="-1">${body()}</main><div class="toast" role="status" aria-live="polite">${esc(S.msg)}</div>`;
  }
  function wire() {
    document.querySelectorAll("[data-flex]").forEach((e) => e.style.setProperty("flex", e.dataset.flex + " 1 0"));
    if (S.tab === "dashboard") TeachDash.wire();
    const bar = document.querySelector(".tabbar"), cur = bar && bar.querySelector("a.on"); if (cur) bar.scrollLeft = Math.max(0, cur.offsetLeft - (bar.clientWidth - cur.offsetWidth) / 2);      // centre the open tab inside the strip without moving the page
  }
  async function open() {
    S.view = "results"; render();
    try { const [stats, dash] = await Promise.all([api("/api/teach/stats"), api("/api/teach/dashboard")]); S.lab = { stats, dash }; S.dash = dash; await loadList(); } catch (e) { S.msg = e.message; }
    render();
  }
  return { html, wire, open, TABS };
})();
