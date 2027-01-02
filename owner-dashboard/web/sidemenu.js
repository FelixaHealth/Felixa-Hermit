/* The side menu of the owner screens: Felixa Master, Training Lab (for the owner Chats and raters and the Research Lab; for a rater Play and Rate chats), Settings (Change password, Sign out).
   One script for both pages. It folds to icons (the choice is kept in this browser) and on a phone it is a drawer behind a Menu button.
   What it shows comes from /api/me: the owner sees Felixa Master and the Training Lab, a rater sees only the Training Lab, anyone else sees the dashboard.
   Nothing here changes what a person is allowed to do: the server still decides every request. */
/* Bright or dark, for the whole of Master: one switch in the menu, kept in this browser. */
(() => {
  const KEY = "mx.dark", root = document.documentElement;
  const dark = () => { try { return localStorage.getItem(KEY) === "1"; } catch (e) { return false; } };
  const paint = () => { const d = dark(); root.classList.toggle("mx-dark", d); root.classList.toggle("mx-bright", !d); document.querySelectorAll('[data-act="theme"] .tx').forEach((t) => { t.textContent = d ? "Bright view" : "Dark view"; }); document.dispatchEvent(new CustomEvent("mxtheme", { detail: { dark: d } })); };
  window.mxTheme = { dark, toggle() { try { localStorage.setItem(KEY, dark() ? "0" : "1"); } catch (e) { root.classList.toggle("mx-dark"); root.classList.toggle("mx-bright"); return; } paint(); }, paint };
  paint();
})();
(() => {
  "use strict";
  const KEY = "hermit.menu", GKEY = "hermit.menu.groups3", root = document.documentElement;
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* no storage: the menu still works */ } },
  };
  const el = (tag, attrs, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) { if (v === false || v == null) continue; if (k === "class") n.className = v; else n.setAttribute(k, v === true ? "" : v); }
    for (const c of kids) n.append(c && c.nodeType ? c : document.createTextNode(c == null ? "" : c));
    return n;
  };
  const ico = (spec, cls) => { if (typeof spec === "string" && /\.(png|svg|webp)(\?|$)/.test(spec)) { const i = document.createElement("img"); i.src = spec; i.alt = ""; i.setAttribute("aria-hidden", "true"); i.className = (cls || "") + " logo"; return i; } return svg(spec, cls); };   // a path to a picture is a logo; anything else is a drawn icon
  const svg = (d, cls) => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor"); s.setAttribute("stroke-width", "1.8"); s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round"); s.setAttribute("aria-hidden", "true"); s.setAttribute("focusable", "false"); if (cls) s.setAttribute("class", cls); const p = document.createElementNS("http://www.w3.org/2000/svg", "path"); p.setAttribute("d", d); s.append(p); return s; };
  const ICON = {
    key: "M15 7a4 4 0 1 1-3.4 6.1L4 20.7V17h3v-2h2v-2h2.1A4 4 0 0 1 15 7zM16 9.5h.01",
    master: "M3 3h8v8H3zM13 3h8v5h-8zM13 10h8v11h-8zM3 13h8v8H3z",
    lab: "M9 3h6M10 3v6L4.5 19a1.5 1.5 0 0 0 1.3 2.2h12.4a1.5 1.5 0 0 0 1.3-2.2L14 9V3M7.5 15h9",
    gear: "M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM19.4 13.5a7.7 7.7 0 0 0 0-3l2-1.5-2-3.4-2.3 1a7.6 7.6 0 0 0-2.6-1.5L14 2.6h-4l-.5 2.5A7.6 7.6 0 0 0 6.9 6.6l-2.3-1-2 3.4 2 1.5a7.7 7.7 0 0 0 0 3l-2 1.5 2 3.4 2.3-1a7.6 7.6 0 0 0 2.6 1.5l.5 2.5h4l.5-2.5a7.6 7.6 0 0 0 2.6-1.5l2.3 1 2-3.4z",
    key: "M14.5 9.5a4.5 4.5 0 1 1-1.3-3.2L21 14.1V17h-2.9v-1.7h-1.7V13.6h-1.7L11 11.9",
    out: "M9 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h4M16 8l4 4-4 4M20 12H9",
    apps: "M12 3l9 5-9 5-9-5 9-5zM3 13l9 5 9-5M3 17.5l9 5 9-5",
    chev: "M9 6l6 6-6 6",
    fold: "M15 6l-6 6 6 6",
    burger: "M4 7h16M4 12h16M4 17h16",
    home: "M4 11l8-7 8 7M6 9.5V20h4v-6h4v6h4V9.5",
    play: "M8 5v14l11-7z",
    rate: "M5 4h14v16H5zM8.5 9.5l1.5 1.5 3-3M8.5 16h7",
    mail: "M3 6.5A2.500 2.500 0 0 1 5.500 4h13A2.500 2.500 0 0 1 21 6.500v11a2.500 2.500 0 0 1-2.500 2.500h-13A2.500 2.500 0 0 1 3 17.500zM3.500 7l8.500 6 8.500-6",
    people: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20c.5-3.5 3-5.5 6.5-5.5s6 2 6.5 5.5M16 4.5a3.5 3.5 0 0 1 0 7M18 14.8c2 .6 3.200 2.400 3.500 5.200",
    bars: "M5 20v-7M12 20V5M19 20v-10M3 20h18",
    price: "M3 12V4h8l10 10-8 8zM7.5 8.5h.01",
    chip: "M7 7h10v10H7zM9 3v4M15 3v4M9 17v4M15 17v4M3 9h4M3 15h4M17 9h4M17 15h4",
    down: "M12 3v12M7 10l5 5 5-5M4 20h16",
    window: "M4 5h16v14H4zM4 9.5h16",
    search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20.5 20.5L16 16",
    section: "M4 6h16M4 12h10M4 18h13",
    plus: "M12 5v14M5 12h14",
    org: "M4 21V5l8-2v18M12 9l8 2v10M7 8h2M7 12h2M7 16h2M15 14h2M15 18h2",
    refresh: "M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7",
    person: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4.5 21c.6-4 3.4-6.5 7.500-6.500s6.900 2.500 7.500 6.500",
    ghost: "M5 21V11a7 7 0 0 1 14 0v10l-3-2-2 2-2-2-2 2-2-2zM9.5 11h.01M14.5 11h.01",
  };
  const here = () => { const p = location.pathname.replace(/^.*\//, "").replace(/^index\.html$/, ""); return { page: p === "teach.html" || p === "research.html" ? "lab" : p === "" ? "master" : "", file: p, hash: location.hash.slice(1) }; };

  let me = null, menu, groupsOpen = {};
  try { groupsOpen = JSON.parse(store.get(GKEY) || "{}") || {}; } catch (e) { groupsOpen = {}; }

  function build() {
    const owner = !!(me && (me.is_owner || me.owner)), teacher = !!(me && me.teacher);
    const asc = me && me.asclepios ? [["asclepios", "Research Lab", "research.html", ICON.rate]] : [];      // the study's practice area: the owner and the raters chosen for it
    const groups = [];
    if (owner) groups.push({ k: "orgs", special: "orgs" }, { k: "people", special: "people" });
    else groups.push({ k: "master", label: "Dashboard", icon: ICON.master, href: "./", items: [] });
    if (owner) groups.push({ k: "hermit", label: "Hermit", icon: "hermit-emblem.png", href: "./#app-hermit", items: [] }, { k: "phantom", label: "Phantom", icon: "phantom-icon.png", href: "./#app-phantom", items: [] }, { k: "decipher", label: "Decipher", icon: ICON.rate, href: "./#app-decipher", items: [] });      // each customer app sits at the same level as the Training Lab; Hermit opens as an organization, Felixa Phantom is not online yet
    if (owner) groups.push({ k: "access", label: "Keys and access", icon: ICON.key, items: [["keys", "Keys", "keys.html", ICON.key]].concat(me && me.license ? [["access", "Manage Access", "./#access", ICON.people], ["plans", "Plans and prices", "licences.html", ICON.bars], ["subscriptions", "Subscriptions", "subscriptions.html", ICON.mail]] : []) });
    if (owner) groups.push({ k: "lab", label: "Training Lab", icon: "icons/teach-192.png", href: "research.html", home: "research.html", items: [["data", "Chats and raters", "teach.html#data", ICON.people]].concat(asc) });
    else if (teacher || asc.length) groups.push({ k: "lab", label: "Training Lab", icon: "icons/teach-192.png", href: teacher ? "teach.html" : "research.html", home: teacher ? "teach.html#overview" : "research.html", items: (teacher ? [["play", "Play", "teach.html#play", ICON.play], ["rate", "Rate chats", "teach.html#rate", ICON.rate]] : []).concat(asc) });
    if (owner) groups.push({ k: "about", label: "About", icon: ICON.apps, items: [["appdocs", "App documentation", "appdocs.html", ICON.apps]] });
    if (!owner && !(me && me.orgs && me.orgs.length) && (teacher || asc.length)) groups.shift();      // a rater who has no organization sees only the Training Lab

    const aside = el("aside", { class: "hsm", id: "hsm", "aria-label": "Side menu" });
    const fold = el("button", { class: "hsm-fold", type: "button", "aria-expanded": "true", "aria-controls": "hsm-nav", "aria-label": "Fold the menu", title: "Fold the menu" }, svg(ICON.fold));
    aside.append(el("div", { class: "hsm-top" }, el("a", { class: "hsm-home", href: here().page === "lab" ? (owner ? "research.html" : "teach.html") : "./", title: "Home" }, (here().page === "lab" ? el("img", { src: "icons/teach-192.png", alt: "", width: "38", height: "38", class: "hsm-logo round" }) : el("img", { src: "master-dial.png", alt: "", width: "38", height: "38", class: "hsm-logo round" })), el("span", { class: "hsm-brand" }, el("small", {}, "Felixa"), el("b", {}, here().page === "lab" ? "Training Lab" : "Master"))), fold));

    const ul = el("ul", {}), nav = el("nav", { class: "hsm-nav", id: "hsm-nav", "aria-label": "Main" }, ul);
    const mkOrgs = (g, label, icon) => {                      // every organization (and, in its own group, every person) is listed: one click opens its folder
      const li = el("li", { "data-g": g }), sid = "hsm-g-" + g, open = groupsOpen[g] === true;
      const b = el("button", { class: "hsm-i", type: "button", "aria-expanded": String(open), "aria-controls": sid, title: label, "data-g": g }, svg(icon, "ic"), el("span", { class: "tx" }, label), svg(ICON.chev, "chev"));
      const sub = el("ul", { class: "hsm-sub", id: sid }); if (!open) sub.hidden = true;
      if (g === "orgs") sub.append(el("li", { class: "hsm-newrow" }, el("button", { class: "hsm-i", type: "button", "data-act": "neworg" }, svg(ICON.plus, "ic"), el("span", { class: "tx" }, "New organization"))));
      else sub.append(el("li", { class: "hsm-newrow" }, el("button", { class: "hsm-i", type: "button", "data-act": "newuser" }, svg(ICON.plus, "ic"), el("span", { class: "tx" }, "New user"))));
      sub.append(el("li", { class: "hsm-orgslot", "data-for": g }, el("span", { class: "hsm-note" }, "Loading\u2026")));
      li.append(b, sub); ul.append(li);
    };
    const mkGroup = (id, label, icon, items, href, home) => {
      const li = el("li", { "data-g": id });
      if (!items.length && href) { li.append(el("a", { class: "hsm-i", href, "data-k": id, title: label }, ico(icon, "ic"), el("span", { class: "tx" }, label))); ul.append(li); return; }
      const sid = "hsm-g-" + id, open = groupsOpen[id] === true;      // groups start folded (a short menu); the group of the page you are on opens by itself, and what you open stays open
      const b = el("button", { class: "hsm-i", type: "button", "aria-expanded": String(open), "aria-controls": sid, title: label, "data-g": id, "data-home": home || false }, ico(icon, "ic"), el("span", { class: "tx" }, label), svg(ICON.chev, "chev"));
      const sub = el("ul", { class: "hsm-sub", id: sid }); if (!open) sub.hidden = true;
      for (const it of items) {
        if (it.act) sub.append(el("li", {}, el("button", { class: "hsm-i", type: "button", "data-act": it.act }, svg(it.icon, "ic"), el("span", { class: "tx" }, it.label))));
        else sub.append(el("li", {}, el("a", { class: "hsm-i", href: it[2], "data-k": id + ":" + it[0] }, it[3] ? ico(it[3], "ic") : "", el("span", { class: "tx" }, it[1]))));
      }
      li.append(b, sub); ul.append(li);
    };
    for (const g of groups) { if (g.special === "orgs") mkOrgs("orgs", "Organizations", ICON.org); else if (g.special === "people") mkOrgs("people", "Personal", ICON.person); else mkGroup(g.k, g.label, g.icon, g.items, g.href, g.home); }
    mkGroup("settings", "Account and settings", ICON.gear, [{ act: "face", icon: ICON.key, label: "Face ID login" }, { act: "pw", icon: ICON.key, label: "Change password" }, ...(owner ? [{ act: "mcode", icon: ICON.key, label: "Master code" }] : []), { act: "theme", icon: ICON.gear, label: (window.mxTheme && window.mxTheme.dark()) ? "Bright view" : "Dark view" }, { act: "upd", icon: ICON.refresh, label: "Check for updates" }, { act: "out", icon: ICON.out, label: "Sign out" }]);
    aside.append(nav);
    if (me && me.email) aside.append(el("div", { class: "hsm-who", title: me.email }, me.email));
    return aside;
  }

  function mark() {
    const h = here();
    menu.querySelectorAll("[aria-current]").forEach((n) => n.removeAttribute("aria-current"));
    menu.querySelectorAll(".here").forEach((n) => n.classList.remove("here"));
    const RESULTS = ["dashboard", "accuracy", "marks", "models", "study"];
    const want = h.file === "research.html" ? "lab:asclepios" : h.page === "master" && h.hash === "access" ? "access:access" : h.page === "master" && h.hash.startsWith("app-") ? h.hash.slice(4) : h.page === "lab" ? (RESULTS.includes(h.hash) ? "lab:dashboard" : h.hash === "play" ? "lab:play" : h.hash === "rate" ? "lab:rate" : h.hash === "data" ? "lab:data" : "lab:overview")
      : h.page === "master" ? "master:" + (["engine", "models"].includes(h.hash) || "master") : here().file === "organization.html" ? "org:" + (new URLSearchParams(location.search).get("org") || "") : "";
    let a = want && menu.querySelector(`a[data-k="${want}"]`);
    if (!a && want === "master:master") { const gb = menu.querySelector('li[data-g="master"] > button.hsm-i'); if (gb) { gb.classList.add("here"); gb.setAttribute("aria-current", "page"); } }      // Master home: the header is the item
    if (!a && h.page === "lab" && want === "lab:overview") { const gb = menu.querySelector('li[data-g="lab"] > button.hsm-i'); if (gb) { gb.classList.add("here"); gb.setAttribute("aria-current", "page"); } }      // Training Lab home: the header is the item
    if (!a && h.page === "lab" && !(menu.querySelector('li[data-g="lab"] > button.hsm-i.here'))) { const gb = menu.querySelector('li[data-g="lab"] > button.hsm-i'); if (gb) { gb.classList.add("here"); gb.setAttribute("aria-current", "page"); } }      // a rater has no Results or Chats and raters: those routes open Home
    if (!a && h.page) a = menu.querySelector(`a[data-k="${h.page}"]`);
    if (!a && h.file) a = menu.querySelector(`a.hsm-i[href="${h.file}"]`);      // Keys, Manage Access, Subscriptions and App documentation: the row of the page you are on
    if (a) { a.setAttribute("aria-current", "page"); const g = a.closest("li[data-g]"); const gb = g && g.parentElement.closest("li[data-g]"); const grp = gb || g; if (grp) { const b = grp.querySelector(":scope > button.hsm-i"); if (b) b.classList.add("here"); if (b && b.hasAttribute("aria-controls") && b.getAttribute("aria-expanded") !== "true") setGroup(b, true); } }      // the group of the page you are on is open
    // the Menu button is hidden by the Training Lab itself while a round is on (html.hsm-noburger): the round has its own close button
  }

  function setGroup(btn, open) {
    btn.setAttribute("aria-expanded", String(open));
    const sub = document.getElementById(btn.getAttribute("aria-controls")); if (sub) sub.hidden = !open;
  }
  function saveGroups() {
    const o = {}; menu.querySelectorAll("button.hsm-i[aria-controls]").forEach((b) => { o[b.dataset.g] = b.getAttribute("aria-expanded") === "true"; });
    groupsOpen = o; store.set(GKEY, JSON.stringify(o));
  }

  const mobile = () => window.matchMedia("(max-width: 800px)").matches;
  function setFolded(f) {
    root.classList.toggle("hsm-folded", f); store.set(KEY, f ? "folded" : "open");
    const b = menu.querySelector(".hsm-fold"); b.setAttribute("aria-expanded", String(!f)); const t = f ? "Unfold the menu" : "Fold the menu"; b.setAttribute("aria-label", t); b.title = t;
  }
  let lastFocus = null;
  function openDrawer(open) {
    root.classList.toggle("hsm-open", open);
    const burger = document.getElementById("hsm-burger"); if (burger) burger.setAttribute("aria-expanded", String(open));
    if (open) { lastFocus = document.activeElement; const first = menu.querySelector("a,button:not(.hsm-fold)"); if (first) first.focus(); }
    else if (lastFocus && lastFocus.focus) { lastFocus.focus(); lastFocus = null; }
  }

  function codeDialog() {                                    // the code that signs the owner in to Master and opens the owner's own places; kept as a hash, never shown
    let d = document.getElementById("hsm-mc");
    if (d) d.remove();
    const msg = el("p", { class: "msg", role: "status", "aria-live": "polite" });
    const nw = el("input", { id: "hsm-mcnew", type: "password", autocomplete: "off", autocapitalize: "none", spellcheck: "false", required: true, placeholder: "New Master code" });
    const go = el("button", { class: "go", type: "submit" }, "Change code"), cancel = el("button", { type: "button" }, "Close");
    const form = el("form", { novalidate: true }, el("h2", {}, "Master code"), nw, msg, el("div", { class: "row" }, cancel, go));
    d = el("dialog", { class: "hsm-dlg", id: "hsm-mc", "aria-labelledby": "hsm-mc-h" }, form); form.querySelector("h2").id = "hsm-mc-h";
    document.body.append(d);
    cancel.onclick = () => d.close();
    d.addEventListener("close", () => d.remove());
    let ask = false;
    form.addEventListener("submit", async (e) => {
      e.preventDefault(); msg.className = "msg"; msg.textContent = "";
      if (!ask) { if (nw.value.trim().length < 4) { msg.className = "msg err"; msg.textContent = "4 to 64 letters or digits"; return; } ask = true; go.textContent = "Yes, change"; msg.textContent = "The old code stops working."; return; }
      go.disabled = true;
      try {
        const r = await fetch("api/master-code", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code: nw.value }) });
        const j = await r.json().catch(() => ({}));
        if (r.status === 401) { location.href = "login.html"; return; }
        if (!r.ok) throw new Error(j.error || "Something went wrong");
        msg.className = "msg ok"; msg.textContent = "Master code changed."; form.reset(); cancel.textContent = "Done"; go.hidden = true;
      } catch (er) { msg.className = "msg err"; msg.textContent = er.message; ask = false; go.textContent = "Change code"; }
      go.disabled = false;
    });
    nw.addEventListener("input", () => { ask = false; go.textContent = "Change code"; });
    d.showModal(); nw.focus();
  }
  function passwordDialog() {
    let d = document.getElementById("hsm-pw");
    if (d) d.remove();
    const msg = el("p", { class: "msg", role: "status", "aria-live": "polite" });
    const cur = el("input", { id: "hsm-cur", type: "password", autocomplete: "current-password", required: true });
    const nw = el("input", { id: "hsm-new", type: "password", autocomplete: "new-password", required: true });
    const go = el("button", { class: "go", type: "submit" }, "Change password"), cancel = el("button", { type: "button" }, "Close");
    const form = el("form", { novalidate: true }, el("h2", {}, "Change password"), el("label", { for: "hsm-cur" }, "Current password"), cur, el("label", { for: "hsm-new" }, "New password"), nw, msg, el("div", { class: "row" }, cancel, go));
    d = el("dialog", { class: "hsm-dlg", id: "hsm-pw", "aria-labelledby": "hsm-pw-h" }, form); form.querySelector("h2").id = "hsm-pw-h";
    document.body.append(d);
    cancel.onclick = () => d.close();
    d.addEventListener("close", () => d.remove());
    form.addEventListener("submit", async (e) => {
      e.preventDefault(); msg.className = "msg"; msg.textContent = ""; go.disabled = true;
      try {
        const r = await fetch("api/password", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ current: cur.value, new: nw.value }) });
        const j = await r.json().catch(() => ({}));
        if (r.status === 401) { location.href = "login.html"; return; }
        if (!r.ok) throw new Error(j.error || "Something went wrong");
        msg.className = "msg ok"; msg.textContent = "Password changed. Your other devices are signed out."; form.reset(); cancel.textContent = "Done";
      } catch (er) { msg.className = "msg err"; msg.textContent = er.message; }
      go.disabled = false;
    });
    d.showModal(); cur.focus();
  }
  function userDialog() {                                  // a new user (a person, not an organization): the Felixa VIP way in; the code goes to them by e-mail
    let d = document.getElementById("hsm-user"); if (d) d.remove();
    const msg = el("p", { class: "msg", role: "status", "aria-live": "polite" });
    const mail = el("input", { type: "email", placeholder: "E-mail", "aria-label": "E-mail", autocomplete: "off", required: true }), name = el("input", { type: "text", placeholder: "Name", "aria-label": "Name", maxlength: "60", autocomplete: "off" });
    const days = el("input", { type: "number", min: "1", max: "3650", value: "31", "aria-label": "Days of access", title: "Days of access" });
    const go = el("button", { class: "go", type: "submit" }, "Add"), cancel = el("button", { type: "button" }, "Close");
    const form = el("form", { novalidate: true }, el("h2", { id: "hsm-user-h" }, "New user"), mail, name, el("div", { class: "row split" }, days, cancel, go), msg);
    d = el("dialog", { class: "hsm-dlg", id: "hsm-user", "aria-labelledby": "hsm-user-h" }, form); document.body.append(d);
    cancel.onclick = () => d.close(); d.addEventListener("close", () => d.remove());
    form.addEventListener("submit", async (e) => {
      e.preventDefault(); msg.className = "msg"; msg.textContent = ""; go.disabled = true;
      try {
        const r = await fetch("api/license/admin/vip", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email: mail.value.trim(), name: name.value.trim(), days: Number(days.value) }) });
        const j = await r.json().catch(() => ({}));
        if (r.status === 401) { location.href = "login.html"; return; }
        if (!r.ok) throw new Error(j.message || j.error || "Could not add the user");
        location.href = "organization.html?org=" + encodeURIComponent(j.org_id);
      } catch (er) { msg.className = "msg err"; msg.textContent = er.message; go.disabled = false; }
    });
    d.showModal(); mail.focus();
  }
  async function openAsDialog() {                          // "Open as...": pick an organization; the Hermit app opens in a new tab signed in as it (an owner preview, counted for that organization)
    let d = document.getElementById("hsm-open"); if (d) d.remove();
    const msg = el("p", { class: "msg hk-busy", role: "status", "aria-live": "polite" }, "Loading organizations…"), list = el("div", { class: "hsm-opts" });
    const close = el("button", { type: "button" }, "Close");
    d = el("dialog", { class: "hsm-dlg", id: "hsm-open", "aria-labelledby": "hsm-open-h" }, el("h2", { id: "hsm-open-h" }, "Open the Hermit app as…"), list, msg, el("div", { class: "row" }, close));
    document.body.append(d); close.onclick = () => d.close(); d.addEventListener("close", () => d.remove()); d.showModal();
    try {
      const r = await fetch("api/overview", { credentials: "same-origin" }); if (!r.ok) throw new Error("Could not load organizations."); const orgs = (await r.json()).organizations || [];
      msg.className = "msg"; msg.textContent = orgs.length ? "Your use counts for that organization." : "No organizations yet. Create one in Felixa Master first.";
      for (const o of orgs) {
        const b = el("button", { type: "button", class: "opt" }, o.name);
        b.onclick = async () => {
          b.disabled = true; msg.className = "msg"; msg.textContent = "";
          try {
            const x = await fetch("api/orgs/" + encodeURIComponent(o.id) + "/open", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: "{}" });
            const j = await x.json().catch(() => ({})); if (!x.ok) throw new Error(j.error || "Something went wrong");
            window.open(j.url, "_blank", "noopener"); d.close();
          } catch (er) { msg.className = "msg err"; msg.textContent = er.message; b.disabled = false; }
        };
        list.append(b);
      }
    } catch (er) { msg.className = "msg err"; msg.textContent = er.message; }
  }
  window.hermitOpenAs = openAsDialog;                       // the Hermit app's dashboard has an Open the app as... button
  const B64 = { enc: (b) => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""), dec: (t) => Uint8Array.from(atob(t.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0)) };
  async function faceDialog() {                              // Face ID, Touch ID or Windows Hello: add this device, see the devices, remove one
    let d = document.getElementById("hsm-face"); if (d) d.remove();
    const msg = el("p", { class: "msg", role: "status", "aria-live": "polite" }), list = el("div", { class: "hsm-opts" }), close = el("button", { type: "button" }, "Close");
    const add = el("button", { class: "go", type: "button" }, "Add this device");
    d = el("dialog", { class: "hsm-dlg", id: "hsm-face", "aria-labelledby": "hsm-face-h" }, el("h2", { id: "hsm-face-h" }, "Face ID login"), el("p", {}, "Sign in with your face or fingerprint. The device checks you; Master keeps only a public key, never a picture."), list, msg, el("div", { class: "row" }, close, add));
    document.body.append(d); close.onclick = () => d.close(); d.addEventListener("close", () => d.remove()); d.showModal();
    const api = async (u, body) => { const r = await fetch(u, { method: body ? "POST" : "GET", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined }); const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || "Something went wrong"); return j; };
    const show = (keys) => { list.replaceChildren(...(keys.length ? keys.map((k) => { const b = el("button", { type: "button", class: "opt", title: "Remove this device" }, k.label + "  ·  remove"); b.onclick = async () => { try { show((await api("api/passkey/remove", { id: k.id })).keys); msg.textContent = "Removed."; } catch (e) { msg.className = "msg err"; msg.textContent = e.message; } }; return b; }) : [el("span", {}, "No device added yet.")])); };
    try { show((await api("api/passkey/list")).keys); } catch (e) { msg.className = "msg err"; msg.textContent = e.message; }
    if (!window.PublicKeyCredential) { add.disabled = true; msg.textContent = "This browser cannot use Face ID or passkeys."; }
    add.onclick = async () => {
      add.disabled = true; msg.className = "msg"; msg.textContent = "";
      try {
        const o = await api("api/passkey/register/options", {});
        let cred;
        try { cred = await navigator.credentials.create({ publicKey: { challenge: B64.dec(o.challenge), rp: o.rp, user: { id: B64.dec(o.user.id), name: o.user.name, displayName: o.user.displayName }, pubKeyCredParams: o.pubKeyCredParams, timeout: o.timeout, attestation: "none", authenticatorSelection: o.authenticatorSelection, excludeCredentials: o.excludeCredentials.map((c) => ({ type: "public-key", id: B64.dec(c.id) })) } }); }
        catch (e) {                                          // the browser's own reason, said plainly
          if (e && e.name === "InvalidStateError") { try { localStorage.setItem("hermit.face", "1"); } catch (e2) {} throw new Error("This device is already added. Next time press Sign in with Face ID."); }
          if (e && e.name === "NotAllowedError") throw new Error("Face ID was cancelled, or this device did not allow it. Check that Face ID and a passcode are on in the phone settings, then try again.");
          if (e && e.name === "SecurityError") throw new Error("This address cannot use Face ID. Open Master at www.felixahealth.com/master.");
          throw new Error("Face ID could not start on this device" + (e && e.name ? " (" + e.name + ")" : "") + ".");
        }
        const r = cred.response, ua = navigator.userAgent, label = /iPhone|iPad/.test(ua) ? "iPhone or iPad" : /Android/.test(ua) ? "Android phone" : /Mac/.test(ua) ? "Mac" : /Windows/.test(ua) ? "Windows PC" : "This device";
        const j = await api("api/passkey/register", { ticket: o.ticket, id: cred.id, clientDataJSON: B64.enc(r.clientDataJSON), attestationObject: B64.enc(r.attestationObject), label });
        try { localStorage.setItem("hermit.face", "1"); } catch (e) {}
        show(j.keys); msg.className = "msg ok"; msg.textContent = "Done. Next time press Sign in with Face ID.";
      } catch (e) { msg.className = "msg err"; msg.textContent = e.message; }
      add.disabled = false;
    };
  }
  function suggestFace() {                                  // after a password sign-in: offer Face ID once, on a device that can do it and has none yet
    try {
      if (!window.PublicKeyCredential || localStorage.getItem("hermit.face") === "1") return;
      const until = Number(localStorage.getItem("hermit.face.later") || 0); if (Date.now() < until) return;
    } catch (e) { return; }
    fetch("api/passkey/available", { credentials: "same-origin" }).then((r) => r.json()).then(async (j) => {
      if (!j.enabled) return;
      try {                                                   // this device already has a key: say nothing and never ask again
        const ua = navigator.userAgent, mine = /iPhone|iPad/.test(ua) ? "iPhone or iPad" : /Android/.test(ua) ? "Android phone" : /Mac/.test(ua) ? "Mac" : /Windows/.test(ua) ? "Windows PC" : "This device";
        const have = await (await fetch("api/passkey/list", { credentials: "same-origin" })).json();
        if ((have.keys || []).some((k) => k.label === mine) && PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable && await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable()) { localStorage.setItem("hermit.face", "1"); return; }
      } catch (e) { /* ask as before */ }
      const box = el("div", { class: "hsm-suggest", role: "status" }, el("b", {}, "Sign in with your face or fingerprint"), el("span", {}, "No password next time."),
        el("div", { class: "row" }, el("button", { type: "button", class: "later" }, "Not now"), el("button", { type: "button", class: "go" }, "Set up")));
      box.querySelector(".go").onclick = () => { box.remove(); faceDialog(); };
      box.querySelector(".later").onclick = () => { try { localStorage.setItem("hermit.face.later", String(Date.now() + 7 * 864e5)); } catch (e) {} box.remove(); };
      document.body.append(box);
    }).catch(() => {});
  }
  const buildNow = async () => { try { const r = await fetch("healthz", { cache: "no-store", credentials: "same-origin" }); return r.ok ? ((await r.json()).build || "") : null; } catch (e) { return null; } };
  const loadedBuild = buildNow();      // the mark of the pages this screen was opened with
  /* a screen kept open on a phone (or an installed app) shows the pages it was opened with: when it comes back to the front or every few minutes it asks the server for the mark, and loads the new pages when the mark changed. A field being typed in is never lost: the screen then says an update is ready. */
  let seenNew = false;
  async function autoUpdate() {
    if (seenNew || document.hidden) return;
    const then = await loadedBuild, now = await buildNow();
    if (!then || now === null || now === then) return;
    seenNew = true;
    const a = document.activeElement;
    if (a && /^(input|textarea|select)$/i.test(a.tagName)) {
      const b = el("button", { class: "hsm-upd", type: "button" }, "Update ready: tap to load"); b.addEventListener("click", () => location.reload()); document.body.append(b);
    } else location.reload();
  }
  document.addEventListener("visibilitychange", autoUpdate); window.addEventListener("pageshow", autoUpdate); window.addEventListener("focus", autoUpdate); setInterval(autoUpdate, 5 * 60 * 1000);
  async function checkUpdate(b) {      // the row itself tells the answer, then returns to its name
    if (b.disabled) return;
    const tx = b.querySelector(".tx"), name = tx.textContent; b.disabled = true; tx.textContent = "Checking\u2026";
    const then = await loadedBuild, now = await buildNow();
    if (now !== null && then && now === then) tx.textContent = "Up to date";
    else if (now === null) tx.textContent = "No connection";
    else { tx.textContent = "Updating\u2026"; location.reload(); return; }
    setTimeout(() => { tx.textContent = name; b.disabled = false; }, 2500);
  }

  /* ---- a small x and a swipe to the left remove a row: the row itself asks once, then the removal runs ---- */
  const X_PATH = "M6 6l12 12M18 6L6 18";
  function rowX(row, name, run) {
    if (!row || row.querySelector(":scope > .rdx")) return;
    row.classList.add("rd"); row.style.touchAction = "pan-y";
    const x = el("button", { class: "rdx", type: "button", title: "Remove", "aria-label": "Remove " + name }, svg(X_PATH));
    row.append(x);
    let strip = null, timer = 0, suppress = 0;
    const close = () => { clearTimeout(timer); if (strip) { strip.remove(); strip = null; } row.classList.remove("rd-ask"); };
    const ask = () => {
      if (strip) return;
      const yes = el("button", { class: "rd-yes", type: "button" }, "Remove"), no = el("button", { class: "rd-no", type: "button" }, "Cancel");
      strip = el("div", { class: "rd-strip", role: "alertdialog", "aria-label": "Remove " + name }, el("span", { class: "rd-q" }, "Remove " + name + "?"), yes, no);
      row.classList.add("rd-ask"); row.append(strip); yes.focus({ preventScroll: true });
      timer = setTimeout(close, 8000);
      strip.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); });
      no.addEventListener("click", close);
      yes.addEventListener("click", async () => {
        yes.disabled = no.disabled = true; clearTimeout(timer); yes.textContent = "Removing\u2026";
        try { await run(); } catch (e) { yes.textContent = "Could not remove"; setTimeout(close, 2200); }
      });
    };
    x.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); ask(); });
    row.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
    row.addEventListener("dragstart", (e) => e.preventDefault());      // a mouse drag on a link would otherwise carry the link away instead of swiping
    document.addEventListener("pointerdown", (e) => { if (strip && !row.contains(e.target)) close(); });
    let sx = 0, sy = 0, dx = 0, on = false, live = false;
    row.addEventListener("pointerdown", (e) => { if (e.target.closest(".rd-strip,.rdx") || (e.pointerType === "mouse" && e.button !== 0)) return; sx = e.clientX; sy = e.clientY; dx = 0; on = true; live = false; });
    row.addEventListener("pointermove", (e) => {
      if (!on) return; dx = e.clientX - sx; const dy = e.clientY - sy;
      if (!live && Math.abs(dx) > 10 && Math.abs(dx) > Math.abs(dy) * 1.5) live = true;
      if (live) { row.style.transition = "none"; row.style.transform = "translateX(" + Math.max(-90, Math.min(0, dx)) + "px)"; }
    });
    const end = () => {
      if (!on) return; on = false; row.style.transition = ""; row.style.transform = "";
      if (live && dx < -56) { suppress = Date.now() + 500; ask(); } else if (live) suppress = Date.now() + 500;
      live = false;
    };
    row.addEventListener("pointerup", end); row.addEventListener("pointercancel", end);
    row.addEventListener("click", (e) => { if (Date.now() < suppress && !e.target.closest(".rd-strip")) { e.preventDefault(); e.stopPropagation(); } }, true);      // the tap that ends a swipe is not a click on the link
  }
  window.FelixaRowX = rowX;
  /* the pages opened from the dashboard carry one arrow in the header: it goes back to the page you came from */
  (() => {
    const file = (location.pathname.split("/").pop() || "index.html");
    if (!["licences.html", "subscriptions.html", "appdocs.html", "keys.html", "organization.html", "unlock.html"].includes(file)) return;
    const put = () => {
      const hd = document.querySelector("body > header"); if (!hd || hd.querySelector(".hback")) return;
      const a = document.createElement("a"); a.className = "hback"; a.href = "./#access"; a.title = "Back"; a.setAttribute("aria-label", "Back");
      a.innerHTML = '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>';
      a.addEventListener("click", (e) => { let same = false; try { same = !!document.referrer && new URL(document.referrer).origin === location.origin; } catch (er) { /* none */ } if (history.length > 1 && same) { e.preventDefault(); history.back(); } });
      hd.prepend(a);
    };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", put); else put();
  })();
  /* the pages opened from the dashboard carry the same top menu: Overview, Access, Organizations, Engine, Billing and Keys */
  function ownerTabs(owner) {
    const file = (location.pathname.split("/").pop() || "index.html");
    if (!owner || !["licences.html", "subscriptions.html", "appdocs.html", "keys.html", "organization.html"].includes(file) || document.querySelector(".hsm-tabs, #ptabs")) return;
    const nav = document.createElement("nav"); nav.className = "hsm-tabs"; nav.setAttribute("aria-label", "Master");
    for (const [t, h] of [["Overview", "./#master"], ["Access", "./#access"], ["Readers", "./#engine"], ["Billing", "./#money"], ["Keys", "keys.html"]]) { const a = document.createElement("a"); a.href = h; a.textContent = t; if (h === file) a.setAttribute("aria-current", "page"); nav.append(a); }
    const hd = document.querySelector("body > header"); if (hd) hd.after(nav); else document.body.prepend(nav);
  }
  async function signOut() {
    try { await fetch("api/logout", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: "{}" }); } catch (e) { /* the sign-in page follows anyway */ }
    location.href = "login.html";
  }

  /* ---- the organizations of the menu, the sections of the Master page, and the Jump palette ---- */
  const get = async (u) => { const r = await fetch(u, { credentials: "same-origin" }); if (!r.ok) throw new Error(String(r.status)); return r.json(); };
  async function orgList() {
    try { const d = await get("api/license/admin/overview"); return d.orgs.filter((o) => !o.removed).map((o) => ({ id: o.org_id, name: o.org_name, state: o.state, rm: !o.owner_org, personal: o.plan === "VIP" || !!(o.profile && o.profile.plan === "personal") })); }
    catch (e) { /* the licence layer is off: the plain overview has the organizations */ }
    const d = await get("api/overview");
    return (d.organizations || []).map((o) => ({ id: o.id, name: o.name, state: String(o.status || "").toLowerCase() }));
  }
  const dotClass = (st) => /active|paid/.test(st) ? "ok" : /trial/.test(st) ? "trial" : /pause|suspend|locked|ended|overdue/.test(st) ? "warn" : "";
  async function fillOrgs() {
    const slots = [...menu.querySelectorAll(".hsm-orgslot")]; if (!slots.length) return;
    let all = []; try { all = await orgList(); } catch (e) { slots.forEach((sl) => sl.replaceChildren(el("span", { class: "hsm-note" }, "Could not load the list."))); return; }
    all.sort((a, b) => a.name.localeCompare(b.name));
    for (const slot of slots) {
      const g = slot.dataset.for, orgs = all.filter((o) => !!o.personal === (g === "people")), what = g === "people" ? "user" : "organization";
      const sub = slot.parentElement, rows = orgs.map((o) => el("li", { class: "hsm-org", "data-name": o.name.toLowerCase() }, el("a", { class: "hsm-i", href: "organization.html?org=" + encodeURIComponent(o.id), "data-k": "org:" + o.id, title: o.name + (o.state ? " (" + o.state + ")" : "") }, el("i", { class: "hsm-dot " + dotClass(o.state), "aria-hidden": "true" }), el("span", { class: "tx" }, o.name))));
      slot.remove(); const hb = menu.querySelector('li[data-g="' + g + '"] > button.hsm-i .tx'); if (hb) hb.after(el("span", { class: "hsm-count" }, String(orgs.length)));
      if (!orgs.length) { sub.append(el("li", {}, el("span", { class: "hsm-note" }, g === "people" ? "Nobody yet." : "No organizations yet."))); continue; }
      if (orgs.length > 7) {                                 // many entries: a field narrows the list as you type
        const find = el("input", { class: "hsm-find", type: "search", placeholder: "Find a " + what, "aria-label": "Find a " + what, autocomplete: "off" });
        find.addEventListener("input", () => { const q = find.value.trim().toLowerCase(); rows.forEach((r) => { r.hidden = !!q && !r.dataset.name.includes(q); }); });
        sub.append(el("li", { class: "hsm-findrow" }, find));
      }
      sub.append(...rows);
      rows.forEach((r, k) => { const o = orgs[k]; if (o.rm) rowX(r, o.name, () => removeOrg(o.id, o.name)); });
    }
    mark();
  }
  async function removeOrg(id, name) {
    const r = await fetch("api/license/admin/remove-org", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ org_id: id, confirm_name: name }) });
    if (!r.ok) throw new Error(String(r.status));
    if (new URLSearchParams(location.search).get("org") === id) { location.href = "./"; return; }      // the folder of a removed organization closes
    window.dispatchEvent(new CustomEvent("felixa-org-removed", { detail: { id } }));
  }
  window.addEventListener("felixa-org-removed", (e) => {      // the menu forgets the organization at once, wherever it was removed
    if (!menu) return; const a = menu.querySelector('a[data-k="org:' + e.detail.id + '"]'); const li = a && a.closest("li.hsm-org"); if (li) li.remove();
    menu.querySelectorAll('li[data-g="orgs"],li[data-g="people"]').forEach((g) => { const c = g.querySelector(".hsm-count"); if (c) c.textContent = String(g.querySelectorAll("li.hsm-org").length); });
  });

  const TAB_LABELS = [["master", "Overview"], ["access", "Manage Access"], ["engine", "Readers"], ["models", "Trained models"], ["money", "Billing"]];      // the tabs of the Master page, for the Jump window on the other pages

  const owner = () => !!(me && (me.is_owner || me.owner));
  function items() {                                         // everything the Jump palette can open: the rows of the menu
    const out = [];
    menu.querySelectorAll("a.hsm-i, button[data-act]").forEach((n) => {
      if (n.closest(".hsm-jumpwrap")) return;
      const label = (n.querySelector(".tx") || n).textContent.trim(), grp = n.closest("li[data-g]"), gl = grp ? (grp.querySelector(":scope > button.hsm-i .tx, :scope > a.hsm-i .tx") || {}).textContent : "";
      out.push({ label, group: n.closest("ul.hsm-sub") && gl && gl.trim() !== label ? gl.trim() : "", node: n });
    });
    if (owner()) TAB_LABELS.forEach(([id, label]) => out.push({ label, group: "Master", url: "./#" + id }));      // the tabs of the Master page
    menu.querySelectorAll("li[data-g] > button.hsm-i[data-home]").forEach((n) => out.push({ label: n.querySelector(".tx").textContent.trim(), group: "Home", node: n, home: true }));
    return out;
  }
  function jump() {
    let d = document.getElementById("hsm-jump"); if (d) { d.showModal(); return; }
    const input = el("input", { type: "search", class: "hsm-jq", placeholder: "Jump to a page, an organization or an action", "aria-label": "Jump to", autocomplete: "off", role: "combobox", "aria-expanded": "true", "aria-controls": "hsm-jl" });
    const list = el("ul", { class: "hsm-jl", id: "hsm-jl", role: "listbox" });
    d = el("dialog", { class: "hsm-dlg hsm-jd", id: "hsm-jump", "aria-label": "Jump to" }, input, list, el("p", { class: "hsm-jh" }, "Enter opens \u00b7 \u2191 \u2193 choose \u00b7 Esc closes"));
    document.body.append(d);
    let all = [], shown = [], at = 0;
    const draw = () => {
      const q = input.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
      shown = all.filter((it) => q.every((w) => (it.label + " " + it.group).toLowerCase().includes(w))).slice(0, 40); at = Math.min(at, Math.max(0, shown.length - 1));
      list.replaceChildren(...(shown.length ? shown.map((it, i) => { const li = el("li", { role: "option", "aria-selected": String(i === at), class: i === at ? "on" : "" }, el("b", {}, it.label), it.group ? el("span", {}, it.group) : ""); li.addEventListener("mousedown", (e) => { e.preventDefault(); go(it); }); return li; }) : [el("li", { class: "none" }, "Nothing matches.")]));
      const on = list.querySelector(".on"); if (on) on.scrollIntoView({ block: "nearest" });
    };
    const go = (it) => {
      d.close(); const n = it.node; if (it.url) { location.href = it.url; return; }
      if (n.tagName === "A") { if (n.getAttribute("href").startsWith("./#") && location.pathname.replace(/^.*\//, "").replace(/^index\.html$/, "") === "") { location.hash = n.getAttribute("href").slice(2); } else n.click(); }
      else if (it.home) { const h = n.dataset.home; if (h) location.href = h; }
      else n.click();
    };
    input.addEventListener("input", () => { at = 0; draw(); });
    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { e.preventDefault(); at = Math.min(shown.length - 1, at + 1); draw(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); at = Math.max(0, at - 1); draw(); }
      else if (e.key === "Enter") { e.preventDefault(); if (shown[at]) go(shown[at]); }
    });
    d.addEventListener("close", () => { input.value = ""; });
    d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
    d._open = () => { all = items(); at = 0; input.value = ""; draw(); d.showModal(); input.focus(); };
    d._open();
  }
  const openJump = () => { const d = document.getElementById("hsm-jump"); if (d && d._open) d._open(); else jump(); };

  function wire() {
    menu.addEventListener("click", (e) => {
      const b = e.target.closest("button,a"); if (!b || !menu.contains(b)) return;
      if (b.classList.contains("hsm-fold")) { setFolded(!root.classList.contains("hsm-folded")); return; }
      if (b.classList.contains("hsm-jump")) { if (mobile()) openDrawer(false); openJump(); return; }
      if (b.dataset.act === "neworg") { if (mobile()) openDrawer(false); const ob = document.getElementById("orgs-btn"); if (ob) { if (ob.getAttribute("aria-expanded") !== "true") ob.click(); setTimeout(() => { const nb = document.querySelector(".orgs-newbtn"); if (nb && nb.getAttribute("aria-expanded") !== "true") nb.click(); }, 80); } else location.href = "./"; return; }
      if (b.dataset.act === "newuser") { if (mobile()) openDrawer(false); userDialog(); return; }
      if (b.dataset.act === "pw") { if (mobile()) openDrawer(false); passwordDialog(); return; }
      if (b.dataset.act === "mcode") { if (mobile()) openDrawer(false); codeDialog(); return; }
      if (b.dataset.act === "face") { if (mobile()) openDrawer(false); faceDialog(); return; }
      if (b.dataset.act === "theme") { window.mxTheme.toggle(); return; }
      if (b.dataset.act === "upd") { checkUpdate(b); return; }
      if (b.dataset.act === "out") { signOut(); return; }
      if (b.matches("button.hsm-i[aria-controls]")) {
        if (root.classList.contains("hsm-folded") && !mobile()) { setFolded(false); setGroup(b, true); saveGroups(); return; }
        if (b.dataset.home && !e.target.closest(".chev")) {                                       // the Master and Training Lab rows open their home page; only the small arrow folds the list
          const id0 = b.dataset.g;
          const h = here(), atHome = id0 === "lab" ? h.page === "lab" && (h.hash === "" || h.hash === "overview") : h.page === "master" && (h.hash === "" || h.hash === "master");
          setGroup(b, true); saveGroups(); if (mobile()) openDrawer(false);
          if (!atHome) location.href = b.dataset.home;
          return;
        }
        setGroup(b, b.getAttribute("aria-expanded") !== "true"); saveGroups(); return;
      }
      if (b.tagName === "A" && mobile()) openDrawer(false);
    });
    document.addEventListener("keydown", (e) => {
      if (!root.classList.contains("hsm-open")) return;
      if (e.key === "Escape") { openDrawer(false); return; }
      if (e.key === "Tab") {                                                                      // keep the focus inside the open drawer
        const f = [...menu.querySelectorAll("a[href],button:not([disabled]):not(.hsm-fold)")].filter((n) => n.offsetParent !== null); if (!f.length) return;
        const a = f[0], z = f[f.length - 1];
        if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
      }
    });
    document.addEventListener("keydown", (e) => {
      const t = e.target, typing = t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable);
      if ((e.key === "k" || e.key === "K") && (e.ctrlKey || e.metaKey)) { e.preventDefault(); openJump(); }
      else if (e.key === "/" && !typing && !e.ctrlKey && !e.metaKey && !e.altKey && menu.querySelector(".hsm-jump")) { e.preventDefault(); openJump(); }
    });
    window.addEventListener("hashchange", mark); window.addEventListener("hermit:route", mark);
    window.matchMedia("(max-width: 800px)").addEventListener("change", () => openDrawer(false));
  }

  async function start() {
    if (document.body.classList.contains("auth") || document.getElementById("hsm")) return;
    try { const r = await fetch("api/me", { credentials: "same-origin" }); if (!r.ok) return; me = await r.json(); } catch (e) { return; }                    // not signed in: no menu
    document.body.classList.add("hasmenu");
    if (store.get(KEY) === "folded") root.classList.add("hsm-folded");
    menu = build();
    const burger = el("button", { class: "hsm-burger", id: "hsm-burger", type: "button", "aria-label": "Open the menu", "aria-expanded": "false", "aria-controls": "hsm" }, svg(ICON.burger));
    const back = el("div", { class: "hsm-back" }); back.addEventListener("click", () => openDrawer(false));
    burger.addEventListener("click", () => openDrawer(true));
    const skip = document.querySelector("a.skip"); if (skip) skip.after(back, burger, menu); else document.body.prepend(back, burger, menu);      // the menu comes first in the tab order, after the skip link
    const f = root.classList.contains("hsm-folded"); const fb = menu.querySelector(".hsm-fold"); fb.setAttribute("aria-expanded", String(!f)); if (f) { fb.setAttribute("aria-label", "Unfold the menu"); fb.title = "Unfold the menu"; }
    wire(); mark(); suggestFace();
    fillOrgs(); ownerTabs(owner);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();

/* One line, never cut: a short text that does not fit its place on one line gets a smaller type until it does. */
(() => {
  "use strict";
  const SKIP = "[data-lines] *,script,style,svg,select,option,input,textarea,pre,code,table *:not(td):not(th),.hsm-menu *,.mx-ft small";
  let busy = false, timer = 0;
  const scrolls = (e) => { const o = getComputedStyle(e).overflowX; return o === "auto" || o === "scroll"; };
  const lines = (e) => { const r = document.createRange(); r.selectNodeContents(e); return new Set([...r.getClientRects()].filter((q) => q.width > 0).map((q) => Math.round(q.top / 4))).size; };
  const textW = (e) => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect().width; };
  const flat = (e) => [...e.children].every((c) => !c.children.length && /^(B|I|EM|STRONG|SPAN|SMALL|A|U)$/.test(c.tagName) && getComputedStyle(c).display === "inline");
  function over(e) {
    let k = 1; const tw = textW(e), cs = getComputedStyle(e), box = e.clientWidth - (parseFloat(cs.paddingLeft) || 0) - (parseFloat(cs.paddingRight) || 0);
    if (box > 0 && tw > box - 0.5 && cs.display !== "inline") k = Math.min(k, (box - 1) / tw);
    for (let p = e.parentElement, n = 0; p && p !== document.body && n < 3; p = p.parentElement, n++) { if (scrolls(p)) break; if (p.scrollWidth > p.clientWidth + 1) k = Math.min(k, p.clientWidth / p.scrollWidth); }
    return k;
  }
  function fit(e) {
    if (e.dataset.fs) { e.style.fontSize = ""; e.style.whiteSpace = ""; e.style.minWidth = ""; delete e.dataset.fs; }
    const cs0 = getComputedStyle(e); const clip = cs0.overflowX !== "visible" && e.scrollWidth > e.clientWidth + 1;
    const spill = cs0.display !== "inline" && e.clientWidth > 0 && textW(e) > e.clientWidth - (parseFloat(cs0.paddingLeft) || 0) - (parseFloat(cs0.paddingRight) || 0) + 1;
    if (lines(e) < 2 && !clip && !spill) return;
    e.style.whiteSpace = "nowrap"; e.style.minWidth = "0"; e.dataset.fs = "1";
    let size = parseFloat(getComputedStyle(e).fontSize) || 14;
    for (let i = 0; i < 4; i++) { const k = over(e); if (k >= 1) break; size = Math.max(9, size * k * 0.98); e.style.fontSize = size + "px"; if (size <= 9) break; }
  }
  function run() {
    busy = true;
    try {
      const all = document.body.querySelectorAll("*");
      for (const e of all) {
        if (!flat(e) || !e.textContent.trim() || e.textContent.length > 90 || e.matches(SKIP) || e.closest(".hsm-menu")) continue;
        if (!e.getClientRects().length) continue;
        fit(e);
      }
    } finally { busy = false; }
  }
  const later = () => { if (busy) return; clearTimeout(timer); timer = setTimeout(run, 90); };
  const start = () => { new MutationObserver(later).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ["hidden", "class"] }); addEventListener("resize", later); if (document.fonts && document.fonts.ready) document.fonts.ready.then(later); later(); };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
