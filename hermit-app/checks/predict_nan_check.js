// The forecast cards of the page (renderPred) on made-up stage sequences of 30 to 70 messages: no card may print NaN, a chat too short for any test (30 to 44 messages)
// has no accuracy line at all, a chat long enough for tests keeps the line "Right X% when tested on this chat (n tests). A plain guess: Y%.". It sets the page's own globals and calls the page's own renderPred.
// Run: node hermit-app/checks/predict_nan_check.js   (one line per step and a JSON summary; exit code 1 if a step failed)
const path = require('path');
const { chromium } = require('playwright');
const HTML = path.join(__dirname, '..', 'index.html');
const results = []; const ok = (c, m) => { if (!c) throw new Error(m); };
async function step(name, fn) { try { await fn(); results.push({ name, ok: true }); console.log('PASS  ' + name); } catch (e) { results.push({ name, ok: false, error: String(e && e.message || e) }); console.log('FAIL  ' + name + '\n      ' + String(e && e.message || e)); } }
(async () => {
  const browser = await chromium.launch(), ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  await ctx.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
  const p = await ctx.newPage(), errs = []; p.on('pageerror', e => errs.push(String(e) + ' @ ' + String(e.stack || '').split('\n').slice(1, 3).join(' <- '))); await p.route('**/api/**', r => r.abort());
  await p.goto('file://' + HTML); await p.waitForTimeout(1500);
  const draw = n => p.evaluate(n => {                   // n messages: a calm start, then stretches of higher stages, so the chain and the Beta models both have something to learn from
    const pts = [], ns = []; for (let i = 1; i <= n; i++) { const w = Math.floor((i - 1) / 5); pts.push(w % 4 === 3 ? 2 : (w % 7 === 5 ? 3 : 0)); ns.push(i); }
    NMSG = n; NREAD = n; STM = { dem: { rungs_read: false }, msgs: new Map(), res: {}, total: n, read: n }; EXS = [{ pts, ns, emp: [], marks: [] }]; PTB.meta = PTB.meta || {};
    renderPred(); const g = document.getElementById('pr-grid'); const cards = [...g.querySelectorAll('.pr-card')];
    const details = cards.map(c => { try { prOpen(c.dataset.c); const d = document.querySelector('dialog[open]'); const t = d ? d.innerText : ''; if (d && d.close) d.close(); return t; } catch (e) { return 'ERR ' + e.message; } });
    return { text: g.innerText, cards: cards.length, tests: g.querySelectorAll('.pr-test').length, details };
  }, n);
  for (const n of [30, 33, 37, 40, 44]) {
    await step(n + ' messages (6 to 8 windows): cards are drawn, no NaN, no accuracy line, the details say nothing about tests', async () => {
      const r = await draw(n); ok(r.cards >= 3, 'cards: ' + r.cards + ' ' + r.text.slice(0, 200)); ok(!/NaN/.test(r.text + r.details.join(' ')), 'NaN is printed: ' + r.text.slice(0, 400));
      ok(r.tests === 0 && !/Right \d|tested on this chat/.test(r.text), 'an accuracy line is printed with no test: ' + r.text.slice(0, 400));
      ok(r.details.every(t => !/\btests\b|right \d+% of the time/.test(t)), 'a detail window talks about tests: ' + r.details.join(' | ').slice(0, 400));
    });
  }
  for (const n of [45, 60, 70]) {
    await step(n + ' messages: the accuracy line stays, with a number of tests above 0 and no NaN', async () => {
      const r = await draw(n); ok(r.cards >= 3, 'cards: ' + r.cards); ok(!/NaN/.test(r.text + r.details.join(' ')), 'NaN is printed: ' + r.text.slice(0, 400));
      ok(r.tests === r.cards && /Right \d+% when tested on this chat \((\d+) tests\)\. A plain guess: \d+%\./.test(r.text), 'the accuracy line is gone or changed: ' + r.text.slice(0, 500));
      ok(r.details.every(t => /right \d+% of the time/.test(t)), 'a detail window lost its test paragraph: ' + r.details.join(' | ').slice(0, 300));
    });
  }
  await step('no page errors', async () => { ok(errs.length === 0, errs.join(' | ')); });
  await browser.close();
  const failed = results.filter(r => !r.ok); console.log(JSON.stringify({ steps: results.length, failed: failed.length, failures: failed })); process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
