// Checks the Community group of hermit-app/index.html when Master says what the organization has (GET /api/gate/products).
// No Phantom: the group is pale, its pages say Request access, and one click sends the request. Phantom on but no result yet: the group is normal and says to run an analysis.
// There is no logo and no tab bar: Community is one more folded group of the side menu.
// Run: node hermit-app/checks/phantom_tab_check.js   (needs Playwright; prints one JSON line and exits 1 on a failed check)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path');
const APP = path.join(__dirname, '..'), PORT = 19900 + Math.floor(Math.random() * 400);
async function run(prod, bad, errs, posts) {
  const b = await chromium.launch(), cx = await b.newContext({ serviceWorkers: 'block', viewport: { width: 1500, height: 1000 } }), pg = await cx.newPage();
  pg.on('pageerror', e => errs.push(e.message));
  await pg.route('**/api/**', route => { const u = new URL(route.request().url()), r = route.request();
    if (u.pathname === '/api/gate/products') return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(prod) });
    if (u.pathname === '/api/gate/products/request' && r.method() === 'POST') { posts.push(r.postData()); return route.fulfill({ status: 201, contentType: 'application/json', body: '{"state":"requested"}' }); }
    return route.fulfill({ status: 404, contentType: 'application/json', body: '{}' }); });
  await pg.goto(`http://127.0.0.1:${PORT}/index.html`); await pg.waitForTimeout(1500); await pg.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); });
  return { b, pg };
}
const open = async pg => { await pg.locator('#cm-fold').click(); await pg.locator('#cm-items [data-pk="results"]').click(); await pg.waitForTimeout(400); };
(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: APP, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  const bad = [], errs = [], posts = []; const ok = (c, w) => { if (!c) bad.push(w); };
  // 1. no Phantom
  let { b, pg } = await run({ hermit: true, phantom: false, requested: { hermit: false, phantom: false } }, bad, errs, posts);
  ok(await pg.locator('#cm-fold').isVisible() && !await pg.evaluate(() => !!document.getElementById('ph-tabs')), 'the Community group shows without any result, and there is no tab bar');
  ok(await pg.evaluate(() => { const a = document.querySelector('.sb .nv.nvplus'), c = document.getElementById('cm-fold'); return a.nextElementSibling === c.parentNode; }), 'it sits directly under Analysis');
  ok(await pg.locator('#cm-fold').evaluate(e => e.classList.contains('ph-pale') && +getComputedStyle(e).opacity < 0.6), 'the group is pale without Phantom');
  ok((await pg.locator('#nv-radar').isVisible()) && (await pg.locator('#rp-fold').isVisible()) && !(await pg.locator('#ap-fold').isVisible()) && (await pg.locator('#sbar .nv[data-s="insights"]').isVisible()) && /Escalation/.test(await pg.locator('#rp-fold').textContent()), 'Radar, Escalation and Insights are there; Help has left the menu');
  await open(pg);
  ok(await pg.locator('#ph-gate').isVisible() && await pg.locator('#ph-frame').isHidden(), 'an item opens the request page, not the frame');
  ok(await pg.locator('#ph-gate img').count() === 0 && !/Phantom/.test(await pg.locator('#ph-gate').textContent()), 'no logo and no Phantom name on it');
  ok(await pg.locator('#ph-gate button').textContent() === 'Request access', 'the button says Request access');
  ok(await pg.locator('#cm-items').isVisible(), 'the menu stays open, so the next item is one click away');
  await pg.locator('#ph-gate button').click(); await pg.waitForTimeout(400);
  ok(posts.length === 1 && JSON.parse(posts[0]).product === 'phantom', 'one click sends one request');
  ok((await pg.locator('#ph-gate button').textContent()) === 'Access requested' && await pg.locator('#ph-gate button').isDisabled(), 'the button then says Access requested and stays off');
  await pg.evaluate(() => document.querySelector('.sb [data-s="radar"]').click()); await pg.waitForTimeout(400);
  ok(await pg.locator('#phantom').isHidden(), 'a Hermit item brings Hermit back');
  await b.close();
  // 2. already asked
  ({ b, pg } = await run({ hermit: true, phantom: false, requested: { hermit: false, phantom: true } }, bad, errs, posts));
  await open(pg);
  ok((await pg.locator('#ph-gate button').textContent()) === 'Access requested' && await pg.locator('#ph-gate button').isDisabled(), 'an earlier request shows Access requested');
  await b.close();
  // 3. Phantom on, no result yet
  ({ b, pg } = await run({ hermit: true, phantom: true, requested: { hermit: false, phantom: false } }, bad, errs, posts));
  ok(await pg.locator('#cm-fold').evaluate(e => !e.classList.contains('ph-pale')), 'the group is normal with Phantom');
  await open(pg);
  ok(/No Interactions results yet/.test(await pg.locator('#ph-gate').textContent()) && await pg.locator('#ph-gate button').textContent() === 'Run an analysis', 'with Phantom and no result the page says to run an analysis');
  await b.close();
  // 4. Phantom on, the run failed for Phantom only
  ({ b, pg } = await run({ hermit: true, phantom: true, requested: { hermit: false, phantom: false } }, bad, errs, posts));
  await pg.evaluate(() => { const d = JSON.parse(document.getElementById('demo-result').textContent); window.setPatternResult({ ...d, family: 'both', phantom: { status: 'failed', message: 'The reader stopped answering.' } }, { source: 'test' }, []); });
  await open(pg);
  const t = await pg.locator('#ph-gate').textContent(); ok(/could not read this chat/.test(t) && /reader stopped answering/.test(t) && /Hermit results are complete/.test(t), 'a failed Phantom run says why and that Hermit is complete');
  await b.close();
  // 5. a client without Hermit sees Community only
  ({ b, pg } = await run({ hermit: false, phantom: true, requested: { hermit: false, phantom: false } }, bad, errs, posts));
  ok(!await pg.locator('#rp-fold').isVisible() && !await pg.locator('#nv-radar').isVisible() && await pg.locator('#cm-fold').isVisible(), 'a client without Hermit sees Community only');
  await b.close();
  ok(errs.length === 0, 'no script errors: ' + errs.join(' | '));
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
