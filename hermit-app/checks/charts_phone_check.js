// Checks that the Stage charts (FEM, TEM, DEM) and the traction charts fit the screen on a phone (hermit-app/index.html).
// A rule for phone widths gives every chart picture a minimum width of 620 px. The Stage chart then ran past the right edge of its panel (it only scrolled, with nothing to show it),
// and the traction charts ran past a card that hides what runs over, so their right part could not be reached at all.
// Fitted to the screen, the axis labels must stay readable (at least 6.5 px on the screen).
// The plain copy of the app, no Master. Run: node hermit-app/checks/charts_phone_check.js
// (needs Playwright; one line per step and a JSON summary; exit code 1 if a step failed; CHARTS_SHOTS=<dir> keeps the screenshots)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..'), HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const SHOTS = process.env.CHARTS_SHOTS || path.join(os.tmpdir(), 'hermit-charts-phone-shots'); fs.mkdirSync(SHOTS, { recursive: true });
const results = [];
async function step(name, fn) {
  try { await fn(); results.push({ name, ok: true }); console.log('PASS  ' + name); }
  catch (e) { results.push({ name, ok: false, error: String(e && e.message || e).split('\n').slice(0, 3).join(' | ') }); console.log('FAIL  ' + name + '\n      ' + String(e && e.message || e).split('\n').slice(0, 3).join('\n      ')); }
}
const ok = (c, m) => { if (!c) throw new Error(m || 'assertion failed'); };
const CHARTS = 'svg.fx-stage, .esc-card.bar-fx svg[role=img]';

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
    return page;
  };
  // every page that holds one of these charts: its charts against the panel or card they sit in
  const measure = async (p, shotName) => {
    const all = await p.evaluate(() => [...document.querySelectorAll('main > section')].map(s => s.id).filter(i => i && i !== 'phantom'));
    const rows = [], ids = [];
    for (const id of all) {
      await p.evaluate(i => { try { show(i); } catch (e) { /* none */ } }, id); await p.waitForTimeout(800);
      if (!(await p.$('#' + id + ' svg.fx-stage, #' + id + ' .esc-card.bar-fx svg[role=img]'))) continue;
      ids.push(id);
      const r = await p.evaluate(({ id, sel }) => [...document.getElementById(id).querySelectorAll(sel)].filter(s => s.getBoundingClientRect().width > 150).map(s => {
        const box = s.closest('.esc-card, .chart'), sr = s.getBoundingClientRect(), br = box.getBoundingClientRect();
        // the axis labels (direct text of the picture): size on the screen = size in picture units x the scale of the picture
        const sc = s.getScreenCTM() ? s.getScreenCTM().a : 1, labels = [...s.children].filter(t => t.tagName === 'text' && t.textContent.trim());
        const label = labels.length ? Math.round(Math.min(...labels.map(t => parseFloat(getComputedStyle(t).fontSize) * sc)) * 10) / 10 : null;
        return { page: id, svg: [Math.round(sr.left), Math.round(sr.width)], box: [Math.round(br.left), Math.round(br.width)], over: Math.round(Math.max(0, sr.right - br.right, br.left - sr.left)), label };
      }), { id, sel: CHARTS });
      rows.push(...r);
      if (shotName && r.length) { const el = await p.$('#' + id + ' svg.fx-stage, #' + id + ' .esc-card.bar-fx svg[role=img]'); if (el) { await el.scrollIntoViewIfNeeded(); await p.waitForTimeout(300); await p.screenshot({ path: path.join(SHOTS, shotName + '-' + id + '.png') }); } }
    }
    return { ids, rows };
  };

  for (const width of [360, 390, 430, 600]) {
    await step('phone ' + width + ' px wide: the Stage and traction charts fit inside their panel', async () => {
      const p = await open(width, true);
      const { ids, rows } = await measure(p, process.env.CHARTS_SHOTS ? 'phone-' + width : null);
      ok(ids.length >= 5, 'fewer chart pages than expected: ' + ids.join(','));
      const bad = rows.filter(x => x.over > 1);
      ok(!bad.length, bad.length + ' of ' + rows.length + ' charts run past their panel, e.g. ' + JSON.stringify(bad[0]));
      const small = rows.filter(x => x.label !== null && x.label < 6.5);
      ok(!small.length, small.length + ' of ' + rows.length + ' charts have axis labels under 6.5 px on the screen, e.g. ' + JSON.stringify(small[0]));
      ok(!p.errors.length, 'page errors: ' + p.errors.join(' | '));
      await p.context().close();
    });
  }

  await step('wide screen 1440 px: the charts still fit their panel', async () => {
    const p = await open(1440, false);
    const { ids, rows } = await measure(p, null);
    ok(ids.length >= 5, 'fewer chart pages than expected: ' + ids.join(','));
    const bad = rows.filter(x => x.over > 1);
    ok(!bad.length, bad.length + ' charts run past their panel, e.g. ' + JSON.stringify(bad[0]));
    await p.context().close();
  });

  await browser.close(); srv.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: process.env.CHARTS_SHOTS ? SHOTS : null, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
