// Checks that the step pictures of the Pattern Map ("how it happens", the cards of P A and P B) fit their box on a phone (hermit-app/index.html).
// A rule for phone widths gave every picture a minimum width of 620 px; the box around a step picture hides what runs over, so the cards were cut at the left and the right.
// The plain copy of the app, no Master. Run: node hermit-app/checks/pattern_map_phone_check.js
// (needs Playwright; one line per step and a JSON summary; exit code 1 if a step failed; PMAP_SHOTS=<dir> keeps the screenshots)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..'), HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const SHOTS = process.env.PMAP_SHOTS || path.join(os.tmpdir(), 'hermit-pattern-map-phone-shots'); fs.mkdirSync(SHOTS, { recursive: true });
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
  const pictures = (p) => p.evaluate(() => [...document.querySelectorAll('#patterns .dg-host')].filter(h => h.getBoundingClientRect().width > 0).map(h => {
    const s = h.querySelector('svg.dg'), hr = h.getBoundingClientRect(), sr = s ? s.getBoundingClientRect() : null;
    return { host: { x: Math.round(hr.x), w: Math.round(hr.width) }, svg: sr && { x: Math.round(sr.x), w: Math.round(sr.width) } };
  }));
  const open = async (width, mobile) => {
    const ctx = await browser.newContext({ viewport: { width, height: 900 }, isMobile: !!mobile, hasTouch: !!mobile, deviceScaleFactor: 2, serviceWorkers: 'block' }), page = await ctx.newPage();
    page.errors = []; page.on('pageerror', e => page.errors.push(String(e)));
    await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
    await page.goto(base); await page.waitForSelector('#sbx-logo', { state: 'attached', timeout: 30000 }); await page.waitForTimeout(800);
    await page.evaluate(() => show('patterns')); await page.waitForTimeout(1500);
    return page;
  };

  for (const width of [360, 390, 430, 600]) {
    await step('phone ' + width + ' px wide: every step picture of the Pattern Map fits inside its box', async () => {
      const p = await open(width, true);
      const list = await pictures(p);
      ok(list.length >= 5, 'fewer step pictures than expected: ' + list.length);
      const bad = list.filter(x => !x.svg || x.svg.x < x.host.x - 1 || x.svg.x + x.svg.w > x.host.x + x.host.w + 1);
      if (process.env.PMAP_SHOTS) { const first = await p.$('#patterns .dg-host svg.dg'); if (first) { await first.scrollIntoViewIfNeeded(); await p.waitForTimeout(400); await p.screenshot({ path: path.join(SHOTS, 'phone-' + width + '.png') }); } }
      ok(!bad.length, bad.length + ' of ' + list.length + ' pictures run over their box, e.g. ' + JSON.stringify(bad[0]));
      ok(!p.errors.length, 'page errors: ' + p.errors.join(' | '));
      await p.context().close();
    });
  }

  await step('wide screen 1440 px: the pictures still fit their box', async () => {
    const p = await open(1440, false);
    const list = await pictures(p);
    ok(list.length >= 5, 'fewer step pictures than expected: ' + list.length);
    const bad = list.filter(x => !x.svg || x.svg.x < x.host.x - 1 || x.svg.x + x.svg.w > x.host.x + x.host.w + 1);
    ok(!bad.length, bad.length + ' pictures run over their box, e.g. ' + JSON.stringify(bad[0]));
    await p.context().close();
  });

  await browser.close(); srv.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: process.env.PMAP_SHOTS ? SHOTS : null, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
