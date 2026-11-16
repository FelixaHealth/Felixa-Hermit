// Tries the Escalation page in a real Chrome (headless) with the fake backend:
//   - no analysis, or no Escalation track: a plain note with the button that leads on
//   - with the track: the numbers, the trend (yellow and red), the flags under it, the legend, the strongest moments (numbers and times, never words)
//   - the switch between "as the conversation goes on" and "by real time" redraws the page in place (no jump, the focus stays), and is off when the chat has no times
//   - the menu item, the buttons on Results and Home that lead here, 320 px with a finger, and the fixed frame on a wide window
// Run: node web/tests/escalation_ui.mjs      (PTB_CHROME sets Chrome)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
const web = await serveWeb();
const chrome = await launch();
const open = async (query = '', size = {}) => { const p = await chrome.page({ width: 1280, height: 900, folds: true, ...size }); await p.goto(`${web.url}&dur=2&home=1${query}`); await p.eval(`localStorage.clear(); return 1;`); await p.goto(`${web.url}&dur=2&home=1${query}`); await p.sleep(500); return p; };
const RUN = (ticks) => `${SLEEP}
  location.hash = '#upload'; await sleep(500); [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the demo chat')).click(); await sleep(900);
  location.hash = '#focus'; await sleep(500); for (const k of ${JSON.stringify(ticks)}) document.querySelector('.track-card[data-key="' + k + '"] input').click(); await sleep(300);
  location.hash = '#engine'; await sleep(500); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300);
  location.hash = '#review'; await sleep(600); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
  for (let i = 0; i < 100 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250);
  return 1;`;
const PAGE = `return { step: document.documentElement.dataset.step, h1: (document.querySelector('main h1') || {}).textContent, text: document.querySelector('main').innerText, area: (document.querySelector('.area-bar [aria-current]') || {}).textContent };`;
const TAB = (pg, i) => pg.eval(`document.querySelectorAll('.esc-tabs [role=tab]')[${i}].click(); await new Promise((r) => setTimeout(r, 350)); return 1;`);
const GO = `${SLEEP} location.hash = '#escalation'; await sleep(600); return 1;`;
try {
  /* ======== no analysis, no track ======== */
  {
    const p = await open();
    await p.eval(GO);
    let r = await p.eval(PAGE);
    ok(r.step === 'escalation' && r.h1 === 'Escalation' && r.area === 'Escalation' && /There is no analysis in this visit yet/.test(r.text), 'with no analysis the page says so and offers to start one', r);
    ok(await p.eval(`const b = document.querySelector('.esc-note button'); return !!b && b.getBoundingClientRect().height >= 43.5;`), 'the button of the note is 44 px high');
    await p.eval(RUN(['conflict'])); await p.eval(GO);
    await p.eval(`${SLEEP} for (let i = 0; i < 40 && !document.querySelector('.esc-tabs'); i++) await sleep(150); return 1;`);
    await TAB(p, 1);
    r = await p.eval(PAGE);
    ok(!/was not picked|Pick tracks/.test(r.text) && /Messages with strong wording/.test(r.text) && !!(await p.eval(`return document.querySelector('.esc-seg') ? 1 : 0;`)), 'a run that was not asked for Escalation shows its results all the same: the page reads it as well and does not ask to pick the track', r.text.slice(0, 200));
    ok(p.logs.length === 0, 'no error in the console (notes)', p.logs);
    await p.close();
  }
  /* ======== the extra reading fails ======== */
  {
    const p = await open('&failextra=1');
    await p.eval(RUN(['conflict'])); await p.eval(GO);
    await p.eval(`${SLEEP} for (let i = 0; i < 40 && !/could not be read/.test(document.querySelector('main').innerText); i++) await sleep(150); return 1;`);
    const r = await p.eval(PAGE);
    ok(/The chat could not be read for escalation\./.test(r.text) && !!(await p.eval(`return [...document.querySelectorAll('.esc-note button')].some((b) => /Try again/.test(b.textContent) && b.getBoundingClientRect().height >= 43.5);`)), 'if the reading fails the page says so in plain words and offers "Try again"', r.text.slice(0, 200));
    await p.close();
  }
  /* ======== with the track ======== */
  {
    const p = await open();
    await p.eval(RUN(['escalation', 'empathy']));
    await p.eval(`${SLEEP} [...document.querySelectorAll('.rtab-bar .tab')].find((x) => /Trends/.test(x.textContent))?.click(); await sleep(400); return 1;`);
    ok(await p.eval(`return !document.querySelector('.trk[data-key=escalation], [data-open-escalation]');`), 'Results no longer has an Escalation row: it has its own page');
    await p.eval(`location.hash = '#escalation'; await new Promise((r) => setTimeout(r, 600)); return 1;`);
    let r = await p.eval(PAGE);
    ok(r.step === 'escalation' && r.area === 'Escalation', 'that button opens the page and the menu marks it', r);
    await TAB(p, 1);
    const d = await p.eval(`const S = (await import('/js/state.js')).S; const t = S.result.tracks.find((x) => x.key === 'escalation');
      const nums = [...document.querySelectorAll('#esc-panel > .esc-sums .hm-big')].map((e) => e.firstChild.textContent);
      return { y: t.heat.yellow.length, red: t.heat.red.length, hits: t.hits, nums, cols: document.querySelectorAll('.esc-col').length, series: t.series.length, mode: document.querySelector('.esc-seg input:checked').value,
        dots: document.querySelectorAll('.esc-dot').length, flags: S.result.flags.length, redBars: document.querySelectorAll('.esc-col i.bar').length, legend: document.querySelectorAll('.esc-legend li').length, chips: document.querySelectorAll('.esc-chips li').length };`);
    ok(d.nums[0] === String(d.y + d.red) && d.nums[1] === String(d.red) && d.nums[2] === String(d.y) && d.y + d.red === d.hits, 'the numbers add up: strong wording = yellow + red = the messages marked', d);
    ok(d.cols === d.series && d.mode === 'conversation', 'as the conversation goes on, one bar for each stretch of the chat (the first view)', d);
    ok(d.redBars === d.cols && d.legend >= 3 && d.dots === 0, 'every slot has one bar that deepens with the rate, the legend names the flags, and the dots of PTB are gone', d);
    ok(d.chips === d.y + d.red, 'the strongest moments list every message (number and time)', d);
    ok(await p.eval(`const t = document.querySelector('main').innerText; return !/\\b(Maya|Marcus|Priya|Ann|Bob)\\b/.test(t) && /Message \\d+/.test(t);`), 'the page names messages and quotes nothing: no word of the chat and no name');
    await TAB(p, 0);
    // Layer 2: the exchanges as FELIXA Core finds them
    const L2 = await p.eval(`const s = document.querySelector('.cx-section'); const c = s && s.querySelector('.cx-card'); const ev = c && c.querySelector('.cx-evidence');
      return { has: !!s, version: s && s.dataset.core, stage: c && c.querySelector('.cx-stage').textContent, roles: c && c.querySelector('.cx-roles').textContent, preds: c ? [...c.querySelectorAll('.cx-preds li')].map((x) => x.textContent) : [], evOpen: ev ? ev.open : null, quotes: c ? c.querySelectorAll('.cx-quote').length : 0,
        quoteVisible: ev ? [...ev.querySelectorAll('.cx-quote')].some((q) => q.offsetParent !== null) : null, noPrint: ev ? ev.classList.contains('no-print') : null, text: s ? s.innerText : '' };`);
    ok(L2.has && /^S3 · Escalating conflict/.test(L2.stage) && L2.preds.length === 1 && /^Met: /.test(L2.preds[0]), 'the exchange shows its stage and the rule that was met', L2);
    const SUM = await p.eval(`const E = (await import('/js/state.js')).S.result.escalation; const t = document.querySelector('.cx-section .esc-sum'); return { text: t ? t.innerText.replace(/\\s+/g, ' ').trim() : null, messages: E.summary.messages, episodes: E.summary.episodes };`);
    ok(SUM.text === `Messages ${SUM.messages} in ${SUM.episodes} ${SUM.episodes === 1 ? 'exchange' : 'exchanges'}` && SUM.messages > SUM.episodes, 'the first card says how many messages there are and then how many exchanges they make ("Messages 50 in 3 exchanges"), never "3 of 50 messages"', SUM);
    const T5 = await p.eval(`const E = (await import('/js/state.js')).S.result.escalation; const t = [...document.querySelectorAll('.cx-section .esc-sum')].find((e) => /Set aside for the safety process/.test(e.innerText)); return { text: t ? t.innerText.replace(/\\s+/g, ' ').trim() : null, n: (E.safety_queue || []).length };`);
    ok(!!T5.text && new RegExp(`^Set aside for the safety process ${T5.n} ${T5.n === 1 ? 'message' : 'messages'} `).test(T5.text), 'the tile of the set-aside messages says "1 message" for one and "N messages" for more', T5);
    ok(/First observed in this transcript: P1/.test(L2.roles) && !/initiator|instigator|aggressor/i.test(L2.text), 'who was first seen is named with the wording "first observed in this transcript" and a pseudonym, never an initiator', L2.roles);
    ok(L2.evOpen === false && L2.quotes > 0 && L2.noPrint === true, 'the quotes are behind a reviewer-only click: closed at first, and not in a printed report', L2);
    await p.eval(`document.querySelector('.cx-evidence summary').click(); await new Promise((r) => setTimeout(r, 200)); return 1;`);
    ok(await p.eval(`return [...document.querySelectorAll('.cx-evidence .cx-quote')].some((q) => q.offsetParent !== null && /Made-up words of message/.test(q.textContent));`), 'opening it shows the messages (number, time, strength, words)');
    ok(/Confidence: unassessed/.test(await p.eval(`const d = document.querySelector('.cx-basis'); d.open = true; return d.innerText;`)), 'every exchange says confidence is unassessed and what the evidence is');
    await TAB(p, 1);
    // the yellow flag where the escalation started, and the line fitted to all the messages (not only the first and the last third)
    const Fq = await p.eval(`const E = (await import('/js/state.js')).S.result.escalation; const flags = [...document.querySelectorAll('.esc-stage .esc-badge.y')], reds = [...document.querySelectorAll('.esc-stage .esc-badge.r')]; const want_r = E.episodes.filter((e) => e.stage === 'S3' || e.stage === 'S4').map((e) => e.stage_timeline.find((x) => x.stage === 'S3' || x.stage === 'S4').n); const st = document.querySelector('.esc-stage').getBoundingClientRect();
      return { want: E.escalation_starts.map((x) => x.n), wantR: want_r, reds: reds.map((f) => ({ label: f.getAttribute('aria-label'), text: f.textContent, bg: getComputedStyle(f).backgroundColor, w: Math.round(f.getBoundingClientRect().width) })), flags: flags.map((f) => ({ label: f.getAttribute('aria-label'), x: Number(f.style.getPropertyValue('--x')), left: Math.round(f.getBoundingClientRect().left - st.left), w: Math.round(f.getBoundingClientRect().width), text: f.textContent, bg: getComputedStyle(f).backgroundColor })), line: !!document.querySelector('.esc-fit .esc-fit-line'), thirds: document.querySelectorAll('.esc-level').length, text: document.querySelector('.esc-trend').innerText, legend: [...document.querySelectorAll('.esc-legend li')].map((l) => l.textContent.trim()), cardText: document.querySelector('.esc-card').innerText };`);
    ok(Fq.flags.length === Fq.want.length && Fq.flags.length >= 1 && Fq.flags.every((f, i) => new RegExp(`^Escalation started here: message ${Fq.want[i]}\\b`).test(f.label) && f.x > 0 && f.x < 100 && f.w >= 22 && f.text === 'Y' && /227, 180, 63/.test(f.bg)), 'a yellow Y flag marks where the escalation started on the chart, over the bar of its first message', Fq);
    ok(Fq.reds.length === Fq.wantR.length && Fq.reds.length >= 1 && Fq.reds.every((f, i) => new RegExp(`^It turned into conflict here: message ${Fq.wantR[i]}\\b`).test(f.label) && f.text === 'R' && /174, 54, 36/.test(f.bg)), 'a red R flag marks where it turned into conflict, over the bar of that message', Fq);
    ok(Fq.line && Fq.thirds === 0 && /Across all the messages read, the share with strong wording (went up|went down|stayed about the same)/.test(Fq.text) && /comes from a simple rule\. It compares only the first third/.test(Fq.text) && Fq.legend.length <= 8 && Fq.legend.some((x) => /Yellow flag: escalation starts/.test(x)) && Fq.legend.some((x) => /Red flag: it turns into conflict/.test(x)), 'the chart has a thin line of the recent level, the legend is short, and the page says why the label looks only at the first and last third', Fq);
    ok(/Escalation started at message \d+/.test(Fq.text) && /It turned into conflict at message \d+/.test(Fq.text) && /The strongest bar is .* in every 100 messages/.test(Fq.text), 'the page also says it in words: where it started, where it turned into conflict, the strongest bar');
    const PG = await p.eval(`const c = document.querySelector('.pg-card'); return { steps: c ? c.querySelectorAll('.pg-step').length : 0, flags: c ? [...c.querySelectorAll('.pg-step .esc-badge')].map((b) => b.textContent).join('') : '', figs: c ? c.querySelectorAll('.pg-ex').length : 0, cols: c ? c.querySelectorAll('.pg-col').length : 0, y: c ? c.querySelectorAll('.pg-col .esc-badge.y').length : 0, r: c ? c.querySelectorAll('.pg-col .esc-badge.r').length : 0, text: c ? c.innerText : '', over: document.documentElement.scrollWidth <= document.documentElement.clientWidth };`);
    ok(PG.steps === 4 && PG.flags === 'YR' && PG.figs >= 1 && PG.cols >= 3 && PG.y >= 1 && PG.r >= 1 && /Made-up example/.test(PG.text) && /It turned into conflict at message \d+/.test(PG.text) && !/Made-up words of message/.test(PG.text) && PG.over, 'under the chart, diagrams show how escalation progresses: four steps with the Y and R flags, and the exchanges of this chat with message numbers only', PG);
    // under each exchange of "How escalation progresses": read the messages, and review it to teach Ollama
    const RD = await p.eval(`const f = document.querySelector('.pg-ex'); const d = f.querySelector('details.pg-read'); const before = d.open; d.open = true; await new Promise((r) => setTimeout(r, 150));
      return { has: !!d, noPrint: d.classList.contains('no-print'), before, after: [...f.querySelectorAll('.cx-quote')].some((q) => q.offsetParent !== null && /Made-up words of message/.test(q.textContent)), h: Math.round(d.querySelector('summary').getBoundingClientRect().height) };`);
    ok(RD.has && RD.noPrint && !RD.before && RD.after && RD.h >= 43.5, 'each exchange has "Read the messages" for a reviewer: closed at first, not printed, and it shows the messages when opened', RD);
    const BTN = await p.eval(`const b = document.querySelector('.pg-ex [data-review-exchange]'); const r = b.getBoundingClientRect(); return { has: !!b, h: Math.round(r.height), teachHere: !!document.querySelector('.pg-teach'), note: /Review section/.test(document.querySelector('.pg-card').innerText) };`);
    ok(BTN.has && BTN.h >= 43.5 && !BTN.teachHere && BTN.note, 'each exchange has a "Review this exchange" button, and Teach Ollama is not on this page: it is in the Review section', BTN);
    await p.eval(`document.querySelector('.pg-ex [data-review-exchange]').click(); await new Promise((r) => setTimeout(r, 700)); return 1;`);
    const RV = await p.eval(`const root = document.querySelector('.rv-overlay'); if (!root) return null; const card = root.querySelector('.rx-card'); const ex = card && card.querySelector('.rx-ex');
      const btn = card.querySelector('.pg-teach button.btn-primary'), box = card.querySelector('.pg-teach input[type=checkbox]');
      const out = { overlay: true, ex: card.querySelectorAll('.rx-ex').length, q: ex.querySelectorAll('fieldset.pg-q').length, focus: document.activeElement === ex, read: !!ex.querySelector('details.pg-read'), disabled0: btn.disabled, status0: card.querySelector('.pg-teach [role=status]').textContent };
      const pick = (i, v) => { ex.querySelectorAll('fieldset.pg-q')[i].querySelector('input[value=' + v + ']').click(); };
      pick(0, 'right'); pick(1, 'wrong'); pick(2, 'not_sure'); out.disabledNoConsent = btn.disabled; box.click(); await new Promise((r) => setTimeout(r, 100)); out.enabled = !btn.disabled; out.status1 = card.querySelector('.pg-teach [role=status]').textContent; out.done = ex.querySelector('.pg-done').textContent;
      const orig = URL.createObjectURL; URL.createObjectURL = (b) => { b.text().then((t) => { window.__teach = t; }); return orig.call(URL, b); };
      btn.click(); await new Promise((r) => setTimeout(r, 400)); URL.createObjectURL = orig; out.file = window.__teach; out.status2 = card.querySelector('.pg-teach [role=status]').textContent; return out;`);
    let line = null; try { line = JSON.parse((RV.file || '').trim().split('\n')[0]); } catch (e) { line = null; }
    ok(RV && RV.overlay && RV.ex >= 1 && RV.q === 3 && RV.focus && RV.read && RV.disabled0 && /Check at least one item/.test(RV.status0) && RV.disabledNoConsent && RV.enabled && /^1 exchange checked\./.test(RV.status1) && RV.done === '3 of 3 answered.', 'the Review section opens on that exchange with its messages, three questions, and a teaching file that needs an answer and a tick', RV);
    ok(line && line.task === 'escalation_exchange' && line.answers.start === 'right' && line.answers.conflict === 'wrong' && line.answers.stage === undefined && line.messages.length >= 2 && typeof line.messages[0].text === 'string' && /^The file ptb-escalation-teaching-.*\.jsonl was saved/.test(RV.status2) && (RV.file.trim().split('\n').length === 1), 'the file has the exchange, what PTB said, only the Right and Wrong answers (Not sure is left out) and the messages', { line, s: RV.status2 });
    await p.key('Escape'); await p.sleep(400);
    // a click on the flag opens the escalation model, on the exchange where it started, with a way back
    await p.eval(`document.querySelector('.esc-stage button.esc-badge.y').click(); await new Promise((r) => setTimeout(r, 400)); return 1;`);
    const FC = await p.eval(`const c = document.querySelector('.cx-card.cx-flash'); return { sel: [...document.querySelectorAll('.esc-tabs [role=tab]')].map((b) => b.getAttribute('aria-selected')).join(), card: !!c, ribbon: !!(c && c.querySelector('.cx-ribbon')), focus: document.activeElement === c, back: !!document.querySelector('.pp-back'), chart: !!document.querySelector('.esc-stage') };`);
    ok(FC.sel === 'true,false,false,false,false,false' && FC.card && FC.ribbon && FC.focus && FC.back && !FC.chart, 'a click on the yellow flag opens the Escalation tab on the exchange where it started (model and stage diagram), with a Back to Traction button', FC);
    await p.eval(`document.querySelector('.pp-back').click(); await new Promise((r) => setTimeout(r, 400)); return 1;`);
    ok(await p.eval(`return document.querySelectorAll('.esc-tabs [role=tab]')[1].getAttribute('aria-selected') === 'true' && !!document.querySelector('.esc-stage') && !document.querySelector('.pp-back');`), 'Back to Traction returns to the chart');
    // the simple Sensitivity meter: four levels, the same one as on Results, and it changes what this page shows
    const pickLevel = (k) => p.eval(`document.querySelector('.sens input[value=${k}]').click(); await new Promise((r) => setTimeout(r, 400)); const S = (await import('/js/state.js')).S; const n = [...document.querySelectorAll('#esc-panel > .esc-sums .hm-big')].map((e) => e.firstChild.textContent); return { sens: S.sensitivity, checked: document.querySelector('.sens input:checked').value, yellow: n[2], red: n[1], say: document.querySelector('.sens-say').textContent, focus: document.activeElement && document.activeElement.value };`);
    const SN0 = await p.eval(`const r = [...document.querySelectorAll('.sens input')]; return { n: r.length, labels: [...document.querySelectorAll('.sens label')].map((l) => l.textContent.trim()).join(), checked: document.querySelector('.sens input:checked').value, h: Math.round(document.querySelector('.sens label').getBoundingClientRect().height) };`);
    const SN1 = await pickLevel('careful'), SN2 = await pickLevel('sensitive'), SN3 = await pickLevel('balanced');
    ok(SN0.n === 4 && SN0.labels === 'Careful,Balanced,Sensitive,Very sensitive' && SN0.checked === 'balanced' && SN0.h >= 43.5 && SN1.sens === 'careful' && SN1.yellow === '0' && Number(SN1.red) > 0 && /Only very strong/.test(SN1.say) && SN1.focus === 'careful' && SN2.sens === 'sensitive' && Number(SN2.yellow) > 0 && /early tension/.test(SN2.say) && SN3.checked === 'balanced', 'a simple Sensitivity meter with four levels: Careful keeps only very strong wording, the level is the same as on Results, and the focus stays on it', { SN0, SN1, SN2, SN3 });
    // no title above the chart; a calendar date and an exact time for the start and the end
    ok(!/Strong wording along the chat/.test(await p.eval(`return document.querySelector('main').innerText;`)), 'the title "Strong wording along the chat" is gone');
    await p.eval(`document.querySelector('.esc-seg input[value=time]').click(); await new Promise((r) => setTimeout(r, 400)); return 1;`);
    const W0 = await p.eval(`const f = document.querySelector('.esc-win-from'), t = document.querySelector('.esc-win-to'); return { has: !!f && !!t, type: f && f.type, min: f && f.min, max: f && f.max, h: f && Math.round(f.getBoundingClientRect().height), axis: [...document.querySelectorAll('.esc-axis span')].map((e) => e.textContent), cols: document.querySelectorAll('.esc-col').length };`);
    await p.eval(`const f = document.querySelector('.esc-win-from'); f.value = '2026-10-15T00:00'; f.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 400)); return 1;`);
    const W1 = await p.eval(`return { axis: [...document.querySelectorAll('.esc-axis span')].map((e) => e.textContent), cols: document.querySelectorAll('.esc-col').length, reset: !!document.querySelector('.esc-win .btn'), focus: document.activeElement && document.activeElement.className };`);
    await p.eval(`const t = document.querySelector('.esc-win-to'); t.value = '2026-10-14T00:00'; t.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 400)); return 1;`);
    const W2 = await p.eval(`const e = document.querySelector('.esc-win .field-error'); return { err: e && e.textContent, axis: document.querySelectorAll('.esc-axis span')[0].textContent };`);
    await p.eval(`document.querySelector('.esc-win .btn').click(); await new Promise((r) => setTimeout(r, 400)); return 1;`);
    const W3 = await p.eval(`return { axis: document.querySelectorAll('.esc-axis span')[0].textContent, cols: document.querySelectorAll('.esc-col').length, reset: !!document.querySelector('.esc-win .btn') };`);
    ok(W0.has && W0.type === 'datetime-local' && /^2026-10-12T09:10$/.test(W0.min) && /^2026-10-16T17:40$/.test(W0.max) && W0.h >= 43.5 && /^Oct 15/.test(W1.axis[0]) && W1.cols > 0 && W1.cols < W0.cols && W1.reset && /esc-win-from/.test(W1.focus) && /^The start must be before the end\./.test(W2.err || '') && /^Oct 12/.test(W2.axis), 'the chart can start and end at a calendar date and an exact time (min and max are the first and last message), and an end before the start says so', { W0, W1, W2 });
    ok(/^Oct 12/.test(W3.axis) && W3.cols === W0.cols && !W3.reset, 'Whole chat shows everything again', W3);
    // the black, green and resolved flags on the chart
    const BF = await p.eval(`const E = (await import('/js/state.js')).S.result.escalation; const q = (k) => [...document.querySelectorAll('.esc-stage .esc-badge.' + k)];
      return { b: q('b').length, g: q('g').length, ok: q('ok').length, wantB: E.toxic.incidents.length, wantG: E.green_flags.length, okText: q('ok').map((x) => x.textContent).join(''), gLabel: q('g')[0] && q('g')[0].getAttribute('aria-label'), text: document.querySelector('.esc-trend').innerText, legend: [...document.querySelectorAll('.esc-legend li')].map((l) => l.textContent.trim()) };`);
    ok(BF.b === 1 && BF.g >= 1 && BF.g <= BF.wantG && BF.ok === 1 && BF.okText === '\u2713' && /^A calming message: message \d+/.test(BF.gLabel) && /A High Risk behaviour \(black flag\) is held at message 30/.test(BF.text) && /It calmed down and was resolved at message \d+.*in \d+ steps?\./.test(BF.text) && BF.legend.some((x) => /Black flag: a High Risk behaviour/.test(x)) && BF.legend.some((x) => /Green flag/.test(x)) && BF.legend.some((x) => /Resolved/.test(x)), 'the chart has a black flag only for a behaviour held by the High Risk module (never for insults or aggression), and green and resolved flags, in the legend and in the sentences', BF);
    const bflags = (k) => p.eval(`document.querySelector('.sens input[value=${k}]').click(); await new Promise((r) => setTimeout(r, 450)); return document.querySelectorAll('.esc-stage .esc-badge.b').length;`);
    const [bc, bs, bb] = [await bflags('careful'), await bflags('sensitive'), await bflags('balanced')];
    ok(bc === 1 && bs === 2 && bb === 1, 'the Sensitivity meter keeps the black flags of the High Risk module: Careful and Balanced show the urgent one, Sensitive adds the question', { bc, bs, bb });
    // the subtab De-escalation
    await p.eval(`document.querySelectorAll('.esc-tabs [role=tab]')[2].click(); await new Promise((r) => setTimeout(r, 500)); return 1;`);
    const DE = await p.eval(`const t = [...document.querySelectorAll('#esc-panel > .esc-sums .esc-sum')].map((e) => e.innerText.replace(/\\s+/g, ' ')); const c = document.querySelector('.pg-calm'); const fig = document.querySelector('.pg-card .ix');
      return { tiles: t, bars: document.querySelectorAll('.esc-col i.bar.calm').length, gs: document.querySelectorAll('.esc-stage .esc-badge.g').length, oks: document.querySelectorAll('.esc-stage .esc-badge.ok').length, line: !!document.querySelector('.esc-fit .esc-fit-line.hot'), seg: !!document.querySelector('.esc-seg'), steps: c ? c.querySelectorAll('.pg-step').length : 0, cflags: c ? [...c.querySelectorAll('.esc-badge')].map((b) => b.textContent).join('') : '', fig: !!fig, figBadges: fig ? [...fig.querySelectorAll('.ix-b')].map((b) => b.textContent).join('') : '', read: !!document.querySelector('.pg-card details.pg-read'), review: !!document.querySelector('.pg-card [data-review-exchange]'), text: document.querySelector('#esc-panel').innerText, over: document.documentElement.scrollWidth <= document.documentElement.clientWidth };`);
    ok(/Exchanges resolved 1 of 1/.test(DE.tiles[0]) && /Steps to resolve \d+ steps?/.test(DE.tiles[1]) && /Green flags \d+ messages/.test(DE.tiles[2]) && DE.bars > 0 && DE.gs >= 1 && DE.oks === 1 && DE.line && DE.seg && DE.steps === 4 && /G/.test(DE.cflags) && DE.cflags.includes('✓') && DE.over, 'the De-escalation subtab shows how many exchanges were resolved and in how many steps, a graph of the calming messages (green bars, red line to compare) and the steps of calming down', DE);
    ok(DE.fig && /Y/.test(DE.figBadges) && /R/.test(DE.figBadges) && /B/.test(DE.figBadges) && /G/.test(DE.figBadges) && DE.figBadges.includes('✓') && DE.read && DE.review && /was resolved at message \d+.* in \d+ steps?\./.test(DE.text) && /Minute by minute, exchange #1/.test(DE.text), 'under it, the exchange of this chat drawn minute by minute with the yellow, red, black and green flags and the tick, with the messages and a Review button', DE);
    await p.eval(`document.querySelectorAll('.esc-tabs [role=tab]')[0].click(); await new Promise((r) => setTimeout(r, 500)); return 1;`);
    const RC = await p.eval(`const c = document.querySelector('.cx-card'); return { chip: c && c.querySelector('.cx-resolved') && c.querySelector('.cx-resolved').textContent, tile: [...document.querySelectorAll('.esc-sum.green')].map((e) => e.innerText.replace(/\\s+/g, ' ')).join('|') };`);
    ok(/Resolved in \d+ steps?/.test(RC.chip || '') && /Calmed down \d+ resolved/.test(RC.tile), 'the exchange says it was resolved, in how many steps, and the summary has a Calmed down tile', RC);
    await TAB(p, 1);
    await p.eval(`document.querySelector('.esc-seg input[value=conversation]').click(); await new Promise((r) => setTimeout(r, 300)); return 1;`);
    // the subtab "Toxic escalation"
    const tabs = await p.eval(`return [...document.querySelectorAll('.esc-tabs [role=tab]')].map((b) => [b.textContent.trim(), b.getAttribute('aria-selected'), Math.round(b.getBoundingClientRect().height)]);`);
    ok(tabs.length === 6 && tabs[5][0] === 'FEM' && tabs[0][0] === 'Escalation' && tabs[1][0] === 'Traction' && tabs[2][0] === 'De-escalation' && tabs[3][0] === 'Toxic escalation' && tabs[4][0] === 'Disagreement' && tabs[1][1] === 'true' && tabs.every((x) => x[2] >= 43.5), 'the Escalation page has six subtabs, Escalation, Traction, De-escalation, Toxic escalation, Disagreement and FEM (44 px high)', tabs);
    await p.eval(`document.querySelectorAll('.esc-tabs [role=tab]')[3].click(); await new Promise((r) => setTimeout(r, 400)); return 1;`);
    const X = await p.eval(`const panel = document.getElementById('esc-panel'); const c = panel.querySelector('.cx-card:not(.bk-card)'); const ev = c && c.querySelector('.cx-evidence');
      return { sel: [...document.querySelectorAll('.esc-tabs [role=tab]')].map((b) => b.getAttribute('aria-selected')), focus: document.activeElement && document.activeElement.id, tiles: panel.querySelectorAll('.esc-sum').length, cards: panel.querySelectorAll('.cx-card').length, steps: c ? c.querySelectorAll('.cx-step').length : 0, toxic: c ? c.querySelectorAll('.cx-step.toxic').length : 0, startFlag: c ? c.querySelectorAll('.cx-step.start .esc-start').length : 0, lines: c ? c.querySelector('.cx-lines').innerText : '', kinds: c ? [...c.querySelectorAll('.cx-kinds li')].map((l) => l.textContent) : [], evOpen: ev ? ev.open : null, noPrint: ev ? ev.classList.contains('no-print') : null, quotes: c ? c.querySelectorAll('.cx-quote').length : 0, escPanelGone: !document.querySelector('.esc-seg'), text: panel.innerText };`);
    ok(X.sel.join() === 'false,false,false,true,false,false' && X.focus === 'esc-tab-toxic' && X.tiles >= 4 && X.cards >= 1 && X.escPanelGone, 'the subtab Toxic escalation shows its own summary and its exchanges, and the chart of the other subtab is not there', X);
    ok(X.steps >= 2 && X.toxic >= 1 && X.startFlag === 1 && /It built up in \d+ steps?/.test(X.lines) && X.kinds.includes('Insult'), 'each exchange shows the steps that led to the toxic messages, with the yellow flag on the step where the escalation started', X);
    ok(X.evOpen === false && X.noPrint === true && X.quotes > 0, 'the messages themselves are behind a reviewer-only click, closed at first and not printed', X);
    ok(!/initiator|instigator|aggressor/i.test(X.text), 'no word that names a person as the start of it', X.text.slice(0, 120));
    // black flags (High Risk) in Toxic escalation, with the graph and the quotes, the way the yellow, red and green flags are shown
    const BKT = await p.eval(`const s = document.querySelector('.bk-section'); const c = s && s.querySelector('.bk-card'); const d = c && c.querySelector('details.cx-evidence'); if (d) d.open = true; await new Promise((r) => setTimeout(r, 200));
      return { has: !!s, cards: s ? s.querySelectorAll('.bk-card').length : 0, h2: s && s.querySelector('h2').textContent, figure: !!(c && c.querySelector('.ix')), figB: c ? [...c.querySelectorAll('.ix-b')].map((b) => b.textContent).join('') : '', kinds: c ? [...c.querySelectorAll('.cx-kinds li')].map((l) => l.textContent) : [], noPrint: d && d.classList.contains('no-print'),
        quote: c ? [...c.querySelectorAll('.cx-quote')].some((q) => q.offsetParent !== null && /Made-up words of message 30/.test(q.textContent)) : false, review: !!(c && c.querySelector('[data-review-match]')), first: s && s === document.querySelector('#esc-panel > section') };`);
    ok(BKT.has && BKT.cards === 1 && BKT.h2 === 'Black flags: danger and hate' && BKT.figure && BKT.figB.includes('B') && BKT.figB.includes('Y') && BKT.kinds.includes('Exposure threat for compliance') && BKT.noPrint && BKT.quote && BKT.review, 'Toxic escalation shows the black flags of High Risk, for each exchange: its graph minute by minute, what was held, the messages behind a reviewer-only click and a Review button', BKT);
    // Toxic library names and High Risk on this tab: the section "What the libraries found", and an amber triangle on each step with a Toxic match (hover shows the type; names and message numbers only)
    const TXL = await p.eval(`const s = document.querySelector('.tx-lib'); const tris = [...document.querySelectorAll('.cx-step .tx-tri')];
      return { has: !!s, h2: s && s.querySelector('h2').textContent, rows: s ? [...s.querySelectorAll('.tx-row')].map((r) => r.textContent) : [], text: s ? s.textContent : '', tris: tris.length, tips: tris.map((t) => t.getAttribute('title')), labels: tris.map((t) => t.getAttribute('aria-label')), role: tris.every((t) => t.getAttribute('role') === 'img' && t.tabIndex === 0), ids: [...document.querySelectorAll('.cx-step')].filter((x) => x.querySelector('.tx-tri')).map((x) => x.dataset.n), cls: tris[0] ? getComputedStyle(tris[0]).backgroundColor : '' };`);
    ok(TXL.has && TXL.h2 === 'What the libraries found' && TXL.rows.some((r) => /Name-calling/.test(r) && /TX-A01/.test(r)) && TXL.rows.some((r) => /Blaming a group/.test(r) && /About who someone is/.test(r)) && TXL.rows.some((r) => /Exposure threat for compliance/.test(r) && /#30/.test(r)), 'Toxic escalation lists the Toxic names (with their library id and the identity note) and the High Risk matches, by message number', TXL);
    ok(TXL.tris >= 1 && TXL.tips.every((t, i) => /^Toxic: /.test(t) && t === TXL.labels[i]) && TXL.tips.some((t) => /Name-calling/.test(t)) && TXL.role && /224, ?162, ?26/.test(TXL.cls), 'an amber triangle marks each step with a Toxic match; its hover text and its spoken label give the Toxic type, and it can be reached by keyboard', TXL);
    ok(!/Made-up words of message/.test(TXL.text) && /never changes a stage or a flag/.test(TXL.text) && /never a conclusion about anyone/.test(TXL.text), 'the list shows no words of the chat and says a name never changes a stage or a flag', TXL.text.slice(0, 200));
    await p.eval(`document.querySelectorAll('.esc-tabs [role=tab]')[0].click(); await new Promise((r) => setTimeout(r, 500)); return 1;`);
    const BKC = await p.eval(`const c = document.querySelector('.cx-card:not(.bk-card)'); const d = [...c.querySelectorAll('details.cx-evidence')].find((x) => /Black flags in this exchange/.test(x.querySelector('summary').textContent)); if (d) d.open = true; await new Promise((r) => setTimeout(r, 150));
      return { chip: c.querySelector('.cx-black') && c.querySelector('.cx-black').textContent.trim(), rows: d ? d.querySelectorAll('.cx-ev').length : 0, quote: d ? /Made-up words of message 30/.test(d.innerText) : false };`);
    ok(/B1blackflag/.test((BKC.chip || '').replace(/\s+/g, '')) && BKC.rows === 1 && BKC.quote, 'the exchange card of the Escalation tab says how many black flags it holds and shows them with their words behind the reviewer click', BKC);
    await p.eval(`document.querySelectorAll('.esc-tabs [role=tab]')[3].click(); await new Promise((r) => setTimeout(r, 500)); return 1;`);
    ok(await p.eval(`const f = document.querySelector('.cx-card:not(.bk-card) .ix'); return !!f && [...f.querySelectorAll('.ix-b')].map((b) => b.textContent).join('').includes('Y') && f.querySelectorAll('.ix-col').length >= 5 && /Minute by minute/.test(f.innerText) && f.getBoundingClientRect().width > 200;`), 'each toxic exchange has the graph minute by minute, with its flags');
    await p.eval(`document.querySelectorAll('.esc-tabs [role=tab]')[3].dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft', bubbles: true })); await new Promise((r) => setTimeout(r, 300)); return 1;`);
    ok(await p.eval(`return document.querySelectorAll('.esc-tabs [role=tab]')[2].getAttribute('aria-selected') === 'true' && !!document.querySelector('.esc-seg');`), 'the arrow keys move between the subtabs');
    await TAB(p, 1);
    // the switch
    await p.eval(`document.getElementById('main').scrollTop = 120; return 1;`);
    const before = await p.eval(`return document.getElementById('main').scrollTop;`);
    await p.eval(`${SLEEP} document.querySelector('.esc-seg input[value=time]').click(); await sleep(400); return 1;`);
    const t = await p.eval(`const ax = [...document.querySelectorAll('.esc-axis span')].map((e) => e.textContent); return { mode: document.querySelector('.esc-seg input:checked').value, cols: document.querySelectorAll('.esc-col').length, axis: ax, focus: document.activeElement && document.activeElement.value, top: document.getElementById('main').scrollTop, times: document.querySelectorAll('.esc-chips li span').length };`);
    ok(t.mode === 'time' && /^Oct 12/.test(t.axis[0]) && /^Oct 16/.test(t.axis[2]) && /in each bar/.test(t.axis[1]) && t.cols >= 2 && t.cols <= 36, 'by real time the bars are slots of real time (12 October to 16 October), at most 36', t);
    ok(t.focus === 'time' && t.top === before && t.times > 0, 'the switch redraws in place: the focus stays on it, the page does not jump, and the moments now carry their times', { t, before });
    // the length of each bar, in real time
    const opts = await p.eval(`const s = document.querySelector('.esc-step'); return { opts: s ? [...s.options].map((o) => o.textContent) : null, h: s ? Math.round(s.getBoundingClientRect().height) : 0, label: document.querySelector('.esc-step-label') && document.querySelector('.esc-step-label').textContent };`);
    ok(opts.opts && opts.opts.join('|') === 'Automatic|Every minute|Every 10 minutes|Every 30 minutes|Every hour|Every 12 hours|Every 24 hours|Custom' && opts.h >= 43.5 && opts.label === 'Time of each bar', 'in real time the page offers the length of each bar: every minute, 10 minutes, 30 minutes, an hour, 12 hours, 24 hours, custom (or Automatic)', opts);
    const pick = (v) => p.eval(`const s = document.querySelector('.esc-step'); s.value = '${v}'; s.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 350)); const ax = [...document.querySelectorAll('.esc-axis span')].map((e) => e.textContent); return { axis: ax, bars: document.querySelectorAll('.esc-col').length, gaps: document.querySelectorAll('.esc-col.gap-before').length, note: (document.querySelector('.esc-stepnote') || {}).textContent || '', skip: /left out/.test(document.querySelector('.esc-timebar').innerText), focus: document.activeElement && document.activeElement.className, flags: document.querySelectorAll('.esc-stage .esc-badge').length };`);
    let q1 = await pick(60);
    ok(/^1 minute in each bar/.test(q1.axis[1]) && q1.bars >= 10 && q1.bars <= 40 && q1.skip && q1.gaps >= 1 && /esc-step/.test(q1.focus), 'every minute: a bar for each minute that has messages, the quiet periods left out and marked, and the focus stays on the list', q1);
    let q2 = await pick(600);
    ok(/^10 minutes in each bar/.test(q2.axis[1]) && q2.bars <= 40 && q2.skip && q2.flags >= 1, 'every 10 minutes', q2);
    let q3 = await pick(1800); ok(/^30 minutes in each bar/.test(q3.axis[1]) && q3.bars <= 40, 'every 30 minutes', q3);
    let q4 = await pick(3600); ok(/^1 hour in each bar/.test(q4.axis[1]), 'every hour', q4);
    let q5 = await pick(43200); ok(/^12 hours in each bar/.test(q5.axis[1]) && q5.bars <= 12, 'every 12 hours', q5);
    let q6 = await pick(86400); ok(/^1 day in each bar/.test(q6.axis[1]) && q6.bars <= 6 && /^Oct 12/.test(q6.axis[0]) && !q6.skip, 'every 24 hours: a bar for each day, with the date', q6);
    let q7 = await pick('custom');
    const cu = await p.eval(`const n = document.querySelector('.esc-custom-n'), u = document.querySelector('.esc-custom-u'); return { has: !!n && !!u, v: n && n.value, units: u ? [...u.options].map((o) => o.textContent).join() : '', hn: n ? Math.round(n.getBoundingClientRect().height) : 0, axis: [...document.querySelectorAll('.esc-axis span')][1].textContent };`);
    ok(cu.has && cu.v === '90' && cu.units === 'minutes,hours,days' && cu.hn >= 43.5 && /^90 minutes in each bar/.test(cu.axis), 'Custom: a number and minutes, hours or days (90 minutes to begin with), 44 px high', cu);
    await p.eval(`const n = document.querySelector('.esc-custom-n'); n.value = '2'; const u = document.querySelector('.esc-custom-u'); u.value = '3600'; u.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 350)); return 1;`);
    ok(await p.eval(`return /^2 hours in each bar/.test([...document.querySelectorAll('.esc-axis span')][1].textContent) && document.querySelector('.esc-custom-n').value === '2';`), 'Custom: 2 hours gives bars of 2 hours');
    await p.eval(`const n = document.querySelector('.esc-custom-n'); n.value = '0'; n.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 350)); return 1;`);
    const bad = await p.eval(`const e = document.querySelector('.esc-timebar .field-error'); return { err: e && e.textContent, axis: [...document.querySelectorAll('.esc-axis span')][1].textContent, focus: document.activeElement && document.activeElement.className };`);
    ok(bad.err === 'Enter a whole number from 1 to 9999.' && /^2 hours in each bar/.test(bad.axis) && /esc-custom-n/.test(bad.focus), 'a number that is not allowed is refused in plain words, the bars stay as they were and the focus stays', bad);
    await p.eval(`const s = document.querySelector('.esc-step'); s.value = 'auto'; s.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 300)); return 1;`);
    // a long chat: a length that would give too many bars is stepped up, and the page says so
    const big = await p.eval(`const m = await import('/js/escalation.js'); const n = Array.from({ length: 1500 }, (_, i) => i + 1), s = n.map((i) => (i - 1) * 60); const R = { times: { base: '2026-10-12T09:00:00', n, s } };
      const d = m.byTime(R, {}, { yellow: [10, 400], red: [900] }, [], 60); const a = m.byTime(R, {}, { yellow: [], red: [] }, [], 'auto');
      return { w: d.width, bars: d.slots.length, note: d.note, autoBars: a.slots.length, autoNote: a.note, lw: [60, 600, 5400, 86400, 172800, 45].map(m.lengthWords) };`);
    ok(big.w > 60 && big.bars <= 400 && /^1 minute in each bar would give more than 400 bars\. The page shows .* in each bar instead\.$/.test(big.note) && big.autoNote === '' && big.autoBars <= 36 && big.lw.join('|') === '1 minute|10 minutes|90 minutes|1 day|2 days|45 seconds', 'more than 400 bars is never drawn: the length is stepped up and the page says so; Automatic gives at most 36 bars', big);
    await p.eval(`${SLEEP} document.querySelector('.esc-seg input[value=conversation]').click(); await sleep(300); return 1;`);
    ok(await p.eval(`return !document.querySelector('.esc-timebar');`), 'in the order of the conversation there is no time to choose');
    ok((await p.eval(`return document.querySelectorAll('.esc-col').length;`)) === d.series, 'back to the order of the conversation');
    ok(p.logs.length === 0, 'no error in the console (page)', p.logs);
    await p.close();
  }
  /* ======== an older server: no times, no heat ======== */
  {
    const p = await open('&oldtracks=1');
    await p.eval(RUN(['escalation'])); await p.eval(GO); await TAB(p, 1);
    const r = await p.eval(`const i = document.querySelector('.esc-seg input[value=time]'); return { off: !!i && i.disabled, mode: document.querySelector('.esc-seg input:checked').value, cols: document.querySelectorAll('.esc-col').length, text: document.querySelector('main').innerText.slice(0, 80) };`);
    ok(r.off && r.mode === 'conversation' && r.cols > 0, 'a result with no times: "By real time" is off and the page still shows the conversation view', r);
    await p.close();
  }
  /* ======== Home ======== */
  {
    const p = await open();
    await p.eval(RUN(['escalation', 'conflict'])); await p.eval(`${SLEEP} location.hash = '#home'; await sleep(700); return 1;`);
    ok(await p.eval(`const b = document.querySelector('.hm-tile [data-open-escalation]'); return !!b && /Escalation over time/.test(b.textContent) && b.getBoundingClientRect().height >= 43.5;`), 'Home has "Escalation over time" in the Tracks tile');
    await p.eval(`document.querySelector('.hm-tile [data-open-escalation]').click(); await new Promise((r) => setTimeout(r, 500)); return 1;`);
    ok((await p.eval(PAGE)).step === 'escalation', 'it opens the page');
    await p.close();
  }
  /* ======== the frame and a phone ======== */
  {
    const p = await open('', { width: 1280, height: 700 });
    await p.eval(RUN(['escalation'])); await p.eval(GO);
    const r = await p.eval(`const m = document.getElementById('main'); return { w: document.scrollingElement.scrollHeight - innerHeight, y: scrollY, oy: getComputedStyle(m).overflowY, over: m.scrollHeight - m.clientHeight };`);
    ok(r.w <= 0 && r.y === 0 && r.oy === 'auto' && r.over > 0, 'on a wide window the window does not scroll; the page scrolls in its own pane', r);
    // the arrow back to the top: hidden at the top, shown after scrolling down, and it goes back to the top
    await p.eval(`document.querySelectorAll('.esc-tabs [role=tab]')[1].click(); await new Promise((r) => setTimeout(r, 350)); return 1;`);
    const T0 = await p.eval(`const b = document.getElementById('to-top'); return { has: !!b, hidden: b.hidden, label: b.getAttribute('aria-label') };`);
    await p.eval(`document.getElementById('main').scrollTop = 1200; await new Promise((r) => setTimeout(r, 300)); return 1;`);
    const T1 = await p.eval(`const b = document.getElementById('to-top'), r = b.getBoundingClientRect(), l = document.querySelector('.chat-launcher').getBoundingClientRect(); return { hidden: b.hidden, w: Math.round(r.width), h: Math.round(r.height), clear: r.bottom <= l.top, inside: r.right <= innerWidth && r.left >= 0 };`);
    await p.eval(`document.getElementById('to-top').click(); await new Promise((r) => setTimeout(r, 1200)); return 1;`);
    const T2 = await p.eval(`return { top: document.getElementById('main').scrollTop, hidden: document.getElementById('to-top').hidden };`);
    ok(T0.has && T0.hidden && T0.label === 'Back to the top' && !T1.hidden && T1.w >= 44 && T1.h >= 44 && T1.clear && T1.inside && T2.top === 0 && T2.hidden, 'an arrow goes back to the top: hidden at the top, shown after scrolling down (44 px, clear of Ask Felixa), and it takes you to the top', { T0, T1, T2 });
    await p.close();
    const q = await open('', { width: 320, height: 700, touch: true });
    await q.eval(RUN(['escalation'])); await q.eval(GO); await TAB(q, 1);
    for (const mode of ['conversation', 'time']) {
      await q.eval(`${SLEEP} document.querySelector('.esc-seg input[value=${mode}]').click(); await sleep(300); return 1;`);
      const s = await q.eval(`const small = [...document.querySelectorAll('main button, main label, main input')].filter((e) => e.offsetParent !== null && e.getBoundingClientRect().height < 43.5 && !e.closest('.esc-legend') && !e.closest('.esc-startflags')).map((e) => [e.tagName, (e.textContent || e.value || '').trim().slice(0, 16), Math.round(e.getBoundingClientRect().height)]);
        return { sw: document.documentElement.scrollWidth, iw: document.documentElement.clientWidth, small: small.filter((x) => x[0] !== 'INPUT') };`);
      ok(s.sw <= s.iw && s.small.length === 0, `at 320 px (${mode}) nothing sticks out sideways and every control is 44 px high`, s);
    }
    await q.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `FAILED: ${count} escalation checks, ${bad} failed` : `ok: ${count} escalation checks passed`);
process.exit(bad ? 1 : 0);
