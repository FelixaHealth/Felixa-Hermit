/* 'Add to Teach queue' from the Hermit app. The app opens this page as teach.html#from-app and, once this page says it is ready, hands over the analysed chat with postMessage.
   Accepted only from the window that opened this page and only from an origin in /api/teach/me app_origins (owner only). The chat then goes to /api/teach/from-app with the owner's signed-in session
   of THIS page: no ingest key, nothing cross-origin. Progress and the result are shown here and sent back to the app. */
(function () {
  if (location.hash !== "#from-app" || !window.opener) return;
  const box = document.createElement("div");
  box.setAttribute("role", "status"); box.setAttribute("aria-live", "polite");
  box.style.cssText = "position:fixed;top:0;left:0;right:0;z-index:50;padding:10px 16px;background:#fff7e6;border-bottom:1px solid #e0b85c;color:#222;font:14px system-ui,sans-serif";
  const say = (t) => { box.textContent = t; };
  if (document.body) document.body.appendChild(box);
  say("Waiting for the chat from the Hermit app ...");
  let origins = [], busy = false;
  const back = (ev, msg) => { try { ev.source.postMessage({ type: "hermit-teach-status", ...msg }, ev.origin); } catch (e) { /* the app tab was closed */ } };
  const fail = (ev, text) => { say(text); back(ev, { state: "error", error: text }); };
  async function call(path, body) {
    const r = await fetch(path, body === undefined ? { credentials: "same-origin" } : { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const d = await r.json().catch(() => ({}));
    if (r.status === 401) throw new Error("You are not signed in. Sign in to the owner dashboard in this tab, then press Add to Teach queue in the app again.");
    if (r.status === 404) throw new Error("Only the owner can add to the Teach queue.");
    if (!r.ok) throw new Error(d.error || "The dashboard answered " + r.status + ".");
    return d;
  }
  /* Follows a job until it is done, saying what it does here and in the app. `app` also sends the new typed messages of the Claude-login route (docs/TEACH_CLAUDE_API.md). */
  async function follow(ev, jobId, app) {
    for (let i = 0; i < 7200; i++) {
      const j = await call("/api/teach/upload/" + jobId);
      if (j.state === "done") {
        say("Done. Added " + j.added + " window" + (j.added === 1 ? "" : "s") + ". You can close this tab or "); const a = document.createElement("a"); a.href = "#rate"; a.textContent = "open Teach"; box.appendChild(a);
        back(ev, { state: "done", job: j });
        if (app) { const { id, cancel, ...counts } = j; try { ev.source.postMessage({ type: "hermit-teach-done", ...counts }, ev.origin); } catch (e) { /* the app tab was closed */ } }
        return;
      }
      if (j.state === "failed") throw new Error(j.error || "The readers could not finish.");
      if (j.state === "cancelled") throw new Error(j.error || "The import was cancelled.");
      const text = app ? "Waiting for Claude's readings (reader A: " + (j.a_done || 0) + " of " + (j.windows || "?") + " windows, reader B: " + (j.b_done || 0) + ") ..." : "Reading windows: " + (j.a_done || 0) + " of " + (j.windows || "?") + " by reader A, " + (j.b_done || 0) + " by reader B ...";
      say(text);
      back(ev, { state: "reading", job: j });
      if (app && j.step !== "waiting_claude") { try { ev.source.postMessage({ type: "hermit-teach-progress", text }, ev.origin); } catch (e) { /* closed */ } }
      await new Promise((k) => setTimeout(k, 1000));
    }
    throw new Error("The readers took too long.");
  }
  async function start(ev, m) {
    if (busy) return; busy = true;
    try {
      const s = await call("/api/teach/from-app", { rights: m.rights === true, claude: m.claude === true, messages: m.messages });
      say("Reading the chat ...");
      await follow(ev, s.job, false);
    } catch (e) { fail(ev, e.message || "It did not work."); } finally { busy = false; }
  }
  /* 'Read with my Claude login': the Master masks and cuts the chat and sends the masked windows back; the app reads each one with the owner's Claude login (the Master never calls Claude)
     and sends the readings, which become reader B. Only the window that opened this page may answer, and only with the job id this page is waiting for. */
  let waitingFor = null;
  async function startApp(ev, m) {
    if (busy) return; busy = true;
    const toApp = (msg) => { try { ev.source.postMessage(msg, ev.origin); } catch (e) { /* the app tab was closed */ } };
    try {
      const b = await call("/api/teach/from-app/begin", { rights: m.rights === true, messages: m.messages });
      if (b.already_in_queue) {
        say("This chat is already in the Teach queue (" + b.duplicates + " window" + (b.duplicates === 1 ? "" : "s") + "). Nothing was added twice.");
        back(ev, { state: "done", job: { added: 0, duplicates: b.duplicates, already_in_queue: true } });
        toApp({ type: "hermit-teach-done", added: 0, duplicates: b.duplicates, already_in_queue: true }); return;
      }
      say("Sent " + b.windows.length + " masked window" + (b.windows.length === 1 ? "" : "s") + " to the app. Waiting for Claude's readings ...");
      const got = new Promise((resolve, reject) => { waitingFor = { job: b.job_id, resolve, reject }; });
      toApp({ type: "hermit-teach-windows", job_id: b.job_id, windows: b.windows });
      const watch = (async () => {                                   // the job can end on its own (reader A failed, it was cancelled, the Master gave up waiting)
        for (let i = 0; i < 7200 && waitingFor; i++) {
          await new Promise((k) => setTimeout(k, 5000));
          if (!waitingFor) return;
          const j = await call("/api/teach/upload/" + b.job_id);
          if (j.state === "failed" || j.state === "cancelled") { const w = waitingFor; waitingFor = null; w.reject(new Error(j.error || (j.state === "cancelled" ? "The import was cancelled." : "The readers could not finish."))); return; }
        }
      })();
      watch.catch(() => {});
      const results = await got;
      waitingFor = null;
      say("Got " + results.length + " reading" + (results.length === 1 ? "" : "s") + " from Claude. Queuing ...");
      await call("/api/teach/from-app/claude", { job_id: b.job_id, results });
      await follow(ev, b.job_id, true);
    } catch (e) {
      waitingFor = null; const text = e.message || "It did not work."; fail(ev, text);
      toApp({ type: "hermit-teach-error", message: text });
    } finally { busy = false; }
  }
  window.addEventListener("message", (ev) => {
    if (ev.source !== window.opener || !origins.includes(ev.origin) || !ev.data) return;
    if (ev.data.type === "hermit-teach-chat") { if (ev.data.claude === "app") startApp(ev, ev.data); else start(ev, ev.data); return; }
    if (ev.data.type === "hermit-teach-claude" && waitingFor && ev.data.job_id === waitingFor.job && Array.isArray(ev.data.results)) { const w = waitingFor; waitingFor = null; w.resolve(ev.data.results); }
  });
  (async () => {
    try {
      const me = await call("/api/teach/me");
      if (!me.owner) throw new Error("Only the owner can add to the Teach queue.");
      origins = me.app_origins || [];
      for (const o of origins) { try { window.opener.postMessage({ type: "hermit-teach-ready" }, o); } catch (e) { /* not that origin */ } }
    } catch (e) { say(e.message); }
  })();
})();
