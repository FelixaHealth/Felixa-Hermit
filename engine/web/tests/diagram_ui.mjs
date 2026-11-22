// The picture "How this pattern works": the label of the loop ("It can go round again") must lie wholly inside the picture, at every width (its top edge once sat 3 px above it and was cut).
// Run: node web/tests/diagram_ui.mjs      (PTB_CHROME sets Chrome)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };
const S = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
const web = await serveWeb();
const chrome = await launch();
try {
  for (const W of [360, 375, 768, 1280]) {
    const p = await chrome.page({ width: W, height: 900, touch: W < 600 });
    await p.goto(`${web.url}&dur=2&home=0`); await p.sleep(400);
    await p.eval(`${S} [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the sample chat')).click(); await sleep(900); location.hash = '#engine'; await sleep(400); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300); location.hash = '#review'; await sleep(500); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click(); for (let i = 0; i < 80 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250); await sleep(600); document.querySelectorAll('#main details').forEach((d) => { d.open = true; }); await sleep(700); return 1;`);
    const r = await p.eval(`const out = []; for (const s of document.querySelectorAll('svg.dg')) { const lab = s.querySelector('.dg-loop-label'); if (!lab) continue; const a = s.getBoundingClientRect(), b = lab.getBoundingClientRect(); const t = lab.querySelector('text').getBoundingClientRect(); out.push({ top: Math.round(b.top - a.top), left: Math.round(b.left - a.left), right: Math.round(a.right - b.right), textTop: Math.round(t.top - a.top) }); } return out;`);
    ok(r.length >= 1, `${W} px: the page has pictures with a loop label`, r.length);
    ok(r.every((x) => x.top >= 0 && x.left >= 0 && x.right >= 0 && x.textTop >= 0), `${W} px: the label of every loop lies wholly inside its picture`, r);
    ok(p.logs.length === 0, `${W} px: no error in the console`, p.logs);
    await p.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `FAILED: ${count} picture checks, ${bad} failed` : `ok: ${count} picture checks passed`);
process.exit(bad ? 1 : 0);
