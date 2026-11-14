// The built-in demo result: until the first real analysis, every page shows the demo (with a banner); the first real run replaces it. Real Chrome, fake backend (&demo=1 turns the demo on there).
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';
if (!findChrome()) { if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose'); process.exit(0); } console.log('FAIL: Chrome was not found'); process.exit(1); }
let bad = 0, count = 0;
const ok = (c, m, x) => { count++; if (!c) { bad++; console.log('FAIL', m, x === undefined ? '' : JSON.stringify(x)); } };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
const web = await serveWeb(); const chrome = await launch();
try {
  const p = await chrome.page({ width: 1280, height: 900, folds: true });
  await p.goto(`${web.url}&dur=2&home=1&demo=1`); await p.eval(`localStorage.clear(); return 1;`); await p.goto(`${web.url}&dur=2&home=1&demo=1`); await p.sleep(900);
  const go = (h) => p.eval(`${SLEEP} location.hash = '#${h}'; await sleep(1300); const m = document.querySelector('main'); return { step: document.documentElement.dataset.step, banner: !!document.querySelector('.demo-banner'), text: m.innerText, h1: (m.querySelector('h1') || {}).textContent };`);
  let r = await p.eval(`return { step: document.documentElement.dataset.step, text: document.querySelector('main').innerText };`);
  ok(r.step === 'home' && /Example data from a made-up chat/.test(r.text) && /Demo analysis/.test(r.text), 'the app starts on Home with the demo in place of real numbers', r.text.slice(0, 120));
  const PAGES = { results: /Flags|Overview/, escalation: /Exchange|Traction|Escalation/, empathy: /Empathy/, conflict: /incidents?/, predictions: /Escalation[\s\S]*Conflict[\s\S]*Empathy[\s\S]*Healthy/, safety: /High Risk|held/i, patterns: /Pre-toxic/i };
  for (const [id, re] of Object.entries(PAGES)) { r = await go(id); ok(r.step === id && r.banner && re.test(r.text) && !/no analysis in this visit yet|Start an analysis[\s\S]*Pick tracks/i.test(r.text.replace(/Start an analysis/g, '')), `${id}: shows the demo, with its banner`, { step: r.step, banner: r.banner, head: r.text.slice(0, 160) }); }
  r = await go('predictions');
  ok(/Based on 180 messages/.test(r.text) && !/Not tested: needs/.test(r.text.split('Escalation')[1] || ''), 'the demo is long enough for Predictions to test itself', r.text.slice(0, 400));
  r = await go('conflict'); ok(/\d+ incidents/.test(r.text), 'Conflict shows incidents from the demo', r.text.slice(0, 200));
  r = await go('safety'); ok(/Held/i.test(r.text) && /\b[1-9]\d* /.test(r.text), 'High Risk shows held matches from the demo', r.text.slice(0, 200));
  r = await go('workplace'); ok(!r.banner && /Example data/.test(r.text), 'the Workplace shows example numbers, with its own note');
  ok(p.logs.length === 0, 'no error in the console on any demo page', p.logs);
  // the first real analysis replaces the demo everywhere
  await p.eval(`${SLEEP}
    location.hash = '#upload'; await sleep(500); [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the sample chat')).click(); await sleep(900);
    location.hash = '#engine'; await sleep(500); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300);
    location.hash = '#review'; await sleep(600); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
    for (let i = 0; i < 100 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250);
    await sleep(500); return 1;`);
  for (const id of ['results', 'home', 'predictions', 'workplace']) { r = await go(id); ok(!r.banner && !/Demo results\.|Example data|Demo analysis/.test(r.text), `after the first real analysis ${id} shows no demo`, r.text.slice(0, 160)); }
  ok(p.logs.length === 0, 'no error in the console after the real run', p.logs);
  await p.close();
} finally { await chrome.close(); web.close(); }
console.log(bad ? `FAILED: ${count} demo checks, ${bad} failed` : `ok: ${count} demo checks passed`);
process.exit(bad ? 1 : 0);
