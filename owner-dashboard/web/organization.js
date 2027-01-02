/* The folder of one account (owner only): the head with its actions, and the same row of cards as in Manage Access. Each kind of information has its own card.
   Everything here uses the routes that already exist; no chat text, no secret is shown. */
"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, cls, ...kids) => {
  const n = document.createElement(tag); if (cls) n.className = cls;
  for (const c of kids) n.append(c && c.nodeType ? c : document.createTextNode(c == null ? "" : c));
  return n;
};
const ORG_ID = new URLSearchParams(location.search).get("org") || "";
const CARD_OF = { access: "plan", products: "products", billing: "payments", time: "dates", payments: "payments", engines: "engines", engine: "engines", keys: "keys", workplace: "products", devices: "devices", people: "people" };   // an old link opens the matching card
let ORG = null, CAT = null, PERSON = false, KEYS = null, PRICE_MODELS = null;
const ENGINE_NAME = { claude_login: "Claude login", engine: "Hermit engine", engine_claude: "Hermit engine and Claude login", claude: "Claude key (cloud reader)", local: "Reader on the Phantom server" };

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
    acts.append(button("Devices" + (o.installs ? " · " + o.installs : ""), "", () => { if (window.maccess) window.maccess.jump("devices"); }));
    acts.append(button("New code", "", () => { if (!confirm("Make an activation code for " + o.org_name + "? It works up to 5 times for 14 days.")) return; api("api/license/admin/code", { org_id: o.org_id }).then((d) => say("Code: " + d.code + ". Send it to the customer.")).catch((e) => say(e.message, true)); }));
    if (o.state === "trial") acts.append(button("Trial +7 days", "", () => { if (confirm("Extend the trial of " + o.org_name + " by 7 days?")) act(() => api("api/license/admin/set", { org_id: o.org_id, extend_trial_days: 7 }), "Trial extended."); }));
  }
  const ic = el("span", "mx-acts"); acts.append(ic); if (window.maccess) window.maccess.actions(o.org_id, ic);      // archive, edit and remove: the same icons as in the list
  box.append(acts); box.hidden = false;
}

/* ---------- 3. engine ---------- */
const OPENAI_LOGIN = "openai_login";
const PHANTOM = "phantom";                                  // the Phantom engine: assigned here like the other engines (kept as the organization's add-on)
function engineKeyRow(provider) { return (((KEYS && (KEYS.orgs || []).find((x) => x.org_id === ORG.org_id)) || {}).engine_keys || []).find((k) => k.provider === provider); }
const shortName = (t) => t.replace(/^(Claude|Gemini|Mistral|DeepSeek) /, "").replace(/^GPT-(\d+ mini)$/, "$1").replace(/^GPT-[\d.]+ (?=[A-Z])/, "").replace(/^[\d.]+ (?=[A-Z])/, "").replace(/ [\d.]+$/, "");
function drawEngines(r, box) {
  box.textContent = "";
  if (PERSON) { box.textContent = ""; box.append(el("p", "muted", "A user has no engine models.")); return; } const o = ORG, models = PRICE_MODELS || [], extra = new Set(o.engine_models || []), hermit = o.product === "hermit";
  const byId = Object.fromEntries(models.map((m) => [m.model, m]));
  const head = el("div", "eng-h"), info = el("details", "eng-i");
  info.append(el("summary", "", "i"), el("p", "muted small", "A tap switches an engine on or off for this organization and saves it. Customers never see this list. Testing shows Engine in the app's Settings, where this organization's people pick the Claude or OpenAI login. Everyone else is read by the Hermit engine, or by word rules while it is offline. Claude and GPT engines read on an active plan with the provider's key. Other engines are recorded for the organization."));
  info.firstChild.setAttribute("aria-label", "About engines");
  head.append(el("h3", "mx-ctitle", "Engines"), info); box.append(head);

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


/* ---------- the dates: what the card row of the list does not have ---------- */
function drawDates(r, pane) {
  const o = ORG; pane.textContent = "";
  pane.append(el("h3", "mx-ctitle", "Dates"));
  const trial = input("date", day(o.trial_ends)), paid = input("date", day(o.paid_until)), next = input("date", day(o.next_charge));
  const g = el("div", "ogrid"); g.append(field("Trial ends", trial, o.trial_ends ? "" : "No trial dates"), field("Paid until", paid), field("Next charge", next)); pane.append(g);
  pane.append(el("div", "orow",
    button("Save dates", "primary", () => {
      const body = { org_id: o.org_id, trial_ends: endOfDay(trial.value), paid_until: endOfDay(paid.value), next_charge: endOfDay(next.value) };
      if (!confirm("Save the dates of " + o.org_name + "?")) return;
      act(() => api("api/license/admin/set", body), "Saved.");
    }),
    button("Extend the trial by 7 days", "", () => { if (confirm("Extend the trial of " + o.org_name + " by 7 days?")) act(() => api("api/license/admin/set", { org_id: o.org_id, extend_trial_days: 7 }), "Trial extended."); })));
  pane.append(el("p", "muted small", "When the trial or the paid time is over, the licence locks and nothing is deleted."));
}

/* ---------- the row of cards ---------- */
async function load() {
  const [ov, ks, pl] = await Promise.all([api("api/license/admin/overview"), api("api/keys/admin").catch(() => null), api("api/price?days=30").catch(() => null)]);
  KEYS = ks; PRICE_MODELS = pl && pl.price_list ? pl.price_list.models : [];
  ORG = (ov.orgs || []).find((x) => x.org_id === ORG_ID);
  if (!ORG) { say("This organization was not found.", true); return; }
  const pr = (ov.products || {})[ORG.product] || {};
  ORG.engine_keys = pr.engine_keys; CAT = { productName: pr.name || ORG.product };
  document.title = ORG.org_name + " · Felixa Master";
  PERSON = ORG.plan === "VIP" || !!(ORG.profile && ORG.profile.plan === "personal");
  if (window.maccess && !ORG.removed) await window.maccess.refresh(true);      // the list data first, so the icons and cards use it and nothing loads twice
  drawHead();
  const box0 = $("odetail");
  if (ORG.removed) {                                           // a removed account can be brought back; nothing else changes until then
    box0.textContent = ""; const c = el("section", "card"); c.append(el("p", "muted", "This account was removed. Nothing about its access can be changed until it is brought back."), el("div", "orow", button("Restore", "primary", () => act(async () => { await api("api/license/admin/restore-org", { org_id: ORG.org_id }); setTimeout(() => location.reload(), 700); }, ORG.org_name + " is back."))));
    box0.append(c); return;
  }
  if (!window.maccess) return;
  const box = $("odetail"), keep = box.firstChild ? 0 : 1;
  const d = await window.maccess.detail(ORG_ID);
  if (!d) { say("This organization was not found.", true); return; }
  box.textContent = ""; box.append(d);
  const want = CARD_OF[location.hash.slice(1)]; if (want && keep) setTimeout(() => window.maccess.jump(want), 150);
}
if (window.maccess) {
  window.maccess.card("dates", "Dates", (r, pane) => drawDates(r, pane));
  window.maccess.card("engines", "Engines", (r, pane) => drawEngines(r, pane));
  window.maccess.onchange = () => { load().catch((e) => { if (e.message !== "signed out") say(e.message, true); }); };
}
window.addEventListener("felixa-org-removed", () => { location.href = "./#access"; });
window.addEventListener("hashchange", () => { const w = CARD_OF[location.hash.slice(1)]; if (w && window.maccess) window.maccess.jump(w); });
if (!ORG_ID) say("Choose an organization from the Organizations button at the top.");
else load().catch((e) => { if (e.message !== "signed out") say(e.message, true); });
