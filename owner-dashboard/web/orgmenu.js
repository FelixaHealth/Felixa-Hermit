/* The Organizations button of the top bar (owner only): a list of every organization; each opens its folder (organization.html).
   Loaded by the Master home and by the organization page. Reads the licence overview when the licence layer is on, else the plain overview. */
(() => {
  "use strict";
  const hdr = document.querySelector("header");
  if (!hdr || document.getElementById("orgs-btn")) return;
  const el = (tag, attrs, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) { if (v === false || v == null) continue; if (k === "class") n.className = v; else n.setAttribute(k, v === true ? "" : v); }
    for (const c of kids) n.append(c && c.nodeType ? c : document.createTextNode(c == null ? "" : c));
    return n;
  };
  const get = async (p) => { const r = await fetch(p, { credentials: "same-origin" }); if (!r.ok) throw new Error(String(r.status)); return r.json(); };

  async function list() {
    try { const d = await get("api/license/admin/overview"); return d.orgs.filter((o) => !o.removed && o.plan !== "VIP" && !(o.profile && o.profile.plan === "personal")).map((o) => ({ id: o.org_id, name: o.org_name, state: o.state, product: o.product })); }      // people are listed under Personal
    catch (e) { /* the licence layer is off: the plain overview has the organizations */ }
    const d = await get("api/overview");
    return (d.organizations || []).map((o) => ({ id: o.id, name: o.name, state: String(o.status || "").toLowerCase(), product: "" }));
  }

  async function start() {
    let me; try { me = await get("api/me"); } catch (e) { return; }
    if (!me || !(me.is_owner || me.owner)) return;
    const btn = el("button", { type: "button", class: "orgs-btn", id: "orgs-btn", "aria-haspopup": "true", "aria-expanded": "false", "aria-controls": "orgs-pop" }, "Organizations", el("span", { class: "orgs-caret", "aria-hidden": "true" }, "▾"));
    const find = el("input", { type: "search", class: "orgs-find", placeholder: "Find an organization", "aria-label": "Find an organization", autocomplete: "off" });
    const ul = el("ul", { class: "orgs-list", role: "menu" });
    const pop = el("div", { class: "orgs-pop", id: "orgs-pop", hidden: true });
    /* New organization: made here, then its folder opens for the set-up (products, time and volume, engine, keys, payments) */
    const nname = el("input", { type: "text", maxlength: "80", placeholder: "Organization name", "aria-label": "Organization name", class: "orgs-find", autocomplete: "off" });
    const nreg = el("select", { "aria-label": "Region", class: "orgs-sel" }, el("option", { value: "US" }, "US"), el("option", { value: "EU" }, "EU"));
    const nst = el("select", { "aria-label": "Status", class: "orgs-sel" }, el("option", { value: "Trial" }, "Trial, 14 days"), el("option", { value: "Active" }, "Active"));
    const nmsg = el("p", { class: "orgs-msg", role: "status", "aria-live": "polite" });
    const ngo = el("button", { type: "button", class: "orgs-go" }, "Create and set up");
    const nform = el("div", { class: "orgs-new", hidden: true }, nname, el("div", { class: "orgs-row" }, nreg, nst), ngo, nmsg);
    const nbtn = el("button", { type: "button", class: "orgs-newbtn", "aria-expanded": "false" }, "+ New organization");
    nbtn.addEventListener("click", () => { nform.hidden = !nform.hidden; nbtn.setAttribute("aria-expanded", String(!nform.hidden)); if (!nform.hidden) nname.focus(); });
    ngo.addEventListener("click", async () => {
      const name = nname.value.trim(); if (!name) { nmsg.textContent = "Give the organization a name."; nname.focus(); return; }
      ngo.disabled = true; nmsg.textContent = "Creating\u2026";
      try {
        const r = await fetch("api/orgs", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name, region: nreg.value, status: nst.value }) });
        const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || "Could not create it");
        location.href = "organization.html?org=" + encodeURIComponent(d.id) + "#products";
      } catch (e) { nmsg.textContent = e.message; ngo.disabled = false; }
    });
    nname.addEventListener("keydown", (e) => { if (e.key === "Enter") ngo.click(); });
    const wrap = el("div", { class: "orgs-menu" }, btn, pop);
    pop.append(nbtn, nform, find, ul);
    const brand = hdr.querySelector(".brandm"); if (brand) brand.after(wrap); else hdr.prepend(wrap);

    let ORGS = null;
    const draw = () => {
      ul.textContent = "";
      const q = find.value.trim().toLowerCase(), rows = (ORGS || []).filter((o) => !q || o.name.toLowerCase().includes(q));
      if (!rows.length) ul.append(el("li", { class: "orgs-none" }, ORGS ? "No organization found." : "Loading…"));
      for (const o of rows) ul.append(el("li", { role: "none" }, el("a", { role: "menuitem", href: "organization.html?org=" + encodeURIComponent(o.id) }, el("span", { class: "n" }, o.name), el("span", { class: "orgs-st " + (o.state || "") }, o.state || ""))));
    };
    const open = async (on) => {
      pop.hidden = !on; btn.setAttribute("aria-expanded", String(on));
      if (on && window.matchMedia("(max-width: 640px)").matches) pop.style.top = Math.round(btn.getBoundingClientRect().bottom + 8) + "px";      // on a phone the list sits right under the button
      if (!on) return;
      draw(); find.focus();
      if (!ORGS) { try { ORGS = await list(); } catch (e) { ORGS = []; } draw(); }
    };
    btn.addEventListener("click", () => open(pop.hidden));
    find.addEventListener("input", draw);
    document.addEventListener("click", (e) => { if (!pop.hidden && !wrap.contains(e.target)) open(false); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !pop.hidden) { open(false); btn.focus(); } });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
