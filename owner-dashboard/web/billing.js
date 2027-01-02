/* Billing: every product and function with its price and what the AI costs for it with the reader you pick, each with an on/off switch,
   and the invoice that is built from what is on. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const el = (t, c, x) => { const n = document.createElement(t); if (c) n.className = c; if (x != null) n.textContent = x; return n; };
  const api = async (p, b) => { const r = await fetch(p, b === undefined ? { credentials: "same-origin" } : { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) }); const d = await r.json().catch(() => ({})); if (r.status === 401) { location.href = "login.html"; throw new Error("signed out"); } if (!r.ok) throw new Error(d.error || "Error " + r.status); return d; };
  const CUR = { USD: "$", CAD: "CA$", EUR: "€" }, sym = (c) => CUR[c] || (c ? c + " " : "$");
  const money = (v, cur) => v > 0 && v < 0.001 ? "<" + sym(cur || "USD") + "0.001" : sym(cur || "USD") + (v > 0 && v < 0.1 ? v.toFixed(3) : v.toFixed(2));
  const PLANS = [["trial", "Trial", 14, "the 14-day trial"], ["use", "Pay per use", 0, "pay per use"], ["month", "Monthly", 30, "a month"], ["year", "Yearly", 365, "a year"]];
  const PERIODS = [["", "-"], ["once", "per report"], ["month", "a month"], ["year", "a year"]];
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

  const S = { cur: "CAD", pr: null, cat: {}, draft: {}, dirty: {}, single: {}, sdirty: false, orgs: [], model: "", plan: "month", depth: "screening", kind: "report", msgs: 1000, reports: 10, on: {}, open: {} };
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
  const priceFor = (cents, period) => {                   // what a price of the list comes to for the chosen plan: per report, a month or a year; the trial is free
    if (!cents || S.plan === "trial") return 0; const c = cents / 100;
    if (S.plan === "use") return period === "once" ? c * S.reports : 0;
    if (period === "once") return 0;
    if (S.plan === "month") return period === "year" ? c / 12 : c;
    return period === "month" ? c * 12 : c;
  };

  /* the price list of a product is a draft you edit here and publish with one tap */
  const makeDraft = (cat) => ({ cur: (cat && cat.currency) || "USD", items: Object.fromEntries(((cat && cat.items) || []).map((it) => [it.key, { label: it.label || LABEL[it.key] || it.key, about: it.description, offered: it.offered !== false, price: it.price_cents ? (it.price_cents / 100).toFixed(2) : "", period: it.period || "" }])) });
  const centsOf = (v) => { const c = v.price === "" ? 0 : Math.round(parseFloat(v.price) * 100); return Number.isFinite(c) && c > 0 ? c : 0; };
  function products() {
    const out = [];
    for (const [pid, title] of [["hermit", "Felixa Hermit"], ["phantom", "Felixa Phantom"]]) {
      const D = S.draft[pid] || { cur: "USD", items: {} };
      out.push({ id: pid, title, cur: S.cur, items: Object.entries(D.items).map(([k, v]) => ({ key: k, label: v.label, about: v.about, cents: centsOf(v), period: v.period, offered: v.offered, fixed: k === "analysis", sec: OF[k] })) });
    }
    return out;
  }
  async function publish(pid) {
    const D = S.draft[pid], items = {};
    for (const [k, v] of Object.entries(D.items)) {
      if (k === "analysis") continue;
      const c = v.price === "" ? null : Math.round(parseFloat(v.price) * 100);
      if (c != null && (!Number.isFinite(c) || c < 0)) throw new Error(v.label + ": the price must be 0 or more.");
      if (c && !v.period) throw new Error(v.label + ": choose a month, a year or one time for the price.");
      items[k] = { offered: v.offered, price_cents: c || null, period: c ? v.period : null };
    }
    await api("api/license/admin/options", { product: pid, items });
    S.cat[pid] = await api("api/license/admin/options?product=" + pid); S.draft[pid] = makeDraft(S.cat[pid]); S.dirty[pid] = false;
  }

  let PRICES = null;
  const foldBox = (title, k, content) => { const w = el("div", "bl-fold"), h = el("button", "bl-fh"); h.type = "button"; h.append(el("b", "", title), el("span", "bl-fc")); content.hidden = !S.open[k]; w.classList.toggle("open", !content.hidden); h.setAttribute("aria-expanded", String(!content.hidden)); h.addEventListener("click", () => { content.hidden = !content.hidden; S.open[k] = !content.hidden; w.classList.toggle("open", !content.hidden); h.setAttribute("aria-expanded", String(!content.hidden)); }); w.append(h, content); return w; };
  const foldSection = (sec, k) => { const body = sec.body, key = "sec:" + k; sec.card.classList.add("bl-folding"); body.hidden = !S.open[key]; sec.card.classList.toggle("open", !body.hidden); sec.head.setAttribute("role", "button"); sec.head.tabIndex = 0; sec.head.setAttribute("aria-expanded", String(!body.hidden)); sec.head.append(el("span", "bl-fc")); const go = () => { body.hidden = !body.hidden; S.open[key] = !body.hidden; sec.card.classList.toggle("open", !body.hidden); sec.head.setAttribute("aria-expanded", String(!body.hidden)); }; sec.head.addEventListener("click", go); sec.head.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } }); return sec.card; };
  function draw() {
    const root = $("billing"); if (!root || !S.pr) return; if (!PRICES) PRICES = document.getElementById("pricescard"); root.textContent = "";
    const m = reader(), st = S.pr.settings, prod = S.pr.products || {}, price = S.pr.price_list;
    /* 1. the filters: one row each */
    const section = (title, cls) => { const card = el("section", "card bl-sec " + (cls || "")), head = el("div", "bl-sh"), body = el("div", "bl-sb"); head.append(el("h2", "", title)); card.append(head, body); return { card, head, body }; };
    const bar = el("div", "bl-bar");
    const sel = (opts, val, fn, label) => { const s = el("select"); s.setAttribute("aria-label", label); for (const [v, t] of opts) { const o = el("option", "", t); o.value = v; s.append(o); } s.value = val; s.addEventListener("change", () => fn(s.value)); return s; };
    const r1 = el("div", "bl-r"), r2 = el("div", "bl-r"), r3 = el("div", "bl-r");
    const r1c = el("div", "bl-r");
    r1.append(sel((price.models || []).map((x) => [x.model, x.label]), m ? m.model : "", (v) => { S.model = v; draw(); }, "Reader"));
    { const cs = sel([["USD", "USD"], ["CAD", "CAD"], ["EUR", "EUR"]], S.cur, (v) => {      // one currency for every price of the organization, asked once
        const ok = el("button", "pl-conf yes", "Apply"), no = el("button", "pl-conf", "Cancel"), msg = el("span", "bl-msg", "New setups and price lists in " + v + "."); ok.type = no.type = "button";
        r1c.replaceChildren(msg, ok, no); no.addEventListener("click", draw);
        ok.addEventListener("click", async () => { ok.disabled = true; try { await api("api/price", { currency: v }); S.pr = null; S.single = {}; S.sdirty = false; await init(); } catch (e) { msg.textContent = e.message || "Could not save."; ok.disabled = false; } }); }, "Default currency of new setups and price lists"); cs.classList.add("bl-cur"); r1c.append(el("span", "bl-n", "Currency"), cs); }
    r2.append(sel(PLANS.map((p) => [p[0], "Plan: " + p[1]]), S.plan, (v) => { S.plan = v; draw(); }, "Plan"), sel([["screening", "Screening"], ["in_depth", "In-depth"]], S.depth, (v) => { S.depth = v; draw(); }, "Depth"));
    const per = S.plan === "use", n = el("input"); n.type = "number"; n.min = "0"; n.step = per ? "1" : "100"; n.value = per ? S.reports : S.msgs; n.placeholder = per ? "Reports" : "Messages a month"; n.setAttribute("aria-label", n.placeholder); n.title = n.placeholder + (per ? " (each reads 100 messages)" : ""); n.addEventListener("change", () => { const v = Math.max(0, parseInt(n.value, 10) || 0); if (per) S.reports = v; else S.msgs = v; draw(); });
    r3.append(sel([["report", "Reports"], ["live", "Live"]], S.kind, (v) => { S.kind = v; draw(); }, "Use"), n);
    bar.append(r2, r3);

    /* 2. the AI cost of each section for 100 messages, with the reader that is chosen */
    const est = el("div", "bl-est"); const eh = el("div", "ch"); eh.append(el("h3", "", "AI cost per 100 messages"));
    const info = el("details", "info"); info.append(el("summary", "", "i")); info.firstChild.setAttribute("aria-label", "About the estimate"); const ib = el("div", "infobody"); ib.append(el("p", "", "What the AI costs for 100 messages in each section, with the reader and the markup that are set. The numbers come from the characters measured on made-up chats; a real chat differs. The message fee is the price you set per 1,000 messages. Ollama runs on your computer and costs nothing.")); info.append(ib); eh.append(info); est.append(eh);
    const tbl = el("div", "bl-t"); let total = 0;
    for (const [id, d] of Object.entries(SECTIONS)) { const v = per100(id); total += id === "tracks" ? 0 : v; const r = el("div", "bl-row"); const t = el("span", "bl-n"); t.append(el("b", "", d.name)); r.append(t, el("span", "bl-v", money(v))); r.title = d.about; tbl.append(r); }
    const feeRow = el("div", "bl-row"); feeRow.append(el("span", "bl-n", "Message fee"), el("span", "bl-v", money(fee100()))); tbl.append(feeRow);
    est.append(tbl, el("p", "note", "Reader: " + (m ? m.label : "none") + (m && m.provider ? " · " + m.provider : "")));

    /* 3. every product and function with its price, its AI cost and one switch */
    const lines = []; const PS = section("Products", "bl-products"), pl = PS.card; PS.body.append(r1c);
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
      const pOn = isOn(key(P.id, "_")), kids = []; let licence = 0, ai = 0; const D = S.draft[P.id];
      for (const it of P.items) {
        const v = D.items[it.key], on = v.offered, price = priceFor(it.cents, it.period), a = it.sec ? per100(it.sec) : 0;
        if (on) { licence += price; if (it.sec) ai += a; if (pOn) lines.push({ cur: P.cur, label: P.title + ": " + it.label, amount: price }); }
        const fr = el("div", "pl-row pl-fn2 bl-fr"), nm = el("div", "pl-n"); nm.append(el("b", "", it.label), el("small", "", (it.sec ? "AI " + money(a) + " per 100 messages" : "no AI cost") + (it.fixed ? " · part of every plan" : "")));
        const sw = el("button", "pl-sw" + (on ? " on" : "")); sw.type = "button"; sw.setAttribute("role", "switch"); sw.setAttribute("aria-checked", String(on)); sw.setAttribute("aria-label", it.label + ": offered"); sw.title = on ? "Offered on the request form" : "Not offered"; sw.innerHTML = "<i></i>"; sw.disabled = it.fixed;
        sw.addEventListener("click", () => { v.offered = !v.offered; S.dirty[P.id] = true; draw(); });
        fr.append(nm, sw);
        if (!it.fixed) {
          const ed = el("div", "bl-ed"), pi = el("input"); pi.type = "number"; pi.min = "0"; pi.step = "0.01"; pi.placeholder = "Included"; pi.value = v.price; pi.setAttribute("aria-label", it.label + ": price");
          pi.addEventListener("change", () => { v.price = pi.value; if (v.price !== "" && !v.period) v.period = "month"; S.dirty[P.id] = true; draw(); });
          const se = el("select"); se.setAttribute("aria-label", it.label + ": charged per"); const opts = PERIODS.some((x) => x[0] === v.period) ? PERIODS : [...PERIODS, [v.period, v.period]]; for (const [pv, pl2] of opts) { const o = el("option", "", pl2); o.value = pv; se.append(o); } se.value = v.period;
          se.addEventListener("change", () => { v.period = se.value; S.dirty[P.id] = true; draw(); });
          ed.append(pi, se); fr.append(ed);
        }
        kids.push(fr);
      }
      { const bar = el("div", "bl-pub"), msg = el("span", "bl-msg"), go = el("button", "pl-go", "Save the price list"); go.type = "button"; go.disabled = !S.dirty[P.id];
        go.addEventListener("click", () => { const ok = el("button", "pl-conf yes", "Publish"), no = el("button", "pl-conf", "Cancel"); ok.type = no.type = "button"; bar.replaceChildren(ok, no, msg); msg.textContent = "Shown to everyone on the request form."; no.addEventListener("click", draw);
          ok.addEventListener("click", async () => { ok.disabled = true; try { await publish(P.id); draw(); } catch (e) { msg.textContent = e.message || "Could not save."; ok.disabled = false; } }); });
        bar.append(go, msg); kids.push(bar); }
      const k = key(P.id, "_"), on = isOn(k);
      list.append(...row(k, P.title, (plan()[0] === "trial" ? "Free for the trial" : licence ? money(licence, P.cur) + (S.plan === "use" ? " for " + S.reports + " reports" : " " + plan()[3]) : "No licence price") + " · AI " + money(ai) + " per 100 messages", on, toggle(k), kids));
    }
    const SET = { wizard: "wizard_cents", vip: "vip_cents", decipher: "deciphier_cents", env: "environment_per_use_cents" };
    const one = (id, name, cents, cur, period, note) => {
      if (!(id in S.single)) S.single[id] = (cents / 100).toFixed(2);
      const v = S.single[id], cc = Math.round(parseFloat(v) * 100) || 0, k = key("x", id), on = isOn(k), c = cc / 100, amount = id === "decipher" || id === "env" ? c : (S.plan === "trial" || S.plan === "use" ? 0 : period === "month" ? priceFor(cc, "month") : c);
      if (on) lines.push({ cur, label: name, amount });
      const r = row(k, name, (period === "month" ? "a month" : period === "once" ? "one time" : "each setup") + (note ? " · " + note : ""), on, toggle(k), null, "bl-fr");
      const ed = el("div", "bl-ed"), pi = el("input"); pi.type = "number"; pi.min = "0"; pi.step = "0.01"; pi.value = v; pi.setAttribute("aria-label", name + ": price in " + cur); pi.title = "Price in " + cur;
      pi.addEventListener("change", () => { S.single[id] = pi.value; S.sdirty = true; draw(); }); ed.append(el("span", "bl-u", sym(cur)), pi);
      if (id === "vip") { const vs = el("select"); vs.setAttribute("aria-label", "VIP currency (the currency of its payment link)"); vs.title = "The currency of the VIP payment link"; for (const c of ["USD", "CAD", "EUR"]) { const o = el("option", "", c); o.value = c; vs.append(o); } vs.value = cur; vs.addEventListener("change", () => { S.vipCur = vs.value; S.sdirty = true; draw(); }); ed.append(vs); } r[0].append(ed);
      list.append(...r);
    };
    one("wizard", "Felixa Wizard", (prod.wizard || {}).price_cents || 0, S.cur, "month", (prod.wizard || {}).trial_days ? (prod.wizard.trial_days + " free days") : "");
    if (!S.vipCur) S.vipCur = (prod.vip || {}).currency || "CAD";
    one("vip", "Felixa VIP", (prod.vip || {}).price_cents || 0, S.vipCur, "month", ((prod.vip || {}).month_limit || 0) + " analyses a month");
    one("decipher", "Decipher", st.deciphier_cents, S.cur, "once", "");
    one("env", "Environment setup", st.environment_per_use_cents, S.cur, "use", "");
    { const bar = el("div", "bl-pub"), msg = el("span", "bl-msg"), go = el("button", "pl-go", "Save these prices"); go.type = "button"; go.disabled = !S.sdirty;
      go.addEventListener("click", () => { const ok = el("button", "pl-conf yes", "Save"), no = el("button", "pl-conf", "Cancel"); ok.type = no.type = "button"; bar.replaceChildren(ok, no, msg); msg.textContent = "Changes the prices for every organization.";
        no.addEventListener("click", draw);
        ok.addEventListener("click", async () => { ok.disabled = true; try { const body = {}; for (const [id, f] of Object.entries(SET)) { const c = Math.round(parseFloat(S.single[id]) * 100); if (!Number.isFinite(c) || c < 0) throw new Error("Check the price of " + id + "."); body[f] = c; }
          body.vip_currency = S.vipCur; await api("api/price", body); S.pr = await api("api/price?days=30"); S.single = {}; S.vipCur = null; S.sdirty = false; draw(); } catch (e) { msg.textContent = e.message || "Could not save."; ok.disabled = false; } }); });
      bar.append(go, msg); list.append(bar); }
    PS.body.append(list);

    /* 4. the invoice built from what is on */
    const IS = section("Invoice", "bl-invoice"), inv = IS.body; inv.append(bar);
    const bycur = {}; for (const l of lines) bycur[l.cur] = (bycur[l.cur] || 0) + l.amount;
    const ib2 = el("div", "bl-t");
    for (const l of lines) { if (!l.amount) continue; const r = el("div", "bl-row"); r.append(el("span", "bl-n", l.label), el("span", "bl-v", money(l.amount, l.cur))); ib2.append(r); }
    if (!ib2.children.length) ib2.append(el("p", "note", S.plan === "trial" ? "The trial is free: nothing to invoice." : "Nothing is priced yet. Switch a product on, or give it a price."));
    for (const [c, v] of Object.entries(bycur)) if (v) { const r = el("div", "bl-row bl-tot"); r.append(el("span", "bl-n", "Total " + c), el("span", "bl-v", money(v, c))); ib2.append(r); }
    const mo = (S.plan === "use" ? S.reports : S.msgs / 100) * (S.plan === "year" ? 12 : 1), aiUse = (() => { let v = 0; for (const P of products()) for (const it of P.items) if (isOn(key(P.id, "_")) && it.offered && it.sec) v += per100(it.sec); return v * mo + fee100() * mo; })();
    ib2.append(el("p", "note", S.plan === "trial" ? "Usage is free during the trial." : "Usage is billed on what is read: about " + money(aiUse) + (S.plan === "use" ? " for " + S.reports + " reports of 100 messages" : S.plan === "year" ? " a year for " + S.msgs.toLocaleString() + " messages a month" : " a month for " + S.msgs.toLocaleString() + " messages") + " (AI and message fee)."));
    inv.append(ib2);
    const send = el("div", "bl-send"), acct = el("select"); acct.setAttribute("aria-label", "Send to"); { const o0 = el("option", "", "Send to…"); o0.value = ""; acct.append(o0); for (const o of S.orgs) { const o1 = el("option", "", o.org_name); o1.value = o.org_id; acct.append(o1); } }
    const btn = el("button", "pl-go", "Send invoice"); btn.type = "button"; const msg = el("span", "bl-msg");
    btn.addEventListener("click", () => {
      if (!acct.value) { msg.textContent = "Choose who receives it."; return; }
      if (!lines.some((l) => l.amount)) { msg.textContent = "Nothing to invoice."; return; }
      const org = S.orgs.find((o) => o.org_id === acct.value);
      if (org.currency && org.currency !== S.cur) { msg.textContent = org.org_name + " is set up in " + org.currency + "; these prices are in " + S.cur + "."; return; }
      const body = () => {
        const L = ["Invoice for " + org.org_name, "Plan: " + plan()[3], ""]; for (const l of lines) if (l.amount) L.push(l.label + ": " + money(l.amount, l.cur)); L.push(""); for (const [c, v] of Object.entries(bycur)) if (v) L.push("Total " + c + ": " + money(v, c)); L.push("", "Usage is billed on what is read.", "", "The Felixa team"); return L.join("\n");
      };
      btn.textContent = ""; btn.append(el("span", "", "Send"));
      const ok = el("button", "pl-conf yes", "Send"), no = el("button", "pl-conf", "Cancel"); ok.type = no.type = "button";
      const back = () => { send.replaceChildren(acct, btn, msg); btn.textContent = "Send invoice"; };
      send.replaceChildren(ok, no);
      no.addEventListener("click", back);
      ok.addEventListener("click", async () => { ok.disabled = true; try { const t = await api("api/license/admin/mail?org_id=" + encodeURIComponent(org.org_id)); const to = (t.to && (t.to[0].email || t.to[0])) || org.contact_email; await api("api/license/admin/mail", { org_id: org.org_id, to, subject: "Invoice from Felixa", body: body() }); msg.textContent = "Sent to " + to + "."; } catch (e) { msg.textContent = e.message || "Could not send."; } back(); });
    });
    send.append(acct, btn, msg); inv.append(send);
    if (PRICES) { const pf = el("div", "bl-prices"); pf.append(PRICES); PRICES.hidden = false; const w = foldBox("Prices", "prices", pf); inv.append(w); }
    /* the three sections in their order: the products, the reader, the invoice */
    const RS = section("Reader", "bl-reader"), rb = RS.body; rb.append(r1, est);
    { const kr = el("div", "bl-keys"), ka = el("a", "pl-go", "Keys"); ka.href = "keys.html"; ka.title = "Provider keys and sources"; kr.append(el("span", "bl-n", "Provider keys and sources"), ka); rb.append(kr); }
    root.append(PS.card, foldSection(RS, "reader"), IS.card);
  }

  async function init() {
    const root = $("billing"); if (!root || S.pr) { if (S.pr) draw(); return; }
    try {
      const [pr, h, p, ov] = await Promise.all([api("api/price?days=30"), api("api/license/admin/options?product=hermit").catch(() => ({ items: [], currency: "USD" })), api("api/license/admin/options?product=phantom").catch(() => ({ items: [], currency: "USD" })), api("api/license/admin/overview").catch(() => ({ orgs: [] }))]);
      S.pr = pr; S.cur = pr.currency || "CAD"; S.cat = { hermit: h, phantom: p }; S.draft = { hermit: makeDraft(h), phantom: makeDraft(p) }; S.dirty = {}; S.orgs = (ov.orgs || []).filter((o) => !o.removed && !o.archived); S.model = ((pr.price_list.models || [])[0] || {}).model || "";
      draw();
    } catch (e) { if (e.message !== "signed out") root.textContent = "Could not load the prices."; }
  }
  window.mxBilling = { init, redraw: draw, reload: () => { S.pr = null; return init(); } };
})();
