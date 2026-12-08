/* The Hermit app opens this page as unlock.html#from-app so the signed-in owner can allow the Engine settings for 30 minutes (docs/OWNER_ENGINE_AND_DANGER_API.md).
   The page only answers the window that opened it, and only an origin the Master lists (owner session). On Allow it asks POST /api/owner/unlock and posts the token to that origin and no other. */
(function () {
  const $ = (id) => document.getElementById(id);
  const say = (t, bad) => { const s = $("u-state"); s.textContent = t; s.className = bad ? "notice bad" : "muted"; s.hidden = !t; };
  if (location.hash !== "#from-app" || !window.opener) { say("Open this page from the Hermit app: Settings, Engine, Unlock as owner."); return; }
  let origins = [], pending = null, busy = false;
  const toApp = (msg, origin) => { try { window.opener.postMessage(msg, origin); } catch (e) { /* the app tab was closed */ } };
  async function api(path, body) {
    const r = await fetch(path, body === undefined ? { credentials: "same-origin" } : { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const d = await r.json().catch(() => ({}));
    if (r.status === 401) throw new Error("You are not signed in. Sign in to the owner dashboard in this tab, then press Unlock as owner in the app again.");
    if (r.status === 404) throw new Error("Only the Felixa owner can do this.");
    if (!r.ok) throw new Error(d.error || "The dashboard answered " + r.status + ".");
    return d;
  }
  function done(text, bad) { $("u-ask").hidden = true; $("u-btns").hidden = true; say(text, bad); pending = null; }
  window.addEventListener("message", (ev) => {
    if (ev.source !== window.opener || !origins.includes(ev.origin) || !ev.data || ev.data.type !== "hermit-owner-unlock-request" || pending || busy) return;
    pending = ev.origin; $("u-origin").textContent = ev.origin; $("u-ask").hidden = false; $("u-btns").hidden = false; say("");
  });
  $("u-allow").addEventListener("click", async () => {
    if (!pending || busy) return; busy = true; const o = pending;
    try {
      const d = await api("/api/owner/unlock", { origin: o });
      toApp({ type: "hermit-owner-unlock", token: d.token, expires: d.expires }, o);
      done("Allowed. The Hermit page can change the engine settings until " + new Date(d.expires * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) + ". You can close this tab.");
    } catch (e) { done(e.message || "It did not work.", true); toApp({ type: "hermit-owner-unlock", cancelled: true }, o); } finally { busy = false; }
  });
  $("u-cancel").addEventListener("click", () => { if (!pending) return; toApp({ type: "hermit-owner-unlock", cancelled: true }, pending); done("Cancelled. Nothing was allowed."); });
  api("/api/owner/unlock").then((d) => {
    origins = d.app_origins || [];
    for (const o of origins) toApp({ type: "hermit-owner-unlock-ready" }, o);       // only the window at that origin receives it
    say("Waiting for the Hermit app ...");
  }).catch((e) => say(e.message, true));
})();
