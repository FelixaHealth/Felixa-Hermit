/* Training Lab: the small drawing helpers every page shares. Icons, the progress ring, the streak flame, the level badge, the page header, the mascot and the confetti.
   Everything is inline SVG or plain markup: no images beyond the logo (icons/teach-512.png), no fonts, no inline style attributes (the page security policy blocks them).
   Loaded first. It uses esc, S and TeachLab at the moment a function is called, never while this file loads. */
const UI = (() => {
  if (typeof document === "undefined") return {};
  const PATHS = {
    sun: "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4",
    moon: "M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z",
    help: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.2 9.2a2.9 2.9 0 0 1 5.6 1c0 1.9-2.8 2.3-2.8 4M12 17.4v.1",
    play: "M8 5.5v13l11-6.5z",
    screen: "M4 5h16v11H4zM9 20h6M12 16v4",
    inbox: "M3 13l2.5-7h13L21 13M3 13v6h18v-6M3 13h5l1.5 2.5h5L16 13h5",
    chart: "M4 20V10M10 20V4M16 20v-7M22 20H2",
    check: "M5 12.5l4.5 4.5L19 7.5",
    arrow: "M5 12h14M13 6l6 6-6 6",
    star: "M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z",
    users: "M16 20v-1.5a3.5 3.5 0 0 0-3.5-3.5h-5A3.5 3.5 0 0 0 4 18.5V20M10 12a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM20 20v-1.5a3.5 3.5 0 0 0-2.5-3.3M15.5 5.2a3.5 3.5 0 0 1 0 6.6",
    file: "M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6",
    mail: "M3 6h18v12H3zM3 7l9 6.5L21 7",
    spark: "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z",
    heart: "M12 20s-7-4.4-9-9.2A4.8 4.8 0 0 1 12 7a4.8 4.8 0 0 1 9 3.8C19 15.6 12 20 12 20z",
    close: "M6 6l12 12M18 6L6 18",
    back: "M15 5l-7 7 7 7",
    plus: "M12 5v14M5 12h14",
    target: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 16.5a4.5 4.5 0 1 0 0-9 4.5 4.5 0 0 0 0 9zM12 12.6a.6.6 0 1 0 0-1.2.6.6 0 0 0 0 1.2z",
    sound: "M4 9.5h3.5L12 6v12l-4.5-3.5H4zM15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11",
    mute: "M4 9.5h3.5L12 6v12l-4.5-3.5H4zM16 9.5l5 5M21 9.5l-5 5",
  };
  const icon = (name, cls, sw) => `<svg class="ico${cls ? " " + cls : ""}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${sw || 2}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="${PATHS[name] || ""}"/></svg>`;

  /* The progress ring. from and to are two counts: the ring is drawn at "to", or at "from" first when they differ so TeachPlay.animate() can fill it. */
  function ring(n, goal, size, o = {}) {
    const r = 18, c = 2 * Math.PI * r, f = (x) => (Math.min(1, Math.max(0, x / goal)) * c).toFixed(1), from = o.from === undefined ? n : o.from;
    const label = o.label || (n > goal ? `${n} chats today, goal done` : `${n} of ${goal} chats today`);
    const done = n >= goal;
    return `<svg class="ring${done ? " full" : ""}" width="${size}" height="${size}" viewBox="0 0 44 44" role="img" aria-label="${esc(label)}"><circle cx="22" cy="22" r="${r}" fill="none" class="rt" stroke-width="5"/><circle cx="22" cy="22" r="${r}" fill="none" class="rf" stroke-width="5" stroke-linecap="round" stroke-dasharray="${f(from)} ${c.toFixed(1)}" data-to="${f(n)}" data-c="${c.toFixed(1)}" transform="rotate(-90 22 22)"/><text x="22" y="26.5" text-anchor="middle" class="rn">${n}</text></svg>`;
  }
  /* The streak flame. lit: played today. alive: a streak is running. A flame with no streak is grey. */
  function flame(streak, litToday, size = 40) {
    const cls = !streak ? "off" : litToday ? "lit" : "dim";
    return `<svg class="flame ${cls}" width="${size}" height="${size}" viewBox="0 0 32 32" aria-hidden="true" focusable="false"><path class="f1" d="M16 2c1.6 5.6 8.5 8.1 8.5 16a8.5 8.5 0 0 1-17 0c0-3 1.4-5 3.2-6.7.1 2.4 1.2 3.9 2.6 4.4C13 11.6 14.2 6.4 16 2z"/><path class="f2" d="M16 15c.9 2.8 4.2 4 4.2 7.6a4.2 4.2 0 0 1-8.4 0c0-1.7.8-2.8 1.8-3.6.2 1.2.8 1.9 1.6 2.1-.2-2.3.1-4.4.8-6.1z"/></svg>`;
  }
  const levelName = (st) => esc(st.levelName);
  /* A shield with the level number. */
  function badge(level, size = 44) {
    return `<svg class="lvl" width="${size}" height="${size}" viewBox="0 0 40 44" role="img" aria-label="Level ${level}"><path class="sh" d="M20 2l15 5v13c0 10-6.4 18-15 22C11.4 38 5 30 5 20V7z"/><path class="sh2" d="M20 6l11 3.7V20c0 7.6-4.6 13.8-11 17.3C13.6 33.8 9 27.6 9 20V9.7z"/><text x="20" y="27" text-anchor="middle" class="ln">${level}</text></svg>`;
  }
  /* The XP bar of the level. */
  const xpBar = (st) => `<div class="xp"><progress max="100" value="${st.pct}" aria-label="${st.next === null ? "Top level" : st.toNext + " XP to the next level"}"></progress><span>${st.next === null ? "Top level reached" : st.toNext + " XP to the next level"}</span></div>`;
  /* The hermit emblem in a soft halo. mood "hop" lets it bounce once; sparkles twinkle around it. */
  const mascot = (size = 72, cls = "") => `<span class="mascot ${cls}" aria-hidden="true"><img src="icons/teach-512.png" alt="" width="${size}" height="${size}">${["a", "b", "c"].map((k) => `<svg class="spk spk-${k}" width="14" height="14" viewBox="0 0 24 24"><path d="M12 1l2.6 8.4L23 12l-8.4 2.6L12 23l-2.6-8.4L1 12l8.4-2.6z"/></svg>`).join("")}</span>`;
  /* Confetti: spans placed and coloured by CSS (nth-child). Drawn only when motion is allowed; the CSS also hides it for people who asked for less motion. */
  const reduced = () => !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const confetti = (n = 24) => (reduced() ? "" : `<div class="confetti" aria-hidden="true">${"<span></span>".repeat(n)}</div>`);

  /* The page header: a slim title with one line of plain help, and two small icon buttons. The side menu is the navigation, so there is nothing else here. */
  function head(title, help, o = {}) {
    const dark = TeachLab.isDark();
    return `<header class="lab-head"><img class="lab-mark" src="icons/training-lab-logo.webp" alt="Felixa Training Lab" width="168" height="56"><div class="lab-ttl"><h1 id="pgh" tabindex="-1">${esc(title)}</h1>${help ? `<p>${esc(help)}</p>` : ""}</div>
      <div class="lab-tools"><button type="button" class="icon-btn" data-theme-toggle="1" aria-label="${dark ? "Switch to the light theme" : "Switch to the dark theme"}" title="${dark ? "Light theme" : "Dark theme"}">${icon(dark ? "sun" : "moon")}</button>
      ${o.hints === false ? "" : `<button type="button" class="icon-btn" data-hints="1" aria-pressed="${S.hints}" aria-label="Hints" title="${S.hints ? "Hints are on. Press to turn them off." : "Hints are off. Press to turn them on."}">${icon("help")}</button>`}</div></header>`;
  }
  /* The same two buttons for the Play screens, which have their own bar. */
  const themeBtn = (cls = "icon-btn") => { const dark = TeachLab.isDark(); return `<button type="button" class="${cls}" data-theme-toggle="1" aria-label="${dark ? "Switch to the light theme" : "Switch to the dark theme"}">${icon(dark ? "sun" : "moon")}</button>`; };

  /* Animate every ring that was drawn at an earlier value up to its real value. No timers: two animation frames, then the CSS transition does the rest (and does nothing for reduced motion). */
  function animateRings(root) {
    const rings = [...(root || document).querySelectorAll("circle.rf[data-to]")].filter((c) => c.getAttribute("stroke-dasharray").split(" ")[0] !== c.dataset.to);
    if (!rings.length) return;
    requestAnimationFrame(() => requestAnimationFrame(() => rings.forEach((c) => c.setAttribute("stroke-dasharray", c.dataset.to + " " + c.dataset.c))));
  }
  const goalText = (st) => (st.today > st.goal ? `${st.today} chats today` : `${st.today} of ${st.goal} chats today`);
  /* the two engines, drawn as on the Master connection tiles: the crab for Hermit, the frog for Phantom */
  const ENGINE_SVG = { hermit: '<path d="M6.5 14.5c0-2.8 2.4-4.6 5.5-4.6s5.5 1.8 5.5 4.6c0 2.4-2.4 3.6-5.5 3.6s-5.5-1.2-5.5-3.6z"/><path d="M10 9.9V7.4M14 9.9V7.4"/><circle cx="10" cy="6.7" r=".9" fill="currentColor"/><circle cx="14" cy="6.7" r=".9" fill="currentColor"/><path d="M6.6 13.2C4.6 12.6 3.6 11 3.6 8.8"/><path d="M3.6 8.8c-1.4-.6-1.8-2.2-1.2-3.5 1 .2 1.8 1 2 2M3.6 8.8c.4-1.6 1.7-2.4 3-2.2-.1 1.4-1.2 2.3-3 2.2z"/><path d="M17.4 13.2c2-.6 3-2.2 3-4.4"/><path d="M20.4 8.8c1.4-.6 1.8-2.2 1.2-3.5-1 .2-1.8 1-2 2M20.4 8.8c-.4-1.6-1.7-2.4-3-2.2.1 1.4 1.2 2.3 3 2.2z"/><path d="M8 17.6l-1.8 2.2M10.2 18.1l-.8 2.4M13.8 18.1l.8 2.4M16 17.6l1.8 2.2"/>', phantom: '<path d="M3.6 15.2c0-3.2 3.6-5.6 8.4-5.6s8.4 2.4 8.4 5.6c0 3-3.6 5-8.4 5s-8.4-2-8.4-5z"/><circle cx="7.6" cy="8.6" r="2.6"/><circle cx="16.4" cy="8.6" r="2.6"/><circle cx="7.6" cy="8.5" r=".9" fill="currentColor"/><circle cx="16.4" cy="8.5" r=".9" fill="currentColor"/><path d="M7.6 16c2.8 2.2 6.8 2.2 8.8 0"/><path d="M11 13.2h.01M13 13.2h.01"/>' };
  const engineIcon = (k, px) => `<span class="engic" style="--s:${px}px" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${ENGINE_SVG[k] || ""}</svg></span>`;
  return { engineIcon, goalText, icon, ring, flame, badge, xpBar, mascot, confetti, head, themeBtn, animateRings, reduced, levelName };
})();
