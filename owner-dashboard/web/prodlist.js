/* The products of one account, one row each: Hermit (or Wizard), Phantom, Decipher, VIP, Wizard.
   Every row folds open, and every row has one switch. The Manage Access card and the folder page draw it the same way. */
(() => {
  "use strict";
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const LABEL = { analysis: "New analysis", upload: "Upload chats and screenshots", live: "Live (Radar, live sources)", stage: "Stage chart and Profiles", escalation: "Escalation (FEM)", toxic: "Toxic (TEM)", deescalation: "De-escalation (DEM)", patternmap: "Pattern Map", results: "Results and Insights", predictive: "Forecast", tension: "Tension layer", decipher: "Deciphier", chat: "Felixa Chat", teach: "Sharing chats for training", tracks: "Track graphs", highrisk: "High Risk", pdf: "Report", vibe: "Vibe Check", sentiment: "Sentiment", heated: "Heated language", empathy: "Empathy", badges: "Badges & Alerts", health: "Community Health" };
  const ABOUT = { health: "The community overview and trends: Vibe Check, Sentiment, Badges & Alerts, Heated language and Empathy." };
  const PER = { month: "per month", year: "per year", once: "one time", days60: "every 60 days", days90: "every 90 days", months6: "every 6 months" };
  const day = (ts) => (ts ? new Date(ts * 1000).toISOString().slice(0, 10) : "");
  const INFO = "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 8h.01M11 12h1v5h1", CHEV = "M6 9l6 6 6-6";
  const icon = (d, title, cls, fn) => { const b = el("button", "pl-i " + (cls || "")); b.type = "button"; b.title = title; b.setAttribute("aria-label", title); b.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="' + d + '"/></svg>'; b.addEventListener("click", (e) => { e.stopPropagation(); fn(b); }); return b; };

  async function render(pane, o, ctx) {
    const open = ctx.open || (ctx.open = {}), box = el("div", "pl"), msg = el("p", "pl-msg"); msg.hidden = true; box.append(msg);
    const say = (t, bad) => { msg.textContent = t; msg.className = "pl-msg" + (bad ? " bad" : ""); msg.hidden = !t; };
    const run = async (fn, ok) => { try { await fn(); await ctx.reload(ok); } catch (e) { if (e && e.message !== "signed out") say(e.message || "Could not save.", true); } };
    const wiz = !!(o.profile && o.profile.plan === "personal"), pid = o.product || "hermit", prod = (ctx.products || {})[pid] || {};
    const vipOn = (o.vip_until || 0) * 1000 >= Date.now(), phantomOn = (o.engine_models || []).includes("phantom"), n = o.decipher_qty || 0;
    const cat = async (p) => { try { return await ctx.get("api/license/admin/options?product=" + encodeURIComponent(p)); } catch (e) { return { items: [], currency: o.currency || "USD" }; } };

    /* a list of functions, one checkbox each; all on, all off, and one Save that asks once */
    const functions = (items, have, cur, save, skipKey) => {
      const wrap = el("div", "pl-fns"), list = el("div", "pl-list"), bx = {};
      for (const it of items) {
        const l = el("label", "pl-fn"), c = document.createElement("input"); c.type = "checkbox"; c.checked = have[it.key] !== false; bx[it.key] = c;
        const t = el("span", "pl-ft"), top = el("span", "pl-fh"), about = it.description || ABOUT[it.key]; top.append(el("b", "", it.label || LABEL[it.key] || it.key)); t.append(top);
        if (about) { const s = el("small", "", about); s.hidden = true; top.append(icon(INFO, "What it does", "pl-fi", () => { s.hidden = !s.hidden; })); t.append(s); }
        const tag = it.key === "analysis" ? "Part of every plan" : it.price_cents ? (it.price_cents / 100).toFixed(2) + " " + (cur || "") + " " + (PER[it.period] || "") : "Included";
        l.append(c, t, el("span", "pl-fp", tag)); list.append(l);
      }
      const all = el("div", "pl-all"); for (const [t, v] of [["All on", true], ["All off", false]]) { const b = el("button", "pl-sm", t); b.type = "button"; b.addEventListener("click", () => { for (const k of Object.keys(bx)) if (k !== skipKey || v) bx[k].checked = v; }); all.append(b); }
      const bar = el("div", "pl-save"), back = () => { bar.textContent = ""; const b = el("button", "pl-go", "Save"); b.type = "button"; b.addEventListener("click", () => { const body = {}; for (const k of Object.keys(bx)) if (bx[k].checked !== (have[k] !== false)) body[k] = bx[k].checked; if (!Object.keys(body).length) { say("Nothing changed."); return; } say(""); ask(bar, "Save", () => run(() => save(body), "Saved."), back); }); bar.append(b); };
      back(); wrap.append(all, list, bar); return wrap;
    };
    /* one question, asked once in the same row */
    function ask(host, label, fn, back) {
      host.textContent = "";
      const yes = el("button", "pl-conf yes", label), no = el("button", "pl-conf", "Cancel"); yes.type = no.type = "button";
      yes.addEventListener("click", async (e) => { e.stopPropagation(); yes.disabled = true; yes.textContent = "…"; try { await fn(); } catch (er) { yes.textContent = "Could not"; setTimeout(back, 1800); } });
      no.addEventListener("click", (e) => { e.stopPropagation(); back(); });
      host.append(yes, no); yes.focus();
    }
    /* one row: the name, a chevron that folds it open, and one switch */
    const row = (name, sub, on, sw, fold) => {
      const key = o.org_id + ":" + (o.id || "") + ":" + name, r = el("div", "pl-row"), f = el("div", "pl-fold"); f.append(...[].concat(fold || []));
      f.hidden = !open[key];
      const cv = icon(CHEV, "Open " + name, (open[key] ? "on " : "") + "pl-cv", () => { f.hidden = !f.hidden; open[key] = !f.hidden; cv.classList.toggle("on", !f.hidden); });
      const nm = el("div", "pl-n"); nm.append(el("b", "", name), el("small", "", sub));
      const host = el("span", "pl-act");
      const draw = () => {
        host.textContent = ""; const b = el("button", "pl-sw" + (on ? " on" : "")); b.type = "button"; b.setAttribute("role", "switch"); b.setAttribute("aria-checked", String(on)); b.title = sw.title || (on ? "Switch off" : "Switch on"); b.setAttribute("aria-label", name + (on ? ": on" : ": off"));
        b.innerHTML = "<i></i>";
        if (!sw.fn) { b.disabled = true; b.title = sw.title || ""; } else b.addEventListener("click", () => { say(""); ask(host, sw.ask, () => run(sw.fn, sw.ok), draw); });
        host.append(b);
      };
      draw(); r.append(cv, nm, host); box.append(r, f);
    };

    const fnCat = await cat(wiz ? "hermit" : pid);

    /* 1. the main product */
    if (wiz) {
      const fns = (o.wizard_functions || []).map((f) => ({ key: f.key, label: f.label, description: f.description })), have = o.wizard || {}, any = fns.some((f) => f.key !== "analysis" && have[f.key] !== false);
      const all = (v) => Object.fromEntries(fns.filter((f) => f.key !== "analysis").map((f) => [f.key, v]));
      row("Wizard", "This is a Wizard account", any, { ask: any ? "Switch off" : "Switch on", fn: () => ctx.post("api/license/admin/wizard", { org_id: o.org_id, switches: all(!any) }), ok: "Saved." }, functions(fns, have, "", (b) => ctx.post("api/license/admin/wizard", { org_id: o.org_id, switches: b })));
    } else {
      const by = Object.fromEntries((fnCat.items || []).map((i) => [i.key, i])), keys = prod.feature_keys || Object.keys(o.features || {}), have = o.features || {};
      const items = keys.map((k) => by[k] || { key: k, label: LABEL[k] || k }), any = keys.some((k) => k !== "analysis" && have[k] !== false);
      const allv = (v) => Object.fromEntries(keys.filter((k) => k !== "analysis").map((k) => [k, v]));
      row(prod.name || "Felixa Hermit", "The main product of this account", any, { ask: any ? "Switch off" : "Switch on", fn: () => ctx.post("api/license/admin/set", { org_id: o.org_id, features: allv(!any) }), ok: "Saved." }, functions(items, have, fnCat.currency || o.currency, (b) => ctx.post("api/license/admin/set", { org_id: o.org_id, features: b })));
    }
    /* 2. Phantom */
    if (!wiz && pid === "hermit" && !ctx.personal) {
      const pc = phantomOn ? await cat("phantom") : null;
      const fold = phantomOn ? functions(pc.items || [], o.phantom_features || {}, pc.currency || o.currency, (b) => ctx.post("api/license/admin/phantom", { org_id: o.org_id, switches: b })) : el("p", "pl-note", "Switch Phantom on to choose its functions.");
      row("Felixa Phantom", "Added on its own", phantomOn, { ask: phantomOn ? "Switch off" : "Switch on", fn: () => ctx.post("api/addons", { org_id: o.org_id, addon: "phantom", enabled: !phantomOn }), ok: "Saved." }, fold);
    }
    /* 2b. Environment setup, an optional add-on: off until it is switched on */
    { let env = { enabled: false, searches: 0, cents: 0 }, cur = "USD";
      try { const pr = await ctx.get("api/price?days=30"); cur = (pr.billing && pr.billing.currency) || cur; const b = ((pr.billing || {}).organizations || []).find((x) => x.id === o.org_id); if (b && b.environment) env = b.environment; } catch (e) { /* the row still shows its switch */ }
      row("Environment setup", env.enabled ? env.searches + " searches · " + (env.cents / 100).toFixed(2) + " " + cur : "Optional add-on", env.enabled, { ask: env.enabled ? "Switch off" : "Switch on", fn: () => ctx.post("api/addons", { org_id: o.org_id, addon: "environment", enabled: !env.enabled }), ok: "Saved." },
        el("p", "pl-note", "It looks up a game, channel, server, community, company or platform by name, never a person. Each setup is billed once, whichever sources answer. Free sources (Wikipedia, Wikidata) come first. Each organization connects its own YouTube, Twitch and Reddit keys in its panel.")); }
    /* 3. Decipher */
    { const f = el("div", "pl-plain"), bar = el("div", "pl-save"); f.append(el("p", "pl-note", n ? "Bought " + n + (n === 1 ? " time." : " times.") + " A purchase stays on record." : "Not bought yet."));
      const back = () => { bar.textContent = ""; const b = el("button", "pl-go", n ? "Record another purchase" : "Record a purchase"); b.type = "button"; b.addEventListener("click", () => { say(""); ask(bar, "Record", () => run(() => ctx.post("api/purchases", { org_id: o.org_id, qty: 1 }), "Recorded."), back); }); bar.append(b); if (ctx.openDecipher) { const op = el("button", "pl-sm", "Open"); op.type = "button"; op.addEventListener("click", ctx.openDecipher); bar.append(op); } };
      back(); f.append(bar);
      row("Decipher", n ? "Bought " + n + (n === 1 ? " time" : " times") : "Not bought yet", n > 0, n > 0 ? { title: "Bought. A purchase stays on record." } : { ask: "Record", fn: () => ctx.post("api/purchases", { org_id: o.org_id, qty: 1 }), ok: "Recorded." }, f); }
    /* 4. VIP */
    { const give = () => { if (!o.contact_email) throw new Error("This account has no e-mail address."); return ctx.post("api/license/admin/vip", { email: o.contact_email, days: 31 }); };
      const f = el("div", "pl-plain"), bar = el("div", "pl-save"); f.append(el("p", "pl-note", vipOn ? "VIP runs until " + day(o.vip_until) + "." : "Not active. One person, paid or given by you."));
      const back = () => { bar.textContent = ""; const b = el("button", "pl-go", vipOn ? "Add 31 days" : "Give 31 days"); b.type = "button"; b.addEventListener("click", () => { say(""); ask(bar, "Give", () => run(give, "VIP added."), back); }); bar.append(b); };
      back(); f.append(bar);
      row("Felixa VIP", vipOn ? "Until " + day(o.vip_until) : "For one person", vipOn, vipOn ? { title: "Active until " + day(o.vip_until) } : { ask: "Give 31 days", fn: give, ok: "VIP added." }, f); }
    /* 5. Wizard, for an account that is not a Wizard account */
    if (!wiz) row("Wizard", "Personal use", false, { title: "People start Wizard from its own page" }, el("p", "pl-note", "People start Wizard from its own page."));
    pane.append(box);
  }
  window.mxProducts = { render };
})();
