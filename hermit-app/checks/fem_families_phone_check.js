// Checks the table "The 14 families of pre-toxic behaviour" on the FEM page (hermit-app/index.html).
// On a phone the four columns did not fit: the table scrolled sideways, and the first column (the family) slid out of sight.
// Now every family reads on its own, with nothing to scroll: all 14 families, each with its letter, name, example, treatment and usual stage, inside the card.
// The plain copy of the app, no Master. Run: node hermit-app/checks/fem_families_phone_check.js
// (needs Playwright; one line per step and a JSON summary; exit code 1 if a step failed; FAM_SHOTS=<dir> keeps the screenshots)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..'), HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const SHOTS = process.env.FAM_SHOTS || path.join(os.tmpdir(), 'hermit-fem-families-shots'); if (process.env.FAM_SHOTS) fs.mkdirSync(SHOTS, { recursive: true });
const results = [];
async function step(name, fn) {
  try { await fn(); results.push({ name, ok: true }); console.log('PASS  ' + name); }
  catch (e) { results.push({ name, ok: false, error: String(e && e.message || e).split('\n').slice(0, 3).join(' | ') }); console.log('FAIL  ' + name + '\n      ' + String(e && e.message || e).split('\n').slice(0, 3).join('\n      ')); }
}
const ok = (c, m) => { if (!c) throw new Error(m || 'assertion failed'); };

(async () => {
  const srv = http.createServer((req, res) => {
    if (new URL(req.url, 'http://x').pathname === '/') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); return res.end(HTML); }
    res.writeHead(404, { 'Content-Type': 'application/json' }); res.end('{}');
  });
  await new Promise(r => srv.listen(0, '127.0.0.1', r)); const base = 'http://127.0.0.1:' + srv.address().port + '/';
  const browser = await chromium.launch();
  const open = async (width, mobile) => {
    const ctx = await browser.newContext({ viewport: { width, height: 900 }, isMobile: !!mobile, hasTouch: !!mobile, deviceScaleFactor: 2, serviceWorkers: 'block' }), page = await ctx.newPage();
    page.errors = []; page.on('pageerror', e => page.errors.push(String(e)));
    await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
    await page.goto(base); await page.waitForSelector('#sbx-logo', { state: 'attached', timeout: 30000 }); await page.waitForTimeout(800);
    await page.evaluate(() => show('fem')); await page.waitForTimeout(800);
    await page.evaluate(() => { document.getElementById('fem-fam').open = true; }); await page.waitForTimeout(300);
    return page;
  };
  const read = p => p.evaluate(() => {
    const card = document.getElementById('fem-fam'), cr = card.getBoundingClientRect(), t = card.querySelector('table'), wrap = t.parentElement;
    const rows = [...t.querySelectorAll('tr')].filter(r => r.querySelector('td'));
    // every visible piece of text of the table must lie inside the card, left and right
    let out = 0, worst = null;
    for (const el of t.querySelectorAll('td, th, td *')) {
      const r = el.getBoundingClientRect(); if (!r.width || !r.height || getComputedStyle(el).display === 'none') continue;
      const o = Math.max(0, Math.round(cr.left - r.left), Math.round(r.right - cr.right)); if (o > 1) { out++; worst = worst || { text: (el.textContent || '').trim().slice(0, 30), over: o }; }
    }
    const first = rows[0], fam = rows.map(r => (r.querySelector('td').textContent || '').trim());
    const fs15 = Math.min(...[...t.querySelectorAll('td')].map(td => parseFloat(getComputedStyle(td).fontSize)));
    return { rows: rows.length, fam, scroll: wrap.scrollWidth - wrap.clientWidth, outside: out, worst, minFont: fs15, tableWidth: Math.round(t.getBoundingClientRect().width), cardWidth: Math.round(cr.width) };
  });
  const shot = async (p, name) => { if (!process.env.FAM_SHOTS) return; await p.evaluate(() => document.getElementById('fem-fam').scrollIntoView()); await p.waitForTimeout(300); await p.screenshot({ path: path.join(SHOTS, name + '.png') }); };

  for (const width of [360, 390, 430, 600]) {
    await step('phone ' + width + ' px wide: the 14 families fit the card, with nothing to scroll sideways', async () => {
      const p = await open(width, true), r = await read(p); await shot(p, 'phone-' + width);
      ok(r.rows === 14, r.rows + ' families instead of 14');
      ok(r.scroll <= 1, 'the table scrolls sideways by ' + r.scroll + ' px (table ' + r.tableWidth + ' px in a card of ' + r.cardWidth + ' px)');
      ok(!r.outside, r.outside + ' pieces of text lie outside the card, e.g. ' + JSON.stringify(r.worst));
      ok(r.minFont >= 13, 'text smaller than 13 px: ' + r.minFont);
      ok(!p.errors.length, 'page errors: ' + p.errors.join(' | '));
      await p.context().close();
    });
  }

  await step('wide screen 1440 px: the table still holds all 14 families in the card', async () => {
    const p = await open(1440, false), r = await read(p); await shot(p, 'wide-1440');
    ok(r.rows === 14, r.rows + ' families instead of 14');
    ok(r.scroll <= 1 && !r.outside, 'the table runs past the card: ' + JSON.stringify(r));
    ok(/^A\b/.test(r.fam[0]) && /^N\b/.test(r.fam[13]), 'families A to N expected, got ' + r.fam[0] + ' … ' + r.fam[13]);
    await p.context().close();
  });

  await browser.close(); srv.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: process.env.FAM_SHOTS ? SHOTS : null, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
