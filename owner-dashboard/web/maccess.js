/* Manage Access: the Master's main window. One row for each account (organization or person): its name and apps, small lights for what needs the owner, and small icons to approve, deny, pause, archive, edit or remove.
   A click on the name unfolds everything about it: the facts, and the tabs Usage, Activity and Keys. Everything comes from the owner routes the Master already has. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  const NS = "http://www.w3.org/2000/svg";
  const IC = {
    flask: "M9 3h6M10 3v6l-5 9.5A1.5 1.5 0 0 0 6.3 21h11.4a1.5 1.5 0 0 0 1.3-2.5L14 9V3M8 15h8",
    inbox: "M3 13l3-8h12l3 8v6H3zM3 13h5l1 2h6l1-2h5", setup: "M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.4 2.4-2.4-.6-.6-2.4z", clock: "M12 7v5l3 2M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z",
    coin: "M12 3v18M16 7.500C16 6 14.200 5 12 5s-4 1-4 2.500 1.800 2.500 4 2.500 4 1 4 2.500S14.200 17 12 17s-4-1-4-2.500", user: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21c.5-4 3-6 7-6s6.500 2 7 6M19 8v6M16 11h6",
    star: "M12 3l2.800 5.700 6.200.9-4.500 4.400 1 6.200L12 17.200 6.500 20.200l1-6.200L3 9.600l6.200-.9z", key: "M14.500 9.500a4.500 4.500 0 1 1-1.300-3.200L21 14.100V17h-2.900v-1.700h-1.700V13.600h-1.700L11 11.900",
    phone: "M8 3h8a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM11 18h2", out: "M9 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h4M16 8l4 4-4 4M20 12H9",
    pause: "M8 5v14M16 5v14", play: "M8 5v14l11-7z", check: "M5 12l5 5L20 7", x: "M6 6l12 12M18 6L6 18", edit: "M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4", box: "M3 5h18v4H3zM5 9v10h14V9M10 13h4",
    back: "M15 5l-7 7 7 7", chev: "M6 9l6 6 6-6", copy: "M9 9h10v11H9zM5 15V4h10", open: "M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5", trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6", gear: "M12 15.500a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7zM19.400 13.500a7.700 7.700 0 0 0 0-3l2-1.500-2-3.400-2.300 1a7.600 7.600 0 0 0-2.600-1.500L14 2.600h-4l-.5 2.500A7.600 7.600 0 0 0 6.900 6.600l-2.300-1-2 3.400 2 1.500a7.700 7.700 0 0 0 0 3l-2 1.500 2 3.400 2.300-1a7.600 7.600 0 0 0 2.600 1.500l.5 2.500h4l.5-2.500a7.600 7.600 0 0 0 2.600-1.500l2.300 1 2-3.400z",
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

  let ROWS = [], FILTER = "all", LIST = "orgs", OPEN = null, TAB = "usage", UNIT = "day", KEYS = null, LOADED = false, BUSY = false, NEED = 0, NOTE = "", PAGE = 0, PRODUCTS = {}, GO = null, REQS = [], FOLDOPEN = {}, WANT = "", WANTF = "", ORGSTAT = { total: 0, active: 0, by: {} };

  /* what asks for the owner: the Master lists it (and mails it again until it is marked done); new customers, devices and wishes come from the news */
  const NEEDKIND = { request: { ic: "inbox", card: "info" }, setup: { ic: "setup", card: "info" }, ending: { ic: "clock", card: "payments", orange: true }, unpaid: { ic: "coin", card: "payments", orange: true }, removal: { ic: "out", card: "info", orange: true }, keyreq: { ic: "key", card: "keys" } };
  function needsOf(r, ctx) {                                  // small lights: [{ic, text, hot, urg, orange, kind, token, card}]; urg = approval, extension, money, smooth running
    const n = [];
    if (r.standalone) { if (r.pending) n.push({ ic: "inbox", text: "Request to approve", hot: true, urg: true, kind: "request", token: r.req && r.req.id }); return n; }
    for (const s of ctx.srv[r.id] || []) { const k = NEEDKIND[s.kind] || { ic: "inbox", card: "info" }; n.push({ ic: k.ic, text: s.text, hot: true, urg: true, orange: !!k.orange, kind: s.kind, token: s.token, card: k.card }); }
    /* a reader must be allocated when none is chosen, and an engine that runs on a key needs that key */
    { const o = r.o || {}, models = o.engine_models || [], logins = ["claude_login", "openai_login", "phantom"];
      if (["trial", "active"].includes(o.state) && !r.archived && !n.some((x) => x.kind === "setup" || x.kind === "keyreq")) {
        const none = !String(o.engine || "").trim() && !models.length, paid = models.filter((x) => !logins.includes(x)).length > 0, keyed = (ctx.ekeys[r.id] || []).some((k) => k.connected);
        if (none) n.push({ ic: "key", text: "No reader is allocated", hot: true, urg: true, kind: "reader", card: "reader", local: true });
        else if (paid && !keyed) n.push({ ic: "key", text: "The reader needs a key", hot: true, urg: true, kind: "reader", card: "keys", local: true });
      } }
    const ev = ctx.unread[r.id] || {};
    if (ev.signup) n.push({ ic: "user", text: "New customer", hot: true });
    if (ev.activate) n.push({ ic: "phone", text: "New device or member", hot: true });
    if (ev.wish) n.push({ ic: "star", text: "Asks for a new feature", hot: true });
    return n;
  }

  async function load(quiet) {
    if (BUSY) return; BUSY = true;
    try {
      const [ov, rq, ev, ks, mo, nd] = await Promise.all([get("api/license/admin/overview"), get("api/license/admin/requests"), get("api/license/admin/events"), get("api/keys/admin"), get("api/overview"), get("api/license/admin/needs")]);
      REQS = rq.requests || []; const srv = {}; for (const x of nd.needs || []) if (x.org_id) (srv[x.org_id] = srv[x.org_id] || []).push(x);
      KEYS = ks; PRODUCTS = ov.products || {};
      const info = Object.fromEntries((mo.organizations || []).map((x) => [x.id, x]));
      const unread = {}; for (const e of ev.events || []) if (!e.read && e.org_id) (unread[e.org_id] = unread[e.org_id] || {})[e.kind] = true;
      const keyreq = {}; for (const k of ks.requests || []) if (k.status === "pending") keyreq[k.org_id] = true;
      const pend = (rq.requests || []).filter((x) => x.status === "pending"), byOrg = {}; for (const x of pend) if (x.org_id) (byOrg[x.org_id] = byOrg[x.org_id] || []).push(x);
      const ekeys = Object.fromEntries((ks.orgs || []).map((x) => [x.org_id, x.engine_keys || []])), ctx = { unread, srv, ekeys };
      ROWS = (ov.orgs || []).filter((o) => !o.removed).map((o) => {
        const i = info[o.org_id] || {}, r = { id: o.org_id, name: o.org_name, o, personal: !!i.personal, apps: i.apps || [PRODUCT[o.product] || "Hermit"], archived: !!o.archived, pending: byOrg[o.org_id] || null, ownerOrg: !!o.owner_org };
        r.needs = needsOf(r, ctx); return r;
      });
      const known = new Set(ROWS.map((r) => r.id));
      for (const x of pend) if (!x.org_id || !known.has(x.org_id)) {       // somebody new who has no account yet
        const per = x.profile && x.profile.plan === "personal", r = { id: "req:" + x.id, name: x.org_name || x.name, standalone: true, req: x, personal: !!per, apps: [per ? "Wizard" : (PRODUCT[x.product] || "Hermit")], pending: [x], o: { state: "new" } };
        r.needs = [{ ic: "user", text: "New customer: " + x.name + (x.email ? " (" + x.email + ")" : ""), hot: true }, { ic: "inbox", text: x.renew_org ? "Request to review" : "Request to approve", hot: true, kind: "request", token: x.id }]; ROWS.push(r);
      }
      ROWS.sort((a, b) => (b.needs.length > 0) - (a.needs.length > 0) || a.name.localeCompare(b.name));
      LOADED = true;
      if (WANTF) { if (WANTF === "orgs" || WANTF === "people") { LIST = WANTF; FILTER = "all"; } else FILTER = WANTF; WANTF = ""; OPEN = null; }
      let jump = false; if (WANT) { const w = ROWS.find((x) => x.name.toLowerCase() === WANT.toLowerCase()); WANT = ""; if (w) { FILTER = w.archived ? "arch" : "all"; LIST = w.personal ? "people" : "orgs"; OPEN = w.id; PAGE = 0; jump = true; } }
      draw(); if (jump) { const o = document.querySelector("#mx .mx-r.open"); if (o) o.scrollIntoView({ block: "start" }); } { const orgs = ROWS.filter((r) => !r.archived && !r.personal && !r.standalone), wk = Date.now() / 1000 - 7 * 86400; const live = (r) => !!(r.o.last_seen && r.o.last_seen >= wk), by = {}; for (const k of ["hermit", "phantom"]) { const g = orgs.filter((r) => r.apps.some((a) => a.toLowerCase() === k)); by[k] = { total: g.length, active: g.filter(live).length }; } ORGSTAT = { total: orgs.length, active: orgs.filter(live).length, by }; document.dispatchEvent(new CustomEvent("access-orgs", { detail: ORGSTAT })); } NEED = ROWS.filter((r) => !r.archived && r.needs.length).length; document.dispatchEvent(new CustomEvent("access-count", { detail: NEED }));
    } catch (e) { if (e.message !== "signed out") { const m = $("mx"); if (m) { m.textContent = ""; m.append(el("p", "note", "Could not load. Reload the page.")); } } }
    finally { BUSY = false; if (quiet !== true && window.maccess && typeof window.maccess.onchange === "function") window.maccess.onchange(); }
  }

  const stateWord = (r) => r.standalone ? "New" : r.o.state === "trial" ? "Trial" : r.o.state === "active" ? "Active" : r.o.state === "setup" ? "Set-up" : r.o.suspended ? "Paused" : "Locked";
  /* what each filter asks for: approve a new customer, give a reader (engine), an open balance, or review a request */
  const askOf = (r, n) => { const q = n.kind === "request" ? ((r.req && String(r.req.id) === String(n.token)) ? r.req : REQS.find((x) => String(x.id) === String(n.token))) : null; return q && q.renew_org ? "review" : n.kind === "request" ? "approve" : n.kind === "setup" || n.kind === "keyreq" || n.kind === "reader" ? "reader" : n.kind === "unpaid" ? "balance" : n.kind === "removal" ? "review" : ""; };
  const WHAT = [["approve", "Approve"], ["reader", "Allocate reader"], ["balance", "Outstanding balance"], ["review", "Review request"]];
  const wants = (r, f) => f === "arch" ? !!r.archived : !r.archived && (f === "all" || (f === "needs" && r.needs.length > 0) || r.needs.some((n) => askOf(r, n) === f));
  function draw() {
    const box = $("mx"); if (!box) return; box.textContent = "";
    const live = ROWS.filter((r) => !r.archived), count = { all: live.length, needs: live.filter((r) => r.needs.length).length, arch: ROWS.length - live.length };
    for (const [k] of WHAT) count[k] = live.filter((r) => wants(r, k)).length;
    if (NOTE) { const n = el("p", "mx-note", NOTE); NOTE = ""; box.append(n); }
    if (FILTER === "people" || FILTER === "orgs") FILTER = "all";
    const bar = el("div", "mx-bar"), sel = el("select", "mx-filter"); sel.setAttribute("aria-label", "Show");
    for (const [k, label] of [["all", "All"], ["needs", "Needs you"], ...WHAT, ["arch", "Archived"]]) {
      if (k === "arch" && !count.arch && FILTER !== "arch") continue;
      const op = el("option", "", label + (k !== "all" && count[k] ? " · " + count[k] : k === "all" ? " · " + count.all : "")); op.value = k; sel.append(op);
    }
    sel.value = FILTER; if (count.needs && FILTER === "all") sel.classList.add("need");          // something waits: the frame blinks gently until a filter of the open actions is chosen
    /* the open list changes when it has nothing for this filter and the other has */
    sel.addEventListener("change", () => { FILTER = sel.value; OPEN = null; const mine = (k) => ROWS.some((r) => (k === "people" ? r.personal : !r.personal) && wants(r, FILTER)); if (!mine(LIST) && mine(LIST === "orgs" ? "people" : "orgs")) LIST = LIST === "orgs" ? "people" : "orgs"; draw(); }); const sw = el("span", "mx-sel"); sw.append(sel); bar.append(sw);
    const gear = el("a", "mx-i mx-gear"); gear.href = "./#money"; gear.title = "Billing"; gear.setAttribute("aria-label", "Billing"); gear.append(icon(IC.gear)); bar.append(gear);
    box.append(bar);
    /* two lists you swipe between: organizations and personal accounts; the filter applies to both */
    const KINDS = [["orgs", "Organizations", (r) => !r.personal], ["people", "Personal", (r) => r.personal]];
    const lists = KINDS.map(([k, , test]) => ROWS.filter((r) => test(r) && wants(r, FILTER)));
    const tabs = el("div", "mx-tabs2", ""); tabs.setAttribute("role", "tablist");
    const pager = el("div", "mx-lp"), pages = [];
    const fit = () => { const p = pages[KINDS.findIndex(([k]) => k === LIST)]; if (p) pager.style.height = p.offsetHeight + "px"; };
    const mark = () => { KINDS.forEach(([k], i) => { const t = tabs.children[i]; t.setAttribute("aria-selected", String(k === LIST)); }); };
    let lock = 0;
    const go = (k, smooth) => { LIST = k; mark(); lock = Date.now() + 500; pager.scrollTo({ left: KINDS.findIndex(([x]) => x === k) * pager.clientWidth, behavior: smooth ? "smooth" : "auto" }); fit(); };
    KINDS.forEach(([k, label], i) => {
      const t = el("button", "mx-tab2" + (lists[i].some((r) => r.needs.length) && FILTER === "all" ? " need" : ""), label + " · " + lists[i].length); t.type = "button"; t.setAttribute("role", "tab"); t.addEventListener("click", () => go(k, true)); tabs.append(t);
      const pg = el("div", "mx-lpage"), table = el("div", "mx-table");
      if (!lists[i].length) pg.append(el("p", "note mx-none", FILTER === "all" || FILTER === "arch" ? "Nobody here yet." : "Nothing needs you here."));
      for (const r of lists[i]) table.append(rowOf(r));
      pg.append(table); pages.push(pg); pager.append(pg);
    });
    box.append(tabs, pager); mark();
    requestAnimationFrame(() => { pager.scrollLeft = KINDS.findIndex(([k]) => k === LIST) * pager.clientWidth; fit(); });
    let tm = 0; pager.addEventListener("scroll", () => { if (Date.now() < lock) return; clearTimeout(tm); tm = setTimeout(() => { const i = Math.round(pager.scrollLeft / Math.max(1, pager.clientWidth)), k = KINDS[i] && KINDS[i][0]; if (k && k !== LIST) { LIST = k; mark(); fit(); } }, 70); });
    if (window.ResizeObserver) { const ro = new ResizeObserver(fit); for (const p of pages) ro.observe(p); ro.observe(pager); }
  }

  function rowOf(r) {
    const wrap = el("div", "mx-r" + (r.archived ? " arch" : "") + (OPEN === r.id ? " open" : "") + (r.o && r.o.mine ? " mine" : "")), row = el("div", "mx-row");
    const head = el("button", "mx-name"); head.type = "button"; head.setAttribute("aria-expanded", String(OPEN === r.id));
    const dot = el("i", "mx-st st-" + stateWord(r).toLowerCase().replace("-", "")); dot.title = stateWord(r);
    const t = el("span", "mx-t"); t.append(el("b", "", r.name), el("small", "", r.apps.join(" · "))); head.append(dot, t);
    head.addEventListener("click", () => { if (OPEN === r.id && !r.standalone && r.o) location.href = "organization.html?org=" + encodeURIComponent(r.o.org_id); else toggle(r); });      // an open account: its name opens its own page
    row.append(head);
    const needs = el("span", "mx-needs");
    for (const n of r.needs) { const s = el("span", "mx-n" + (n.hot ? " hot" : "") + (n.urg ? " urg" : "") + (n.orange ? " warn" : "")); s.title = n.text; s.append(icon(IC[n.ic]), el("i", "mx-light")); needs.append(s); }
    row.append(needs);
    let panel = null;
    if (OPEN === r.id && !r.standalone) { const keys = el("div", "okeys okeys-h"); panel = el("div", "oacard"); panel.hidden = true; actionKeys(keys, panel, r, true); row.append(keys); }      // the keys sit in the top right corner of the open card, at the level of its name
    else { const acts = el("span", "mx-acts"); drawActs(acts, r); row.append(acts); }
    wrap.append(row);
    if (OPEN === r.id) wrap.append(detail(r, false, panel));
    return wrap;
  }

  function ask(acts, label, fn, back) {                                  // one question, asked once in the same row
    acts.textContent = "";
    const yes = el("button", "mx-conf yes", label), no = el("button", "mx-conf", "Cancel"); yes.type = no.type = "button";
    yes.addEventListener("click", async (e) => { e.stopPropagation(); yes.disabled = true; yes.textContent = "…"; try { await fn(); } catch (er) { yes.textContent = "Could not"; setTimeout(back, 1800); } });
    no.addEventListener("click", (e) => { e.stopPropagation(); back(); });
    acts.append(yes, no); yes.focus();
  }
  function drawActs(acts, r, f) {                                           // f: the folder page, where the folder and the pause button are already in the card                                              // the icons of one account, at the level of its name, in a tiny frame; each change asks once before it is applied
    acts.textContent = "";
    const back = () => drawActs(acts, r, f), again = async () => { await load(); }, oops = (e) => { alert(e.message); back(); };
    if (r.pending && OPEN !== r.id) {                                       // open: the same two actions are the buttons in the card
      const q0 = r.pending[0]; acts.append(ibtn(IC.check, "Approve", "go", () => { location.href = "licences.html?req=" + encodeURIComponent(q0.id) + "&approve=1"; }));
      acts.append(ibtn(IC.x, "Deny", "bad", () => ask(acts, "Deny", async () => { for (const q of r.pending) await post("api/license/admin/requests/decide", { request_id: q.id, decision: "deny" }); await again(); }, back)));
      if (r.standalone && !r.pending[0].renew_org) acts.append(ibtn(IC.trash, "Remove", "bad", () => ask(acts, "Remove", async () => { for (const q of r.pending) await post("api/license/admin/requests/remove", { request_id: q.id }); await again(); }, back)));
    }
    if (r.standalone) return;
    const o = r.o;
    if (!r.pending && OPEN !== r.id && o.state === "setup") acts.append(ibtn(IC.check, "Set up", "go", () => { location.href = "licences.html?setup=" + encodeURIComponent(o.org_id); }));
    if (!f) acts.append(ibtn(IC.open, "Open the folder", "", () => { location.href = "organization.html?org=" + encodeURIComponent(o.org_id); }));
    if (!f && (!r.ownerOrg || o.suspended)) acts.append(ibtn(o.suspended && !r.archived ? IC.play : IC.pause, o.suspended ? "Resume" : "Pause", o.suspended ? "on need" : "", () => ask(acts, o.suspended ? "Resume" : "Pause", async () => { await post("api/license/admin/set", { org_id: o.org_id, suspended: !o.suspended }); await again(); }, back)));
  }

  function editBox(o) {                                                       // the edit form on a page that has no list: name, e-mail and region, saved with one tap
    const old = document.getElementById("org-edit"); if (old) old.remove();
    const d = document.createElement("dialog"); d.className = "hsm-dlg"; d.id = "org-edit";
    const name = el("input"); name.type = "text"; name.maxLength = 80; name.value = o.name; name.setAttribute("aria-label", "Name");
    const mail = el("input"); mail.type = "email"; mail.maxLength = 200; mail.value = o.contact_email || ""; mail.placeholder = "E-mail"; mail.setAttribute("aria-label", "E-mail");
    const reg = el("select"); for (const v of ["US", "EU"]) { const op = el("option", "", v); op.value = v; reg.append(op); } reg.value = o.region || "US";
    const msg = el("p", "mx-msg"), close = el("button", "", "Close"), go = el("button", "go", "Save"); msg.hidden = true; close.type = "button"; go.type = "submit";
    const form = el("form"); form.noValidate = true; const row = el("div", "row"); row.append(close, go); form.append(el("h2", "", o.personal ? "Edit user" : "Edit organization"), name, mail, ...(o.personal ? [] : [reg]), row, msg); d.append(form); document.body.append(d);
    close.addEventListener("click", () => d.close()); d.addEventListener("close", () => d.remove());
    form.addEventListener("submit", async (ev) => { ev.preventDefault(); go.disabled = true; try { const body = { org_id: o.id, name: name.value, contact_email: mail.value }; if (!o.personal) body.region = reg.value; await post("api/license/admin/edit-org", body); d.close(); await load(); } catch (e) { msg.textContent = e.message; msg.className = "mx-msg bad"; msg.hidden = false; go.disabled = false; } });
    d.showModal(); name.focus(); name.select();
  }
  /* the keys of one account are the actions that need the owner and have to do with billing: answer a renewal, set up, activate a paid plan, pause for non-payment, give more trial. Everything else (trials, codes, devices, passwords) happens by itself; the account's own actions sit in its Account card. */
  const swOf = (on) => { const sw = el("i", "mx-asw" + (on ? " on" : "")); sw.append(el("i")); return sw; };
  function actionList(r) {
    if (r.standalone) return [];
    const o = r.o, again = async () => { await load(); }, has = (k) => r.needs.some((n) => n.kind === k);
    const rows = [];
    const add = (ic, label, sub, cls, run, extra, opt) => rows.push({ ic, label, sub, cls: cls || "", run, extra, key: label, ...(opt || {}) });
    if (r.pending) { const q0 = r.pending[0];
      add(IC.check, "Approve request", "A request waits for your answer", "urg go", () => { location.href = "licences.html?req=" + encodeURIComponent(q0.id) + "&approve=1"; }, null, { short: "Approve", direct: true });
      add(IC.x, "Deny request", "The person is told no", "", (host, back) => ask(host, "Deny", async () => { for (const q of r.pending) await post("api/license/admin/requests/decide", { request_id: q.id, decision: "deny" }); await again(); }, back), null, { short: "Deny" }); }
    if (o.state === "setup") add(IC.check, "Set up access", "Reader, functions, caps, plan and code are chosen in one window", "urg go", () => { location.href = "licences.html?setup=" + encodeURIComponent(o.org_id); }, null, { short: "Set up", direct: true });
    if (!r.ownerOrg && o.state !== "setup") {
      const paid = o.state === "active";
      add(IC.check, paid ? "Renew" : "Activate", paid ? "Payment arrived: the paid time starts again" : "Payment arrived: the account moves from trial to the plan", has("ending") || has("expired") || o.state === "locked" ? "need go" : "go", (host, back) => {
        host.textContent = ""; const sel = el("select", "mx-psel"); sel.setAttribute("aria-label", "Plan"); for (const [v, tx] of PLANS.filter((x) => x[0] !== "trial")) { const op = el("option", "", tx); op.value = v; sel.append(op); }
        sel.value = o.price_period === "year" ? "year" : o.price_period === "once" ? "once" : "days30";
        const yes = el("button", "mx-conf yes", paid ? "Renew" : "Activate"), no = el("button", "mx-conf", "Cancel"); yes.type = no.type = "button";
        yes.addEventListener("click", async (e) => { e.stopPropagation(); yes.disabled = true; yes.textContent = "…"; try { await post("api/license/admin/set", { org_id: o.org_id, plan: sel.value }); await again(); } catch (er) { yes.textContent = "Could not"; setTimeout(back, 1800); } });
        no.addEventListener("click", (e) => { e.stopPropagation(); back(); }); host.append(sel, yes, no);
      }, null, { short: paid ? "Renew" : "Activate" });
    }
    if (!r.ownerOrg) add(IC.coin, "Record a Decipher purchase", (o.decipher_qty ? "Bought " + o.decipher_qty + (o.decipher_qty === 1 ? " time" : " times") + ". " : "") + "Quantity and amount are kept on record and reach the invoice", "", (host, back) => {
      host.textContent = ""; const q = el("input", "mx-psel"), am = el("input", "mx-psel"); q.type = am.type = "number"; q.min = "1"; q.step = "1"; q.value = "1"; am.min = "0"; am.step = "0.01"; am.placeholder = "Amount"; q.setAttribute("aria-label", "Quantity"); am.setAttribute("aria-label", "Amount");
      const yes = el("button", "mx-conf yes", "Record"), no = el("button", "mx-conf", "Cancel"); yes.type = no.type = "button";
      yes.addEventListener("click", async (e) => { e.stopPropagation(); const n = parseInt(q.value, 10); if (!(n >= 1)) { q.focus(); return; } yes.disabled = true; yes.textContent = "…"; try { const body = { org_id: o.org_id, qty: n }; if (am.value !== "") body.amount_cents = Math.round(parseFloat(am.value) * 100); await post("api/purchases", body); await again(); } catch (er) { yes.textContent = "Could not"; setTimeout(back, 1800); } });
      no.addEventListener("click", (e) => { e.stopPropagation(); back(); }); host.append(q, am, yes, no);
    }, null, { short: "Decipher" });
    if (!r.ownerOrg || o.suspended) add(o.suspended ? IC.play : IC.pause, o.suspended ? "Resume access" : "Pause access", o.suspended ? "Paused: every device is locked" : "Every device locks at its next check", o.suspended ? "need" : "", (host, back) => ask(host, o.suspended ? "Resume" : "Pause", async () => { await post("api/license/admin/set", { org_id: o.org_id, suspended: !o.suspended }); await again(); }, back), null, { short: o.suspended ? "Resume" : "Pause" });
    if (o.state === "trial") add(IC.clock, "Trial +7 days", o.trial_ends ? "Ends " + day(o.trial_ends) : "Gives the trial seven more days", has("ending") ? "need" : "", (host, back) => ask(host, "Extend", async () => { await post("api/license/admin/set", { org_id: o.org_id, extend_trial_days: 7 }); await again(); }, back), null, { short: "Trial +7" });
    return rows;
  }
  function accountList(r) {                                           // what the owner may still do to the account itself, apart from billing
    if (r.standalone) return [];
    const o = r.o, again = async () => { await load(); }, rows = [];
    const add = (ic, label, sub, cls, run, extra) => rows.push({ ic, label, sub, cls: cls || "", run, extra, key: label });
    add(IC.edit, "Edit", "Name, e-mail and region", "", () => { const eo = { id: o.org_id, name: o.org_name, contact_email: o.contact_email, region: o.region, personal: r.personal }; if (window.editDialog) window.editDialog(eo); else editBox(eo); });
    if ((o.product || "hermit") === "hermit") add(IC.flask, "Testing", o.testing ? "On: this account tests and trains, and may pick the Claude or OpenAI login in the app" : "Off: the Claude and OpenAI login are not offered", "", (host, back) => ask(host, o.testing ? "Switch off" : "Switch on", async () => { await post("api/orgs/" + encodeURIComponent(o.org_id) + "/appaccess", { action: "testing", on: !o.testing }); await again(); }, back), { sw: !!o.testing });
    add(IC.box, r.archived ? "Take out of the archive" : "Archive", r.archived ? "It is hidden from the list" : "Hides it from the list; nothing is deleted", r.archived ? "need" : "", (host, back) => ask(host, r.archived ? "Restore" : "Archive", async () => { await post("api/license/admin/archive-org", { org_id: o.org_id, archive: !r.archived }); await again(); }, back));
    if (!r.ownerOrg) add(IC.trash, "Remove", r.needs.some((n) => n.kind === "removal") ? "Asks to be removed" : "Locks it for good; it can be brought back", r.needs.some((n) => n.kind === "removal") ? "urg bad" : "bad", (host, back) => ask(host, "Remove", async () => { await post("api/license/admin/remove-org", { org_id: o.org_id, confirm_name: o.org_name }); window.dispatchEvent(new CustomEvent("felixa-org-removed", { detail: { id: o.org_id } })); location.href = "./#access"; }, back));
    return rows;
  }
  function accountCard(r) {
    const box = el("div", "mx-form");
    for (const d of accountList(r)) {
      const row = el("div", "mx-ar " + d.cls), b = el("button", "mx-ab"); b.type = "button";
      const ic = el("span", "mx-aic"); ic.append(icon(d.ic)); const tx = el("span", "mx-at"); tx.append(el("b", "", d.label), el("small", "", d.sub)); b.append(ic, tx);
      const host = el("span", "mx-ah"), back = () => { host.textContent = ""; if (d.extra && "sw" in d.extra) host.append(swOf(d.extra.sw)); };
      back(); b.addEventListener("click", () => { if (!host.querySelector(".mx-conf")) d.run(host, back, row); }); row.append(b, host); box.append(row);
    }
    if (!r.standalone) { const dv = el("div", "mx-pane"); box.append(dv); extra(r, dv, "devices"); }          // the devices and the manual code live here: a person gets in with a code by themselves
    return box;
  }
  function actionKeys(keys, panel, r, link) {
    keys.textContent = ""; panel.textContent = ""; panel.hidden = true;
    const list = actionList(r); if (!list.length) return;
    if (link) list.unshift({ ic: IC.open, label: "Open the folder", sub: "The full page of this account", cls: "", key: "Open the folder", run: () => { location.href = "organization.html?org=" + encodeURIComponent(r.o.org_id); }, short: "Open", direct: true });
    const frame = el("div", "mx-ak"), tiles = new Map(); let cur = null, defOnly = false;
    const close = () => { cur = null; panel.textContent = ""; panel.hidden = true; mark(); };
    const show = (d, def) => {                                            // the row above the info: what the key is, its state and its question; the definition unfolds only from the name
      panel.textContent = ""; const row = el("div", "mx-ar " + d.cls), b = el("button", "mx-ab"); b.type = "button";
      const ic = el("span", "mx-aic"); ic.append(icon(d.ic)); const t = el("span", "mx-at"), sub = el("small", "", d.sub); sub.hidden = !def; t.append(el("b", "", d.label), sub); b.append(ic, t); row.sub = sub;
      const host = el("span", "mx-ah"), back = () => { host.textContent = ""; if (d.extra && "sw" in d.extra) host.append(swOf(d.extra.sw)); };
      back(); b.addEventListener("click", () => { if (def) { close(); return; } if (!host.querySelector(".mx-conf")) d.run(host, back, row); });
      row.append(b, host); panel.append(row); panel.hidden = false;
      return { host, back, row };
    };
    const mark = () => { for (const [k, t] of tiles) t.classList.toggle("open", k === cur); };
    for (const d of list) {
      const cls = (/\burg\b/.test(d.cls) ? "urg " : /\bneed\b/.test(d.cls) ? "need " : "") + (/\bbad\b/.test(d.cls) ? "bad " : "") + (/\bgo\b/.test(d.cls) ? "go " : "") + (d.extra && d.extra.sw ? "on" : "");
      const tile = el("div", "mx-kt " + cls.trim());
      const btn = el("button", "mx-kb"); btn.type = "button"; btn.title = d.label; btn.setAttribute("aria-label", d.label); btn.append(icon(d.ic));
      const nm = el("button", "mx-kl", d.short || d.label); nm.type = "button"; nm.title = "What it does";
      btn.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); if (d.direct) { close(); d.run(); return; } if (cur === d.key && !defOnly) { close(); return; } cur = d.key; defOnly = false; const p = show(d, false); mark(); d.run(p.host, p.back, p.row); });
      nm.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); if (cur === d.key && defOnly) { close(); return; } cur = d.key; defOnly = true; show(d, true); mark(); });
      tile.append(btn, nm); tiles.set(d.key, tile); frame.append(tile);
    }
    keys.append(frame);
  }
  async function toggle(r) {
    OPEN = OPEN === r.id ? null : r.id; TAB = "usage"; PAGE = 0; draw();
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
    const again = async () => { await fill(r, pane, "keys"); };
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
    if (eng.length) { const e = el("div", "mx-k"); e.append(el("b", "", "Readers"), el("span", "mx-sub", eng.join(" · "))); box.append(e); }
    pane.append(box, msg);
  }

  const fact = (k, v, jump) => {                                             // a fact that opens its own card when it is tapped
    const d = el("div", "mx-f"); d.append(el("span", "k", k)); const x = el("span", "v"); if (v instanceof Node) x.append(v); else x.textContent = v; d.append(x);
    if (jump) { d.classList.add("jump"); d.tabIndex = 0; d.setAttribute("role", "button"); d.title = "Change"; d.append(el("i", "go")); const go = () => { if (GO) GO(jump); }; d.addEventListener("click", go); d.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } }); }
    return d;
  };
  const PLANS = [["trial", "Trial"], ["once", "Pay per use"], ["days30", "Monthly"], ["year", "Yearly"]];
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
    const gear = ibtn(IC.gear, q && !renew ? "Open every option of this account" : "All settings of the plan", "mx-gear", () => {
      if (q && !renew) ask(row, "Open", async () => { try { const d = await post("api/license/admin/requests/decide", { request_id: q.id, decision: "approve" }); OPEN = d.org_id || null; NOTE = ""; await load(); } catch (e) { fail(e); throw e; } }, back);
      else location.href = q ? "licences.html?req=" + encodeURIComponent(q.id) + "&approve=1" : "licences.html?setup=" + encodeURIComponent(r.id);
    });
    const fail = (e) => { msg.textContent = e.message; msg.className = "mx-msg bad"; msg.hidden = false; };
    const approve = async () => {
      try {
        const to = q ? q.email : r.o.contact_email;
        if (renew) { await post("api/license/admin/requests/decide", { request_id: q.id, decision: "approve", plan: sel.value }); NOTE = "Access given. " + to + " was e-mailed."; }
        else if (q) { const d = await post("api/license/admin/requests/decide", { request_id: q.id, decision: "approve", setup: { plan: sel.value } }); OPEN = d.org_id || null; NOTE = "Approved. The code was e-mailed to " + to + ". Code: " + d.code; }
        else { const d = await post("api/license/admin/setup/confirm", { org_id: r.id, setup: { plan: sel.value } }); NOTE = d.code_sent ? "Set up. The code was e-mailed to " + to + "." : "Set up. Give this code to the customer: " + d.code; }
        await load();
      } catch (e) { fail(e); throw e; }
    };
    ok.addEventListener("click", () => ask(row, "Approve", approve, back));
    let back = () => { row.textContent = ""; row.append(sel, ok, no, gear); };
    no.addEventListener("click", () => ask(row, "Deny", async () => { if (q) await post("api/license/admin/requests/decide", { request_id: q.id, decision: "deny" }); else { const rq = (await get("api/license/admin/requests")).requests.find((x) => x.org_id === r.id && x.status === "reviewing"); if (rq) await post("api/license/admin/requests/decide", { request_id: rq.id, decision: "deny" }); } NOTE = "Denied."; OPEN = null; await load(); }, back));
    back(); box.append(row, msg);
    if (r.standalone && q && !renew) { const rm = ibtn(IC.trash, "Remove the request", "bad", () => ask(row, "Remove", async () => { try { await post("api/license/admin/requests/remove", { request_id: q.id }); OPEN = null; await load(); } catch (e) { fail(e); throw e; } }, back)); const b0 = back; back = () => { b0(); row.append(rm); }; back(); }
    return box;
  }
  /* ---- the cards of one account: swipe left and right (or tap a name) ---- */
  const FLABEL = { analysis: "New analysis", upload: "Upload chats and screenshots", live: "Live (Radar, live sources)", stage: "Stage chart and Profiles", escalation: "Escalation (FEM)", toxic: "Toxic (TEM)", deescalation: "De-escalation (DEM)", patternmap: "Pattern Map", results: "Results and Insights", predictive: "Forecast", tension: "Tension layer", decipher: "Deciphier", chat: "Felixa Chat", teach: "Sharing chats for training", tracks: "Track graphs", highrisk: "High Risk", pdf: "Report", vibe: "Vibe Check", sentiment: "Sentiment", heated: "Heated language", empathy: "Empathy", badges: "Badges & Alerts", health: "Community Health" };
  const PERIODS = [["", "not set"], ["once", "per report"], ["month", "monthly"], ["year", "yearly"]];
  const PENAME = { claude_login: "Claude login", openai_login: "OpenAI login", ollama: "Ollama (local models)", claude: "Claude key (cloud reader)" };
  const CARDS = [["info", "Info"], ["payments", "Billing"], ["reader", "Reader"], ["products", "Products"], ["account", "Account"], ["keys", "Keys"], ["people", "People"], ["email", "Email"], ["notes", "Notes"]];
  const FILLED = new Set(["usage", "activity", "keys"]), CUSTOM = {};      // CUSTOM: cards a page adds to the row of cards (the folder adds its dates)
  const cardTop = (title) => { const t = el("div", "mx-ctop"); t.append(ibtn(IC.back, "Back to the account", "mx-back", () => { if (GO) GO("info"); }), el("b", "", title)); return t; };
  const field = (label, ctl) => { const l = el("label", "mx-fl"); l.append(el("span", "", label), ctl); return l; };
  const inp = (type, val, extra) => { const i = el("input"); i.type = type; i.value = val == null ? "" : val; if (type === "number") i.inputMode = "decimal"; Object.assign(i, extra || {}); return i; };
  /* one Save button; a press asks once, in the same place, before anything is changed */
  function saveRow(r, msg, collect, what) {
    const row = el("div", "mx-saverow");
    const back = () => { row.textContent = ""; const b = el("button", "mx-sv", "Save"); b.type = "button"; b.addEventListener("click", () => { msg.hidden = true; const body = collect(msg); if (!body) return; ask(row, "Save", async () => { try { if (body.wizard) await post("api/license/admin/wizard", { org_id: r.id, switches: body.wizard }); else if (body.phantom) await post("api/license/admin/phantom", { org_id: r.id, switches: body.phantom }); else await post("api/license/admin/set", { org_id: r.id, ...body }); } catch (e) { msg.textContent = e.message; msg.className = "mx-msg bad"; msg.hidden = false; throw e; } NOTE = what + " saved."; await load(); }, back); }); row.append(b); };
    back();
    setTimeout(() => { const f = row.closest(".mx-form"); if (!f) return; const mark = () => { row.dataset.dirty = "1"; }; f.addEventListener("input", mark); f.addEventListener("change", mark); }, 0);
    return row;
  }
  /* small buttons to click, for a few options: .value and a change event, like a select */
  const chipSel = (opts, initial, toggleOff) => {
    const box = el("div", "mx-chips"); let cur = initial == null ? "" : initial;
    const draw = () => { box.textContent = ""; for (const [v, tx] of opts) { const b = el("button", "mx-chip" + (v === cur ? " on" : ""), tx); b.type = "button"; b.setAttribute("aria-pressed", String(v === cur)); b.addEventListener("click", () => { const n = toggleOff && v === cur ? "" : v; if (n === cur) return; cur = n; draw(); box.dispatchEvent(new Event("change")); }); box.append(b); } };
    Object.defineProperty(box, "value", { get: () => cur, set: (v) => { cur = v; draw(); } }); draw(); return box;
  };
  const curSel = (v) => { const s = el("select"); for (const c of [...new Set(["USD", "CAD", "EUR", v])]) { const op = el("option", "", c); op.value = c; s.append(op); } s.value = v; return s; };      // the three currencies; one already set stays
  const bad = (msg, t) => { msg.textContent = t; msg.className = "mx-msg bad"; msg.hidden = false; return null; };
  function planForm(r) {
    const o = r.o, box = el("div", "mx-form"), msg = el("p", "mx-msg"); msg.hidden = true;
    const plan = chipSel(PLANS, "", true);
    const trial = inp("number", 14, { min: "1", max: "3650" }), price = inp("number", o.price_cents ? (o.price_cents / 100).toFixed(2) : "", { min: "0", step: "0.01" }), cur = chipSel([...new Set(["USD", "CAD", "EUR", o.currency || "CAD"])].map((c) => [c, c]), o.currency || "CAD");
    const per = chipSel((PERIODS.some((x) => x[0] === (o.price_period || "")) ? PERIODS : [...PERIODS, [o.price_period, o.price_period]]).map(([v, tx]) => [v, v === "" ? "Not set" : tx]), o.price_period || "");
    const note = el("textarea"); note.rows = 2; note.maxLength = 500; note.value = o.pay_note || ""; note.placeholder = "Shown to the customer on the locked screen";
    const tf = field("Trial days", trial), pf = field("Per", per); tf.hidden = true;
    plan.addEventListener("change", () => { tf.hidden = plan.value !== "trial"; pf.hidden = !!plan.value; });
    const g = el("div", "mx-fg"); g.append(field("Price", price), field("Currency", cur)); box.append(field("Plan (keep the current one, or choose)", plan), tf, g, pf, field("How to pay", note), msg);
    box.append(saveRow(r, msg, (m2) => {
      const body = {};
      if (plan.value) { body.plan = plan.value; if (plan.value === "trial") { const td = parseInt(trial.value, 10); if (!(td >= 1 && td <= 3650)) return bad(m2, "Trial days: a whole number from 1 to 3650."); body.trial_days = td; } }
      else if ((per.value || null) !== (o.price_period || null)) body.price_period = per.value || null;
      const pc = price.value === "" ? 0 : Math.round(parseFloat(price.value) * 100); if (!(pc >= 0)) return bad(m2, "The price is a number."); if (pc !== (o.price_cents || 0)) body.price_cents = pc;
      if (cur.value !== (o.currency || "")) body.currency = cur.value;
      if (note.value.trim() !== (o.pay_note || "")) body.pay_note = note.value;
      return Object.keys(body).length ? body : bad(m2, "Nothing changed.");
    }, "Plan"));
    return box;
  }
  function readerCard(r) {
    const o = r.o, box = el("div", "mx-form"), msg = el("p", "mx-msg"); msg.hidden = true; const product = o.product || "hermit", P = PRODUCTS[product] || { engine_keys: [] };
    const on = String(o.engine || "").split(",").map((x) => x === "local" ? "ollama" : x), models = o.engine_models || [], items = [];
    if (product === "phantom") for (const k of P.engine_keys) { if (k !== "local") items.push([k, PENAME[k] || k, on.includes(k)]); }
    else items.push(["engine", "Ollama (Hermit engine)", on.includes("engine") || on.includes("engine_claude")], ["claude_login", "Claude login", on.includes("claude_login") || on.includes("engine_claude")], ["openai_login", "OpenAI login", models.includes("openai_login")]);
    const ticks = el("div", "mx-ticks"), boxes = {};
    for (const [k, t, v] of items) { const l = el("label", "mx-tk"), c = el("input"); c.type = "checkbox"; c.checked = v; boxes[k] = c; l.append(c, el("span", "", t)); ticks.append(l); }
    box.append(ticks, msg);
    box.append(saveRow(r, msg, (m2) => {
      const t = Object.keys(boxes).filter((k) => boxes[k].checked), body = {};
      if (product === "phantom") { const v = t.join(",") || "claude"; if (v !== o.engine) body.engine = v; }
      else {
        const a = t.includes("engine"), b = t.includes("claude_login"); if (!a && !b) return bad(m2, "Tick Hermit engine or Claude login.");
        const v = a && b ? "engine_claude" : a ? "engine" : "claude_login"; if (v !== o.engine) body.engine = v;
        const next = models.filter((x) => x !== "openai_login").concat(t.includes("openai_login") ? ["openai_login"] : []); if (next.slice().sort().join() !== models.slice().sort().join()) body.engine_models = next;
      }
      return Object.keys(body).length ? body : bad(m2, "Nothing changed.");
    }, "Reader"));
    return box;
  }
  function limitsForm(r) {
    const o = r.o, box = el("div", "mx-form"), msg = el("p", "mx-msg"); msg.hidden = true; const L = o.limits || {}, U = o.used || {}, ins = {};
    const g = el("div", "mx-fg3");
    for (const [k, t] of [["week", "Per 7 days"], ["month", "Per 30 days"], ["year", "Per 365 days"]]) { ins[k] = inp("number", L[k] == null ? "" : L[k], { min: "0", step: "1", placeholder: "no cap" }); g.append(field(t + " · used " + (U[k] || 0), ins[k])); }
    box.append(g, msg);
    box.append(saveRow(r, msg, (m2) => {
      const lim = {}; for (const k of Object.keys(ins)) { const v = ins[k].value === "" ? null : parseInt(ins[k].value, 10); if (v !== null && !(v >= 0)) return bad(m2, "A cap is a whole number or empty."); if (v !== (L[k] == null ? null : L[k])) lim[k] = v; }
      return Object.keys(lim).length ? { limits: lim } : bad(m2, "Nothing changed.");
    }, "Limits"));
    return box;
  }
  const PERW = { month: "per month", year: "per year", once: "one time", days60: "every 60 days", days90: "every 90 days", months6: "every 6 months" };
  /* the functions of one product, listed like the account's own page: name, what it does, and whether it is included or priced */
  function fname(t, name, text) {                                           // one line for the name; what it does opens behind an "i"
    const top = el("span", "mx-fh"); top.append(el("b", "", name)); t.append(top); if (!text) return;
    const small = el("small", "", text); small.hidden = true; top.append(ibtn("M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 8h.01M11 12h1v5h1", "What it does", "mx-fi", () => { small.hidden = !small.hidden; })); t.append(small);
  }
  /* the Needs you rows of the Info card: what is open, the card where it is dealt with, and Done (mailed again until it is done) */
  function needsPanel(r) {
    const items = r.needs.filter((n) => n.kind); if (!items.length) return null;
    const box = el("div", "mx-needsbox");
    for (const n of items) {
      const row = el("div", "mx-nd"), ic = el("span", "mx-n hot urg" + (n.orange ? " warn" : "")); ic.append(icon(IC[n.ic]), el("i", "mx-light"));
      const acts = el("span", "mx-ndact"); row.append(ic, el("span", "mx-ndt", n.text), acts);
      const draw = () => {
        acts.textContent = "";
        if (n.card && n.card !== "info") { const b = el("button", "mx-b urg", "Open"); b.type = "button"; b.addEventListener("click", () => { if (GO) GO(n.card); }); acts.append(b); }
        if (!n.local) acts.append(ibtn(IC.check, "Mark done: no more reminders", "", () => ask(acts, "Done", async () => { await post("api/license/admin/need-done", { org_id: r.id, kind: n.kind, token: n.token }); NOTE = "Marked done."; await load(); }, draw)));
      };
      draw(); box.append(row);
    }
    return box;
  }
  /* long lists are always folded: one row with the name and the count; it opens on a tap and stays open while the account is open */
  const fold = (r, title, n, list) => {
    const key = r.id + ":list:" + title, w = el("div", "mx-fold"), h = el("button", "mx-foldh"); h.type = "button";
    const cv = el("span", "mx-foldc"); cv.append(icon("M6 9l6 6 6-6")); h.append(el("b", "", title), el("small", "", String(n)), cv);
    list.hidden = !FOLDOPEN[key]; w.classList.toggle("open", !list.hidden); h.setAttribute("aria-expanded", String(!list.hidden));
    h.addEventListener("click", () => { list.hidden = !list.hidden; FOLDOPEN[key] = !list.hidden; w.classList.toggle("open", !list.hidden); h.setAttribute("aria-expanded", String(!list.hidden)); });
    w.append(h, list); return w;
  };
  const enc = encodeURIComponent;
  const kindWord = { payment: "Payment", charge: "Charge", fee: "Fee" };
  const TEMPLATES = [["Welcome", "Welcome", (o) => "Welcome to Felixa. Your access for " + o + " is ready. Reply to this e-mail if you need anything."], ["Payment", "A payment is open", (o) => "A payment for " + o + " is still open. Reply to this e-mail if you have a question about it."], ["Ending", "Your access ends soon", (o) => "Your access for " + o + " ends soon. Reply to this e-mail and we will extend it."], ["Thanks", "Thank you", (o) => "Thank you for using Felixa with " + o + ". Tell us what you would like to see next."]];
  /* the cards that are loaded when they open: devices, codes, payments, products, people, requests, e-mail, notes. Each change asks once before it is applied. */
  async function extra(r, pane, tab) {
    pane.textContent = "";
    const o = r.o, again = () => extra(r, pane, tab), msg = el("p", "mx-msg"); msg.hidden = true;
    const say = (t, bad) => { msg.textContent = t; msg.className = "mx-msg" + (bad ? " bad" : ""); msg.hidden = !t; };
    const guard = (fn) => async () => { try { await fn(); } catch (e) { say(e.message || "Could not do that", true); throw e; } };
    const askBtn = (cls, label, what, fn, whole, ok) => {                   // a neutral button that asks once, in its own place, before it acts
      const wrap = el("div", "mx-saverow"), draw = () => { wrap.textContent = ""; const b = el("button", "mx-b " + cls, label); b.type = "button"; b.addEventListener("click", () => ask(wrap, what, guard(async () => { await fn(); if (whole) { if (ok) NOTE = ok; await load(); } else if (whole !== null) { await again(); const m2 = pane.querySelector(".mx-msg"); if (m2 && ok) { m2.textContent = ok; m2.hidden = false; } } }), draw)); wrap.append(b); };
      draw(); return wrap;
    };
    const rowK = (title, sub) => { const x = el("div", "mx-k"), nm = el("div", "mx-kn"); nm.append(el("b", "", title)); if (sub) nm.append(el("span", "mx-sub", sub)); x.append(nm); return x; };
    const iconAsk = (row, ic, title, cls, what, fn) => { const a = el("span", "mx-acts"), draw = () => { a.textContent = ""; a.append(ibtn(ic, title, cls, () => ask(a, what, guard(async () => { await fn(); await again(); }), draw))); }; draw(); row.append(a); };
    try {
      if (tab === "devices") {
        pane.append(el("p", "mx-sub", "A code lets a person open the app for this account: up to 5 times in 14 days."));
        const out = el("div", "mx-codeout"); out.hidden = true;
        pane.append(askBtn("need", "Make an activation code", "Make", async () => { const d = await post("api/license/admin/code", { org_id: r.id }); out.textContent = ""; out.append(el("code", "", d.code), ibtn(IC.copy, "Copy the code", "", () => { try { navigator.clipboard.writeText(d.code); } catch (e) { /* none */ } })); out.hidden = false; }, null, ""), out);
        const d = await get("api/license/admin/installs?org_id=" + enc(r.id));
        if (!d.installs.length) pane.append(el("p", "note", "No device has opened the app yet."));
        const dl = el("div"); for (const i of d.installs) { const row = rowK("Device " + i.token_prefix, "added " + day(i.created) + (i.last_seen ? " · seen " + day(i.last_seen) : "")); if (i.revoked) row.append(el("span", "mx-pill off", "revoked")); else iconAsk(row, IC.x, "Revoke this device", "bad", "Revoke", () => post("api/license/admin/revoke-install", { org_id: r.id, token_prefix: i.token_prefix })); dl.append(row); }
        if (d.installs.length) pane.append(fold(r, "Devices", d.installs.length, dl));
      } else if (tab === "payments") {
        const lg = await get("api/license/admin/ledger?org_id=" + enc(r.id)), cur = lg.currency || o.currency || "USD", owed = lg.balance_cents > 0;
        /* the invoice is calculated from the plan price, what was used in the last 30 days, the add-ons and the purchases; the limits it counts against sit right under it */
        { const pr = await get("api/price?days=30").catch(() => null), bl = (pr && pr.billing) || {}, b = (bl.organizations || []).find((x) => x.id === r.id), bc = bl.currency || "USD", lines = [];
          if (o.state !== "trial" && o.price_cents) lines.push(["Plan" + (o.price_period ? " · " + (PERW[o.price_period] || o.price_period) : ""), o.price_cents, o.currency || cur]);
          if (b) { const env = b.environment || { cents: 0, searches: 0 }, use = b.usage_cents - env.cents; if (use > 0) lines.push(["Usage, last 30 days", use, bc]); if (env.cents) lines.push(["Environment setup · " + env.searches + " searches", env.cents, bc]); if (b.deciphier_cents) lines.push(["Decipher · " + b.deciphier_qty + " bought", b.deciphier_cents, bc]); }
          const inv = el("div", "mx-inv"); inv.append(el("h3", "mx-ctitle", "Invoice"));
          if (!lines.length) inv.append(el("p", "note", o.state === "trial" ? "Free during the trial." : "Nothing to invoice yet."));
          const tot = {}; for (const [lab, c, cu] of lines) { const row = rowK(lab, ""); row.append(el("span", "mx-sub", money(c, cu))); inv.append(row); tot[cu] = (tot[cu] || 0) + c; }
          for (const [cu, c] of Object.entries(tot)) { const row = rowK("Total", ""); row.classList.add("mx-tot"); row.append(el("b", "", money(c, cu))); inv.append(row); }
          if (lines.length) inv.append(askBtn("need", "Send the invoice", "Send", async () => {
            const m = await get("api/license/admin/mail?org_id=" + enc(r.id)), to = (m.to && m.to[0] && (m.to[0].email || m.to[0])) || o.contact_email; if (!to) throw new Error("This account has no e-mail address.");
            const L = ["Invoice for " + o.org_name, ""]; for (const [lab, c, cu] of lines) L.push(lab + ": " + money(c, cu)); L.push(""); for (const [cu, c] of Object.entries(tot)) L.push("Total " + cu + ": " + money(c, cu)); L.push("", "The Felixa team");
            await post("api/license/admin/mail", { org_id: r.id, to, subject: "Invoice from Felixa", body: L.join("\n") });
          }, false, "Invoice sent."));
          const plw = (PLANS.find((x) => x[0] === (o.state === "trial" ? "trial" : o.price_period === "year" ? "year" : o.price_period === "once" ? "once" : "days30")) || ["", ""])[1];
          pane.append(inv, planForm(r), fold(r, "Reports included", o.limits && o.limits.month != null ? o.used.month + "/" + o.limits.month : "", limitsForm(r))); }
        const top = rowK("Balance", owed ? "An open amount" : ""); top.append(el("span", "mx-pill " + (owed ? "" : "ok"), owed ? "owed " + money(lg.balance_cents, cur) : "paid up")); pane.append(top);
        const kind = el("select"); for (const [v, t] of [["payment", "Payment received"], ["charge", "Charge"], ["fee", "Fee"]]) { const op = el("option", "", t); op.value = v; kind.append(op); }
        const amt = inp("number", "", { min: "0.01", step: "0.01", placeholder: "Amount" }), lbl = inp("text", "", { maxLength: 120, placeholder: "What it is for" }), ext = inp("number", "", { min: "1", step: "1", placeholder: "Days" });
        const g = el("div", "mx-fg3"); g.append(field("Kind", kind), field("Amount (" + cur + ")", amt), field("Label", lbl), field("Extend the paid time by (days)", ext)); pane.append(g);
        pane.append(askBtn(owed ? "urg" : "need", "Record", "Record", async () => {
          const cents = Math.round(parseFloat(amt.value) * 100); if (!(cents >= 1) || !lbl.value.trim()) throw new Error("Give an amount and a label.");
          const body = { org_id: r.id, kind: kind.value, amount_cents: cents, label: lbl.value.trim() }; if (kind.value === "payment" && ext.value) body.extend_paid_days = parseInt(ext.value, 10);
          await post("api/license/admin/ledger", body);
        }, true, "Recorded."));
        try {                                                                  // what was bought on its own (Decipher), so the invoice above can be checked
          const all = await get("api/price?days=30"), mineP = (all.purchases || []).filter((q) => q.org_id === r.id).slice(0, 12);
          if (mineP.length) { const pl2 = el("div"); for (const x of mineP) { const row = rowK(day(x.ts), x.note || "Decipher"); row.append(el("span", "mx-sub", "× " + x.qty + (x.amount_cents ? " · " + money(x.amount_cents, o.currency || "USD") : ""))); pl2.append(row); } pane.append(fold(r, "Decipher purchases", mineP.length, pl2)); }
        } catch (e) { /* the list stays out */ }
        { const ll = el("div"); for (const e of lg.entries.slice(0, 8)) { const row = rowK(e.label, day(e.ts) + " · " + (kindWord[e.kind] || e.kind)); row.append(el("span", "mx-sub", money(e.amount_cents, cur))); ll.append(row); } if (lg.entries.length) pane.append(fold(r, "Entries", Math.min(8, lg.entries.length), ll)); }
      } else if (tab === "products") {
        /* the products: the same rows as the folder page, each folds open and has one switch */
        await window.mxProducts.render(pane, o, { get, post, products: PRODUCTS, open: FOLDOPEN, personal: r.personal, openDecipher: () => { if (GO) GO("decipher"); }, reload: async (ok) => { NOTE = ok || ""; await load(); } });
      } else if (tab === "people") {
        if (r.personal) { pane.append(el("p", "note", "A person has no members.")); }
        else {
          const d = await get("api/orgs/" + enc(r.id) + "/members");
          if (!d.members.length && !d.pending.length) pane.append(el("p", "note", "Nobody has joined yet."));
          const pl = el("div"); for (const x of d.members) { const row = rowK(x.email, ""); const a = el("span", "mx-acts"), draw = () => { a.textContent = ""; const to = x.role === "admin" ? "viewer" : "admin"; const rb = el("button", "mx-b", x.role); rb.type = "button"; rb.title = "Make " + to; rb.addEventListener("click", () => ask(a, "Make " + to, guard(async () => { await post("api/orgs/" + enc(r.id) + "/members/role", { email: x.email, role: to }); await again(); }), draw)); a.append(rb, ibtn(IC.x, "Remove this person", "bad", () => ask(a, "Remove", guard(async () => { await post("api/orgs/" + enc(r.id) + "/members/remove", { email: x.email }); await again(); }), draw))); }; draw(); row.append(a); pl.append(row); }
          for (const x of d.pending) { const row = rowK(x.email, "Invited as " + x.role); row.append(el("span", "mx-pill off", "invited")); iconAsk(row, IC.x, "Withdraw the invitation", "bad", "Withdraw", () => post("api/orgs/" + enc(r.id) + "/invites/revoke", { email: x.email })); pl.append(row); }
          if (d.members.length + d.pending.length) pane.append(fold(r, "People", d.members.length + d.pending.length, pl));
          const mail = inp("email", "", { placeholder: "E-mail", autocomplete: "off" }), role = el("select"); for (const v of ["viewer", "admin"]) { const op = el("option", "", v); op.value = v; role.append(op); }
          const g = el("div", "mx-fg"); g.append(field("Invite", mail), field("As", role)); pane.append(g, askBtn("need", "Send the invitation", "Invite", async () => { if (!mail.value.trim()) throw new Error("Type an e-mail address."); await post("api/orgs/" + enc(r.id) + "/invites", { email: mail.value.trim(), role: role.value }); }, false, "Invitation sent."));
        }
      } else if (tab === "requests") {
        const mine = REQS.filter((x) => x.org_id === r.id || x.renew_org === r.id);
        if (!mine.length) pane.append(el("p", "note", "No request from this account."));
        { const ql = el("div"); for (const x of mine) { const row = rowK(x.name + (x.renew_org ? " · more time" : ""), day(x.ts) + " · " + x.email + (x.note ? " · " + x.note : "")); row.append(el("span", "mx-pill " + (x.status === "pending" ? "" : x.status === "approved" ? "ok" : "off"), x.status === "reviewing" ? "waiting" : x.status)); ql.append(row); } if (mine.length) pane.append(fold(r, "Requests", mine.length, ql)); }
      } else if (tab === "notes") {
        const d = await get("api/license/admin/note?org_id=" + enc(r.id)), t = el("textarea"); t.rows = 6; t.maxLength = 2000; t.value = d.note || ""; t.placeholder = "Only you see this note";
        pane.append(field("Note", t), askBtn("need", "Save", "Save", () => post("api/license/admin/note", { org_id: r.id, note: t.value }), false, "Note saved."));
      } else if (tab === "email") {
        const d = await get("api/license/admin/mail?org_id=" + enc(r.id));
        if (!d.to.length) { pane.append(el("p", "note", "This account has no e-mail address yet.")); }
        else {
          const to = el("select"); for (const x of d.to) { const op = el("option", "", x.email + (x.label ? " · " + x.label : "")); op.value = x.email; to.append(op); }
          const subj = inp("text", "", { maxLength: 120, placeholder: "Subject" }), body = el("textarea"); body.rows = 7; body.maxLength = 5000; body.placeholder = "Your message";
          const tp = el("div", "mx-tpl"); for (const [t, s, f] of TEMPLATES) { const b = el("button", "mx-sm", t); b.type = "button"; b.addEventListener("click", () => { subj.value = s; body.value = f(r.name); }); tp.append(b); }
          pane.append(field("To", to), tp, field("Subject", subj), field("Message", body), askBtn("need", "Send", "Send", async () => { await post("api/license/admin/mail", { org_id: r.id, to: to.value, subject: subj.value, body: body.value }); }, false, "Sent to the address."));
          pane.append(el("p", "mx-sub", "Signed The Felixa Health team. Nothing is sent before you confirm."));
        }
        { const sl = el("div"); for (const s of d.sent.slice(0, 6)) sl.append(rowK(s.subject || "(no subject)", day(s.ts) + " · " + s.to)); if (d.sent.length) pane.append(fold(r, "Sent", Math.min(6, d.sent.length), sl)); }
      }
    } catch (e) { if (e.message !== "signed out") pane.append(el("p", "note", "Could not load this.")); }
    pane.append(msg);
  }
  /* the plan and what is owed, on a card of its own: plan buttons and the billing overview first; opened, it shows the whole billing window */
  function billingCard(r, full) {
    const o = r.o, box = el("div", "mx-bc"), ov = el("div", "mx-bov"), det = el("div", "mx-pane"), key = r.id + ":billing:open";
    const now = o.state === "trial" ? "trial" : o.price_period === "year" ? "year" : o.price_period === "once" ? "once" : "days30", host = el("div", "mx-bpl");
    const drawPlans = () => {
      host.textContent = ""; const chips = el("div", "mx-chips");
      for (const [v, tx] of PLANS) {
        const b = el("button", "mx-chip" + (v === now ? " on" : ""), tx); b.type = "button"; b.setAttribute("aria-pressed", String(v === now));
        b.addEventListener("click", () => { if (v === now) return; host.textContent = ""; ask(host, "Switch to " + tx, async () => { await post("api/license/admin/set", v === "trial" ? { org_id: o.org_id, plan: v, trial_days: 14 } : { org_id: o.org_id, plan: v }); await load(); }, drawPlans); host.prepend(el("span", "mx-bq", "Plan: " + tx + "?")); });
        chips.append(b);
      }
      host.append(chips);
    };
    drawPlans();
    const g = el("div", "mx-facts"), bal = el("span", "", "…");
    g.append(fact("Price", o.price_cents ? money(o.price_cents, o.currency) + (o.price_period ? " per " + ({ month: "month", year: "year", once: "report" }[o.price_period] || o.price_period) : "") : "Not set"), fact(o.state === "active" ? "Paid until" : "Ends", day(o.state === "active" ? o.paid_until : o.trial_ends) || "–"),
      fact("Reports", (o.used ? o.used.month : 0) + (o.limits && o.limits.month != null ? " / " + o.limits.month + " a month" : " a month")), fact("Balance", bal));
    ov.append(host, g);
    get("api/license/admin/ledger?org_id=" + enc(r.id)).then((lg) => { bal.textContent = lg.balance_cents > 0 ? "owed " + money(lg.balance_cents, lg.currency || o.currency) : "paid up"; }).catch(() => { bal.textContent = "–"; });
    if (!full) { box.append(ov); return box; }                                                   // on the swipe card: the overview only; its full window is on the account's page
    const more = el("button", "mx-foldh mx-bmore"); more.type = "button"; const cv = el("span", "mx-foldc"); cv.append(icon("M6 9l6 6 6-6")); more.append(el("b", "", "Billing window"), cv);
    let built = false; const set = (open) => { det.hidden = !open; more.setAttribute("aria-expanded", String(open)); more.classList.toggle("open", open); FOLDOPEN[key] = open; if (open && !built) { built = true; extra(r, det, "payments"); } };
    more.addEventListener("click", () => set(det.hidden)); set(FOLDOPEN[key] !== false);
    box.append(ov, more, det); box.expand = () => set(true); return box;
  }
  /* the whole account on its own page: its facts, then a fold for each aspect, the billing window open */
  function fullPage(r, facts) {
    const wrap = el("div", "mx-stack"), panes = { reader: readerCard, account: accountCard, payments: (x) => billingCard(x, true) }, folds = {};
    const needOf = (k) => { const need = r.needs.filter((n) => n.card === k); return need.length ? (need.some((n) => n.urg) ? "urg" : "need") : ""; };
    wrap.append(facts);
    for (const [k, label] of CARDS.filter((c) => c[0] !== "info")) {
      const key = r.id + ":card:" + k, body = el("div", "mx-cf-body"), w = el("div", "mx-fold mx-cfold"), h = el("button", "mx-foldh"); h.type = "button";
      const cv = el("span", "mx-foldc"); cv.append(icon("M6 9l6 6 6-6")); h.append(el("b", "", label), cv); const nd = needOf(k); if (nd) w.classList.add(nd);
      let built = false;
      const build = () => { if (built) return; built = true; if (panes[k]) body.append(panes[k](r)); else { const p = el("div", "mx-pane"); body.append(p); if (CUSTOM[k]) CUSTOM[k](r, p); else if (FILLED.has(k)) fill(r, p, k); else extra(r, p, k); } };
      const set = (open) => { body.hidden = !open; w.classList.toggle("open", open); h.setAttribute("aria-expanded", String(open)); FOLDOPEN[key] = open; if (open) build(); };
      h.addEventListener("click", () => set(body.hidden)); set(FOLDOPEN[key] === undefined ? k === "payments" : !!FOLDOPEN[key]);
      w.append(h, body); folds[k] = { w, set }; wrap.append(w);
    }
    GO = (key) => { key = { plan: "payments", devices: "account", decipher: "products" }[key] || key; if (key === "info") { facts.scrollIntoView({ block: "start", behavior: "smooth" }); return; } const f = folds[key]; if (f) { f.set(true); setTimeout(() => f.w.scrollIntoView({ block: "start", behavior: "smooth" }), 150); } };
    return wrap;
  }
  /* in the list an account is three small cards to swipe between: the account, its products, its billing; each has a way to its own page with everything */
  function pager(r, facts) {
    if (r.standalone) return facts;
    const wrap = el("div", "mx-pager"), nav = el("div", "mx-pgn"), track = el("div", "mx-pg"), cards = [];
    const expand = (hash) => { const b = el("button", "mx-chip mx-xp", "All details"); b.type = "button"; b.title = "The whole page of this account"; b.addEventListener("click", () => { location.href = "organization.html?org=" + enc(r.o.org_id) + (hash ? "#" + hash : ""); }); return b; };
    const needOf = (k) => { const need = r.needs.filter((n) => n.card === k); return need.length ? (need.some((n) => n.urg) ? "urg" : "need") : ""; };
    const prodPane = el("div", "mx-pane"); extra(r, prodPane, "products");
    const defs = [["Account", "account", (c) => c.append(facts)], ["Products", "products", (c) => c.append(prodPane)], ["Billing", "payments", (c) => c.append(billingCard(r, false))]];
    const tabs = defs.map(([label, hash, fillCard], i) => {
      const card = el("section", "mx-card"); card.setAttribute("aria-label", label); fillCard(card); { const xr = el("div", "mx-xrow"); { const cl = el("button", "mx-chip mx-xp", "Close"); cl.type = "button"; cl.title = "Close this account"; cl.addEventListener("click", () => toggle(r)); xr.append(cl); } xr.append(expand(hash === "account" ? "" : hash)); card.append(xr); }
      cards.push(card); track.append(card);
      const b = el("button", "mx-chip", label); b.type = "button"; b.addEventListener("click", () => go(i)); nav.append(b);
      const nd = needOf(hash); if (nd) b.classList.add(nd); return b;
    });
    const go = (i) => track.scrollTo({ left: i * track.clientWidth, behavior: "smooth" });
    const mark = () => tabs.forEach((b, i) => { b.classList.toggle("on", i === PAGE); b.setAttribute("aria-pressed", String(i === PAGE)); });
    const fit = () => { const c = cards[PAGE]; if (c) track.style.height = c.offsetHeight + "px"; };
    GO = (key) => { key = { plan: "payments", devices: "account", info: "account", decipher: "products" }[key] || key; const i = { account: 0, products: 1, payments: 2 }[key]; if (i != null) go(i); else location.href = "organization.html?org=" + enc(r.o.org_id) + "#" + key; };
    let tm = 0; track.addEventListener("scroll", () => { clearTimeout(tm); tm = setTimeout(() => { const i = Math.round(track.scrollLeft / Math.max(1, track.clientWidth)); if (i !== PAGE) { PAGE = i; mark(); fit(); } }, 70); });
    if (window.ResizeObserver) { const ro = new ResizeObserver(fit); cards.forEach((c) => ro.observe(c)); }
    wrap.append(nav, track); requestAnimationFrame(() => { track.scrollLeft = PAGE * track.clientWidth; fit(); mark(); });
    return wrap;
  }
  function detail(r, bare, panel) {
    const d = el("div", "mx-d");
    { const dec = decision(r); if (dec) d.append(dec); }
    if (r.standalone) {
      const x = r.req, g = el("div", "mx-facts");
      g.append(fact("Name", x.name), fact("E-mail", x.email || "–"), fact("Asked", day(x.ts)), fact("App", r.apps.join(" · ")));
      if (x.note) g.append(fact("Note", x.note));
      d.append(g); return d;
    }
    if (panel) d.append(panel);
    else if (!bare) { const keys = el("div", "okeys"), p2 = el("div", "oacard"); p2.hidden = true; d.append(keys, p2); actionKeys(keys, p2, r, true); }      // the keys of the account: a tap opens what it does above the info
    const o = r.o, g = el("div", "mx-facts");
    const feats = Object.entries(o.features || {}).filter(([, v]) => v).map(([k]) => FEAT[k] || k);
    const wiz = r.personal && o.profile && o.profile.plan === "personal" ? Object.entries(o.wizard || {}).filter(([, v]) => v).map(([k]) => FEAT[k] || k) : null;
    const shown = wiz || feats, fv = el("span", "mx-pills"); shown.slice(0, 2).forEach((f) => fv.append(el("span", "mx-pill", f))); if (shown.length > 2) { const m = el("span", "mx-pill", "+" + (shown.length - 2)); m.title = shown.slice(2).join(", "); fv.append(m); }
    g.append(fact("E-mail", o.contact_email || "–", "email"), fact("Activated", o.first_seen ? day(o.first_seen) : "Not yet", "account"), fact("Reader", (String(o.engine).split(",").map((k) => ENGINE[k] || k).join(", ")) || "–", "reader"), fact("Features", shown.length ? fv : "None", "products"),
      fact("Reports", String(o.reports_total) + (o.limits.month != null ? " · " + o.used.month + "/" + o.limits.month + " this month" : " · " + o.used.month + " this month")),
      fact(o.state === "active" ? "Paid until" : "Ends", day(o.state === "active" ? o.paid_until : o.trial_ends), "payments"), fact("Devices", o.installs + (o.last_seen ? " · seen " + day(o.last_seen) : ""), "account"), fact("Apps", r.apps.join(" · "), "products"));
    if (o.price_cents) g.append(fact("Price", money(o.price_cents, o.currency) + (o.price_period ? " per " + o.price_period : ""), "payments"));
    const info = el("div", "mx-info"); const np = needsPanel(r); if (np) info.append(np); info.append(g);
    /* what is only to be read sits folded in the Info card, loaded when it is opened; a card exists only for what needs an action */
    const lazy = (title, build) => { const list = el("div", "mx-pane"), w = fold(r, title, "", list); let done = false; w.querySelector(".mx-foldh").addEventListener("click", () => { if (!done && !list.hidden) { done = true; build(list); } }); if (!list.hidden) { done = true; build(list); } info.append(w); };
    if (bare) { lazy("Usage", (l) => fill(r, l, "usage")); lazy("Requests", (l) => extra(r, l, "requests")); { const ap = el("div", "mx-pane"); info.append(ap); fill(r, ap, "activity"); } }      // the activity list folds itself
    d.append(bare ? fullPage(r, info) : pager(r, info)); return d;
  }

  async function fill(r, pane, tab) {
    pane.textContent = "";
    try {
      if (tab === "usage") {
        const bar = el("div", "mx-units");
        for (const u of ["day", "week", "month"]) { const b = el("button", "mx-chip" + (UNIT === u ? " on" : ""), u === "day" ? "Days" : u === "week" ? "Weeks" : "Months"); b.type = "button"; b.addEventListener("click", () => { UNIT = u; fill(r, pane, "usage"); }); bar.append(b); }
        const d = await get("api/license/admin/usage?org_id=" + encodeURIComponent(r.id) + "&unit=" + UNIT), max = Math.max(1, ...d.points.map((p) => p.n));
        if (!d.total) { pane.append(bar, el("p", "mx-sum", "No reports yet.")); return; }
        const chart = el("div", "mx-chart"); for (const p of d.points) { const c = el("div", "mx-bar1"), i = el("i"); i.style.height = Math.round(100 * p.n / max) + "%"; c.title = new Date(p.start * 1000).toLocaleDateString("en-CA", { month: "short", day: "numeric" }) + ": " + p.n; c.append(i, el("span", "", p.n ? String(p.n) : "")); chart.append(c); }
        pane.append(bar, chart, el("p", "mx-sum", d.total + " report" + (d.total === 1 ? "" : "s") + " in all"));
      } else if (tab === "activity") {
        const d = await get("api/license/admin/activity?org_id=" + encodeURIComponent(r.id));
        if (!d.items.length) pane.append(el("p", "note", "Nothing yet."));
        const list = el("div", "mx-log"); for (const it of d.items) { const row = el("div", "mx-l"); row.append(el("span", "when", stamp(it.ts)), el("span", "what", plain(it))); list.append(row); } if (d.items.length) pane.append(fold(r, "Activity", d.items.length, list));
      } else {
        await drawKeys(r, pane);
      }
    } catch (e) { if (e.message !== "signed out") pane.append(el("p", "note", "Could not load this.")); }
  }

  window.maccess = { async actionKeys(id, keys, panel) { await this.ensure(); const r = ROWS.find((x) => x.id === id); if (!r) return false; actionKeys(keys, panel, r); return true; }, async detail(id, holder, bare) { await this.ensure(); const r = ROWS.find((x) => x.id === id); if (!r) return null; OPEN = r.id; const d = detail(r, bare); if (holder) holder.r = r; return d; }, async actions(id, box) { await this.ensure(); const r = ROWS.find((x) => x.id === id); if (!r) return false; box.textContent = ""; drawActs(box, r, true); return true; }, card(key, label, build) { if (!CARDS.some((c) => c[0] === key)) CARDS.splice(CARDS.findIndex((c) => c[0] === "keys") + 1, 0, [key, label]); CUSTOM[key] = build; }, jump: (key) => { if (GO) GO(key); }, onchange: null, needs: () => NEED, orgs: () => ORGSTAT, async ensure() { for (let i = 0; BUSY && i < 100; i++) await new Promise((r) => setTimeout(r, 100)); if (!LOADED) await load(); }, go(filter) { WANTF = filter; if (filter === "orgs" || filter === "people") { LIST = filter; } if (location.hash === "#access") load(); else location.hash = "#access"; }, refresh: (quiet) => load(quiet), open(name) { WANT = String(name || ""); if (location.hash === "#access") load(); else location.hash = "#access"; }, show() { if (!LOADED) { const m = $("mx"); if (m) m.append(el("p", "note", "Loading…")); } load(); } };
  document.addEventListener("orgs-rendered", () => { if (document.getElementById("v-master") && document.getElementById("v-master").dataset.tab === "access") load(); });
  window.addEventListener("felixa-org-removed", () => { if (LOADED) load(); });
})();
