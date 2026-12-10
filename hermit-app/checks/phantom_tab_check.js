// Checks the Phantom tab of hermit-app/index.html when Master says what the organization has (GET /api/gate/products).
// No Phantom: the tab is pale, opens a page with "Request access", and one click sends the request. Phantom on but no result yet: the tab is normal and says to run an analysis.
// Run: node hermit-app/checks/phantom_tab_check.js   (needs Playwright; prints one JSON line and exits 1 on a failed check)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path');
const APP = path.join(__dirname, '..'), ICON = path.join(__dirname, '..', '..', 'engine', 'phantom', 'static', 'icon-192.png'), PORT = 19900 + Math.floor(Math.random() * 400);
async function run(prod, bad, errs, posts) {
  const b = await chromium.launch(), pg = await b.newPage({ viewport: { width: 1500, height: 1000 } });
  pg.on('pageerror', e => errs.push(e.message));
  await pg.route('**/api/**', route => { const u = new URL(route.request().url()), r = route.request();
    if (u.pathname === '/api/gate/products') return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(prod) });
    if (u.pathname === '/api/gate/products/request' && r.method() === 'POST') { posts.push(r.postData()); return route.fulfill({ status: 201, contentType: 'application/json', body: '{"state":"requested"}' }); }
    return route.fulfill({ status: 404, contentType: 'application/json', body: '{}' }); });
  await pg.route('**/phantom-static/icon-192.png', route => route.fulfill({ path: ICON, contentType: 'image/png' }));
  await pg.goto(`http://127.0.0.1:${PORT}/index.html`); await pg.waitForTimeout(1500); await pg.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); });
  return { b, pg };
}
(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: APP, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  const bad = [], errs = [], posts = []; const ok = (c, w) => { if (!c) bad.push(w); };
  // 1. no Phantom
  let { b, pg } = await run({ hermit: true, phantom: false, requested: { hermit: false, phantom: false } }, bad, errs, posts);
  ok(await pg.locator('#ph-tabs').isVisible() && await pg.locator('#ph-tabs button').count() === 2, 'both tabs show without any result');
  const tabP = pg.locator('#ph-tabs button').nth(1);
  ok(await tabP.evaluate(e => e.classList.contains('ph-pale') && +getComputedStyle(e).opacity < 0.6), 'the Phantom tab is pale without Phantom');
  await tabP.click(); await pg.waitForTimeout(400);
  ok(await pg.locator('#ph-gate').isVisible() && await pg.locator('#ph-frame').isHidden(), 'the tab opens the request page, not the frame');
  ok(await pg.locator('#ph-gate button').textContent() === 'Request access', 'the button says Request access');
  ok(await pg.locator('#ph-menu').isHidden(), 'no Phantom menu without Phantom');
  await pg.locator('#ph-gate button').click(); await pg.waitForTimeout(400);
  ok(posts.length === 1 && JSON.parse(posts[0]).product === 'phantom', 'one click sends one request for Phantom');
  ok((await pg.locator('#ph-gate button').textContent()) === 'Access requested' && await pg.locator('#ph-gate button').isDisabled(), 'the button then says Access requested and stays off');
  await pg.locator('#ph-tabs button').first().click(); await pg.waitForTimeout(400);
  ok(await pg.locator('#phantom').isHidden(), 'the Hermit tab brings Hermit back');
  await b.close();
  // 2. already asked
  ({ b, pg } = await run({ hermit: true, phantom: false, requested: { hermit: false, phantom: true } }, bad, errs, posts));
  await pg.locator('#ph-tabs button').nth(1).click(); await pg.waitForTimeout(400);
  ok((await pg.locator('#ph-gate button').textContent()) === 'Access requested' && await pg.locator('#ph-gate button').isDisabled(), 'an earlier request shows Access requested');
  await b.close();
  // 3. Phantom on, no result yet
  ({ b, pg } = await run({ hermit: true, phantom: true, requested: { hermit: false, phantom: false } }, bad, errs, posts));
  ok(await pg.locator('#ph-tabs button').nth(1).evaluate(e => !e.classList.contains('ph-pale')), 'the Phantom tab is normal with Phantom');
  await pg.locator('#ph-tabs button').nth(1).click(); await pg.waitForTimeout(400);
  ok(/Run an analysis/.test(await pg.locator('#ph-gate').textContent()) && await pg.locator('#ph-gate button').count() === 0, 'with Phantom and no result the page says to run an analysis');
  await b.close();
  ok(errs.length === 0, 'no script errors: ' + errs.join(' | '));
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
