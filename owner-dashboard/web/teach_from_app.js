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
    if (r.status === 401) throw new Error("You are not signed in. Sign in to the owner dashboard in this tab, then press Add to Training Lab queue in the app again.");
    if (r.status === 404) throw new Error("Only the owner can add to the Training Lab queue.");
    if (!r.ok) throw new Error(d.error || "The dashboard answered " + r.status + ".");
    return d;
  }
  async function start(ev, m) {
    if (busy) return; busy = true;
    try {
      const s = await call("/api/teach/from-app", { rights: m.rights === true, claude: m.claude === true, messages: m.messages });
      say("Reading the chat ...");
      for (let i = 0; i < 7200; i++) {
        const j = await call("/api/teach/upload/" + s.job);
        if (j.state === "done") { say("Done. Added " + j.added + " window" + (j.added === 1 ? "" : "s") + ". You can close this tab or "); const a = document.createElement("a"); a.href = "#rate"; a.textContent = "open the Training Lab"; box.appendChild(a); back(ev, { state: "done", job: j }); return; }
        if (j.state === "failed") throw new Error(j.error || "The readers could not finish.");
        if (j.state === "cancelled") throw new Error("The import was cancelled.");
        say("Reading windows: " + (j.a_done || 0) + " of " + (j.windows || "?") + " by reader A, " + (j.b_done || 0) + " by reader B ...");
        back(ev, { state: "reading", job: j });
        await new Promise((k) => setTimeout(k, 1000));
      }
      throw new Error("The readers took too long.");
    } catch (e) { fail(ev, e.message || "It did not work."); } finally { busy = false; }
  }
  window.addEventListener("message", (ev) => {
    if (ev.source !== window.opener || !origins.includes(ev.origin) || !ev.data || ev.data.type !== "hermit-teach-chat") return;
    start(ev, ev.data);
  });
  (async () => {
    try {
      const me = await call("/api/teach/me");
      if (!me.owner) throw new Error("Only the owner can add to the Training Lab queue.");
      origins = me.app_origins || [];
      for (const o of origins) { try { window.opener.postMessage({ type: "hermit-teach-ready" }, o); } catch (e) { /* not that origin */ } }
    } catch (e) { say(e.message); }
  })();
})();
