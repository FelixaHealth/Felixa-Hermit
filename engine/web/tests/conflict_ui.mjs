// Tries the Conflict page (its own item of the menu) in a real Chrome (headless) with the fake backend:
//   - the menu: High Risk sits between Empathy and Review; no analysis: a plain note
//   - graph, incidents, detail, hover, quotes tick box, the links to and from Escalation
//   - 320 px with a finger
// Run: node web/tests/conflict_ui.mjs      (PTB_CHROME sets Chrome)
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
const open = async (size = {}) => { const p = await chrome.page({ width: 1280, height: 900, folds: true, ...size }); await p.goto(`${web.url}&dur=2&home=1`); await p.eval(`localStorage.clear(); return 1;`); await p.goto(`${web.url}&dur=2&home=1`); await p.sleep(500); return p; };
const RUN = (ticks) => `${SLEEP}
  location.hash = '#upload'; await sleep(500); [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the demo chat')).click(); await sleep(900);
  location.hash = '#focus'; await sleep(500); for (const k of ${JSON.stringify(ticks)}) document.querySelector('.track-card[data-key="' + k + '"] input').click(); await sleep(300);
  location.hash = '#engine'; await sleep(500); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300);
  location.hash = '#review'; await sleep(600); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
  for (let i = 0; i < 100 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250);
  return 1;`;
const PAGE = `return { step: document.documentElement.dataset.step, h1: (document.querySelector('main h1') || {}).textContent, text: document.querySelector('main').innerText, area: (document.querySelector('.area-bar [aria-current]') || {}).textContent };`;
const GO = `${SLEEP} location.hash = '#conflict'; await sleep(600); return 1;`;
try {
  {
    const p = await open();
    await p.eval(GO);
    let r = await p.eval(PAGE);
    ok(r.step === 'conflict' && r.h1 === 'Conflict' && /There is no analysis in this visit yet/.test(r.text), 'with no analysis the Conflict page says so and offers to start one', r);
    await p.eval(RUN(['escalation'])); await p.eval(GO);
    r = await p.eval(PAGE);
    ok(r.step === 'conflict' && /Conflict/.test(r.area || ''), 'the menu marks Conflict when the page is open', r);
    const A = await p.eval(`const q = (s) => [...document.querySelectorAll(s)]; return { svg: q('.cf-svg').length, inc: q('.cf-inc').length, tags: q('.cf-tags .cf-tag').map((e) => e.textContent), detail: !!document.querySelector('.cf-detail'), quotes: document.querySelector('.cf-top-r input[type=checkbox]')?.checked, folded: document.querySelector('.cf-msgs')?.open === false, open: !!document.querySelector('[data-open-exchange]'), text: document.querySelector('main').innerText, sens: q('.sens input').length };`);
    ok(A.svg >= 2 && A.inc >= 1 && A.detail && A.quotes === true && A.folded && A.open && A.sens >= 4, 'the page shows the graph, the incident list, the detail, quotes on and folded, and the link to Escalation', A);
    ok(!/\b(proven|proof|verdict|diagnos|accuracy)\b/i.test(A.text), 'the page claims no proof', A.text.slice(0, 160));
    await p.eval(`document.querySelector('.cf-hit')?.dispatchEvent(new MouseEvent('mouseenter', { bubbles: true, clientX: 200, clientY: 200 })); return 1;`);
    const T = await p.eval(`return { tip: !document.querySelector('.cf-tip').hidden, text: document.querySelector('.cf-tip').innerText };`);
    ok(T.tip && T.text.length > 5, 'hovering the graph shows an explanation', T);
    await p.eval(`document.querySelector('[data-open-exchange]').click(); await new Promise((r) => setTimeout(r, 900)); return 1;`);
    const E = await p.eval(`return { step: document.documentElement.dataset.step, back: [...document.querySelectorAll('.pp-back')].map((b) => b.textContent), asconf: !!document.querySelector('.cx-asconf') };`);
    ok(E.step === 'escalation' && E.back.some((t) => /Back to Conflict/.test(t)) && E.asconf, 'Open in Escalation lands on the exchange with a way back, and the card offers See as a conflict', E);
    await p.eval(`document.querySelector('.cx-asconf').click(); await new Promise((r) => setTimeout(r, 700)); return 1;`);
    ok((await p.eval(`return document.documentElement.dataset.step;`)) === 'conflict', 'See as a conflict returns to the Conflict page');
    await p.eval(`document.querySelector('.cf-top-r input[type=checkbox]').click(); await new Promise((r) => setTimeout(r, 300)); return 1;`);
    ok(!(await p.eval(`return !!document.querySelector('.cf-quote');`)), 'the Quotes tick box hides the quotes');
    ok(p.logs.length === 0, 'no error in the console (page)', p.logs);
    await p.close();
  }
  {
    const q = await open({ width: 320, height: 700, touch: true });
    await q.eval(RUN(['escalation'])); await q.eval(GO);
    const s = await q.eval(`const small = [...document.querySelectorAll('main button, main label, main summary')].filter((e) => e.offsetParent !== null && e.getBoundingClientRect().height < 43.5).map((e) => [e.tagName, (e.textContent || '').trim().slice(0, 16), Math.round(e.getBoundingClientRect().height)]); return { sw: document.documentElement.scrollWidth, iw: document.documentElement.clientWidth, small };`);
    ok(s.sw <= s.iw && s.small.length === 0, 'at 320 px nothing sticks out sideways and every control is 44 px high', s);
    await q.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `FAILED: ${count} conflict checks, ${bad} failed` : `ok: ${count} conflict checks passed`);
process.exit(bad ? 1 : 0);
