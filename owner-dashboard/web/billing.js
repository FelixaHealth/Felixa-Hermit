/* Billing: every product and function with its price and what the AI costs for it with the reader you pick, each with an on/off switch,
   and the invoice that is built from what is on. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const el = (t, c, x) => { const n = document.createElement(t); if (c) n.className = c; if (x != null) n.textContent = x; return n; };
  const api = async (p, b) => { const r = await fetch(p, b === undefined ? { credentials: "same-origin" } : { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) }); const d = await r.json().catch(() => ({})); if (r.status === 401) { location.href = "login.html"; throw new Error("signed out"); } if (!r.ok) throw new Error(d.error || "Error " + r.status); return d; };
  const CUR = { USD: "$", CAD: "CA$", EUR: "€" }, sym = (c) => CUR[c] || (c ? c + " " : "$");
  const money = (v, cur) => v > 0 && v < 0.001 ? "<" + sym(cur || "USD") + "0.001" : sym(cur || "USD") + (v > 0 && v < 0.1 ? v.toFixed(3) : v.toFixed(2));
  const PLANS = [["trial", "Trial", 14, "the 14-day trial"], ["days30", "30 days", 30, "30 days"], ["days60", "60 days", 60, "60 days"], ["days90", "90 days", 90, "90 days"], ["months6", "6 months", 180, "6 months"], ["year", "1 year", 365, "a year"], ["once", "One time", 0, "one time use"]];
  const SPAN = { month: 30, year: 365, days60: 60, days90: 90, months6: 180, once: 0 };
  const LABEL = { analysis: "New analysis", upload: "Upload chats and screenshots", live: "Live (Radar, live sources)", stage: "Stage chart and Profiles", escalation: "Escalation (FEM)", toxic: "Toxic (TEM)", deescalation: "De-escalation (DEM)", patternmap: "Pattern Map", results: "Results and Insights", predictive: "Forecast", tension: "Tension layer", decipher: "Deciphier", chat: "Felixa Chat", health: "Community Health", teach: "Sharing chats for training", tracks: "Track graphs", highrisk: "High Risk", pdf: "Report", vibe: "Vibe Check", sentiment: "Sentiment", heated: "Heated language", empathy: "Empathy", badges: "Badges & Alerts" };

  /* what the AI reads for 100 messages, by section: the characters sent (measured on made-up chats) and the share that comes back */
  const CPT = 3.8, READ_SHARE = 0.95, TRACK_SHARE = 0.97, WINDOW = 30, MSG_CHARS = 90;
  const CORE = { screening: [[0, 0], [100, 174856], [350, 495213], [1000, 1124224], [2000, 2240000]], in_depth: [[0, 0], [100, 349839], [350, 1059502], [1000, 2550573], [2000, 5100000]] };
  const line = (pts, r) => { for (let i = 1; i < pts.length; i++) if (r <= pts[i][0]) return pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * (Math.max(0, r) - pts[i - 1][0]) / (pts[i][0] - pts[i - 1][0]); return pts[pts.length - 1][1]; };
  const SECTIONS = {
    reading: { name: "Reading (semantic analysis)", about: "The AI reads the messages and marks what it finds. Screening is the quick pass, In-depth reads each window twice.", chars: (n, depth) => line(CORE[depth], Math.ceil(READ_SHARE * n)), share: 0.05 },
    look: { name: "Second look (hints and patterns)", about: "A second pass over the stretches the reading marked: hints and patterns, with a check for each pattern.", chars: (n) => { const R = Math.ceil(TRACK_SHARE * n); return 2 * R * MSG_CHARS + Math.ceil(R / WINDOW) * 9350; }, share: 0.05 },
    tracks: { name: "Tracks (Conflict, Passive-aggressive), each", about: "One extra pass for each track that is ticked.", chars: (n) => { const R = Math.ceil(TRACK_SHARE * n); return Math.ceil(R / WINDOW) * 3200 + R * MSG_CHARS; }, share: 0.03 },
    empathy: { name: "Empathy", about: "Its own pass over windows of 30 messages.", chars: (n) => { const R = Math.ceil(TRACK_SHARE * n); return Math.ceil(R / WINDOW) * 5900 + R * MSG_CHARS; }, share: 0.03 },
    tension: { name: "Tension signals", about: "The tension layer: one more pass over windows of 30 messages.", chars: (n) => { const R = Math.ceil(TRACK_SHARE * n); return Math.ceil(R / WINDOW) * 3900 + R * MSG_CHARS; }, share: 0.05 },
  };
  const OF = { analysis: "reading", escalation: "reading", toxic: "reading", deescalation: "reading", tension: "tension", patternmap: "look", tracks: "tracks", empathy: "empathy", health: "empathy" };          // the section a function is read in; the others need no AI

  const S = { pr: null, cat: {}, orgs: [], model: "", plan: "days30", depth: "screening", kind: "report", msgs: 1000, on: {}, open: {} };
  const key = (p, k) => p + ":" + k;
  const isOn = (k) => (k in S.on ? S.on[k] : !k.startsWith("x:"));          // Hermit and Phantom start on; the single products start off
  const reader = () => (S.pr.price_list.models || []).find((m) => m.model === S.model) || (S.pr.price_list.models || [])[0];
  const perDollars = (sec, n) => {                         // AI dollars (with the markup) for n messages in one section
    const m = reader(); if (!m) return 0; const def = SECTIONS[sec]; if (!def) return 0;
    const tin = def.chars(n, S.depth) / CPT, tout = tin * def.share, pin = S.kind === "live" ? m.live_in : m.report_in, pout = S.kind === "live" ? m.live_out : m.report_out;
    return (tin * pin + tout * pout) / 1e6;
  };
  const per100 = (sec) => perDollars(sec, 100);
  const fee100 = () => (S.kind === "live" ? S.pr.price_list.live_per_1k_cents : S.pr.price_list.report_per_1k_cents) / 1000;
  const plan = () => PLANS.find((p) => p[0] === S.plan);
  const priceFor = (cents, period) => {                   // what a price of the list comes to for the chosen plan
    if (!cents) return 0; const p = plan(), c = cents / 100;
    if (S.plan === "trial") return 0; if (period === "once") return c; if (S.plan === "once") return c;
    return c * p[2] / (SPAN[period] || 30);
  };

  /* the products: what each one is made of */
  function products() {
    const out = [];
    for (const [pid, title] of [["hermit", "Felixa Hermit"], ["phantom", "Felixa Phantom"]]) {
      const cat = S.cat[pid] || { items: [], currency: "USD" };
      out.push({ id: pid, title, cur: cat.currency || "USD", items: (cat.items || []).map((it) => ({ key: it.key, label: it.label || LABEL[it.key] || it.key, about: it.description, cents: it.price_cents, period: it.period, sec: OF[it.key] })) });
    }
    return out;
  }

  function draw() {
    const root = $("billing"); if (!root || !S.pr) return; root.textContent = "";
    const m = reader(), st = S.pr.settings, prod = S.pr.products || {}, price = S.pr.price_list;
    /* 1. the filters: one row each */
    const bar = el("section", "card bl-bar");
    const sel = (opts, val, fn, label) => { const s = el("select"); s.setAttribute("aria-label", label); for (const [v, t] of opts) { const o = el("option", "", t); o.value = v; s.append(o); } s.value = val; s.addEventListener("change", () => fn(s.value)); return s; };
    const r1 = el("div", "bl-r"), r2 = el("div", "bl-r"), r3 = el("div", "bl-r");
    r1.append(sel((price.models || []).map((x) => [x.model, x.label]), m ? m.model : "", (v) => { S.model = v; draw(); }, "Reader"));
    r2.append(sel(PLANS.map((p) => [p[0], "Plan: " + p[1]]), S.plan, (v) => { S.plan = v; draw(); }, "Plan"), sel([["screening", "Screening"], ["in_depth", "In-depth"]], S.depth, (v) => { S.depth = v; draw(); }, "Depth"));
    const n = el("input"); n.type = "number"; n.min = "0"; n.step = "100"; n.value = S.msgs; n.placeholder = "Messages a month"; n.setAttribute("aria-label", "Messages a month"); n.title = "Messages a month"; n.addEventListener("change", () => { S.msgs = Math.max(0, parseInt(n.value, 10) || 0); draw(); });
    r3.append(sel([["report", "Reports"], ["live", "Live"]], S.kind, (v) => { S.kind = v; draw(); }, "Use"), n);
    bar.append(r1, r2, r3); root.append(bar);

    /* 2. the AI cost of each section for 100 messages, with the reader that is chosen */
    const est = el("section", "card"); const eh = el("div", "ch"); eh.append(el("h2", "", "AI cost per 100 messages"));
    const info = el("details", "info"); info.append(el("summary", "", "i")); info.firstChild.setAttribute("aria-label", "About the estimate"); const ib = el("div", "infobody"); ib.append(el("p", "", "What the AI costs for 100 messages in each section, with the reader and the markup that are set. The numbers come from the characters measured on made-up chats; a real chat differs. The message fee is the price you set per 1,000 messages. Ollama runs on your computer and costs nothing.")); info.append(ib); eh.append(info); est.append(eh);
    const tbl = el("div", "bl-t"); let total = 0;
    for (const [id, d] of Object.entries(SECTIONS)) { const v = per100(id); total += id === "tracks" ? 0 : v; const r = el("div", "bl-row"); const t = el("span", "bl-n"); t.append(el("b", "", d.name)); r.append(t, el("span", "bl-v", money(v))); r.title = d.about; tbl.append(r); }
    const feeRow = el("div", "bl-row"); feeRow.append(el("span", "bl-n", "Message fee"), el("span", "bl-v", money(fee100()))); tbl.append(feeRow);
    est.append(tbl, el("p", "note", "Reader: " + (m ? m.label : "none") + (m && m.provider ? " · " + m.provider : ""))); root.append(est);

    /* 3. every product and function with its price, its AI cost and one switch */
    const lines = []; const pl = el("section", "card"); const ph = el("div", "ch"); ph.append(el("h2", "", "Products")); pl.append(ph);
    const list = el("div", "pl");
    const row = (k, name, sub, on, onToggle, fold, cls) => {
      const r = el("div", "pl-row " + (cls || "")), nm = el("div", "pl-n"); nm.append(el("b", "", name), el("small", "", sub));
      const f = fold ? el("div", "pl-fold") : null;
      if (fold) { f.append(...fold); f.hidden = !S.open[k]; const cv = el("button", "pl-i pl-cv" + (S.open[k] ? " on" : "")); cv.type = "button"; cv.title = "Open " + name; cv.setAttribute("aria-label", "Open " + name); cv.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>'; cv.addEventListener("click", () => { f.hidden = !f.hidden; S.open[k] = !f.hidden; cv.classList.toggle("on", !f.hidden); }); r.append(cv); }
      r.append(nm); const sw = el("button", "pl-sw" + (on ? " on" : "")); sw.type = "button"; sw.setAttribute("role", "switch"); sw.setAttribute("aria-checked", String(on)); sw.setAttribute("aria-label", name); sw.title = on ? "Included" : "Left out"; sw.innerHTML = "<i></i>"; sw.addEventListener("click", onToggle); r.append(sw);
      return f ? [r, f] : [r];
    };
    const toggle = (k) => () => { S.on[k] = !isOn(k); draw(); };
    for (const P of products()) {
      const pOn = isOn(key(P.id, "_")), kids = []; let licence = 0, ai = 0;
      for (const it of P.items) {
        const k = key(P.id, it.key), on = isOn(k), price = priceFor(it.cents, it.period), a = it.sec ? per100(it.sec) : 0;
        if (on) { licence += price; if (it.sec) ai += a; if (pOn) lines.push({ cur: P.cur, label: P.title + ": " + it.label, amount: price }); }
        const bits = [it.cents ? money(it.cents / 100, P.cur) + " " + ({ month: "a month", year: "a year", once: "one time", days60: "every 60 days", days90: "every 90 days", months6: "every 6 months" }[it.period] || "") : "Included", it.sec ? "AI " + money(a) + " per 100 messages" : "no AI cost"];
        kids.push(...row(k, it.label, bits.join(" · "), on, toggle(k), null, "pl-fn2"));
      }
      const k = key(P.id, "_"), on = isOn(k);
      list.append(...row(k, P.title, (plan()[0] === "trial" ? "Free for the trial" : licence ? money(licence, P.cur) + " for " + plan()[3] : "No licence price") + " · AI " + money(ai) + " per 100 messages", on, toggle(k), kids));
    }
    const one = (id, name, cents, cur, period, note) => {
      const k = key("x", id), on = isOn(k), c = cents / 100, amount = S.plan === "trial" && id !== "decipher" && id !== "env" ? 0 : (period === "month" ? priceFor(cents, "month") : c);
      if (on) lines.push({ cur, label: name, amount });
      list.append(...row(k, name, money(c, cur) + (period === "month" ? " a month" : period === "once" ? " one time" : " each setup") + (note ? " · " + note : ""), on, toggle(k), null));
    };
    one("wizard", "Felixa Wizard", (prod.wizard || {}).price_cents || 0, (prod.wizard || {}).currency || "CAD", "month", (prod.wizard || {}).trial_days ? (prod.wizard.trial_days + " free days") : "");
    one("vip", "Felixa VIP", (prod.vip || {}).price_cents || 0, (prod.vip || {}).currency || "USD", "month", ((prod.vip || {}).month_limit || 0) + " analyses a month");
    one("decipher", "Decipher", st.deciphier_cents, "USD", "once", "");
    one("env", "Environment setup", st.environment_per_use_cents, "USD", "use", "");
    pl.append(list); root.append(pl);

    /* 4. the invoice built from what is on */
    const inv = el("section", "card"); const ih = el("div", "ch"); ih.append(el("h2", "", "Invoice")); inv.append(ih);
    const bycur = {}; for (const l of lines) bycur[l.cur] = (bycur[l.cur] || 0) + l.amount;
    const ib2 = el("div", "bl-t");
    for (const l of lines) { if (!l.amount) continue; const r = el("div", "bl-row"); r.append(el("span", "bl-n", l.label), el("span", "bl-v", money(l.amount, l.cur))); ib2.append(r); }
    if (!ib2.children.length) ib2.append(el("p", "note", S.plan === "trial" ? "The trial is free: nothing to invoice." : "Nothing is priced yet. Switch a product on, or give it a price."));
    for (const [c, v] of Object.entries(bycur)) if (v) { const r = el("div", "bl-row bl-tot"); r.append(el("span", "bl-n", "Total " + c), el("span", "bl-v", money(v, c))); ib2.append(r); }
    const mo = S.msgs / 100, aiUse = (() => { let v = 0; for (const P of products()) for (const it of P.items) if (isOn(key(P.id, "_")) && isOn(key(P.id, it.key)) && it.sec) v += per100(it.sec); return v * mo + fee100() * mo; })();
    ib2.append(el("p", "note", "Usage is billed on what is read: about " + money(aiUse) + " a month for " + S.msgs.toLocaleString() + " messages (AI and message fee)."));
    inv.append(ib2);
    const send = el("div", "bl-send"), acct = el("select"); acct.setAttribute("aria-label", "Send to"); { const o0 = el("option", "", "Send to…"); o0.value = ""; acct.append(o0); for (const o of S.orgs) { const o1 = el("option", "", o.org_name); o1.value = o.org_id; acct.append(o1); } }
    const btn = el("button", "pl-go", "Send invoice"); btn.type = "button"; const msg = el("span", "bl-msg");
    btn.addEventListener("click", () => {
      if (!acct.value) { msg.textContent = "Choose who receives it."; return; }
      if (!lines.some((l) => l.amount)) { msg.textContent = "Nothing to invoice."; return; }
      const org = S.orgs.find((o) => o.org_id === acct.value), body = () => {
        const L = ["Invoice for " + org.org_name, "Plan: " + plan()[3], ""]; for (const l of lines) if (l.amount) L.push(l.label + ": " + money(l.amount, l.cur)); L.push(""); for (const [c, v] of Object.entries(bycur)) if (v) L.push("Total " + c + ": " + money(v, c)); L.push("", "Usage is billed on what is read.", "", "The Felixa team"); return L.join("\n");
      };
      btn.textContent = ""; btn.append(el("span", "", "Send"));
      const ok = el("button", "pl-conf yes", "Send"), no = el("button", "pl-conf", "Cancel"); ok.type = no.type = "button";
      const back = () => { send.replaceChildren(acct, btn, msg); btn.textContent = "Send invoice"; };
      send.replaceChildren(ok, no);
      no.addEventListener("click", back);
      ok.addEventListener("click", async () => { ok.disabled = true; try { const t = await api("api/license/admin/mail?org_id=" + encodeURIComponent(org.org_id)); const to = (t.to && (t.to[0].email || t.to[0])) || org.contact_email; await api("api/license/admin/mail", { org_id: org.org_id, to, subject: "Invoice from Felixa", body: body() }); msg.textContent = "Sent to " + to + "."; } catch (e) { msg.textContent = e.message || "Could not send."; } back(); });
    });
    send.append(acct, btn, msg); inv.append(send); root.append(inv);
  }

  async function init() {
    const root = $("billing"); if (!root || S.pr) { if (S.pr) draw(); return; }
    try {
      const [pr, h, p, ov] = await Promise.all([api("api/price?days=30"), api("api/license/admin/options?product=hermit").catch(() => ({ items: [], currency: "USD" })), api("api/license/admin/options?product=phantom").catch(() => ({ items: [], currency: "USD" })), api("api/license/admin/overview").catch(() => ({ orgs: [] }))]);
      S.pr = pr; S.cat = { hermit: h, phantom: p }; S.orgs = (ov.orgs || []).filter((o) => !o.removed && !o.archived); S.model = ((pr.price_list.models || [])[0] || {}).model || "";
      draw();
    } catch (e) { if (e.message !== "signed out") root.textContent = "Could not load the prices."; }
  }
  window.mxBilling = { init, redraw: draw, reload: () => { S.pr = null; return init(); } };
})();
