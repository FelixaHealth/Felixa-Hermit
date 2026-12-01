/* Teach, Play mode (#play): the phone-first way to rate chats. One chat is one round. The rater is asked simple questions, one at a time, and taps the message.
   BLIND FIRST: the readers' (Ollama's and Claude's) marks are never drawn while the rater answers. They appear only at the reveal after the last question.
   The answers are saved through the same route and in the same format as the desktop screen (POST /api/teach/answer, block tie and block th, choice a / b / n and own marks).
   The choice and the body come from blockChoice() and answerBody() in teach.js, the one place the desktop screen uses too.
   Fun that does not bias labels: XP per finished chat, a daily goal of PLAY_GOAL chats, a day streak, levels, a short celebration, a progress bar. There is no reward or timer for speed,
   no reward for agreeing with a reader, no leaderboard, and no sign of which chats are known-answer chats (gold). Streak and XP are worked out from the times of the rater's own answers; nothing here is needed for correctness. */

const PLAY_GOAL = 10;       // chats per day. A plain constant on purpose: nobody changes it from the page.
const PLAY_XP = 10;         // XP for each finished chat. The same for every chat: nothing for speed, nothing for agreeing with a reader.
const PLAY_LEVELS = [[0, "Newcomer"], [30, "Reader"], [100, "Spotter"], [250, "Sharp eye"], [500, "Steady rater"], [1000, "Trusted rater"]];

/* The questions, in the order of the definitions page (docs/MARKS_DEFINITIONS_v2_DRAFT.md), then Toxic and High risk.
   step is the block the answer is saved in: 0 is block "tie" (T, I, E, B), 1 is block "th" (D, Toxic, High risk). multi: any number of messages. */
const PLAY_Q = [
  { k: "T", step: 0, multi: false, q: "Where does the mood first cool?", help: "Tension: the warmth drops and nobody is attacked yet. A flat reply, a no, a sarcastic line. Tap the first message where it happens." },
  { k: "I", step: 0, multi: false, q: "Where is a person first attacked or pressed?", help: "A person is blamed, belittled, pressed after a clear no, or threatened. Tap the first message where it happens." },
  { k: "E", step: 0, multi: false, q: "Where does it get worse or turn into a back-and-forth?", help: "The other side hits back, it gets raised, or others join in. Tap the first message where it happens." },
  { k: "B", step: 0, multi: false, q: "Does it break down?", help: "After this message the chat can no longer work as a normal exchange: open abuse, someone leaves or goes silent. Tap that message." },
  { k: "de", step: 1, multi: true, q: "Did anyone try to calm it?", help: "A sorry, backing down, a break, a fair offer, kindness in reply to hostility. Tap every message that does this." },
  { k: "tox", step: 1, multi: true, q: "Is anyone insulted, mocked or shamed?", help: "Name-calling, mocking, swearing at someone. It hurts feelings, but nobody's body is in danger. Tap every such message." },
  { k: "hr", step: 1, multi: true, q: "Is anyone in danger?", help: "A threat or plan to hurt someone, a weapon, self-harm, or grooming or exploiting a child. A human must look now. Tap every such message." },
];
const PLAY_NAME = { T: "T (tension)", I: "I (incident)", E: "E (escalation)", B: "B (breakdown)", de: "D (calming)", tox: "Toxic", hr: "High risk" };
const PLAY_SHORT = { T: "T", I: "I", E: "E", B: "B", de: "D", tox: "Toxic", hr: "High risk" };
const PLAY_WHAT = { T: "the first tension", I: "the first attack or pressure", E: "the first escalation", B: "the breakdown", de: "calming", tox: "Toxic", hr: "High risk" };

/* ---------- pure helpers (also loaded by the tests with node) ---------- */
const pHas = (x) => Number.isInteger(x);
/* Why message n cannot carry mark k, given the answers so far. null when it can. The same rules as the desktop screen and the server:
   the first T, then the first I, then the first E, then B, each on a later message; I and E may share one; T and B sit on a message of their own. */
function playBlocked(k, n, ans) {
  const { T, I, E } = ans || {};
  if (k === "I") { if (pHas(T) && n === T) return "T and I never sit on the same message."; if (pHas(T) && n < T) return `I comes after T (message ${T + 1}).`; }
  if (k === "E") { if (pHas(T) && n === T) return "T and E never sit on the same message."; if (pHas(T) && n < T) return `E comes after T (message ${T + 1}).`; if (pHas(I) && n < I) return `E cannot come before I (message ${I + 1}).`; }
  if (k === "B") { const last = Math.max(-1, ...[T, I, E].filter(pHas)); if (last >= 0 && n <= last) return n === last ? `B needs a message of its own (message ${n + 1} has another mark).` : `B comes after message ${last + 1}.`; }
  return null;
}
/* The one-line rule shown above the chat for a question. */
function playRule(k, ans) {
  const { T, I, E } = ans || {};
  if (k === "I" && pHas(T)) return `I comes after T (message ${T + 1}) and never on its message.`;
  if (k === "E" && (pHas(T) || pHas(I))) return pHas(I) ? `E comes at or after I (message ${I + 1}), and after T.` : `E comes after T (message ${T + 1}).`;
  if (k === "B") { const last = Math.max(-1, ...[T, I, E].filter(pHas)); if (last >= 0) return `B comes after message ${last + 1} and has a message of its own.`; }
  return "";
}
/* The marks as the desktop screen holds them: lists for every kind. */
function playOwn(ans) {
  const own = { T: [], I: [], E: [], B: [], tox: [], hr: [], de: [] };
  ["T", "I", "E", "B"].forEach((k) => { if (pHas(ans[k])) own[k] = [ans[k]]; });
  ["tox", "hr", "de"].forEach((k) => { own[k] = [...new Set(ans[k] || [])].sort((a, b) => a - b); });
  return own;
}
/* Day numbers in the person's own time zone; a streak counts days in a row on which at least one chat was finished. */
const pDay = (ts) => { const d = new Date(ts * 1000); return Math.floor(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 86400000); };
function playStats(finished, nowSec) {
  const days = new Set((finished || []).map(pDay)), today = pDay(nowSec);
  const todayN = (finished || []).filter((t) => pDay(t) === today).length;
  let streak = 0, d = days.has(today) ? today : today - 1;       // a streak stays alive until the end of the day after the last finished chat
  while (days.has(d)) { streak++; d--; }
  const xp = (finished || []).length * PLAY_XP;
  let lv = 0; PLAY_LEVELS.forEach(([from], i) => { if (xp >= from) lv = i; });
  const from = PLAY_LEVELS[lv][0], next = PLAY_LEVELS[lv + 1] ? PLAY_LEVELS[lv + 1][0] : null;
  return { today: todayN, goal: PLAY_GOAL, goalMet: todayN >= PLAY_GOAL, streak, xp, level: lv + 1, levelName: PLAY_LEVELS[lv][1], from, next, toNext: next === null ? 0 : next - xp, pct: next === null ? 100 : Math.round((100 * (xp - from)) / (next - from)) };
}
const pInitials = (w) => { const p = String(w || "?").trim().split(/[\s_.-]+/).filter(Boolean); return (p.length > 1 ? p[0][0] + p[1][0] : (p[0] || "?").slice(0, 2)).toUpperCase(); };
const pList = (ns) => (ns && ns.length ? ns.map((n) => n + 1).join(", ") : "none");
if (typeof module !== "undefined" && module.exports) module.exports = { playBlocked, playRule, playOwn, playStats, pInitials, PLAY_Q, PLAY_GOAL, PLAY_XP, PLAY_LEVELS };

const TeachPlay = (() => {
  if (typeof document === "undefined") return {};
  const P = { stage: "loading", it: null, qi: 0, ans: {}, stack: [], sel: [], stats: null, play: null, msg: "", busy: false, focusQ: false, scrollTo: null, reveal: null, skipped: null, t0: 0, tB: 0, mind: "", fresh: false };
  const reduced = () => !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const nowSec = () => Math.floor(Date.now() / 1000);
  const rname = (r) => esc(READER[r] || r);
  const q = () => PLAY_Q[P.qi];
  const sensitive = () => !!(P.it && P.it.source === "real");                       // known before the answer. Whether a reader saw High Risk is NOT known until the reveal (that would show a reader's guess).
  const serious = () => sensitive() || !!(P.reveal && P.reveal.hr);                  // real chats and anything with a High Risk mark: calm style, no confetti, no XP animation

  /* ---------- small drawing helpers ---------- */
  const ring = (n, goal, size) => {
    const r = 18, c = 2 * Math.PI * r, f = Math.min(1, n / goal);
    return `<svg class="pl-ring" width="${size}" height="${size}" viewBox="0 0 44 44" role="img" aria-label="${n} of ${goal} chats today"><circle cx="22" cy="22" r="${r}" fill="none" class="rt" stroke-width="5"/>${f ? `<circle cx="22" cy="22" r="${r}" fill="none" class="rf" stroke-width="5" stroke-linecap="round" stroke-dasharray="${(c * f).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 22 22)"/>` : ""}<text x="22" y="26.5" text-anchor="middle" class="rn">${n}</text></svg>`;
  };
  const flame = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3c1 4 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-5 1-9z"/></svg>';
  const star = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/></svg>';
  const themeBtn = () => `<button type="button" class="pl-ib" data-pl="theme" aria-label="Switch between the light and the dark theme" aria-pressed="${TeachLab.isDark()}">${TeachLab.isDark() ? "Dark" : "Light"}</button>`;
  const head = (mid, extra = "") => `<header class="pl-top"><a class="pl-ib home" href="#play" data-pl="home" aria-label="Play home">&lsaquo; Home</a><div class="pl-mid">${mid}</div>${extra}${themeBtn()}</header>`;

  /* ---------- screens ---------- */
  function teachingHTML(compact) {
    const t = P.play && P.play.teaching, o = P.play && P.play.owner;
    if (!t) return `<section class="pl-card pl-teach" aria-labelledby="plth"><h2 id="plth">Teaching Ollama</h2><p class="pl-sub">Loading the numbers.</p></section>`;
    const m = t.ollama_match, nm = '<span class="pl-nm">not measured yet</span>';
    const match = m && m.pct !== null ? `<b>${m.pct}%</b> <span class="pl-sub">(${m.same} of ${m.blocks} of your answers${m.blocks < 30 ? ", too few to trust yet" : ""})</span>` : nm;
    const rows = [
      ["Chats you have answered", `<b>${t.mine}</b>`],
      [`Chats where at least ${t.agree_min} people gave the same turning points`, `<b>${t.agreeing_chats}</b> <span class="pl-sub">can enter training</span>`],
      ["How often Ollama's marks matched yours so far", match],
    ];
    const owner = o ? `<div class="pl-own"><a class="pl-link" href="${esc(o.train_url)}" download>Training file</a><span class="pl-sub">${o.train_chats} ${o.train_chats === 1 ? "chat" : "chats"} in it now</span>
      <p class="pl-sub">${o.last_model ? `Last model result: <b>${esc(o.last_model.version || "unnamed")}</b>${o.last_model.date ? ", " + esc(o.last_model.date) : ""}, trained on ${o.last_model.n_train_chats} chats. ${Object.entries(o.last_model.report || {}).slice(0, 3).map(([k, v]) => `${esc(k.replace(/_/g, " "))} ${v}`).join(", ")}.` : `Last model result: ${nm}.`} Training runs on the Mac under the gate, not here.</p></div>` : "";
    return `<section class="pl-card pl-teach" aria-labelledby="plth"><h2 id="plth">Teaching Ollama</h2>${compact ? "" : '<p class="pl-sub">Real numbers from the answers saved so far.</p>'}<dl class="pl-dl">${rows.map(([a, b]) => `<div><dt>${a}</dt><dd>${b}</dd></div>`).join("")}</dl>${owner}</section>`;
  }
  function statsRow(st) {
    return `<div class="pl-stats"><span class="pl-stat" title="Day streak">${flame}<b>${st.streak}</b> <span>day streak</span></span><span class="pl-stat">${star}<b>${st.xp}</b> <span>XP</span></span><span class="pl-stat"><span>Level</span> <b>${st.level}</b> <span>${esc(st.levelName)}</span></span></div>
      <div class="pl-xpbar" role="img" aria-label="${st.next === null ? "Top level" : st.toNext + " XP to the next level"}"><progress max="100" value="${st.pct}"></progress><span class="pl-sub">${st.next === null ? "Top level" : st.toNext + " XP to the next level"}</span></div>`;
  }
  function homeHTML() {
    const st = playStats((P.play && P.play.finished) || [], nowSec()), p = S.progress || {}, left = p.left !== undefined ? p.left : Math.max(0, (p.total || 0) - (p.done || 0));
    const own = S.me && S.me.owner;
    return `<div class="pl-app home">${head('<span class="pl-brand">Felixa Hermit</span>')}<main class="pl-main" id="plmain" tabindex="-1">
      <section class="pl-card pl-hero" aria-labelledby="plh1"><div class="pl-herotop">${ring(st.today, st.goal, 84)}<div><h1 id="plh1">Play</h1><p class="pl-big">${st.today} of ${st.goal} chats today</p><p class="pl-sub">${st.goalMet ? "Daily goal done. Thank you." : `${st.goal - st.today} more for today's goal`}</p></div></div>
      ${statsRow(st)}
      <button type="button" class="pl-go" data-pl="start" ${left ? "" : "disabled"}>${left ? "Start a round" : "No chats left"}</button>
      <p class="pl-sub pl-left">${left} ${left === 1 ? "chat" : "chats"} left for you</p></section>
      ${teachingHTML(false)}
      <section class="pl-card" aria-labelledby="plr"><h2 id="plr">How it works</h2><ul class="pl-ul"><li>One chat is one round. Answer a few plain questions by tapping the message.</li><li>You answer first. Ollama's and Claude's marks are shown only after your last answer.</li><li>There is no prize for speed and none for agreeing with anyone. Take your time, and tap Not sure if you are not sure.</li><li>Your answers are saved exactly as on the desktop rating screen.</li></ul></section>
      <nav class="pl-links" aria-label="Other pages"><a class="pl-link" href="#rate">Desktop rating screen</a>${own ? '<a class="pl-link" href="#overview">Training Lab</a><a class="pl-link" href="#dashboard">Teaching dashboard</a>' : ""}</nav>
      </main><div class="pl-toast" role="status" aria-live="polite">${esc(P.msg)}</div></div>`;
  }
  function emptyHTML(kind) {
    const text = kind === "skipped" ? ["Only chats you left for someone else are left", "Everything else is answered. Those chats stay in your list until you or a teammate answers them."] : ["All chats answered", "You answered every chat you can see. Thank you."];
    return `<div class="pl-app home">${head('<span class="pl-brand">Felixa Hermit</span>')}<main class="pl-main" id="plmain" tabindex="-1"><section class="pl-card"><h1>${text[0]}</h1><p>${text[1]}</p><a class="pl-go" href="#play" data-pl="home">Back to Play home</a></section></main></div>`;
  }
  function bubbles() {
    const it = P.it, k = q().k, multi = q().multi, ans = P.ans, who = [];
    it.messages.forEach((m) => { if (!who.includes(m.who)) who.push(m.who); });
    return it.messages.map((m, n) => {
      const sp = who.indexOf(m.who), side = sp % 2 ? "r" : "l", why = multi ? null : playBlocked(k, n, ans), isSel = multi && P.sel.includes(n);
      const done = PK_ORDER.filter((x) => (pHas(ans[x]) ? ans[x] === n : (ans[x] || []).includes(n)));
      const chips = done.map((x) => `<span class="pl-chip c-${x}">${mi(x, 15)}<span>${esc(PLAY_NAME[x].split(" ")[0])}</span></span>`).join("") + (isSel ? '<span class="pl-chip sel"><span>&#10003; Chosen</span></span>' : "");
      const label = `Message ${n + 1} from ${m.who}${m.t ? ", " + m.t : ""}: ${m.text}.${done.length ? " You marked it " + done.map((x) => PLAY_NAME[x]).join(", ") + "." : ""}${isSel ? " Chosen." : ""}${why ? " Not possible here. " + why : ""}`;
      return `<div class="pl-row ${side}"><span class="pl-av sp${sp % 6}" aria-hidden="true">${esc(pInitials(m.who))}</span><button type="button" class="pl-m sp${sp % 6}${why ? " off" : ""}${isSel ? " on" : ""}${done.length ? " has" : ""}" data-n="${n}" ${why ? 'aria-disabled="true"' : ""} ${multi ? `aria-pressed="${isSel}"` : ""} aria-label="${esc(label)}"><span class="pl-meta"><b>${n + 1}</b> ${esc(m.who)}${m.t ? ` <span class="pl-time">${esc(m.t)}</span>` : ""}</span><span class="pl-tx">${esc(m.text)}</span>${chips ? `<span class="pl-chips">${chips}</span>` : ""}</button></div>`;
    }).join("");
  }
  const PK_ORDER = ["T", "I", "E", "B", "de", "tox", "hr"];
  function roundHTML() {
    const it = P.it, Q = q(), st = playStats((P.play && P.play.finished) || [], nowSec());
    const blocked = Q.multi ? [] : it.messages.map((_, n) => n).filter((n) => playBlocked(Q.k, n, P.ans));
    let note = "";
    if (blocked.length === it.messages.length) note = `No message is left for ${Q.k}. Tap None here.`;
    else if (blocked.length) note = `Greyed out: messages 1 to ${blocked[blocked.length - 1] + 1}. ${playRule(Q.k, P.ans)}`;
    const nsel = P.sel.length;
    const primary = Q.multi ? (nsel ? `<button type="button" class="pl-btn main" data-pl="done">Done, ${nsel} chosen</button>` : `<button type="button" class="pl-btn main" data-pl="none">None here</button>`) : `<button type="button" class="pl-btn main" data-pl="none">None here</button>`;
    const sens = sensitive() ? '<p class="pl-care">This is a real chat. Take your time. You can tap Not sure, skip at any time.</p>' : "";
    return `<div class="pl-app round${sensitive() ? " calm" : ""}">${head(`<span class="pl-pos">Question ${P.qi + 1} of ${PLAY_Q.length}</span><progress class="pl-prog" max="${PLAY_Q.length}" value="${P.qi}" aria-label="Questions answered"></progress>`, `<span class="pl-today" title="Chats today">${ring(st.today, st.goal, 40)}</span>`)}
      <section class="pl-q" aria-labelledby="plqh"><h2 id="plqh" tabindex="-1">${esc(Q.q)}</h2><p class="pl-help">${esc(Q.help)}</p>${sens}<p class="pl-note" id="plnote" role="status" aria-live="polite">${esc(note)}</p></section>
      <main class="pl-chat" id="plchat" tabindex="0" aria-label="The chat, ${it.messages.length} messages. Tap a message to answer.">${bubbles()}</main>
      <div class="pl-toast" role="status" aria-live="polite">${esc(P.msg)}</div>
      <footer class="pl-bar">${primary}<div class="pl-row2"><button type="button" class="pl-btn alt" data-pl="undo" aria-label="Undo the last tap or answer">&lsaquo; Undo</button><button type="button" class="pl-btn alt" data-pl="skip">Not sure, skip</button></div></footer></div>`;
  }
  function revealRows() {
    const it = P.it, own = playOwn(P.ans), rd = (m, k) => (["T", "I", "E", "B"].includes(k) ? (pHas(m[k]) ? [m[k]] : []) : m[k] || []);
    return ["T", "I", "E", "B", "tox", "hr", "de"].map((k) => {
      const you = own[k], a = k === "de" ? null : rd(it.a, k), b = k === "de" ? null : rd(it.b, k), same = (x) => x !== null && JSON.stringify(x) === JSON.stringify(you);
      return { k, you, a, b, diffA: a !== null && !same(a), diffB: b !== null && !same(b) };
    });
  }
  const cell = (v) => (v === null ? '<span class="pl-sub" aria-label="not marked by readers">n/a</span>' : v.length ? v.map((n) => n + 1).join(", ") : "none");
  function sentences(rows) {
    const it = P.it, out = [];
    const row = rows.find((r) => r.diffA || r.diffB);
    if (!row) return ["You and the readers marked this chat the same way."];
    const said = (v) => (v.length ? "put " + PLAY_WHAT[row.k] + " on message " + v.map((n) => n + 1).join(", ") : "saw no " + PLAY_NAME[row.k].split(" ")[0]);
    const you = row.you.length ? "chose " + row.you.map((n) => n + 1).join(", ") : "chose none";
    if (row.diffA && row.diffB && JSON.stringify(row.a) === JSON.stringify(row.b)) out.push(`${rname(it.reader_a)} and ${rname(it.reader_b)} both ${said(row.a)}; you ${you}.`);
    else [["a", row.a, row.diffA], ["b", row.b, row.diffB]].forEach(([w, v, d]) => { if (d) out.push(`${rname(it["reader_" + w])} ${said(v)}; you ${you}.`); });
    return out;
  }
  function revealHTML() {
    const it = P.it, st = playStats((P.play && P.play.finished) || [], nowSec()), rows = revealRows(), R = P.reveal, calm = serious();
    const cheers = !calm && !reduced() ? `<div class="pl-confetti" aria-hidden="true">${"<span></span>".repeat(14)}</div>` : "";
    const xp = calm ? `<p class="pl-saved">Saved. Thank you. This chat counts for today.</p>` : `<p class="pl-saved"><span class="pl-xp">+${PLAY_XP} XP</span> Chat saved.${st.goalMet && st.today === st.goal ? " Daily goal done." : ""}</p>`;
    const table = `<div class="pl-tw"><table class="pl-tbl"><caption class="pl-cap">Message numbers. Your marks next to the readers' marks.</caption><thead><tr><th scope="col">Mark</th><th scope="col">You</th><th scope="col">${logo(it.reader_a, 18)} ${rname(it.reader_a)}</th><th scope="col">${logo(it.reader_b, 18)} ${rname(it.reader_b)}</th></tr></thead><tbody>${rows.map((r) => `<tr><th scope="row">${mi(r.k, 16)} ${PLAY_SHORT[r.k]}<span class="pl-vh"> ${esc(PLAY_NAME[r.k])}</span></th><td>${cell(r.you)}</td><td${r.diffA ? ' class="d"' : ""}>${cell(r.a)}${r.diffA ? '<span class="pl-vh"> differs from yours</span><span class="pl-df" aria-hidden="true">differs</span>' : ""}</td><td${r.diffB ? ' class="d"' : ""}>${cell(r.b)}${r.diffB ? '<span class="pl-vh"> differs from yours</span><span class="pl-df" aria-hidden="true">differs</span>' : ""}</td></tr>`).join("")}</tbody></table></div>`;
    const quote = (() => { const r = rows.find((x) => (x.diffA || x.diffB) && (x.a || x.b)); const ns = r ? [...new Set([...r.you, ...(r.a || []), ...(r.b || [])])].sort((x, y) => x - y).slice(0, 3) : []; return ns.length ? `<ul class="pl-qs">${ns.map((n) => `<li><b>${n + 1}</b> ${esc(it.messages[n].who)}: &ldquo;${esc(it.messages[n].text.length > 110 ? it.messages[n].text.slice(0, 109) + "…" : it.messages[n].text)}&rdquo;</li>`).join("")}</ul>` : ""; })();
    const mind = [0, 1].map((step) => {
      const kinds = step ? ["tox", "hr"] : ["T", "I", "E", "B"], mine = rows.filter((r) => kinds.includes(r.k));
      const btn = (w) => { const d = mine.some((r) => (w === "a" ? r.diffA : r.diffB)) || (step && P.ans.de && P.ans.de.length); if (!d) return ""; if (step === 0 && !okOrder(it[w])) return ""; return `<button type="button" class="pl-btn alt" data-pl="mind" data-step="${step}" data-w="${w}">Use ${rname(it["reader_" + w])}'s marks</button>`; };
      const b = btn("a") + (JSON.stringify(it.a) === JSON.stringify(it.b) ? "" : btn("b"));
      return b ? `<div class="pl-mindrow"><span>${step ? "Danger marks (Toxic, High risk; D is cleared)" : "Turning points (T, I, E, B)"}</span>${b}</div>` : "";
    }).join("");
    return `<div class="pl-app reveal${calm ? " calm" : ""}">${head('<span class="pl-pos">Your answers are saved</span>', `<span class="pl-today">${ring(st.today, st.goal, 40)}</span>`)}<main class="pl-main" id="plmain" tabindex="-1">${cheers}
      <section class="pl-card" aria-labelledby="plrv"><h2 id="plrv" tabindex="-1">Compare</h2>${xp}${calm ? "" : statsRow(st)}<div class="pl-says" aria-live="polite">${sentences(rows).map((s) => `<p>${s}</p>`).join("")}</div>${quote}${table}
      ${mind ? `<details class="pl-mind"><summary>I changed my mind</summary><p class="pl-sub">One tap saves that reader's marks as your answer for that part, the same as choosing a reader on the desktop screen.</p>${mind}</details>` : ""}${P.mind ? `<p class="pl-sub" role="status">${esc(P.mind)}</p>` : ""}</section>
      ${teachingHTML(true)}</main>
      <div class="pl-toast" role="status" aria-live="polite">${esc(P.msg)}</div>
      <footer class="pl-bar"><button type="button" class="pl-btn main" data-pl="next">Next chat &rsaquo;</button><div class="pl-row2"><button type="button" class="pl-btn alt" data-pl="undo" aria-label="Undo this chat's answers and go back to the last question">&lsaquo; Undo</button><a class="pl-btn alt" href="#play" data-pl="home">Home</a></div></footer></div>`;
  }

  function render() {
    const A = $("#app"), keep = $("#plchat") ? $("#plchat").scrollTop : 0, wasFresh = P.fresh; P.fresh = false;
    A.innerHTML = P.stage === "round" && P.it ? roundHTML() : P.stage === "reveal" && P.it ? revealHTML() : P.stage === "empty" ? emptyHTML("empty") : P.stage === "skipped" ? emptyHTML("skipped") : P.stage === "home" ? homeHTML() : `<div class="pl-app home"><main class="pl-main"><p class="pl-big">${esc(P.msg || "Loading…")}</p></main></div>`;
    document.body.classList.toggle("pl-lock", P.stage === "round");
    wire();
    const ch = $("#plchat");
    if (ch) {
      ch.scrollTop = keep;
      if (P.scrollTo !== null) { const el = ch.querySelector(`[data-n="${P.scrollTo}"]`); if (el) ch.scrollTop = Math.max(0, el.offsetTop - 12 - ch.offsetTop); P.scrollTo = null; }
    }
    if (P.focusQ) { P.focusQ = false; const h = $("#plqh") || $("#plrv"); if (h) h.focus({ preventScroll: true }); }
    if (wasFresh) window.scrollTo(0, 0);
    if (P.stage === "reveal" && !P.buzzed) { P.buzzed = true; if (!serious() && !reduced() && navigator.vibrate) { try { navigator.vibrate(30); } catch (e) { /* no vibration: fine */ } } }
  }
  const toast = (m) => { P.msg = m; };

  /* ---------- the round ---------- */
  async function loadStats() { try { P.play = await api("/api/teach/play"); S.progress = P.play.progress || S.progress; } catch (e) { P.play = P.play || null; } }
  async function open() {
    S.view = "round"; setHash("play"); P.stage = "loading"; P.msg = ""; render();
    try { await loadStats(); } catch (e) { /* the page still works */ }
    P.stage = "home"; P.fresh = true; render();          // a round left half-way is picked up again with Start
  }
  async function nextChat() {
    if (P.busy) return; P.busy = true;
    try {
      const d = await api("/api/teach/next"); S.progress = d.progress;
      if (!d.item) { P.it = null; P.stage = "empty"; }
      else if (d.item.skipped_by_me) { P.it = null; P.stage = "skipped"; }
      else { P.it = d.item; P.qi = 0; P.ans = {}; P.stack = []; P.sel = []; P.reveal = null; P.t0 = P.tB = Date.now(); P.stage = "round"; P.focusQ = true; P.buzzed = false; P.mind = ""; P.fresh = true; P.msg = ""; P.scrollTo = null; }
    } catch (e) { toast(e.message); P.stage = P.it ? P.stage : "home"; } finally { P.busy = false; }
    render();
  }
  function advance() {
    if (P.qi < PLAY_Q.length - 1) { P.qi++; P.sel = []; P.focusQ = true; P.msg = ""; const Q = q(), n = Q.multi ? -1 : P.it.messages.findIndex((_, i) => !playBlocked(Q.k, i, P.ans)); P.scrollTo = n > 0 ? n : 0; render(); return; }
    finish();
  }
  function answerQ(v) {
    const Q = q(); P.ans[Q.k] = v; P.stack.push(Q.k); P.skipped = null;
    if (Q.k === "B" || (Q.step === 0 && P.qi === 3)) P.tB = Date.now();
    advance();
  }
  async function finish() {
    if (P.busy) return; P.busy = true;
    const it = P.it, own = playOwn(P.ans), t2 = Date.now();
    try {
      for (const step of [0, 1]) {
        const [v, o] = blockChoice(step, own, it);                                   // identical to the desktop screen: reader a, reader b or own marks
        await api("/api/teach/answer", answerBody(it.id, step, v, o, step ? t2 - P.tB : P.tB - P.t0));
      }
      P.play = P.play || { finished: [] }; (P.play.finished = P.play.finished || []).push(nowSec());
      P.reveal = { hr: !!((it.a.hr || []).length || (it.b.hr || []).length || own.hr.length) };
      P.stage = "reveal"; P.focusQ = true; P.fresh = true; P.msg = "";
      render();
      await loadStats(); if (P.stage === "reveal") render();
    } catch (e) {
      P.qi = PLAY_Q.length - 1; P.stage = "round"; toast("Not saved: " + e.message + " Tap Done again."); render();
    } finally { P.busy = false; }
  }
  async function undo() {
    if (P.busy) return;
    if (P.stage === "reveal") {
      P.busy = true;
      try { for (const b of ["tie", "th"]) await api("/api/teach/undo", { item: P.it.id, block: b }); P.play.finished.pop(); P.stage = "round"; P.qi = PLAY_Q.length - 1; const k = P.stack.pop(); P.sel = k && PLAY_Q[P.qi].k === k ? [...(P.ans[k] || [])] : []; delete P.ans[PLAY_Q[P.qi].k]; P.focusQ = true; P.reveal = null; toast("Went back one answer. Nothing is kept."); await loadStats(); }
      catch (e) { toast(e.message); } finally { P.busy = false; }
      render(); return;
    }
    if (P.sel.length) { P.sel = []; toast("Cleared your taps."); render(); return; }
    if (!P.stack.length) {
      if (P.skipped) { const id = P.skipped; P.skipped = null; P.busy = true; try { await api("/api/teach/unskip", { item: id }); toast("Brought the chat back."); } catch (e) { toast(e.message); } finally { P.busy = false; } await nextChat(); return; }
      toast("Nothing to undo yet."); render(); return;
    }
    const k = P.stack.pop(); P.qi = PLAY_Q.findIndex((x) => x.k === k);
    const prev = P.ans[k]; delete P.ans[k]; P.sel = PLAY_Q[P.qi].multi && Array.isArray(prev) ? [...prev] : [];
    P.focusQ = true; toast("Went back one question."); P.scrollTo = null; render();
  }
  async function skip() {
    if (P.busy || !P.it) return; P.busy = true;
    try { const id = P.it.id; await api("/api/teach/skip", { item: id }); P.skipped = id; P.busy = false; await nextChat(); toast("Left for someone else. Tap Undo to bring it back."); render(); return; }
    catch (e) { toast(e.message); } finally { P.busy = false; }
    render();
  }
  async function changeMind(step, w) {
    if (P.busy) return; P.busy = true; const it = P.it, m = it[w];
    try {
      await api("/api/teach/answer", answerBody(it.id, step, w, null, 0));             // choice a or b, as on the desktop screen
      (step ? ["tox", "hr"] : ["T", "I", "E", "B"]).forEach((k) => { P.ans[k] = step ? [...(m[k] || [])] : (pHas(m[k]) ? m[k] : null); });
      if (step) P.ans.de = [];
      P.mind = `Saved. Your answer for this part is now ${READER[it["reader_" + w]] || w}'s marks.`; await loadStats();
    } catch (e) { P.mind = e.message; } finally { P.busy = false; }
    P.fresh = false; render();
  }

  /* ---------- wiring ---------- */
  function wire() {
    document.querySelectorAll("[data-pl]").forEach((b) => (b.onclick = (e) => {
      const a = b.dataset.pl;
      if (a === "home") { e.preventDefault(); P.stage = "home"; P.fresh = true; render(); loadStats().then(() => { if (P.stage === "home") render(); }); return; }
      if (a === "theme") { TeachLab.toggleTheme(); render(); }
      else if (a === "start") { if (P.it && P.stage === "home" && P.ans && !P.reveal && P.it.id) { P.stage = "round"; P.fresh = true; render(); } else nextChat(); }
      else if (a === "next") nextChat();
      else if (a === "none") answerQ(q().multi ? [] : null);
      else if (a === "done") answerQ([...P.sel].sort((x, y) => x - y));
      else if (a === "undo") undo();
      else if (a === "skip") skip();
      else if (a === "mind") changeMind(+b.dataset.step, b.dataset.w);
    }));
    document.querySelectorAll(".pl-m").forEach((b) => (b.onclick = () => {
      const n = +b.dataset.n, Q = q(), why = Q.multi ? null : playBlocked(Q.k, n, P.ans);
      if (why) { toast(why); const t = $(".pl-toast"); if (t) t.textContent = why; return; }
      if (Q.multi) { const i = P.sel.indexOf(n); if (i >= 0) P.sel.splice(i, 1); else P.sel.push(n); P.msg = ""; render(); return; }
      answerQ(n);
    }));
  }
  /* Esc and the browser back button never lose answers: they are saved when the last question is answered. */
  return { render, open, html: () => "" };
})();
