/* The "?" guide of Manage Access: a small step-by-step panel that stays at the bottom of the page, scrolls to the part it talks about and lights it up.
   AccessHelp.button(steps) returns the round "?" button; AccessHelp.open(steps) opens the guide. A step is { title, text, target } where target is a CSS selector (optional). */
"use strict";
(function () {
  const mk = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  let panel = null, lit = null;
  function unlight() { if (lit) { lit.classList.remove("ahl"); lit = null; } }
  function close() { unlight(); if (panel) { panel.remove(); panel = null; } document.removeEventListener("keydown", onKey); }
  function onKey(e) { if (e.key === "Escape") close(); }
  function open(steps, at) {
    close(); let i = Math.max(0, at || 0);
    panel = mk("section", "ahelp"); panel.setAttribute("role", "dialog"); panel.setAttribute("aria-label", "Step by step guide");
    const top = mk("div", "ahelp-top"), count = mk("span", "ahelp-count"), x = mk("button", "ahelp-x", "×"); x.type = "button"; x.setAttribute("aria-label", "Close the guide"); x.addEventListener("click", close);
    top.append(count, x);
    const h = mk("h3", "ahelp-h"), p = mk("p", "ahelp-p"), dots = mk("div", "ahelp-dots"), nav = mk("div", "ahelp-nav");
    const back = mk("button", "", "Back"), next = mk("button", "primary", "Next"); back.type = next.type = "button";
    nav.append(back, next); panel.append(top, h, p, dots, nav); document.body.append(panel);
    function draw() {
      const s = steps[i]; count.textContent = "Step " + (i + 1) + " of " + steps.length; h.textContent = s.title; p.textContent = s.text;
      dots.textContent = ""; steps.forEach((_, k) => { const d = mk("button", "ahelp-dot" + (k === i ? " on" : "")); d.type = "button"; d.setAttribute("aria-label", "Step " + (k + 1)); d.addEventListener("click", () => { i = k; draw(); }); dots.append(d); });
      back.disabled = i === 0; next.textContent = i === steps.length - 1 ? "Done" : "Next";
      unlight(); const t = s.target && document.querySelector(s.target);          // the panel sits at the bottom, so the part it talks about scrolls to the top
      if (t && !t.hidden) { lit = t; t.classList.add("ahl"); t.scrollIntoView({ behavior: "smooth", block: "start" }); }
    }
    back.addEventListener("click", () => { if (i > 0) { i--; draw(); } });
    next.addEventListener("click", () => { if (i < steps.length - 1) { i++; draw(); } else close(); });
    document.addEventListener("keydown", onKey); draw(); next.focus({ preventScroll: true });
  }
  function button(steps) {
    const b = mk("button", "ahelp-btn", "?"); b.type = "button"; b.title = "Step by step guide"; b.setAttribute("aria-label", "Step by step guide");
    b.addEventListener("click", () => open(steps)); return b;
  }
  window.AccessHelp = { open, button, close };
})();
