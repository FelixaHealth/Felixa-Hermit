/* Manage Access: the Master's main window. One row for each account (organization or person): its name and apps, small lights for what needs the owner, and small icons to approve, deny, pause, archive, edit or remove.
   A click on the name unfolds everything about it: the facts, and the tabs Usage, Activity and Keys. Everything comes from the owner routes the Master already has. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  const NS = "http://www.w3.org/2000/svg";
  const IC = {
    inbox: "M3 13l3-8h12l3 8v6H3zM3 13h5l1 2h6l1-2h5", setup: "M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.4 2.4-2.4-.6-.6-2.4z", clock: "M12 7v5l3 2M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z",
    coin: "M12 3v18M16 7.500C16 6 14.200 5 12 5s-4 1-4 2.500 1.800 2.500 4 2.500 4 1 4 2.500S14.200 17 12 17s-4-1-4-2.500", user: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21c.5-4 3-6 7-6s6.500 2 7 6M19 8v6M16 11h6",
    star: "M12 3l2.800 5.700 6.200.9-4.500 4.400 1 6.200L12 17.200 6.500 20.200l1-6.200L3 9.600l6.200-.9z", key: "M14.500 9.500a4.500 4.500 0 1 1-1.300-3.200L21 14.100V17h-2.900v-1.700h-1.700V13.600h-1.700L11 11.900",
    phone: "M8 3h8a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM11 18h2", out: "M9 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h4M16 8l4 4-4 4M20 12H9",
    pause: "M8 5v14M16 5v14", play: "M8 5v14l11-7z", check: "M5 12l5 5L20 7", x: "M6 6l12 12M18 6L6 18", edit: "M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4", box: "M3 5h18v4H3zM5 9v10h14V9M10 13h4",
    open: "M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5", trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6", gear: "M12 15.500a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7zM19.400 13.500a7.700 7.700 0 0 0 0-3l2-1.500-2-3.400-2.300 1a7.600 7.600 0 0 0-2.600-1.500L14 2.600h-4l-.5 2.500A7.600 7.600 0 0 0 6.900 6.600l-2.300-1-2 3.400 2 1.500a7.700 7.700 0 0 0 0 3l-2 1.500 2 3.400 2.300-1a7.600 7.600 0 0 0 2.600 1.500l.5 2.500h4l.5-2.500a7.600 7.600 0 0 0 2.600-1.500l2.300 1 2-3.400z",
  };
  const icon = (d) => { const s = document.createElementNS(NS, "svg"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor"); s.setAttribute("stroke-width", "1.9"); s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round"); s.setAttribute("aria-hidden", "true"); const p = document.createElementNS(NS, "path"); p.setAttribute("d", d); s.append(p); return s; };
  const ibtn = (d, title, cls, fn) => { const b = el("button", "mx-i " + (cls || "")); b.type = "button"; b.title = title; b.setAttribute("aria-label", title); b.append(icon(d)); b.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); fn(e); }); return b; };
  const get = async (u) => { const r = await fetch(u, { credentials: "same-origin" }); if (r.status === 401) { location.href = "login.html"; throw new Error("signed out"); } if (!r.ok) throw new Error(String(r.status)); return r.json(); };
  const post = async (u, body) => { const r = await fetch(u, { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); const j = await r.json().catch(() => ({})); if (r.status === 401) { location.href = "login.html"; throw new Error("signed out"); } if (!r.ok) throw new Error(j.error || j.message || "Could not do that"); return j; };
  const day = (ts) => ts ? new Date(ts * 1000).toLocaleDateString("en-CA", { year: "numeric", month: "short", day: "numeric" }) : "–";
  const stamp = (ts) => new Date(ts * 1000).toLocaleString("en-CA", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  const money = (c, cur) => (c / 100).toFixed(2) + " " + (cur || "");
  const ENGINE = { claude_login: "Claude login", engine: "Hermit engine", engine_claude: "Hermit engine and Claude login", claude: "Claude key", local: "Phantom server reader", openai_login: "OpenAI login", ollama: "Ollama" };
  const FEAT = { analysis: "Analysis", upload: "Upload", live: "Live", stage: "Stage", escalation: "Escalation", toxic: "Toxicity", deescalation: "De-escalation", patternmap: "Patterns", results: "Results", predictive: "Forecast", tension: "Tension", decipher: "Decipher", chat: "Chat", health: "Community health", teach: "Teach", heated: "Heated language", sentiment: "Sentiment" };
  const PRODUCT = { hermit: "Hermit", phantom: "Phantom" };
  const AUDIT = { "lic.set": "Settings changed", "lic.remove": "Removed", "lic.restore": "Brought back", "lic.archive": "Archived", "lic.unarchive": "Taken out of the archive", "lic.request_approve": "Request approved", "lic.request_deny": "Request denied", "lic.activate": "Device added", "lic.activate_owner": "Device added with the owner code", "lic.vip": "Felixa VIP time added", "lic.edit": "Details edited", "lic.wizard": "Wizard functions changed", "lic.workplace": "Workplace changed", "lic.code": "Code made", "lic.ledger": "Money entry recorded", "source.remove": "Key removed", "source.set": "Key saved", "key.approve": "Key request approved", "key.deny": "Key request denied", "purchase.deciphier": "Decipher purchase recorded", "addon.on": "Product switched on", "addon.off": "Product switched off", "lic.setup_confirm": "Set-up confirmed" };
  const plain = (it) => { if (it.kind !== "audit") return it.text; const m = it.text.match(/^[^:]*:\s*(\S+)\s*(.*)$/); if (!m) return it.text; return (AUDIT[m[1]] || m[1].replace(/[._]/g, " ")) + (m[2] ? " (" + m[2] + ")" : ""); };

  let ROWS = [], FILTER = "all", OPEN = null, TAB = "usage", UNIT = "day", KEYS = null, LOADED = false, BUSY = false, NEED = 0, NOTE = "";

  function needsOf(r, ctx) {                                  // what asks for the owner, as small lights: [{ic, text, hot, orange}]
    const n = [], o = r.o;
    if (r.pending) n.push({ ic: "inbox", text: "Request to approve", hot: true });
    if (r.standalone) return n;
    const ev = ctx.unread[o.org_id] || {};
    if (o.state === "setup") n.push({ ic: "setup", text: "Waiting for set-up", hot: true });
    const end = o.state === "active" ? o.paid_until : o.trial_ends, left = end ? Math.ceil((end - Date.now() / 1000) / 86400) : null;
    if ((o.state === "trial" || o.state === "active") && left != null && left <= 3) n.push({ ic: "clock", text: left <= 0 ? "Ends today" : "Ends in " + left + " day" + (left === 1 ? "" : "s"), hot: true, orange: true });
    if (o.state === "locked" && (o.reason === "trial_ended" || o.reason === "payment_overdue")) n.push({ ic: "clock", text: o.reason === "trial_ended" ? "The trial ended" : "The paid time ended", hot: true, orange: true });
    if (o.balance_cents > 0) n.push({ ic: "coin", text: "Unpaid: " + money(o.balance_cents, o.currency), hot: true, orange: true });
    if (o.removal_requested) n.push({ ic: "out", text: "Asks to be removed", hot: true, orange: true });
    if (ev.signup) n.push({ ic: "user", text: "New customer", hot: true });
    if (ev.activate) n.push({ ic: "phone", text: "New device or member", hot: true });
    if (ev.wish) n.push({ ic: "star", text: "Asks for a new feature", hot: true });
    if (ctx.keyreq[o.org_id]) n.push({ ic: "key", text: "Key request", hot: true });
    return n;
  }

  async function load() {
    if (BUSY) return; BUSY = true;
    try {
      const [ov, rq, ev, ks, mo] = await Promise.all([get("api/license/admin/overview"), get("api/license/admin/requests"), get("api/license/admin/events"), get("api/keys/admin"), get("api/overview")]);
      KEYS = ks;
      const info = Object.fromEntries((mo.organizations || []).map((x) => [x.id, x]));
      const unread = {}; for (const e of ev.events || []) if (!e.read && e.org_id) (unread[e.org_id] = unread[e.org_id] || {})[e.kind] = true;
      const keyreq = {}; for (const k of ks.requests || []) if (k.status === "pending") keyreq[k.org_id] = true;
      const pend = (rq.requests || []).filter((x) => x.status === "pending"), byOrg = {}; for (const x of pend) if (x.org_id) (byOrg[x.org_id] = byOrg[x.org_id] || []).push(x);
      const ctx = { unread, keyreq };
      ROWS = (ov.orgs || []).filter((o) => !o.removed).map((o) => {
        const i = info[o.org_id] || {}, r = { id: o.org_id, name: o.org_name, o, personal: !!i.personal, apps: i.apps || [PRODUCT[o.product] || "Hermit"], archived: !!o.archived, pending: byOrg[o.org_id] || null, ownerOrg: !!o.owner_org };
        r.needs = needsOf(r, ctx); return r;
      });
      const known = new Set(ROWS.map((r) => r.id));
      for (const x of pend) if (!x.org_id || !known.has(x.org_id)) {       // somebody new who has no account yet
        const per = x.profile && x.profile.plan === "personal", r = { id: "req:" + x.id, name: x.org_name || x.name, standalone: true, req: x, personal: !!per, apps: [per ? "Wizard" : (PRODUCT[x.product] || "Hermit")], pending: [x], o: { state: "new" } };
        r.needs = [{ ic: "user", text: "New customer: " + x.name + (x.email ? " (" + x.email + ")" : ""), hot: true }, { ic: "inbox", text: "Request to approve", hot: true }]; ROWS.push(r);
      }
      ROWS.sort((a, b) => (b.needs.length > 0) - (a.needs.length > 0) || a.name.localeCompare(b.name));
      LOADED = true; draw(); NEED = ROWS.filter((r) => !r.archived && r.needs.length).length; document.dispatchEvent(new CustomEvent("access-count", { detail: NEED }));
    } catch (e) { if (e.message !== "signed out") { const m = $("mx"); if (m) { m.textContent = ""; m.append(el("p", "note", "Could not load. Reload the page.")); } } }
    finally { BUSY = false; }
  }

  const stateWord = (r) => r.standalone ? "New" : r.o.state === "trial" ? "Trial" : r.o.state === "active" ? "Active" : r.o.state === "setup" ? "Set-up" : r.o.suspended ? "Paused" : "Locked";
  function draw() {
    const box = $("mx"); if (!box) return; box.textContent = "";
    const count = { all: 0, needs: 0, orgs: 0, people: 0, arch: 0 };
    for (const r of ROWS) { if (r.archived) { count.arch++; continue; } count.all++; if (r.needs.length) count.needs++; (r.personal ? count.people++ : count.orgs++); }
    if (NOTE) { const n = el("p", "mx-note", NOTE); NOTE = ""; box.append(n); }
    const bar = el("div", "mx-bar");
    for (const [k, label] of [["all", "All"], ["needs", "Needs you"], ["orgs", "Organizations"], ["people", "Personal"], ["arch", "Archived"]]) {
      if (k === "arch" && !count.arch && FILTER !== "arch") continue;
      const b = el("button", "mx-chip" + (FILTER === k ? " on" : ""), label + (count[k] ? " " + count[k] : "")); b.type = "button"; b.setAttribute("aria-pressed", String(FILTER === k)); if (k === "needs" && count.needs) b.classList.add("hot");
      b.addEventListener("click", () => { FILTER = k; OPEN = null; draw(); }); bar.append(b);
    }
    const gear = el("a", "mx-i mx-gear"); gear.href = "licences.html"; gear.title = "Plans and prices"; gear.setAttribute("aria-label", "Plans and prices"); gear.append(icon(IC.gear)); bar.append(gear);
    box.append(bar);
    const list = ROWS.filter((r) => FILTER === "arch" ? r.archived : !r.archived && (FILTER === "all" || (FILTER === "needs" && r.needs.length) || (FILTER === "orgs" && !r.personal) || (FILTER === "people" && r.personal)));
    if (!list.length) { box.append(el("p", "note mx-none", FILTER === "needs" ? "Nothing needs you." : "Nobody here yet.")); return; }
    const table = el("div", "mx-table");
    for (const r of list) table.append(rowOf(r));
    box.append(table);
  }

  function rowOf(r) {
    const wrap = el("div", "mx-r" + (r.archived ? " arch" : "") + (OPEN === r.id ? " open" : "")), row = el("div", "mx-row");
    const head = el("button", "mx-name"); head.type = "button"; head.setAttribute("aria-expanded", String(OPEN === r.id));
    const dot = el("i", "mx-st st-" + stateWord(r).toLowerCase().replace("-", "")); dot.title = stateWord(r);
    const t = el("span", "mx-t"); t.append(el("b", "", r.name), el("small", "", r.apps.join(" · "))); head.append(dot, t);
    head.addEventListener("click", () => toggle(r));
    row.append(head);
    const needs = el("span", "mx-needs");
    for (const n of r.needs) { const s = el("span", "mx-n" + (n.hot ? " hot" : "") + (n.orange ? " warn" : "")); s.title = n.text; s.append(icon(IC[n.ic]), el("i", "mx-light")); needs.append(s); }
    row.append(needs);
    const acts = el("span", "mx-acts"); drawActs(acts, r); row.append(acts);
    wrap.append(row);
    if (OPEN === r.id) wrap.append(detail(r));
    return wrap;
  }

  function ask(acts, label, fn, back) {                                  // one question, asked once in the same row
    acts.textContent = "";
    const yes = el("button", "mx-conf yes", label), no = el("button", "mx-conf", "Cancel"); yes.type = no.type = "button";
    yes.addEventListener("click", async (e) => { e.stopPropagation(); yes.disabled = true; yes.textContent = "…"; try { await fn(); } catch (er) { yes.textContent = "Could not"; setTimeout(back, 1800); } });
    no.addEventListener("click", (e) => { e.stopPropagation(); back(); });
    acts.append(yes, no); yes.focus();
  }
  function drawActs(acts, r, inCard) {                                      // the icons of one account: in its row while it is closed, in its card while it is open
    acts.textContent = "";
    if (OPEN === r.id && !inCard) return;
    const back = () => drawActs(acts, r, inCard), again = async () => { await load(); };
    if (r.pending && OPEN !== r.id) {                                       // open: the same two actions are the big buttons below
      const q0 = r.pending[0]; acts.append(ibtn(IC.check, "Approve", "go", () => { location.href = "licences.html?req=" + encodeURIComponent(q0.id) + "&approve=1"; }));
      acts.append(ibtn(IC.x, "Deny", "bad", () => ask(acts, "Deny", async () => { for (const q of r.pending) await post("api/license/admin/requests/decide", { request_id: q.id, decision: "deny" }); await again(); }, back)));
    }
    if (inCard) {
      if (!r.standalone) acts.append(ibtn(IC.open, "Open the folder", "", () => { location.href = "organization.html?org=" + encodeURIComponent(r.id); }));
    }
    if (r.standalone) return;
    const o = r.o;
    if (!r.pending && OPEN !== r.id && o.state === "setup") acts.append(ibtn(IC.check, "Set up", "go", () => { location.href = "licences.html?setup=" + encodeURIComponent(o.org_id); }));
    if (!r.ownerOrg) acts.append(ibtn(o.suspended && !r.archived ? IC.play : IC.pause, o.suspended ? "Resume" : "Pause", o.suspended ? "on" : "", async () => { try { await post("api/license/admin/set", { org_id: o.org_id, suspended: !o.suspended }); await again(); } catch (e) { alert(e.message); } }));
    acts.append(ibtn(IC.box, r.archived ? "Take out of the archive" : "Archive", r.archived ? "on" : "", async () => { try { await post("api/license/admin/archive-org", { org_id: o.org_id, archive: !r.archived }); await again(); } catch (e) { alert(e.message); } }));
    acts.append(ibtn(IC.edit, "Edit", "", () => { if (window.editDialog) window.editDialog({ id: o.org_id, name: o.org_name, contact_email: o.contact_email, region: o.region, personal: r.personal }); }));
    if (!r.ownerOrg) acts.append(ibtn(IC.trash, "Remove", "bad", () => ask(acts, "Remove", async () => { await post("api/license/admin/remove-org", { org_id: o.org_id, confirm_name: o.org_name }); window.dispatchEvent(new CustomEvent("felixa-org-removed", { detail: { id: o.org_id } })); OPEN = null; await again(); }, back)));
  }

  async function toggle(r) {
    OPEN = OPEN === r.id ? null : r.id; TAB = "usage"; draw();
    if (OPEN && !r.standalone && r.needs.some((n) => n.hot && ["user", "phone", "star"].includes(n.ic))) {      // opening it reads its news
      try { await post("api/license/admin/events/read", { org_id: r.id }); r.needs = r.needs.filter((n) => !["user", "phone", "star"].includes(n.ic)); draw(); } catch (e) { /* the lights stay */ }
    }
  }

  const KIND = { radar_source: "Radar source", discord_bot: "Discord bot", youtube: "YouTube", reddit: "Reddit", other: "Other" };
  const PLUS = "M12 5v14M5 12h14";
  /* The Keys tab of one account: its source keys (add, change, remove), the remembered keys it may use (add from a list, replace, take away) and the engines that are on. */
  async function drawKeys(r, pane) {
    const [ks, rk] = await Promise.all([get("api/keys/admin"), get("api/keys")]); KEYS = ks;
    const o = (ks.orgs || []).find((x) => x.org_id === r.id), box = el("div", "mx-keys"), msg = el("p", "mx-msg"); msg.hidden = true;
    const say = (t, bad) => { msg.textContent = t; msg.className = "mx-msg" + (bad ? " bad" : ""); msg.hidden = !t; };
    const again = async () => { await fill(r, pane); };
    const act = async (fn, ok) => { try { await fn(); await again(); const m = pane.querySelector(".mx-msg"); if (m && ok) { m.textContent = ok; m.hidden = false; } } catch (e) { say(e.message, true); } };
    const form = (ph, run, extra) => {                                         // a key field with a gold Save button, folded under its row
      const f = el("form", "mx-kf"); f.noValidate = true; f.hidden = true;
      const i = el("input"); i.type = "password"; i.autocomplete = "off"; i.placeholder = ph; i.setAttribute("aria-label", ph);
      const sv = el("button", "mx-save", "Save"); sv.type = "submit"; f.append(...(extra || []), i, sv);
      f.addEventListener("submit", (e) => { e.preventDefault(); const v = i.value.trim(); if (!v) { say("Paste the key first.", true); return; } run(v); });
      f.toggle = () => { f.hidden = !f.hidden; if (!f.hidden) i.focus(); };
      return f;
    };
    const wrap = (row, f) => { const w = el("div", "mx-kw"); w.append(row, f); box.append(w); return w; };
    const rowx = (row, name, run) => { if (window.FelixaRowX) window.FelixaRowX(row, name, run); };
    for (const s of (o ? o.sources : [])) {                                    // the keys of YouTube, Reddit, Twitch and the other sources
      const label = (ks.sources.find((y) => y.source === s.source) || {}).label || s.source, row = el("div", "mx-k");
      const f = form(label + " key", (v) => act(() => post("api/keys/admin/set", { org_id: r.id, source: s.source, secret: v }), label + " key saved."));
      row.append(el("b", "", label), el("span", "mx-pill " + (s.connected ? "ok" : "off"), s.connected ? "key in place" : "no key"), ibtn(s.connected ? IC.edit : PLUS, s.connected ? "Change the key" : "Add the key", "", () => f.toggle()));
      wrap(row, f);
      if (s.connected) rowx(row, label + " key of " + r.name, () => post("api/keys/admin/set", { org_id: r.id, source: s.source, remove: true }).then(again));
    }
    const mine = new Set();                                                    // the remembered keys this account may use
    for (const k of (rk.keys || [])) for (const g of k.grants) if (g.org_id === r.id) {
      if (g.workplace_id === 0) mine.add(k.id);
      const row = el("div", "mx-k"), name = el("b", "", k.label + (g.workplace ? " · " + g.workplace : ""));
      const sub = el("span", "mx-sub", (KIND[k.kind] || k.kind) + " · " + k.fingerprint); sub.title = "Fingerprint " + k.fingerprint;
      const left = el("div", "mx-kn"); left.append(name, sub);
      row.append(left, el("span", "mx-pill " + (k.revoked ? "off" : "ok"), k.revoked ? "revoked" : "allowed"));
      let f = null;
      if (g.workplace_id === 0) {
        f = form("New key for " + k.label, (v) => act(async () => { const n = await post("api/keys/add", { kind: k.kind, label: k.label, secret: v }); await post("api/keys/grant", { id: n.id, org_id: r.id, workplace_id: 0, allowed: true }); if (n.id !== k.id) await post("api/keys/grant", { id: k.id, org_id: r.id, workplace_id: 0, allowed: false }); }, "Key replaced."));
        row.append(ibtn(IC.edit, "Replace the key", "", () => f.toggle()));
      }
      wrap(row, f || el("span")); const w = box.lastChild; if (!f) w.lastChild.remove();
      rowx(row, k.label + " of " + r.name, () => post("api/keys/grant", { id: k.id, org_id: r.id, workplace_id: g.workplace_id, allowed: false }).then(again));
    }
    const free = (rk.keys || []).filter((k) => !k.revoked && !mine.has(k.id));   // the add row: pick a remembered key from the list, or a new one
    const add = el("div", "mx-add"), pick = el("select"); pick.setAttribute("aria-label", "Key to add");
    for (const k of free) { const op = el("option", "", k.label + " · " + (KIND[k.kind] || k.kind)); op.value = String(k.id); pick.append(op); }
    const mk = el("option", "", "A new key\u2026"); mk.value = "new"; pick.append(mk);
    const fresh = el("div", "mx-new"); fresh.hidden = !!free.length;
    const kind = el("select"); kind.setAttribute("aria-label", "Kind"); for (const [v, t] of Object.entries(KIND)) { const op = el("option", "", t); op.value = v; kind.append(op); }
    const lab = el("input"); lab.type = "text"; lab.maxLength = 80; lab.placeholder = "Label"; lab.setAttribute("aria-label", "Label");
    const sec = el("input"); sec.type = "password"; sec.autocomplete = "off"; sec.placeholder = "The key"; sec.setAttribute("aria-label", "The key");
    fresh.append(kind, lab, sec);
    pick.addEventListener("change", () => { fresh.hidden = pick.value !== "new"; });
    if (!free.length) pick.value = "new";
    const go = ibtn(PLUS, "Add to " + r.name, "mx-plus", () => act(async () => {
      let id = Number(pick.value);
      if (pick.value === "new") { if (!sec.value.trim()) throw new Error("Paste the key first."); id = (await post("api/keys/add", { kind: kind.value, label: lab.value, secret: sec.value.trim() })).id; }
      await post("api/keys/grant", { id, org_id: r.id, workplace_id: 0, allowed: true });
    }, "Key added."));
    add.append(pick, go);
    box.append(add, fresh);
    const models = String(r.o.engine || "").split(",");                         // the engines that are on: their keys live in the Engine tab
    const eng = [];
    for (const k of (o ? o.engine_keys : [])) if (k.connected) eng.push(k.provider + " key");
    for (const m of ["claude_login", "openai_login"]) if (models.includes(m) || (r.o.engine_models || []).includes(m)) eng.push(ENGINE[m]);
    if ((r.o.engine_models || []).includes("phantom")) eng.push("Phantom engine");
    if (eng.length) { const e = el("div", "mx-k"); e.append(el("b", "", "Engines"), el("span", "mx-sub", eng.join(" · "))); box.append(e); }
    pane.append(box, msg);
  }

  const fact = (k, v) => { const d = el("div", "mx-f"); d.append(el("span", "k", k)); const x = el("span", "v"); if (v instanceof Node) x.append(v); else x.textContent = v; d.append(x); return d; };
  const PLANS = [["trial", "Trial"], ["days30", "Billing every 30 days"], ["days60", "Billing every 60 days"], ["days90", "Billing every 90 days"], ["months6", "Billing every 6 months"], ["year", "Billing every year"], ["once", "One time use"]];
  const RENEW_FOR = { month: "days30", days60: "days60", days90: "days90", months6: "months6", year: "year" };
  /* The decision of a request, made in the open row: a plan, a big gold Approve and a big Deny. The gear opens every setting (reader, limits, functions, price) for that person. */
  function decision(r) {
    const q = r.pending ? r.pending[0] : null, setup = !q && !r.standalone && r.o.state === "setup";
    if (!q && !setup) return null;
    const box = el("div", "mx-dec"), msg = el("p", "mx-msg"); msg.hidden = true;
    const renew = q && q.renew_org, plans = renew ? PLANS.filter((p) => p[0] !== "once") : PLANS;
    const sel = el("select", "mx-plan"); sel.setAttribute("aria-label", "Plan"); for (const [v, t] of plans) { const op = el("option", "", t); op.value = v; sel.append(op); }
    if (renew) sel.value = RENEW_FOR[(r.o || {}).price_period] || "days30";
    const row = el("div", "mx-decrow"), ok = el("button", "mx-big yes", "Approve"), no = el("button", "mx-big", "Deny"); ok.type = no.type = "button";
    const gear = ibtn(IC.gear, "All settings of the plan", "mx-gear", () => { location.href = q ? "licences.html?req=" + encodeURIComponent(q.id) + "&approve=1" : "licences.html?setup=" + encodeURIComponent(r.id); });
    const fail = (e) => { msg.textContent = e.message; msg.className = "mx-msg bad"; msg.hidden = false; ok.disabled = no.disabled = false; ok.textContent = "Approve"; };
    ok.addEventListener("click", async () => {
      ok.disabled = no.disabled = true; ok.textContent = "…";
      try {
        const to = q ? q.email : r.o.contact_email;
        if (renew) await post("api/license/admin/requests/decide", { request_id: q.id, decision: "approve", plan: sel.value });
        else if (q) { const d = await post("api/license/admin/requests/decide", { request_id: q.id, decision: "approve", setup: { plan: sel.value } }); OPEN = d.org_id || null; NOTE = "Approved. The code was e-mailed to " + to + ". Code: " + d.code; }
        else { const d = await post("api/license/admin/setup/confirm", { org_id: r.id, setup: { plan: sel.value } }); NOTE = d.code_sent ? "Set up. The code was e-mailed to " + to + "." : "Set up. Give this code to the customer: " + d.code; }
        if (renew) NOTE = "Access given. " + to + " was e-mailed.";
        await load();
      } catch (e) { fail(e); }
    });
    const back = () => { row.textContent = ""; row.append(sel, ok, no, gear); };
    no.addEventListener("click", () => ask(row, "Deny", async () => { if (q) await post("api/license/admin/requests/decide", { request_id: q.id, decision: "deny" }); else { const rq = (await get("api/license/admin/requests")).requests.find((x) => x.org_id === r.id && x.status === "reviewing"); if (rq) await post("api/license/admin/requests/decide", { request_id: rq.id, decision: "deny" }); } NOTE = "Denied."; OPEN = null; await load(); }, back));
    back(); box.append(row, msg);
    return box;
  }
  function detail(r) {
    const d = el("div", "mx-d");
    { const dec = decision(r); if (dec) d.append(dec); }
    { const bar = el("div", "mx-cardacts"); drawActs(bar, r, true); if (bar.children.length) d.append(bar); }
    if (r.standalone) {
      const x = r.req, g = el("div", "mx-facts");
      g.append(fact("Name", x.name), fact("E-mail", x.email || "–"), fact("Asked", day(x.ts)), fact("App", r.apps.join(" · ")));
      if (x.note) g.append(fact("Note", x.note));
      d.append(g); return d;
    }
    const o = r.o, g = el("div", "mx-facts");
    const feats = Object.entries(o.features || {}).filter(([, v]) => v).map(([k]) => FEAT[k] || k);
    const wiz = r.personal && o.profile && o.profile.plan === "personal" ? Object.entries(o.wizard || {}).filter(([, v]) => v).map(([k]) => FEAT[k] || k) : null;
    const shown = wiz || feats, fv = el("span", "mx-pills"); shown.slice(0, 6).forEach((f) => fv.append(el("span", "mx-pill", f))); if (shown.length > 6) { const m = el("span", "mx-pill", "+" + (shown.length - 6)); m.title = shown.slice(6).join(", "); fv.append(m); }
    g.append(fact("E-mail", o.contact_email || "–"), fact("Activated", o.first_seen ? day(o.first_seen) : "Not yet"), fact("Engine", (String(o.engine).split(",").map((k) => ENGINE[k] || k).join(", ")) || "–"), fact("Features", shown.length ? fv : "None"),
      fact("Reports", String(o.reports_total) + (o.limits.month != null ? " · " + o.used.month + "/" + o.limits.month + " this month" : " · " + o.used.month + " this month")),
      fact(o.state === "active" ? "Paid until" : "Ends", day(o.state === "active" ? o.paid_until : o.trial_ends)), fact("Devices", o.installs + (o.last_seen ? " · seen " + day(o.last_seen) : "")));
    if (o.price_cents) g.append(fact("Price", money(o.price_cents, o.currency) + (o.price_period ? " per " + o.price_period : "")));
    d.append(g);
    const tabs = el("div", "mx-tabs"), pane = el("div", "mx-pane");
    for (const [k, label] of [["usage", "Usage"], ["activity", "Activity"], ["keys", "Keys"]]) { const b = el("button", "mx-tab" + (TAB === k ? " on" : ""), label); b.type = "button"; b.setAttribute("aria-selected", String(TAB === k)); b.addEventListener("click", () => { TAB = k; tabs.querySelectorAll(".mx-tab").forEach((x) => { x.classList.toggle("on", x === b); x.setAttribute("aria-selected", String(x === b)); }); fill(r, pane); }); tabs.append(b); }
    d.append(tabs, pane); fill(r, pane); return d;
  }

  async function fill(r, pane) {
    pane.textContent = "";
    try {
      if (TAB === "usage") {
        const bar = el("div", "mx-units");
        for (const u of ["day", "week", "month"]) { const b = el("button", "mx-chip" + (UNIT === u ? " on" : ""), u === "day" ? "Days" : u === "week" ? "Weeks" : "Months"); b.type = "button"; b.addEventListener("click", () => { UNIT = u; fill(r, pane); }); bar.append(b); }
        const d = await get("api/license/admin/usage?org_id=" + encodeURIComponent(r.id) + "&unit=" + UNIT), max = Math.max(1, ...d.points.map((p) => p.n));
        if (!d.total) { pane.append(bar, el("p", "mx-sum", "No reports yet.")); return; }
        const chart = el("div", "mx-chart"); for (const p of d.points) { const c = el("div", "mx-bar1"), i = el("i"); i.style.height = Math.round(100 * p.n / max) + "%"; c.title = new Date(p.start * 1000).toLocaleDateString("en-CA", { month: "short", day: "numeric" }) + ": " + p.n; c.append(i, el("span", "", p.n ? String(p.n) : "")); chart.append(c); }
        pane.append(bar, chart, el("p", "mx-sum", d.total + " report" + (d.total === 1 ? "" : "s") + " in all"));
      } else if (TAB === "activity") {
        const d = await get("api/license/admin/activity?org_id=" + encodeURIComponent(r.id));
        if (!d.items.length) pane.append(el("p", "note", "Nothing yet."));
        const list = el("div", "mx-log"); for (const it of d.items) { const row = el("div", "mx-l"); row.append(el("span", "when", stamp(it.ts)), el("span", "what", plain(it))); list.append(row); } pane.append(list);
      } else {
        await drawKeys(r, pane);
      }
    } catch (e) { if (e.message !== "signed out") pane.append(el("p", "note", "Could not load this.")); }
  }

  window.maccess = { needs: () => NEED, refresh: load, show() { if (!LOADED) { const m = $("mx"); if (m) m.append(el("p", "note", "Loading…")); } load(); } };
  document.addEventListener("orgs-rendered", () => { if (document.getElementById("v-master") && document.getElementById("v-master").dataset.tab === "access") load(); });
  window.addEventListener("felixa-org-removed", () => { if (LOADED) load(); });
})();
