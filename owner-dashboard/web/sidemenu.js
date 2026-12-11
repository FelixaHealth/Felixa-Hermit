/* The side menu of the owner screens: Hermit Master, Training Lab (Home, Play, Rate chats, and for the owner Chats and raters and Results), Settings (Change password, Sign out).
   One script for both pages. It folds to icons (the choice is kept in this browser) and on a phone it is a drawer behind a Menu button.
   What it shows comes from /api/me: the owner sees Hermit Master and the Training Lab, a rater sees only the Training Lab, anyone else sees the dashboard.
   Nothing here changes what a person is allowed to do: the server still decides every request. */
(() => {
  "use strict";
  const KEY = "hermit.menu", GKEY = "hermit.menu.groups", root = document.documentElement;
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
    ghost: "M5 21V11a7 7 0 0 1 14 0v10l-3-2-2 2-2-2-2 2-2-2zM9.5 11h.01M14.5 11h.01",
  };
  const here = () => { const p = location.pathname.replace(/^.*\//, "").replace(/^index\.html$/, ""); return { page: p === "teach.html" ? "lab" : p === "" ? "master" : "", hash: location.hash.slice(1) }; };

  let me = null, menu, groupsOpen = {};
  try { groupsOpen = JSON.parse(store.get(GKEY) || "{}") || {}; } catch (e) { groupsOpen = {}; }

  function build() {
    const owner = !!(me && (me.is_owner || me.owner)), teacher = !!(me && me.teacher);
    const groups = [];
    if (owner) groups.push({ k: "master", label: "Master", icon: "master-dial.png", href: "./", home: "./#master", items: [["engine", "Engine", "./#engine", ICON.chip], ["models", "Trained models", "./#models", ICON.chip]] });
    else groups.push({ k: "master", label: "Dashboard", icon: ICON.master, href: "./", items: [] });
    if (owner) groups.push({ k: "hermit", label: "Hermit", icon: "hermit-emblem.png", href: "./#app-hermit", items: [] }, { k: "phantom", label: "Felixa Phantom", icon: "phantom-icon.png", href: "./#app-phantom", items: [] });      // each customer app sits at the same level as the Training Lab; Hermit opens as an organization, Felixa Phantom is not online yet
    if (owner) groups.push({ k: "keys", label: "Keys", icon: ICON.key, href: "keys.html", items: [] });
    if (owner && me && me.license) groups.push({ k: "licences", label: "Manage Access", icon: ICON.people, href: "licences.html", items: [] });
    if (owner && me && me.license) groups.push({ k: "subscriptions", label: "Subscriptions", icon: ICON.mail, href: "subscriptions.html", items: [] });
    if (owner) groups.push({ k: "appdocs", label: "App documentation", icon: ICON.apps, href: "appdocs.html", items: [] });
    if (owner) groups.push({ k: "lab", label: "Training Lab", icon: "icons/teach-192.png", href: "teach.html", home: "teach.html#overview", items: [["play", "Play", "teach.html#play", ICON.play], ["rate", "Rate chats", "teach.html#rate", ICON.rate], ["data", "Chats and raters", "teach.html#data", ICON.people], ["dashboard", "Results", "teach.html#dashboard", ICON.bars]] });
    else if (teacher) groups.push({ k: "lab", label: "Training Lab", icon: "icons/teach-192.png", href: "teach.html", home: "teach.html#overview", items: [["play", "Play", "teach.html#play", ICON.play], ["rate", "Rate chats", "teach.html#rate", ICON.rate]] });
    if (!owner && !(me && me.orgs && me.orgs.length) && teacher) groups.shift();      // a rater who has no organization sees only the Training Lab

    const aside = el("aside", { class: "hsm", id: "hsm", "aria-label": "Side menu" });
    const fold = el("button", { class: "hsm-fold", type: "button", "aria-expanded": "true", "aria-controls": "hsm-nav", "aria-label": "Fold the menu", title: "Fold the menu" }, svg(ICON.fold));
    aside.append(el("div", { class: "hsm-top" }, (here().page === "lab" ? el("img", { src: "icons/teach-192.png", alt: "", width: "38", height: "38", class: "hsm-logo round" }) : el("img", { src: "master-dial.png", alt: "", width: "38", height: "38", class: "hsm-logo round" })), el("span", { class: "hsm-brand" }, el("small", {}, "Felixa"), el("b", {}, here().page === "lab" ? "Training Lab" : "Master")), fold));

    const ul = el("ul", {}), nav = el("nav", { class: "hsm-nav", id: "hsm-nav", "aria-label": "Main" }, ul);
    const mkGroup = (id, label, icon, items, href, home) => {
      const li = el("li", { "data-g": id });
      if (!items.length && href) { li.append(el("a", { class: "hsm-i", href, "data-k": id, title: label }, ico(icon, "ic"), el("span", { class: "tx" }, label))); ul.append(li); return; }
      const sid = "hsm-g-" + id, open = groupsOpen[id] === true;
      const b = el("button", { class: "hsm-i", type: "button", "aria-expanded": String(open), "aria-controls": sid, title: label, "data-g": id, "data-home": home || false }, ico(icon, "ic"), el("span", { class: "tx" }, label), svg(ICON.chev, "chev"));
      const sub = el("ul", { class: "hsm-sub", id: sid }); if (!open) sub.hidden = true;
      for (const it of items) {
        if (it.act) sub.append(el("li", {}, el("button", { class: "hsm-i", type: "button", "data-act": it.act }, svg(it.icon, "ic"), el("span", { class: "tx" }, it.label))));
        else sub.append(el("li", {}, el("a", { class: "hsm-i", href: it[2], "data-k": id + ":" + it[0] }, it[3] ? ico(it[3], "ic") : "", el("span", { class: "tx" }, it[1]))));
      }
      li.append(b, sub); ul.append(li);
    };
    for (const g of groups) mkGroup(g.k, g.label, g.icon, g.items, g.href, g.home);
    mkGroup("settings", "Settings", ICON.gear, [{ act: "face", icon: ICON.key, label: "Face ID login" }, { act: "pw", icon: ICON.key, label: "Change password" }, { act: "out", icon: ICON.out, label: "Sign out" }]);
    aside.append(nav);
    if (me && me.email) aside.append(el("div", { class: "hsm-who", title: me.email }, me.email));
    return aside;
  }

  function mark() {
    const h = here();
    menu.querySelectorAll("[aria-current]").forEach((n) => n.removeAttribute("aria-current"));
    menu.querySelectorAll(".here").forEach((n) => n.classList.remove("here"));
    const RESULTS = ["dashboard", "accuracy", "marks", "models", "study"];
    const want = h.page === "master" && h.hash.startsWith("app-") ? h.hash.slice(4) : h.page === "lab" ? (RESULTS.includes(h.hash) ? "lab:dashboard" : h.hash === "play" ? "lab:play" : h.hash === "rate" ? "lab:rate" : h.hash === "data" ? "lab:data" : "lab:overview")
      : h.page === "master" ? "master:" + (["engine", "models"].includes(h.hash) ? h.hash : "master") : "";
    let a = want && menu.querySelector(`a[data-k="${want}"]`);
    if (!a && want === "master:master") { const gb = menu.querySelector('li[data-g="master"] > button.hsm-i'); if (gb) { gb.classList.add("here"); gb.setAttribute("aria-current", "page"); } }      // Master home: the header is the item
    if (!a && h.page === "lab" && want === "lab:overview") { const gb = menu.querySelector('li[data-g="lab"] > button.hsm-i'); if (gb) { gb.classList.add("here"); gb.setAttribute("aria-current", "page"); } }      // Training Lab home: the header is the item
    if (!a && h.page === "lab" && !(menu.querySelector('li[data-g="lab"] > button.hsm-i.here'))) { const gb = menu.querySelector('li[data-g="lab"] > button.hsm-i'); if (gb) { gb.classList.add("here"); gb.setAttribute("aria-current", "page"); } }      // a rater has no Results or Chats and raters: those routes open Home
    if (!a && h.page) a = menu.querySelector(`a[data-k="${h.page}"]`);
    if (a) { a.setAttribute("aria-current", "page"); const g = a.closest("li[data-g]"); const gb = g && g.parentElement.closest("li[data-g]"); const grp = gb || g; if (grp) { const b = grp.querySelector(":scope > button.hsm-i"); if (b) b.classList.add("here"); if (b && !(b.getAttribute("aria-expanded") === "true") && groupsOpen[b.dataset.g] === undefined) setGroup(b, true); } }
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
  async function openAsDialog() {                          // "Open as...": pick an organization; the Hermit app opens in a new tab signed in as it (an owner preview, counted for that organization)
    let d = document.getElementById("hsm-open"); if (d) d.remove();
    const msg = el("p", { class: "msg hk-busy", role: "status", "aria-live": "polite" }, "Loading organizations…"), list = el("div", { class: "hsm-opts" });
    const close = el("button", { type: "button" }, "Close");
    d = el("dialog", { class: "hsm-dlg", id: "hsm-open", "aria-labelledby": "hsm-open-h" }, el("h2", { id: "hsm-open-h" }, "Open the Hermit app as…"), list, msg, el("div", { class: "row" }, close));
    document.body.append(d); close.onclick = () => d.close(); d.addEventListener("close", () => d.remove()); d.showModal();
    try {
      const r = await fetch("api/overview", { credentials: "same-origin" }); if (!r.ok) throw new Error("Could not load organizations."); const orgs = (await r.json()).organizations || [];
      msg.className = "msg"; msg.textContent = orgs.length ? "Your use counts for that organization." : "No organizations yet. Create one in Hermit Master first.";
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
        catch (e) { throw new Error("Face ID was cancelled or is not set up on this device."); }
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
    fetch("api/passkey/available", { credentials: "same-origin" }).then((r) => r.json()).then((j) => {
      if (!j.enabled) return;
      const box = el("div", { class: "hsm-suggest", role: "status" }, el("b", {}, "Sign in with your face or fingerprint"), el("span", {}, "No password next time."),
        el("div", { class: "row" }, el("button", { type: "button", class: "later" }, "Not now"), el("button", { type: "button", class: "go" }, "Set up")));
      box.querySelector(".go").onclick = () => { box.remove(); faceDialog(); };
      box.querySelector(".later").onclick = () => { try { localStorage.setItem("hermit.face.later", String(Date.now() + 7 * 864e5)); } catch (e) {} box.remove(); };
      document.body.append(box);
    }).catch(() => {});
  }
  async function signOut() {
    try { await fetch("api/logout", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: "{}" }); } catch (e) { /* the sign-in page follows anyway */ }
    location.href = "login.html";
  }

  function wire() {
    menu.addEventListener("click", (e) => {
      const b = e.target.closest("button,a"); if (!b || !menu.contains(b)) return;
      if (b.classList.contains("hsm-fold")) { setFolded(!root.classList.contains("hsm-folded")); return; }
      if (b.dataset.act === "pw") { if (mobile()) openDrawer(false); passwordDialog(); return; }
      if (b.dataset.act === "face") { if (mobile()) openDrawer(false); faceDialog(); return; }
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
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
