// Checks that the "Show from" row (S0 to S4) and the layer row (FEM, TEM, HR, DEM) above the Stage charts each sit in ONE row inside the chart panel on phones.
// The plain copy of the app, no Master. Run: node hermit-app/checks/stage_filters_phone_check.js
// (needs Playwright; one line per step and a JSON summary; exit code 1 if a step failed; FILT_SHOTS=<dir> keeps the screenshots)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os');
const { chromium } = require('playwright');
const HTML = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
const SHOTS = process.env.FILT_SHOTS || path.join(os.tmpdir(), 'hermit-stage-filters-shots'); if (process.env.FILT_SHOTS) fs.mkdirSync(SHOTS, { recursive: true });
const results = [];
async function step(name, fn) {
  try { await fn(); results.push({ name, ok: true }); console.log('PASS  ' + name); }
  catch (e) { const m = String(e && e.message || e).split('\n').slice(0, 3).join(' | '); results.push({ name, ok: false, error: m }); console.log('FAIL  ' + name + '\n      ' + m); }
}
const ok = (c, m) => { if (!c) throw new Error(m || 'assertion failed'); };
(async () => {
  const srv = http.createServer((req, res) => { if (new URL(req.url, 'http://x').pathname === '/') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); return res.end(HTML); } res.writeHead(404); res.end('{}'); });
  await new Promise(r => srv.listen(0, '127.0.0.1', r)); const base = 'http://127.0.0.1:' + srv.address().port + '/';
  const browser = await chromium.launch();
  const open = async (width, mobile) => {
    const ctx = await browser.newContext({ viewport: { width, height: 900 }, isMobile: !!mobile, hasTouch: !!mobile, deviceScaleFactor: 2, serviceWorkers: 'block' }), page = await ctx.newPage();
    page.errors = []; page.on('pageerror', e => page.errors.push(String(e)));
    await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
    await page.goto(base); await page.waitForSelector('#sbx-logo', { state: 'attached', timeout: 30000 }); await page.waitForTimeout(800); return page;
  };
  const rows = (p, id) => p.evaluate(id => {
    const sec = document.getElementById(id), chart = sec.querySelector(':scope > .chart'), cr = chart.getBoundingClientRect();
    const grab = els => { const r = els.map(e => e.getBoundingClientRect()).filter(r => r.width > 0); if (!r.length) return null; return { n: r.length, tops: [...new Set(r.map(x => Math.round(x.top)))].length, left: Math.min(...r.map(x => x.left)), right: Math.max(...r.map(x => x.right)), h: Math.round(Math.max(...r.map(x => x.height))) }; };
    const sf = sec.querySelector('.sflt[id^=sflt]');
    return { cl: cr.left, cr: cr.right, from: grab([...sf.querySelectorAll('button')]), label: sf.querySelector('.k') ? Math.round(sf.querySelector('.k').getBoundingClientRect().top) : null, first: Math.round(sf.querySelector('button').getBoundingClientRect().top), layers: grab([...sec.querySelectorAll('.layb .layt')]), over: [...sf.querySelectorAll('button'), ...sec.querySelectorAll('.layb .layt')].filter(b => b.scrollWidth > b.clientWidth + 1).length };
  }, id);
  const pages = ['fem', 'tem', 'hermit'];
  for (const w of [360, 390, 430]) for (const id of pages) {
    await step('Phone ' + w + ' px, ' + id + ': "Show from" and the layer chips each sit in one row inside the panel', async () => {
      const p = await open(w, true); await p.evaluate(i => show(i), id); await p.waitForTimeout(1200);
      const r = await rows(p, id);
      ok(r.from && r.from.n === 5, 'expected 5 Show-from buttons, found ' + (r.from && r.from.n));
      ok(r.from.tops === 1, 'the Show-from buttons sit in ' + r.from.tops + ' rows');
      ok(Math.abs(r.label - r.first) < 14, 'the "Show from" label is on another row than the buttons (' + r.label + ' vs ' + r.first + ')');
      ok(r.from.left >= r.cl - 1 && r.from.right <= r.cr + 1, 'the Show-from row runs outside the panel: ' + Math.round(r.from.left) + ' to ' + Math.round(r.from.right) + ' in ' + Math.round(r.cl) + ' to ' + Math.round(r.cr));
      if (r.layers) { ok(r.layers.tops === 1, 'the layer chips sit in ' + r.layers.tops + ' rows'); ok(r.layers.right <= r.cr + 1, 'the layer chips run outside the panel'); }
      ok(r.over === 0, r.over + ' buttons are too narrow for their own text');
      ok(r.from.h <= 28, 'the buttons are ' + r.from.h + ' px high');
      ok(!p.errors.length, p.errors.join(' | ')); if (process.env.FILT_SHOTS) await p.screenshot({ path: path.join(SHOTS, id + '-' + w + '.png') });
      await p.context().close();
    });
  }
  await step('A tap on S3 still sets the starting stage and marks the button', async () => {
    const p = await open(390, true); await p.evaluate(() => show('fem')); await p.waitForTimeout(1000);
    await p.locator('#sflt button[data-s="3"]').click(); await p.waitForTimeout(500);
    ok(await p.evaluate(() => document.querySelector('#sflt button[data-s="3"]').classList.contains('on')), 'S3 is not marked after the tap'); await p.context().close();
  });
  await step('Wide screen (1440 px): both rows still sit in one row', async () => {
    const p = await open(1440, false); await p.evaluate(() => show('fem')); await p.waitForTimeout(1000);
    const r = await rows(p, 'fem'); ok(r.from.tops === 1 && (!r.layers || r.layers.tops === 1), 'rows wrapped on the wide screen'); await p.context().close();
  });
  await browser.close(); srv.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, failures: failed.map(f => f.name) }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
