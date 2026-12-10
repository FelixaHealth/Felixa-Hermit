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
    try { const d = await get("api/license/admin/overview"); return d.orgs.filter((o) => !o.removed).map((o) => ({ id: o.org_id, name: o.org_name, state: o.state, product: o.product })); }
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
    const pop = el("div", { class: "orgs-pop", id: "orgs-pop", hidden: true }, find, ul);
    const wrap = el("div", { class: "orgs-menu" }, btn, pop);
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
