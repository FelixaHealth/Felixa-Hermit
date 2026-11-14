// Tries the Empathy page (under Escalation in the menu) in a real Chrome (headless) with the fake backend:
//   - the menu: Workplace, Home, Analytics, Results, Escalation, Empathy (and Review when it is on)
//   - no analysis or no Empathy track: a plain note with the button that leads on
//   - with the track: the same content as the Empathy window, on a page; the window itself still opens from Results
//   - 320 px with a finger
// Run: node web/tests/empathy_page_ui.mjs      (PTB_CHROME sets Chrome)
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
const GO = `${SLEEP} location.hash = '#empathy'; await sleep(600); return 1;`;
try {
  {
    const p = await open();
    ok(await p.eval(`return [...document.querySelectorAll('.area-bar > li > button')].map((b) => b.textContent.trim()).slice(0, 7).join() === 'Workplace,Home,Analytics,Results,Pre-toxic Patterns,Escalation,Empathy';`), 'the menu lists Pre-toxic Patterns, Escalation and, right under it, Empathy');
    await p.eval(GO);
    let r = await p.eval(PAGE);
    ok(r.step === 'empathy' && r.h1 === 'Empathy' && r.area === 'Empathy' && /There is no analysis in this visit yet/.test(r.text), 'with no analysis the page says so and offers to start one', r);
    await p.eval(RUN(['conflict'])); await p.eval(GO);
    await p.eval(`${SLEEP} for (let i = 0; i < 40 && !document.querySelector('.emp-page .emp-stat'); i++) await sleep(150); return 1;`);
    r = await p.eval(PAGE);
    ok(!/was not picked|Pick tracks/.test(r.text) && (await p.eval(`return document.querySelectorAll('.emp-page .emp-stat').length;`)) >= 3, 'a run that was not asked for Empathy shows its results all the same: the page reads it as well and does not ask to pick the track', r.text.slice(0, 200));
    ok(p.logs.length === 0, 'no error in the console (notes)', p.logs);
    await p.close();
  }
  {
    const p = await open();
    await p.eval(RUN(['empathy', 'escalation'])); await p.eval(GO);
    const r = await p.eval(`const b = document.querySelector('.emp-page .emp-body'); return { step: document.documentElement.dataset.step, area: (document.querySelector('.area-bar [aria-current]') || {}).textContent, h2: (document.querySelector('.emp-page h2') || {}).textContent, stats: document.querySelectorAll('.emp-page .emp-stat').length, chart: !!document.querySelector('.emp-page .emp-chart, .emp-page .emp-plot'), text: b ? b.innerText.slice(0, 200) : '', dialogs: document.querySelectorAll('dialog[open]').length };`);
    ok(r.step === 'empathy' && r.area === 'Empathy' && /^Empathy/.test(r.h2) && r.stats >= 3 && r.chart && r.dialogs === 0, 'the page draws the content of the Empathy window (numbers and bars) and opens no window', r);
    await p.eval(`${SLEEP} location.hash = '#results'; await sleep(500); [...document.querySelectorAll('.rtab-bar .tab')].find((x) => /Trends/.test(x.textContent))?.click(); await sleep(400); return 1;`);
    ok(await p.eval(`return !document.querySelector('[data-open-empathy]') && document.querySelectorAll('dialog.emp-win').length === 0;`), 'Results has no button for an Empathy window any more');
    ok(p.logs.length === 0, 'no error in the console (page)', p.logs);
    await p.close();
  }
  {
    const q = await open({ width: 320, height: 700, touch: true });
    await q.eval(RUN(['empathy'])); await q.eval(GO);
    const s = await q.eval(`const small = [...document.querySelectorAll('main button')].filter((e) => e.offsetParent !== null && !e.classList.contains('emp-pin') && e.getBoundingClientRect().height < 43.5).map((e) => [e.textContent.trim().slice(0, 16), Math.round(e.getBoundingClientRect().height)]); return { sw: document.documentElement.scrollWidth, iw: document.documentElement.clientWidth, small };`);
    ok(s.sw <= s.iw && s.small.length === 0, 'at 320 px nothing sticks out sideways and every button is 44 px high (the round numbered pins on the bars are 24 px, as in the window)', s);
    await q.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `FAILED: ${count} empathy page checks, ${bad} failed` : `ok: ${count} empathy page checks passed`);
process.exit(bad ? 1 : 0);
