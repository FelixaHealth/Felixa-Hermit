// Checks the Phantom part of hermit-app/index.html in Chromium: the two product tabs, Phantom's own menu, and the frame that shows Phantom's own pages (served by the engine beside the job).
// Nothing of it exists until a result carries result.phantom.pages_base. The engine's page and file routes are stubbed; the app is served from a static copy.
// Run: node hermit-app/checks/phantom_page_check.js   (needs Playwright; prints one JSON line and exits 1 on a failed check)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path');
const APP = path.join(__dirname, '..'), ICON = path.join(__dirname, '..', '..', 'engine', 'phantom', 'static', 'icon-192.png'), PORT = 19500 + Math.floor(Math.random() * 400);
const PHANTOM = { status: 'complete', pages_base: '/api/jobs/jobX/phantom/', page_keys: ['results', 'results/vibe', 'results/alerts', 'safety', 'report'], read: 12 };
(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: APP, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  const b = await chromium.launch(), pg = await b.newPage({ viewport: { width: 1700, height: 1150 } }), errs = [], bad = [], frames = [];
  const ok = (c, what) => { if (!c) bad.push(what); };
  pg.on('pageerror', e => errs.push(e.message));
  await pg.route('**/api/**', route => { const u = new URL(route.request().url()); const m = u.pathname.match(/^\/api\/jobs\/jobX\/phantom\/(.*)$/);
    if (m) { frames.push(m[1]); return route.fulfill({ status: 200, contentType: 'text/html', body: `<html><body style="margin:0;height:900px"><h1>Phantom page: ${m[1]}</h1></body></html>` }); }
    return route.fulfill({ status: 404, contentType: 'application/json', body: '{}' }); });
  await pg.route('**/phantom-static/icon-192.png', route => route.fulfill({ path: ICON, contentType: 'image/png' }));
  await pg.goto(`http://127.0.0.1:${PORT}/index.html`); await pg.waitForTimeout(1500); await pg.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); });
  const has = id => pg.evaluate(i => !!document.getElementById(i), id), off = id => pg.evaluate(i => document.getElementById(i).classList.contains('ph-off'), id);
  const feed = (extra) => pg.evaluate(e => { const d = JSON.parse(document.getElementById('demo-result').textContent); window.setPatternResult({ ...d, ...e }, { source: 'test' }, []); }, extra);
  ok(!await has('ph-tabs') && !await has('phantom') && !await has('ph-menu'), 'nothing of Phantom before a result with Phantom pages');
  await feed({}); ok(!await has('ph-tabs'), 'nothing for a result without Phantom');
  await feed({ family: 'both', phantom: { status: 'complete', read: 3 } }); ok(!await has('ph-tabs'), 'nothing while the result has Phantom numbers but no pages');
  await feed({ family: 'both', phantom: PHANTOM });
  ok(await pg.locator('#ph-tabs').isVisible() && await pg.locator('#ph-tabs button').count() === 2, 'two product tabs appear with Phantom pages');
  ok((await pg.locator('#ph-tabs button').first().getAttribute('aria-selected')) === 'true' && await pg.locator('#phantom').evaluate(e => e.classList.contains('hide')), 'the Hermit tab stays selected and the Phantom page stays closed');
  ok(!await off('hm-fold') && !await off('lv-fold') && await off('ph-menu'), 'the Hermit menu is as before and Phantom\'s menu is not shown');
  await pg.locator('#ph-tabs button').nth(1).click(); await pg.waitForTimeout(600);
  ok(await pg.locator('#phantom').isVisible() && await pg.locator('main > section:not(.hide)').count() === 1, 'the Phantom tab opens the Phantom page alone');
  ok(await off('hm-fold') && await off('rp-fold') && !await off('ph-menu'), 'the sidebar shows Phantom\'s menu instead of the Hermit groups');
  ok((await pg.locator('#ph-frame').getAttribute('src')) === '/api/jobs/jobX/phantom/results', 'the frame loads the hub of this job');
  const f = pg.frameLocator('#ph-frame'); ok(/Phantom page: results/.test(await f.locator('h1').textContent()), 'the frame shows the page the engine sent');
  const items = await pg.locator('#ph-menu .nv:not(.ph-off)').allTextContents(); ok(items.includes('Vibe Check') && items.includes('High Risk') && !items.includes('Sentiment'), 'the menu lists only the pages this run has: ' + items.join(','));
  await pg.locator('#ph-menu .nv', { hasText: 'Vibe Check' }).click(); await pg.waitForTimeout(600);
  ok((await pg.locator('#ph-frame').getAttribute('src')) === '/api/jobs/jobX/phantom/results/vibe' && frames.includes('results/vibe'), 'a menu item opens its page'); ok(await pg.locator('#ph-menu .nv.on').count() === 1 && /Vibe Check/.test(await pg.locator('#ph-menu .nv.on').textContent()), 'the open page is marked');
  ok(await pg.locator('#ph-frame').evaluate(e => e.getBoundingClientRect().height) >= 880, 'the frame grows to the height of the page');
  await pg.locator('#ph-tabs button').first().click(); await pg.waitForTimeout(500);
  ok(await pg.locator('#phantom').isHidden() && !await off('hm-fold') && await off('ph-menu'), 'the Hermit tab brings the Hermit page and menu back');
  await feed({ family: 'phantom', phantom: PHANTOM }); await pg.waitForTimeout(500);
  ok(await pg.locator('#ph-tabs button').first().isHidden() && await pg.locator('#phantom').isVisible(), 'a Phantom-only result hides the Hermit tab and opens Phantom');
  await feed({}); await pg.waitForTimeout(500); ok(await pg.locator('#ph-tabs').isHidden() && !await off('hm-fold') && await pg.locator('#phantom').isHidden(), 'a result without Phantom pages takes it all away again');
  ok(errs.length === 0, 'no script errors: ' + errs.join(' | '));
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
