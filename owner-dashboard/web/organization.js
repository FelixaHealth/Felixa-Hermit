/* One folder per organization (owner only): Access, Products, Billing (time, volume and payments), Engine, Keys. The folders are cards you swipe between.
   Everything here uses the routes that already exist (licence admin routes and the keys routes); no chat text, no secret is shown. */
"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, cls, ...kids) => {
  const n = document.createElement(tag); if (cls) n.className = cls;
  for (const c of kids) n.append(c && c.nodeType ? c : document.createTextNode(c == null ? "" : c));
  return n;
};
const ORG_ID = new URLSearchParams(location.search).get("org") || "";
const FOLDERS = ["access", "products", "billing", "engines", "keys"], OLD = { time: "billing", payments: "billing", workplace: "products" };
let ORG = null, CAT = null, KEYS = null, LEDGER = null, PRICE_MODELS = null, INSTALLS = [], REQS = [];

function say(text, bad) { const m = $("om"); m.textContent = text || ""; m.className = "notice" + (bad ? " bad" : ""); m.hidden = !text; if (text) m.scrollIntoView({ block: "nearest" }); }
async function api(path, body) {
  const r = await fetch(path, body === undefined ? { credentials: "same-origin" } : { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (r.status === 401) { location.href = "login.html"; throw new Error("signed out"); }
  if (!r.ok) throw new Error(d.error || "Error " + r.status);
  return d;
}
const day = (ts) => (ts ? new Date(ts * 1000).toISOString().slice(0, 10) : "");
const endOfDay = (s) => (s ? Math.floor(new Date(s + "T23:59:59").getTime() / 1000) : null);
const money = (c, cur) => (c < 0 ? "-" : "") + (Math.abs(c) / 100).toFixed(2) + " " + (cur || "USD");
const PER = { month: "per month", year: "per year", once: "one time", days60: "every 60 days", days90: "every 90 days", months6: "every 6 months" };
const PLANS = [["trial", "Trial"], ["days30", "Billing every 30 days"], ["days60", "Billing every 60 days"], ["days90", "Billing every 90 days"], ["months6", "Billing every 6 months"], ["year", "Billing every year"], ["once", "One time use (1 analysis, valid 30 days)"]];
const ENGINE_NAME = { claude_login: "Claude login", engine: "Hermit engine", engine_claude: "Hermit engine and Claude login", claude: "Claude key (cloud reader)", local: "Reader on the Phantom server" };

async function act(fn, ok) { try { await fn(); await load(); if (ok) say(ok); } catch (e) { if (e.message !== "signed out") say(e.message, true); } }
const field = (label, input, hint) => { const w = el("label", "ofield"); w.append(el("span", "ol", label), input); if (hint) w.append(el("small", "muted", hint)); return w; };
const input = (type, value, attrs) => { const i = el("input"); i.type = type; if (value != null) i.value = value; for (const [k, v] of Object.entries(attrs || {})) i.setAttribute(k, v); return i; };
const button = (text, cls, fn) => { const b = el("button", cls || "", text); b.type = "button"; if (fn) b.addEventListener("click", fn); return b; };

/* ---------- the head: who this is, and where it stands ---------- */
function drawHead() {
  const o = ORG, box = $("ohead"); box.textContent = "";
  const left = el("div", "ohead-l");
  left.append(el("h1", "", o.org_name));
  const bits = (PERSON ? [o.plan === "VIP" ? "Felixa VIP" : "Wizard", o.contact_email] : [(CAT && CAT.productName) || o.product, o.region, o.contact_email]).filter(Boolean).join(" · ");      // a user: the app, not the region
  left.append(el("div", "muted", bits));
  { const p = o.profile || {}; [p.goals && p.goals.length ? "Goals: " + p.goals.join(", ") : "", p.detail ? "About the goal: " + p.detail : "", !PERSON && p.size ? "Group size: " + p.size + (p.estimate ? " (about " + p.estimate + ")" : "") : "", !PERSON && (p.admins != null || p.devices != null) ? "Admins: " + (p.admins ?? "?") + ", devices: " + (p.devices ?? "?") : "", !PERSON && p.features && p.features.length ? "Features asked for: " + p.features.join(", ") : ""].filter(Boolean).forEach(x => left.append(el("div", "muted", x))); }
  const why = { suspended: "Paused", trial_ended: "Trial ended", over_limit: "Over its limit", expired: "Paid time ended", removed: "Removed" };
  const state = o.state === "trial" ? "Trial" + (o.trial_ends ? ", ends " + day(o.trial_ends) : "") : o.state === "active" ? "Active" + (o.paid_until ? ", paid until " + day(o.paid_until) : "") : o.state === "setup" ? "Waiting for setup" : o.suspended ? "Paused" : (why[o.reason] || "Locked" + (o.reason ? ": " + String(o.reason).replace(/_/g, " ") : ""));
  const live = o.state === "trial" || o.state === "active";
  const right = el("div", "ohead-r"); right.append(el("span", "ostate " + o.state, state));
  right.append(el("span", "muted", o.installs + " device" + (o.installs === 1 ? "" : "s") + (o.last_seen ? ", last seen " + day(o.last_seen) : "")));
  if (o.removed) right.append(el("span", "ostate locked", "Removed"));
  box.append(left, right);
  const acts = el("div", "oacts"), mark = (b, c) => { b.classList.add(...c.split(" ")); return b; };
  acts.append(el("span", "olive " + (live ? "on" : "off"), live ? "Active: devices can open the app" : o.state === "setup" ? "Not active yet: the set-up is waiting" : "Not active: every device is locked at its next check"));
  if (!o.removed && o.state !== "setup") {
    acts.append(o.suspended
      ? mark(button("Resume access", "", () => { if (confirm("Give access back to " + o.org_name + "?")) act(() => api("api/license/admin/set", { org_id: o.org_id, suspended: false }), "Access is back."); }), "pri need")
      : button("Pause access", "", () => { if (confirm("Pause access of " + o.org_name + "?\n\nEvery device locks at its next check. Nothing is deleted.")) act(() => api("api/license/admin/set", { org_id: o.org_id, suspended: true }), "Paused."); }));
    acts.append(button("Devices" + (o.installs ? " · " + o.installs : ""), "", () => { const t = $("t-access"); if (t) { t.click(); setTimeout(() => { const d = $("a-code"); if (d) d.scrollIntoView({ block: "start", behavior: "smooth" }); }, 120); } }));
    acts.append(button("New code", "", () => { if (!confirm("Make an activation code for " + o.org_name + "? It works up to 5 times for 14 days.")) return; api("api/license/admin/code", { org_id: o.org_id }).then((d) => say("Code: " + d.code + ". Send it to the customer.")).catch((e) => say(e.message, true)); }));
    if (o.state === "trial") acts.append(button("Trial +7 days", "", () => { if (confirm("Extend the trial of " + o.org_name + " by 7 days?")) act(() => api("api/license/admin/set", { org_id: o.org_id, extend_trial_days: 7 }), "Trial extended."); }));
  }
  box.append(acts); box.hidden = false;
}

/* ---------- 1. products ---------- */
function drawWizardProducts() {
  const box = $("f-products"); box.textContent = ""; const o = ORG, fns = o.wizard_functions || [], have = o.wizard || {};
  box.append(el("h2", "", "Products"));
  box.append(el("p", "muted", "This account has Felixa Wizard (personal use). Switch off a function and the app hides it at its next licence check."));
  const grid = el("div", "ofeats"), boxes = {};
  for (const f of fns) {
    const lab = el("label", "chk ofeat"), cb = input("checkbox"); cb.checked = have[f.key] !== false; boxes[f.key] = cb;
    const t = el("span", "ot"); t.append(el("b", "", f.label), el("small", "muted", f.description));
    lab.append(cb, t, el("span", "op", f.key === "analysis" ? "Part of every plan" : "Included")); grid.append(lab);
  }
  box.append(grid);
  const row = el("div", "orow");
  row.append(button("Save products", "primary", () => {
    const body = {}; for (const [k, cb] of Object.entries(boxes)) if (cb.checked !== (have[k] !== false)) body[k] = cb.checked;
    if (!Object.keys(body).length) { say("Nothing changed."); return; }
    act(() => api("api/license/admin/wizard", { org_id: o.org_id, switches: body }), "Products saved.");
  }));
  box.append(row);
  drawOtherProducts(box);
}
function drawDecipher() {                                  // Decipher is a product of its own: bought once, whatever other apps the user has
  const o = ORG, box = $("f-products"), n = o.decipher_qty || 0;
  box.append(block("Decipher", n ? "Bought " + n + (n === 1 ? " time" : " times") : "Not bought yet", n > 0, button(n ? "Record another" : "Record a purchase", "", () => { if (confirm("Record a Decipher purchase for " + o.org_name + "?")) act(() => api("api/purchases", { org_id: o.org_id, qty: 1 }), "Recorded."); })));
}
function drawProducts() {
  if (ORG && ORG.profile && ORG.profile.plan === "personal" && ORG.wizard_functions) return drawWizardProducts();
  const box = $("f-products"); box.textContent = "";
  const o = ORG, labels = Object.fromEntries(((CAT && CAT.items) || []).map((i) => [i.key, i]));
  box.append(el("h2", "", "Products"));
  box.append(el("p", "muted", "This organization has " + ((CAT && CAT.productName) || o.product) + ". Switch off a function and the app hides it at its next licence check."));
  const grid = el("div", "ofeats"), boxes = {};
  for (const k of Object.keys(o.features)) {
    const it = labels[k], lab = el("label", "chk ofeat"), cb = input("checkbox"); cb.checked = o.features[k] !== false; boxes[k] = cb;
    const t = el("span", "ot"); t.append(el("b", "", it ? it.label : (k === "teach" ? "Sharing chats for training" : k)));
    if (!it && k === "teach") t.append(el("small", "muted", "Your own switch: a customer cannot turn it on"));
    if (it && it.description) t.append(el("small", "muted", it.description));
    const price = it && it.price_cents ? (it.price_cents / 100).toFixed(2) + " " + (CAT.currency || "USD") + " " + (PER[it.period] || "") : "Included";
    lab.append(cb, t, el("span", "op", k === "analysis" ? "Part of every plan" : price)); grid.append(lab);
  }
  box.append(grid);
  const row = el("div", "orow");
  row.append(button("Save products", "primary", () => {
    const body = {}; for (const [k, cb] of Object.entries(boxes)) if (cb.checked !== (o.features[k] !== false)) body[k] = cb.checked;
    if (!Object.keys(body).length) { say("Nothing changed."); return; }
    if (!confirm("Save the functions of " + o.org_name + "?\n\n" + Object.entries(body).map(([k, v]) => (v ? "On: " : "Off: ") + ((labels[k] || {}).label || k)).join("\n"))) return;
    act(() => api("api/license/admin/set", { org_id: o.org_id, features: body }), "Products saved.");
  }));
  box.append(row);
  drawOtherProducts(box);
}
/* Phantom, Decipher, VIP and Wizard: what people add on their own, one block each */
function block(title, sub, on, ...controls) {
  const sec = el("section", "astep oprod"), row = el("div", "oprodrow"), t = el("div", "oprodt"); t.append(el("b", "", title), el("small", "muted", sub));
  row.append(t, ...(on === null ? [] : [el("span", "ostate " + (on ? "active" : "locked"), on ? "on" : "off")]), ...controls); sec.append(row); return sec;
}
async function drawOtherProducts(box) {
  const o = ORG, phantomOn = (o.engine_models || []).includes("phantom"), wiz = !!(o.profile && o.profile.plan === "personal");
  if (!wiz && o.product === "hermit") {
    const sec = block("Felixa Phantom", "Added on its own", phantomOn, button(phantomOn ? "Switch off" : "Switch on", "", () => { if (confirm((phantomOn ? "Switch off Phantom for " : "Switch on Phantom for ") + o.org_name + "?")) act(() => api("api/addons", { org_id: o.org_id, addon: "phantom", enabled: !phantomOn }), "Saved."); }));
    if (phantomOn) {
      let cat = { items: [] }; try { cat = await api("api/license/admin/options?product=phantom"); } catch (e) { /* none */ }
      const have = o.phantom_features || {}, grid = el("div", "ofeats"), boxes = {};
      for (const it of cat.items || []) {
        const lab = el("label", "chk ofeat"), cb = input("checkbox"); cb.checked = have[it.key] !== false; boxes[it.key] = cb;
        const t = el("span", "ot"); t.append(el("b", "", it.label)); if (it.description) t.append(el("small", "muted", it.description));
        lab.append(cb, t, el("span", "op", it.key === "analysis" ? "Part of every plan" : it.price_cents ? (it.price_cents / 100).toFixed(2) + " " + (cat.currency || "USD") + " " + (PER[it.period] || "") : "Included")); grid.append(lab);
      }
      sec.append(grid, el("div", "orow", button("Save Phantom functions", "primary", () => {
        const body = {}; for (const [k, cb] of Object.entries(boxes)) if (cb.checked !== (have[k] !== false)) body[k] = cb.checked;
        if (!Object.keys(body).length) { say("Nothing changed."); return; }
        if (confirm("Save the Phantom functions of " + o.org_name + "?")) act(() => api("api/license/admin/phantom", { org_id: o.org_id, switches: body }), "Phantom functions saved.");
      })));
    }
    box.append(sec);
  }
  drawDecipher();
  const vipOn = (o.vip_until || 0) * 1000 >= Date.now();
  box.append(block("Felixa VIP", vipOn ? "Until " + day(o.vip_until) : "For one person", vipOn, button("Give 31 days", "", () => {
    if (!o.contact_email) { say("This account has no e-mail address.", true); return; }
    if (confirm("Give " + o.contact_email + " 31 days of VIP?")) act(() => api("api/license/admin/vip", { email: o.contact_email, days: 31 }), "VIP added.");
  })));
  if (!wiz) box.append(block("Wizard", "People start Wizard from its own page", null));
}

/* ---------- 2. time and volume ---------- */
function drawTime() {
  const box = $("f-time"); box.textContent = ""; const o = ORG, L = o.limits || {}, U = o.used || {};
  box.append(el("h2", "", "Time and volume"));
  const trial = input("date", day(o.trial_ends)), paid = input("date", day(o.paid_until));
  const lim = {}; for (const [k, t] of [["week", "Per 7 days"], ["month", "Per 30 days"], ["year", "Per 365 days"]]) lim[k] = [input("number", L[k] == null ? "" : L[k], { min: "0", step: "1", placeholder: "No cap" }), t];
  const g = el("div", "ogrid");
  g.append(field("Trial ends", trial, o.trial_ends ? "" : "No trial dates"), field("Paid until", paid));
  for (const k of Object.keys(lim)) g.append(field("Analyses " + lim[k][1].toLowerCase(), lim[k][0], "Used: " + (U[k] == null ? 0 : U[k])));
  box.append(g);
  const row = el("div", "orow");
  row.append(button("Save time and volume", "primary", () => {
    const body = { org_id: o.org_id, trial_ends: endOfDay(trial.value), paid_until: endOfDay(paid.value), limits: {} };
    for (const k of Object.keys(lim)) body.limits[k] = lim[k][0].value === "" ? null : parseInt(lim[k][0].value, 10);
    if (Object.values(body.limits).some((v) => v !== null && (!Number.isInteger(v) || v < 0))) { say("A cap is a whole number or empty.", true); return; }
    if (!confirm("Save the dates and caps of " + o.org_name + "?")) return;
    act(() => api("api/license/admin/set", body), "Saved.");
  }));
  row.append(button("Extend the trial by 7 days", "", () => { if (confirm("Extend the trial of " + o.org_name + " by 7 days?")) act(() => api("api/license/admin/set", { org_id: o.org_id, extend_trial_days: 7 }), "Trial extended.") }));
  row.append(button(o.suspended ? "Lift the suspension" : "Suspend", o.suspended ? "" : "danger", () => { if (confirm((o.suspended ? "Lift the suspension of " : "Suspend ") + o.org_name + "?" + (o.suspended ? "" : "\n\nThe app stops at its next licence check."))) act(() => api("api/license/admin/set", { org_id: o.org_id, suspended: !o.suspended }), o.suspended ? "Suspension lifted." : "Suspended.") }));
  box.append(row);
  box.append(el("p", "muted small", "Trials and caps are the licence's. Empty means no cap. When the trial or the paid time is over, the licence locks and nothing is deleted."));
}

/* ---------- 3. engine ---------- */
const OPENAI_LOGIN = "openai_login";
const PHANTOM = "phantom";                                  // the Phantom engine: assigned here like the other engines (kept as the organization's add-on)
function engineKeyRow(provider) { return (((KEYS && (KEYS.orgs || []).find((x) => x.org_id === ORG.org_id)) || {}).engine_keys || []).find((k) => k.provider === provider); }
const shortName = (t) => t.replace(/^(Claude|Gemini|Mistral|DeepSeek) /, "").replace(/^GPT-(\d+ mini)$/, "$1").replace(/^GPT-[\d.]+ (?=[A-Z])/, "").replace(/^[\d.]+ (?=[A-Z])/, "").replace(/ [\d.]+$/, "");
function drawEngines() {
  const box = $("f-engines"); box.textContent = ""; const o = ORG, models = PRICE_MODELS || [], extra = new Set(o.engine_models || []), hermit = o.product === "hermit";
  const byId = Object.fromEntries(models.map((m) => [m.model, m]));
  const head = el("div", "eng-h"), info = el("details", "eng-i");
  info.append(el("summary", "", "i"), el("p", "muted small", "A tap switches an engine on or off for this organization and saves it. Customers never see this list. Testing shows Engine in the app's Settings, where this organization's people pick the Claude or OpenAI login. Everyone else is read by the Hermit engine, or by word rules while it is offline. Claude and GPT engines read on an active plan with the provider's key. Other engines are recorded for the organization."));
  info.firstChild.setAttribute("aria-label", "About engines");
  head.append(el("h2", "", "Engine"), info); box.append(head);

  const save = (body, what) => { box.querySelectorAll("button").forEach((x) => { x.disabled = true; }); act(() => api("api/license/admin/set", { org_id: o.org_id, ...body }), what); };
  const row = (name) => { const r = el("div", "eng-row"), set = el("div", "eng-set"); r.append(el("span", "eng-n", name), set); box.append(r); return set; };
  const eng = (set, text, on, tap) => { const x = button(text, "eng", tap); x.setAttribute("aria-pressed", on ? "true" : "false"); set.append(x); return x; };
  const toggled = (list, k) => (list.includes(k) ? list.filter((v) => v !== k) : [...list, k]);
  const extraTap = (k, label) => save({ engine_models: toggled([...extra], k) }, label + (extra.has(k) ? " is off." : " is on."));

  /* the readers: an organization keeps at least one */
  const readers = row("Readers");
  if (hermit) {
    const on = o.engine === "engine_claude" ? ["engine", "claude_login"] : [o.engine];
    for (const [k, label] of [["engine", "Hermit"], ["claude_login", "Claude"]]) eng(readers, label, on.includes(k), () => {
      const next = toggled(on, k);
      if (!next.length) { say("One of Hermit engine and Claude login stays on: the app reads with it.", true); return; }
      save({ engine: next.length === 2 ? "engine_claude" : next[0] }, label + (on.includes(k) ? " is off." : " is on."));
    });
  } else {
    const on = String(o.engine || "").split(",").filter(Boolean);
    for (const k of (o.engine_keys || ["claude", "local"])) eng(readers, ENGINE_NAME[k] || k, on.includes(k), () => {
      const next = toggled(on, k);
      if (!next.length) { say("One reader stays on: the app reads with it.", true); return; }
      save({ engine: next.join(",") }, (ENGINE_NAME[k] || k) + (on.includes(k) ? " is off." : " is on."));
    });
  }
  eng(readers, "OpenAI", extra.has(OPENAI_LOGIN), () => extraTap(OPENAI_LOGIN, "OpenAI login"));
  if (hermit) eng(row("In app"), "Testing", !!o.testing, () => {
    box.querySelectorAll("button").forEach((x) => { x.disabled = true; });
    act(() => api("api/orgs/" + encodeURIComponent(o.org_id) + "/appaccess", { action: "testing", on: !o.testing }), o.testing ? "Testing is off." : "Testing is on. Open the app again to see Engine in Settings.");
  });
  if (hermit) eng(row("Add-on"), "Phantom", extra.has(PHANTOM), () => extraTap(PHANTOM, "Phantom engine"));

  const groups = {}; for (const m of models) (groups[m.provider || "Other"] = groups[m.provider || "Other"] || []).push(m);
  for (const [prov, list] of Object.entries(groups)) {
    const set = row(prov);
    for (const m of list) eng(set, shortName(m.label), extra.has(m.model), () => extraTap(m.model, m.label)).title = m.label + " · $" + m.cost_in.toFixed(2) + " in / $" + m.cost_out.toFixed(2) + " out per 1M tokens";
    const kr = engineKeyRow(prov);
    if (!kr || !list.some((m) => extra.has(m.model))) continue;
    const kb = el("div", "eng-key"), inp = input("password", null, { autocomplete: "off", placeholder: kr.connected ? "New " + prov + " key" : prov + " API key", "aria-label": prov + " API key" });
    kb.append(el("span", "st " + (kr.connected ? "active" : "trial"), kr.connected ? "Key in place" : "Key needed"), inp, button("Save key", "eng", () => {
      if (!inp.value.trim()) { inp.focus(); return; }
      act(() => api("api/keys/admin/set", { org_id: o.org_id, source: kr.source, secret: inp.value.trim() }), prov + " key saved.");
    }));
    if (kr.connected) { const rm = button("✕", "eng", () => { if (confirm("Remove the " + prov + " API key of " + o.org_name + "?")) act(() => api("api/keys/admin/set", { org_id: o.org_id, source: kr.source, remove: true }), prov + " key removed."); }); rm.title = "Remove the " + prov + " key"; rm.setAttribute("aria-label", rm.title); kb.append(rm); }
    box.append(kb);
  }
  const gone = [...extra].filter((k) => k !== OPENAI_LOGIN && k !== PHANTOM && !byId[k]);
  if (gone.length) { const set = row("Retired"); for (const k of gone) eng(set, k, true, () => extraTap(k, k)); }
  if (hermit) box.append(button("Default engines", "eng eng-d", () => {
    const body = {}; if (o.engine !== "engine_claude") body.engine = "engine_claude";
    const keep = extra.has(PHANTOM) ? [PHANTOM] : []; if ([...extra].some((k) => k !== PHANTOM)) body.engine_models = keep;
    if (!Object.keys(body).length) { say("The default engines are on."); return; }
    save(body, "The default engines are on.");
  }));
}

/* ---------- 4. keys ---------- */
function drawKeys() {
  const box = $("f-keys"); box.textContent = ""; const o = ORG;
  box.append(el("h2", "", "Keys"));
  const k = KEYS && (KEYS.orgs || []).find((x) => x.org_id === o.org_id);
  if (!k) { box.append(el("p", "muted", "No key information for this organization.")); return; }
  box.append(el("p", "muted", "Keys for the sources this organization uses. They are stored encrypted."));
  const labelOf = (s) => ((KEYS.sources || []).find((y) => y.source === s) || {}).label || s, fmtOf = (s) => ((KEYS.sources || []).find((y) => y.source === s) || {}).format || "key";
  for (const s of k.sources) {
    const row = el("div", "krow"), lab = labelOf(s.source);
    row.append(el("b", "", lab), el("span", "st " + (s.connected ? "active" : "trial"), s.connected ? "key in place" : "no key"));
    if (s.connected) row.append(button("Remove", "", () => { if (confirm("Remove the " + lab + " key of " + o.org_name + "? People there lose " + lab + ".")) act(() => api("api/keys/admin/set", { org_id: o.org_id, source: s.source, remove: true }), "Key removed."); }));
    const f = el("form", "keyform"), i = input("password", null, { autocomplete: "off", placeholder: lab + " key (" + fmtOf(s.source) + ")", "aria-label": lab + " key" }); f.noValidate = true;
    const sv = el("button", "primary", s.connected ? "Replace key" : "Save key"); sv.type = "submit"; f.append(i, sv);
    f.addEventListener("submit", (ev) => { ev.preventDefault(); const v = i.value.trim(); if (!v) { say("Paste the key first.", true); return; } act(() => api("api/keys/admin/set", { org_id: o.org_id, source: s.source, secret: v }), lab + " key saved."); });
    row.append(f); box.append(row);
  }
  const ek = (k.engine_keys || []);
  if (ek.length) {
    box.append(el("h3", "", "Engine API keys"));
    for (const e of ek) {
      const row = el("div", "krow"); row.append(el("b", "", e.provider + " API key"), el("span", "st " + (e.connected ? "active" : "trial"), e.connected ? "key in place" : "no key"));
      if (e.connected) row.append(button("Remove", "", () => { if (confirm("Remove the " + e.provider + " API key of " + o.org_name + "?")) act(() => api("api/keys/admin/set", { org_id: o.org_id, source: e.source, remove: true }), "Key removed."); }));
      const f = el("form", "keyform"), i = input("password", null, { autocomplete: "off", placeholder: e.provider + " API key", "aria-label": e.provider + " API key" }); f.noValidate = true;
      const sv = el("button", "primary", e.connected ? "Replace key" : "Save key"); sv.type = "submit"; f.append(i, sv);
      f.addEventListener("submit", (ev) => { ev.preventDefault(); const v = i.value.trim(); if (!v) { say("Paste the key first.", true); return; } act(() => api("api/keys/admin/set", { org_id: o.org_id, source: e.source, secret: v }), e.provider + " key saved."); });
      row.append(f); box.append(row);
    }
  }
  const open = ((KEYS.requests || []).filter((r) => r.org_id === o.org_id && (r.status === "pending" || r.status === "approved")));
  if (open.length) {
    box.append(el("h3", "", "Requests"));
    for (const r of open) {
      const row = el("div", "krow"); row.append(el("b", "", r.label), el("span", "muted", r.who + " · " + day(r.ts) + (r.note ? " · " + r.note : "")), el("span", "st trial", r.status === "pending" ? "new" : "approved: add the key"));
      if (r.status === "pending") { row.append(button("Approve", "primary", () => act(() => api("api/keys/admin/decide", { id: r.id, action: "approve" }), "Approved.")), button("Deny", "", () => act(() => api("api/keys/admin/decide", { id: r.id, action: "deny" }), "Denied."))); }
      box.append(row);
    }
  }
}

/* ---------- 5. payments ---------- */
function drawPayments() {
  const box = $("f-payments"); box.textContent = ""; const o = ORG, cur = o.currency || "USD";
  box.append(el("h2", "", "Payments"));
  box.append(el("p", "muted", "Billing is recorded by hand: an entry can be added, never changed. Balance: " + money(o.balance_cents || 0, cur) + (o.balance_cents > 0 ? " owed." : ".")));
  const price = input("number", o.price_cents ? (o.price_cents / 100).toFixed(2) : "", { min: "0", step: "0.01", placeholder: "No price" });
  const per = el("select"); for (const [v, t] of [["", "No period"], ["month", "every 30 days"], ["days60", "every 60 days"], ["days90", "every 90 days"], ["months6", "every 6 months"], ["year", "per year"], ["once", "one time"]]) { const op = el("option"); op.value = v; op.textContent = t; per.append(op); } per.value = o.price_period || "";
  const cu = input("text", cur, { maxlength: "3", size: "4" }), next = input("date", day(o.next_charge)), note = input("text", o.pay_note || "", { maxlength: "500" });
  const g = el("div", "ogrid"); g.append(field("Price", price), field("Period", per), field("Currency", cu), field("Next charge", next), field("How they pay", note));
  box.append(g);
  box.append(el("div", "orow", button("Save price and pay note", "primary", () => {
    const body = { org_id: o.org_id, price_cents: price.value === "" ? 0 : Math.round(parseFloat(price.value) * 100), price_period: per.value || null, currency: cu.value.trim().toUpperCase(), next_charge: endOfDay(next.value), pay_note: note.value };
    if (Number.isNaN(body.price_cents) || body.price_cents < 0) { say("Check the price.", true); return; }
    if (!confirm("Save the price and the pay note of " + o.org_name + "?")) return;
    act(() => api("api/license/admin/set", body), "Saved.");
  })));
  box.append(el("h3", "", "Record an entry"));
  const kind = el("select"); for (const [v, t] of [["payment", "Payment received"], ["charge", "Charge"], ["fee", "Fee"]]) { const op = el("option"); op.value = v; op.textContent = t; kind.append(op); }
  const amt = input("number", "", { min: "0.01", step: "0.01", placeholder: "Amount" }), lbl = input("text", "", { maxlength: "120", placeholder: "What it is for" }), ext = input("number", "", { min: "1", step: "1", placeholder: "Days" });
  const g2 = el("div", "ogrid"); g2.append(field("Kind", kind), field("Amount (" + cur + ")", amt), field("Label", lbl), field("Extend the paid time by", ext, "Payments only"));
  box.append(g2);
  box.append(el("div", "orow", button("Record", "primary", () => {
    const cents = Math.round(parseFloat(amt.value) * 100); if (!(cents >= 1) || !lbl.value.trim()) { say("Give an amount and a label.", true); return; }
    const body = { org_id: o.org_id, kind: kind.value, amount_cents: cents, label: lbl.value.trim() }; if (kind.value === "payment" && ext.value) body.extend_paid_days = parseInt(ext.value, 10);
    if (!confirm("Record " + kind.options[kind.selectedIndex].textContent.toLowerCase() + " of " + money(cents, cur) + " for " + o.org_name + "? An entry cannot be changed afterwards.")) return;
    act(() => api("api/license/admin/ledger", body), "Recorded.");
  })));
  const entries = (LEDGER && LEDGER.entries) || [];
  box.append(el("h3", "", "Ledger"));
  if (!entries.length) box.append(el("p", "muted", "No entries yet."));
  else {
    const t = el("table", "otable"), hd = el("tr"); for (const h of ["Date", "Kind", "Amount", "What", "By"]) hd.append(el("th", "", h)); t.append(el("thead", "", hd));
    const tb = el("tbody"); for (const e of entries) { const tr = el("tr"); tr.append(el("td", "", day(e.ts)), el("td", "", e.kind), el("td", "n", money(e.kind === "payment" ? -e.amount_cents : e.amount_cents, cur)), el("td", "", e.label), el("td", "muted", e.actor)); tb.append(tr); }
    t.append(tb); const w = el("div", "scroll"); w.append(t); box.append(w);
  }
}


/* ---------- 6. manage access: this organization's licence, in steps ---------- */
const PLAN_TILES = [["trial", "Trial", "Try it for a number of days"], ["days30", "Every 30 days", "Billing, 30 days at a time"], ["days60", "Every 60 days", "Billing, 60 days at a time"], ["days90", "Every 90 days", "Billing, 90 days at a time"], ["months6", "Every 6 months", "Billing, half a year at a time"], ["year", "Every year", "Billing, a year at a time"], ["once", "One time use", "1 analysis, valid 30 days"]];
const PLAN_OF = { month: "days30", days60: "days60", days90: "days90", months6: "months6", year: "year", once: "once" };
const stepBox = (n, title, hint, id) => { const s = el("section", "astep"); s.id = id; const h = el("h3", ""); h.append(el("span", "anum", String(n)), title); s.append(h); if (hint) s.append(el("p", "muted", hint)); return s; };
const stat = (label, value, sm) => { const d = el("div", "astat"); d.append(el("small", "", label), el("b", sm ? "sm" : "", value)); return d; };
function accessSteps(o) {
  return [
    { title: "Welcome", text: "This is the access of " + o.org_name + ". Four steps, top to bottom. Press Next, or a dot, to move.", target: "#f-access .ahero" },
    { title: "At a glance", text: "The state, how long the access runs, how many analyses were used and how many devices opened the app.", target: "#f-access .ahero" },
    { title: "1. Choose the plan", text: "Press a plan, then Apply the plan. A trial starts a new trial from today. A billing plan or one time use starts now and runs for its period. Payments are still written down by hand in the Payments folder.", target: "#a-plan" },
    { title: "2. Pause or resume", text: "Pausing locks every device of this organization at its next check. Nothing is deleted; lift the pause and the app works again.", target: "#a-pause" },
    { title: "3. Code and devices", text: "Make an activation code to send to a person. Under it you see each device that opened the app, and you can revoke one.", target: "#a-code" },
    { title: "4. Requests", text: "Requests that came from this organization. Approve opens the full approval window, where you also choose the plan.", target: "#a-req" },
    { title: "Remove", text: "Only you can remove an organization. It locks for good, and the ledger and the audit log are kept.", target: "#a-remove" },
  ];
}
function drawAccess() {
  const box = $("f-access"); box.textContent = ""; const o = ORG;
  const head = el("div", "ahead"); head.append(el("h2", "", "Manage Access"), AccessHelp.button(accessSteps(o))); box.append(head);
  box.append(el("p", "muted", "Who may use " + o.org_name + ", how, and until when. Four steps."));
  const stateWord = o.state === "setup" ? "Waiting for setup" : o.state === "trial" ? "Trial" : o.state === "active" ? "Active" : o.removed ? "Removed" : o.reason === "suspended" ? "Paused" : "Locked";
  const end = o.state === "active" ? o.paid_until : o.state === "trial" ? o.trial_ends : null, daysLeft = end ? Math.max(0, Math.ceil((end - Date.now() / 1000) / 86400)) : null;
  const cap = (k) => (o.limits[k] == null ? "\u221e" : o.limits[k]);
  const hero = el("div", "ahero"); hero.append(stat("State", stateWord), stat(o.state === "active" ? "Paid until" : "Ends", end ? day(end) + (daysLeft != null ? " (" + daysLeft + " d)" : "") : "\u2014"), stat("Used 7 / 30 / 365 days", ["week", "month", "year"].map((k) => o.used[k] + "/" + cap(k)).join(" \u00b7 "), true), stat("Plan", o.state === "active" ? ((PLAN_TILES.find((p) => p[0] === PLAN_OF[o.price_period]) || [])[1] || "Paid") : o.state === "trial" ? "Trial" : "\u2014"), stat("Devices", String(o.installs)), stat("Price", o.price_cents ? money(o.price_cents, o.currency) + " " + (PER[o.price_period] || "") : "No price"));
  box.append(hero);
  if (o.removed) {
    box.append(el("p", "muted", "This organization was removed. Nothing about its access can be changed until it is brought back."));
    box.append(el("div", "orow", button("Restore", "primary", () => act(async () => { await api("api/license/admin/restore-org", { org_id: o.org_id }); setTimeout(() => location.reload(), 700); }, o.org_name + " is back."))));
    return;
  }
  if (o.setup === "pending") {
    const s = stepBox(1, "Set up the access", "This organization waits for you. The reader, the functions, the caps, the plan and the code are chosen in one window.", "a-plan");
    const a = el("a", "button primary", "Set up access"); a.href = "licences.html?setup=" + encodeURIComponent(o.org_id); s.append(el("div", "orow", a)); box.append(s);
  } else {
    // 1. plan
    const s1 = stepBox(1, "Choose the plan", "A billing plan or one time use starts now and replaces the dates it has.", "a-plan");
    let pick = o.state === "trial" ? "trial" : (PLAN_OF[o.price_period] || null);          // nothing is pre-selected when the plan is not known: Apply asks for a choice
    const tiles = el("div", "atiles"), td = input("number", 14, { min: "1", max: "3650" }), tdf = field("Trial days", td);
    const paint = () => { for (const t of tiles.children) t.setAttribute("aria-pressed", String(t.dataset.v === pick)); tdf.hidden = pick !== "trial"; apply.disabled = !pick; };
    for (const [v, t, sub] of PLAN_TILES) { const b = el("button", "atile"); b.type = "button"; b.dataset.v = v; b.append(el("b", "", t), el("small", "", sub)); b.addEventListener("click", () => { pick = v; paint(); }); tiles.append(b); }
    s1.append(tiles, tdf);
    const apply = button("Apply the plan", "primary", () => {
      const body = { org_id: o.org_id, plan: pick }; if (pick === "trial") body.trial_days = parseInt(td.value, 10);
      if (pick === "trial" && !(body.trial_days >= 1 && body.trial_days <= 3650)) { say("Trial days must be a whole number from 1 to 3650.", true); return; }
      const name = PLAN_TILES.find((p) => p[0] === pick)[1];
      if (!confirm("Change the plan of " + o.org_name + " to: " + name + "?\n\nIt starts now and replaces the dates it has.")) return;
      act(() => api("api/license/admin/set", body), "Plan changed.");
    }); s1.append(el("div", "orow", apply)); paint();
    box.append(s1);
    // 2. pause
    const s2 = stepBox(2, o.suspended ? "Access is paused" : "Pause or resume", o.suspended ? "Every device is locked at its next check. Lift the pause to let people in again." : "Pausing locks every device of this organization at its next check. Nothing is deleted.", "a-pause");
    s2.append(el("div", "orow", button(o.suspended ? "Lift the pause" : "Pause access", o.suspended ? "primary" : "", () => {
      if (!confirm((o.suspended ? "Lift the pause of " : "Pause access of ") + o.org_name + "?" + (o.suspended ? "" : "\n\nEvery device locks at its next check."))) return;
      act(() => api("api/license/admin/set", { org_id: o.org_id, suspended: !o.suspended }), o.suspended ? "Pause lifted." : "Paused.");
    })));
    box.append(s2);
  }
  // 3. code and devices
  const s3 = stepBox(3, "Code and devices", "A code lets a person open the app for this organization: it works up to 5 times for 14 days.", "a-code");
  if (o.setup !== "pending") {
    const out = el("code", "ocode"); out.hidden = true;
    s3.append(el("div", "orow", button("Make an activation code", "", () => {
      if (!confirm("Make an activation code for " + o.org_name + "? It works up to 5 times for 14 days.")) return;
      api("api/license/admin/code", { org_id: o.org_id }).then((d) => { out.textContent = d.code; out.hidden = false; say("Code made. Send it to the customer."); }).catch((e) => say(e.message, true));
    }), out));
  }
  const inst = INSTALLS || [];
  if (!inst.length) s3.append(el("p", "muted", "No device has opened the app yet."));
  for (const i of inst) {
    const row = el("div", "krow"); row.append(el("b", "", "Device " + i.token_prefix), el("span", "muted", "added " + day(i.created) + (i.last_seen ? " \u00b7 seen " + day(i.last_seen) : "")), i.revoked ? el("span", "st trial", "revoked") : button("Revoke", "", () => {
      if (confirm("Revoke this device? It loses access at its next check.")) act(() => api("api/license/admin/revoke-install", { org_id: o.org_id, token_prefix: i.token_prefix }), "Device revoked.");
    }));
    s3.append(row);
  }
  box.append(s3);
  // 4. requests
  const mine = (REQS || []).filter((r) => r.org_id === o.org_id || r.renew_org === o.org_id || (!r.renew_org && r.org_name === o.org_name && r.status === "pending"));
  const s4 = stepBox(4, "Requests", "Requests that came from this organization.", "a-req");
  if (!mine.length) s4.append(el("p", "muted", "No requests."));
  for (const r of mine) {
    const row = el("div", "krow"); row.append(el("b", "", r.name), el("span", "muted", r.email + " \u00b7 " + day(r.ts)), el("span", "st " + (r.status === "approved" ? "active" : "trial"), r.status === "reviewing" ? "waiting for setup" : r.status));
    if (r.status === "pending") { const a = el("a", "button primary", "Approve"); a.href = "licences.html?req=" + encodeURIComponent(r.id) + "&approve=1"; row.append(a); }
    s4.append(row);
  }
  box.append(s4);
  // remove
  const z = el("section", "astep"); z.id = "a-remove"; z.append(el("h3", "", "Remove this organization"));
  if (o.owner_org) { z.append(el("p", "muted", "This is your own organization. Your code opens it, so it cannot be removed.")); box.append(z); return; }
  z.append(el("p", "muted", o.removal_requested ? "The organization asked for removal on " + day(o.removal_requested) + (o.removal_note ? ": \u201c" + o.removal_note + "\u201d" : ".") + " Only you can remove it." : "Only you can remove an organization. It locks for good: every device shows \u201cThis organization was removed.\u201d and the activation codes are deleted. The ledger, the audit log and the usage counts are kept."));
  z.append(el("div", "orow", button("Remove organization", "danger", () => {
    const typed = prompt("Remove " + o.org_name + "?\n\nIt locks for good. Type the name of the " + (PERSON ? "user" : "organization") + " to confirm.");
    if (typed == null) return;
    if (typed.trim() !== o.org_name) { say("The name did not match. Nothing was removed.", true); return; }
    act(async () => { await api("api/license/admin/remove-org", { org_id: o.org_id, confirm_name: typed.trim() }); window.dispatchEvent(new CustomEvent("felixa-org-removed", { detail: { id: o.org_id } })); }, o.org_name + " was removed.");
  })));
  box.append(z);
}

/* ---------- the folders ---------- */
const DRAW = { access: drawAccess, products: drawProducts, billing: () => { drawTime(); drawPayments(); }, engines: drawEngines, keys: drawKeys };
let PERSON = false;
function userWords(root) {                                  // a person's folder speaks of a user, never of an organization
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let n;
  while ((n = w.nextNode())) { const t = n.nodeValue; if (!/rganization/.test(t) || n.parentNode.closest("input,textarea,script,style")) continue; n.nodeValue = t.replace(/organizations/g, "users").replace(/Organizations/g, "Users").replace(/organization/g, "user").replace(/Organization/g, "User"); }
}
let SHOWN = "", SCROLLING = 0;
function show(f, smooth) {
  f = OLD[f] || f;
  if (!FOLDERS.includes(f) || (PERSON && ["keys", "engines"].includes(f))) f = "access";
  const pg = $("opager"), i = FOLDERS.indexOf(f), w = pg.clientWidth;
  for (const k of FOLDERS) { const t = $("t-" + k); t.setAttribute("aria-selected", String(k === f)); t.tabIndex = k === f ? 0 : -1; }
  if (SHOWN !== f) { SCROLLING = Date.now() + 500; pg.scrollTo({ left: i * w, behavior: smooth ? "smooth" : "auto" }); }
  SHOWN = f; fitPager();
  if (location.hash.slice(1) !== f) history.replaceState(null, "", "#" + f);
}
function fitPager() { const pg = $("opager"), p = $("f-" + SHOWN); if (p) pg.style.height = p.offsetHeight + "px"; }
$("opager").addEventListener("scroll", () => {
  if (Date.now() < SCROLLING) return; clearTimeout(SCROLLING && window.__os); window.__os = setTimeout(() => {
    const pg = $("opager"), i = Math.round(pg.scrollLeft / Math.max(1, pg.clientWidth)), f = FOLDERS[i]; if (f && f !== SHOWN) { SHOWN = ""; show(f); }
  }, 70);
});
if (window.ResizeObserver) { const ro = new ResizeObserver(() => fitPager()); ro.observe($("opager")); for (const k of FOLDERS) ro.observe($("f-" + k)); }
async function load() {
  const [ov, lg, ks, pl] = await Promise.all([api("api/license/admin/overview"), api("api/license/admin/ledger?org_id=" + encodeURIComponent(ORG_ID)).catch(() => null), api("api/keys/admin").catch(() => null), api("api/price?days=30").catch(() => null)]);
  PRICE_MODELS = pl && pl.price_list ? pl.price_list.models : [];
  ORG = (ov.orgs || []).find((x) => x.org_id === ORG_ID);
  if (!ORG) { say("This organization was not found.", true); return; }
  const pr = (ov.products || {})[ORG.product] || {};
  ORG.engine_keys = pr.engine_keys;
  CAT = await api("api/license/admin/options?product=" + encodeURIComponent(ORG.product)).catch(() => ({ items: [], currency: "USD" })); CAT.productName = pr.name || ORG.product;
  LEDGER = lg; KEYS = ks;
  const [ins, rq] = await Promise.all([api("api/license/admin/installs?org_id=" + encodeURIComponent(ORG_ID)).catch(() => ({ installs: [] })), api("api/license/admin/requests").catch(() => ({ requests: [] }))]);
  INSTALLS = ins.installs || []; REQS = rq.requests || [];
  document.title = ORG.org_name + " · Felixa Master";
  PERSON = ORG.plan === "VIP" || !!(ORG.profile && ORG.profile.plan === "personal");
  drawHead(); for (const k of FOLDERS) DRAW[k]();
  if (PERSON) {                                             // a user has no workplace; the words follow every redraw
    $("t-keys").hidden = true; $("t-engines").hidden = true; const main = document.querySelector("main"); userWords(main);
    let busy = false; new MutationObserver(() => { if (busy) return; busy = true; userWords(main); busy = false; }).observe(main, { childList: true, subtree: true, characterData: true });
  }
  $("otabs").hidden = false; show(location.hash.slice(1));
}
for (const k of FOLDERS) $("t-" + k).addEventListener("click", () => show(k, true));
window.addEventListener("hashchange", () => show(location.hash.slice(1), true));
$("otabs").addEventListener("keydown", (e) => {
  if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
  const i = FOLDERS.indexOf(document.activeElement.dataset.f); if (i < 0) return;
  const n = FOLDERS[(i + (e.key === "ArrowRight" ? 1 : FOLDERS.length - 1)) % FOLDERS.length]; show(n, true); $("t-" + n).focus(); e.preventDefault();
});
if (!ORG_ID) say("Choose an organization from the Organizations button at the top.");
else load().catch((e) => { if (e.message !== "signed out") say(e.message, true); });
