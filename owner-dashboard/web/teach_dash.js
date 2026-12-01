/* Teaching dashboard (owner only): how each rater answers, how raters agree, the known-answer scores, and how the model is learning.
   Loaded before teach.js; it uses S, api, esc, $, render, showChat and the set-up panel (toolsHTML) from teach.js when they are called. */
const TeachDash = (() => {
  const pct = (v) => (v === null || v === undefined ? "–" : v + "%");
  const tone = (v) => (v === null || v === undefined ? "na" : v >= 80 ? "good" : v >= 60 ? "mid" : "low");
  const bar = (v) => `<svg class="mbar" width="64" height="8" viewBox="0 0 64 8" aria-hidden="true"><rect width="64" height="8" rx="4" class="mb0"/><rect width="${v === null || v === undefined ? 0 : Math.round(0.64 * v)}" height="8" rx="4" class="mb1 t-${tone(v)}"/></svg>`;
  const lown = (p) => (p.low_n ? ' <span class="lown" title="Fewer than 30 shared chats. Do not read much into this number.">low n</span>' : "");
  const cellPair = (p) => `<td class="num ${tone(p.pct)}"><b>${pct(p.pct)}</b>${bar(p.pct)}<small>${p.agree} of ${p.shared} chats${lown(p)}</small></td>`;
  const BLOCK = { tie: "Turning points", th: "Danger" };

  /* ---- the learning curve: score against the number of chats the model was trained on ---- */
  const SERIES = [["T_exact", "T", "#8A5A00", "M"], ["I_exact", "I", "#B8470D", "C"], ["E_exact", "E", "#C92D2D", "S"]];
  function curve(models) {
    const W = 640, H = 280, L = 44, R = 56, Tp = 14, B = 44, xs = models.map((m) => m.n_train_chats), maxX = Math.max(1, ...xs), minX = Math.min(...xs);
    const x = (n) => L + (maxX === minX ? (W - L - R) / 2 : ((n - minX) / (maxX - minX)) * (W - L - R)), y = (v) => Tp + (1 - v / 100) * (H - Tp - B);
    const grid = [0, 25, 50, 75, 100].map((g) => `<line x1="${L}" x2="${W - R}" y1="${y(g)}" y2="${y(g)}" class="gl"/><text x="${L - 6}" y="${y(g) + 4}" text-anchor="end" class="ax">${g}%</text>`).join("");
    const xt = models.map((m) => `<text x="${x(m.n_train_chats)}" y="${H - B + 16}" text-anchor="middle" class="ax">${m.n_train_chats}</text>`).join("");
    const lines = SERIES.map(([k, name, col, shape]) => {
      const pts = models.filter((m) => m.report[k] !== undefined).map((m) => [x(m.n_train_chats), y(m.report[k]), m.report[k], m]);
      if (!pts.length) return "";
      const mark = ([px, py]) => (shape === "M" ? `<circle cx="${px}" cy="${py}" r="5" fill="${col}"/>` : shape === "C" ? `<rect x="${px - 5}" y="${py - 5}" width="10" height="10" fill="${col}"/>` : `<path d="M${px} ${py - 6}L${px + 6} ${py + 5}L${px - 6} ${py + 5}Z" fill="${col}"/>`);
      const last = pts[pts.length - 1];
      return `<g><polyline fill="none" stroke="${col}" stroke-width="2.5" points="${pts.map((p) => p[0] + "," + p[1]).join(" ")}"/>${pts.map(mark).join("")}<text x="${last[0] + 10}" y="${last[1] + 4}" class="sl" fill="${col}">${name} ${last[2]}%</text></g>`;
    }).join("");
    return `<svg class="curve" viewBox="0 0 ${W} ${H}" role="img" aria-label="Learning curve: how often the model puts T, I and E on exactly the right message, by the number of chats it was trained on. The table below has the same numbers.">${grid}${xt}<text x="${(L + W - R) / 2}" y="${H - 6}" text-anchor="middle" class="ax">Chats the model was trained on</text>${lines}</svg>
      <ul class="key" aria-hidden="true">${SERIES.map(([k, n, c, s]) => `<li><svg width="16" height="14" viewBox="0 0 16 14"><line x1="0" x2="16" y1="7" y2="7" stroke="${c}" stroke-width="2.5"/>${s === "M" ? `<circle cx="8" cy="7" r="4" fill="${c}"/>` : s === "C" ? `<rect x="4" y="3" width="8" height="8" fill="${c}"/>` : `<path d="M8 2L13 11L3 11Z" fill="${c}"/>`}</svg>${n} exactly right</li>`).join("")}</ul>`;
  }
  const gateText = (g) => (g === true ? "Passed" : g === false ? "Not passed" : typeof g === "string" ? esc(g) : g && typeof g === "object" ? (g.passed === true ? "Passed" : g.passed === false ? "Not passed" : "See report") : "–");
  const num = (v, suffix = "%") => (v === undefined ? "–" : v + suffix);
  function modelsHTML(m) {
    if (!m || !m.found) return `<p class="empty2"><b>No model results yet.</b> After each training run the Mac writes <code>models.json</code> next to the dashboard data, and the curve appears here. Nothing is shown until then.</p>`;
    const ms = m.models, last = ms[ms.length - 1];
    const note = ms.length < 2 ? '<p class="sub">One model so far. The curve needs two or more models to show a trend.</p>' : "";
    return `${curve(ms)}${note}<div class="tscroll"><table class="grid" aria-label="Model results"><thead><tr><th>Model</th><th>Date</th><th>Chats trained on</th><th>T exact</th><th>I exact</th><th>E exact</th><th>Toxic precision</th><th>Toxic recall</th><th>High Risk recall</th><th>False alarms per 100</th><th>Gate</th></tr></thead><tbody>${ms.map((r) => `<tr${r === last ? ' class="latest"' : ""}><th scope="row">${esc(r.version || "–")}</th><td>${esc(r.date || "–")}</td><td class="num">${r.n_train_chats}</td><td class="num">${num(r.report.T_exact)}</td><td class="num">${num(r.report.I_exact)}</td><td class="num">${num(r.report.E_exact)}</td><td class="num">${num(r.report.toxic_precision)}</td><td class="num">${num(r.report.toxic_recall)}</td><td class="num">${num(r.report.high_risk_recall)}</td><td class="num">${num(r.report.false_alarms_per_100, "")}</td><td>${gateText(r.gate)}</td></tr>`).join("")}</tbody></table></div>`;
  }

  /* ---- raters ---- */
  function goldText(g) {
    if (!g) return '<span class="sub">none yet</span>';
    const f = (ok, n) => (n ? `${ok} of ${n}` : "–");
    return `Marks ${f(g.tie_ok, g.tie_n)}<br>Danger ${f(g.danger_ok, g.danger_n)}${g.pattern_n ? `<br>Pattern ${f(g.pattern_ok, g.pattern_n)}` : ""}`;
  }
  function ratersHTML(d) {
    if (!d.raters.length) return '<p class="empty2">No answers yet. The numbers appear after raters answer chats.</p>';
    return `<div class="tscroll"><table class="grid" aria-label="Raters"><thead><tr><th>Rater</th><th>Answers</th><th>Chats</th><th>Agreed with reader A</th><th>Reader B</th><th>Own marks</th><th>None</th><th>Average time</th><th>Agrees with the other raters</th><th>Known answers (only you see this)</th></tr></thead><tbody>
      ${d.raters.map((r) => `<tr><th scope="row">${esc(r.rater_id)}${r.flag ? `<span class="flag" title="${esc(r.flag)}">Check</span>` : ""}</th><td class="num">${r.answers}</td><td class="num">${r.chats}</td>${["a", "b", "n", "z"].map((k) => `<td class="num">${r.answers ? Math.round(100 * r.share[k]) + "%" : "–"}</td>`).join("")}<td class="num">${r.avg_seconds === null ? "–" : r.avg_seconds + " s"}</td><td class="num ${tone(r.agree_pct)}"><b>${pct(r.agree_pct)}</b>${bar(r.agree_pct)}<small>${r.agree_shared ? r.agree_shared + " shared answers" : "no shared chats yet"}${r.agree_shared && r.agree_shared < d.low_n ? ' <span class="lown">low n</span>' : ""}</small></td><td>${goldText(r.gold)}</td></tr>${r.flag ? `<tr class="flagrow"><td colspan="10"><b>${esc(r.rater_id)}:</b> ${esc(r.flag)}</td></tr>` : ""}`).join("")}</tbody></table></div>
      <p class="sub">Reader A and reader B are the two readers of each chat (usually Ollama and Claude). "Agreed with" counts how often the rater picked that reader's marks.</p>`;
  }
  function pairsHTML(d) {
    if (!d.pairs.length) return '<p class="empty2">No two raters have answered the same chat yet.</p>';
    return `<div class="tscroll"><table class="grid" aria-label="Agreement between raters"><thead><tr><th>Raters</th><th>Turning points: T, I and E on exactly the same messages</th><th>Danger: both say Toxic or High Risk is there, or both say not</th></tr></thead><tbody>${d.pairs.map((p) => `<tr><th scope="row">${esc(p.a)} and ${esc(p.b)}</th>${cellPair(p.tie)}${cellPair(p.danger)}</tr>`).join("")}</tbody></table></div>
      <p class="sub">Only chats both raters answered count. A chat a rater left for someone else does not count. "Low n" means fewer than ${d.low_n} shared chats.</p>`;
  }
  function disHTML(d) {
    if (!d.disagreement_count) return '<p class="empty2">No disagreements. Every shared answer matches.</p>';
    const rows = d.disagreements.slice(0, 40);
    return `<p class="sub">${d.disagreement_count} ${d.disagreement_count === 1 ? "answer where" : "answers where"} raters differ. Open one, then answer it yourself. Your answer is the newest, so it is the one the training file uses.</p>
      <ul class="dislist">${rows.map((x) => `<li><div><b>${esc(x.item)}</b> <span class="blk2">${BLOCK[x.block]}</span>${x.gold ? ' <span class="badge gold">Known answer</span>' : ""}<ul>${x.picks.map((p) => `<li><b>${esc(p.rater_id)}</b> ${esc(p.says)}</li>`).join("")}</ul></div><button class="b chg" data-adj="${esc(x.item)}">Open this chat</button></li>`).join("")}</ul>${d.disagreement_count > rows.length ? `<p class="sub">Showing the first ${rows.length}.</p>` : ""}`;
  }

  function html() {
    const D = S.dash;
    if (!D) return `<main class="dashpage"><h2>Teaching dashboard</h2><p>Loading…</p></main>`;
    const anyAnswers = D.raters.reduce((s, r) => s + r.answers, 0);
    return `<main class="dashpage"><div class="dashhead"><h2>Teaching dashboard</h2><p class="sub">${D.raters.length} ${D.raters.length === 1 ? "rater" : "raters"} · ${anyAnswers} answers · ${D.gold_items} known-answer ${D.gold_items === 1 ? "chat" : "chats"}. Raters are shown by ID. Only you see this page.</p></div>
      <section class="panel" aria-labelledby="h-model"><h2 id="h-model">How is the model learning?</h2>${modelsHTML(D.models)}</section>
      <section class="panel" aria-labelledby="h-raters"><h2 id="h-raters">Raters</h2>${ratersHTML(D)}</section>
      <section class="panel" aria-labelledby="h-pairs"><h2 id="h-pairs">How the raters agree with each other</h2>${pairsHTML(D)}</section>
      <section class="panel" aria-labelledby="h-dis"><h2 id="h-dis">Disagreements to settle</h2>${disHTML(D)}</section>
      ${toolsHTML()}<div class="toast" role="status" aria-live="polite">${esc(S.msg)}</div></main>`;
  }
  function wire() {
    wireTools();
    document.querySelectorAll("[data-adj]").forEach((b) => (b.onclick = async () => {
      try { await showChat(b.dataset.adj); S.view = "play"; setHash("rate"); S.msg = "Answer this chat yourself. Your answer replaces the others in the training file."; render(); window.scrollTo(0, 0); }
      catch (e) { S.msg = e.message; render(); }
    }));
  }
  async function open() {
    S.view = "dash"; S.dash = null; S.tdata = null; render();
    try { const [d] = await Promise.all([api("/api/teach/dashboard"), loadTools()]); S.dash = d; } catch (e) { S.msg = e.message; S.view = "play"; }
    render();
  }
  return { html, wire, open, modelsHTML, pct, tone };
})();
