// Checks the Phantom tab of hermit-app/index.html when Master says what the organization has (GET /api/gate/products).
// No Phantom: the tab is pale, opens a page with the whole Phantom logo and "Request access", and one click sends the request. Phantom on but no result yet: the tab is normal and says to run an analysis.
// Run: node hermit-app/checks/phantom_tab_check.js   (needs Playwright; prints one JSON line and exits 1 on a failed check)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path');
const APP = path.join(__dirname, '..'), STATIC = path.join(__dirname, '..', '..', 'engine', 'phantom', 'static'), PORT = 19900 + Math.floor(Math.random() * 400);
// How the logo on the request page is drawn: the whole picture (square, nothing cut off, not faded, not clipped to a circle) and, by pixels, the orange lettering under the frog.
const logoInfo = pg => pg.evaluate(() => { const c = document.querySelector('#ph-gate .ph-logo'), i = c && c.querySelector('img'); if (!i) return null;
  const cr = c.getBoundingClientRect(), ir = i.getBoundingClientRect(); let o = 1; for (let e = i; e && e.id !== 'phantom'; e = e.parentElement) o *= +getComputedStyle(e).opacity;
  return { nat: i.naturalWidth, w: ir.width, h: ir.height, fit: getComputedStyle(i).objectFit, opacity: o, radiusShare: (parseFloat(getComputedStyle(c).borderRadius) || 0) / cr.width, left: cr.left, right: cr.right, vw: innerWidth,
    inside: ir.left >= cr.left - 1 && ir.top >= cr.top - 1 && ir.right <= cr.right + 1 && ir.bottom <= cr.bottom + 1 }; });
const lettering = async pg => { const b64 = (await pg.locator('#ph-gate .ph-logo').screenshot()).toString('base64');
  return pg.evaluate(async b64 => { const im = new Image(); im.src = 'data:image/png;base64,' + b64; await im.decode(); const c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
    const x = c.getContext('2d'); x.drawImage(im, 0, 0); const d = x.getImageData(0, Math.floor(im.height * 0.62), im.width, Math.floor(im.height * 0.34)).data; let n = 0;
    for (let k = 0; k < d.length; k += 4) if (d[k] > 220 && d[k + 1] > 90 && d[k + 1] < 195 && d[k + 2] < 90) n++; return n / (d.length / 4); }, b64); };
async function run(prod, bad, errs, posts) {
  const b = await chromium.launch(), ctx = await b.newContext({ viewport: { width: 1500, height: 1000 }, serviceWorkers: 'block' }), pg = await ctx.newPage();   // no service worker: its own fetches would skip the routes below
  pg.on('pageerror', e => errs.push(e.message));
  await pg.route('**/api/**', route => { const u = new URL(route.request().url()), r = route.request();
    if (u.pathname === '/api/gate/products') return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(prod) });
    if (u.pathname === '/api/gate/products/request' && r.method() === 'POST') { posts.push(r.postData()); return route.fulfill({ status: 201, contentType: 'application/json', body: '{"state":"requested"}' }); }
    return route.fulfill({ status: 404, contentType: 'application/json', body: '{}' }); });
  await pg.route('**/phantom-static/icon-*.png', route => route.fulfill({ path: path.join(STATIC, path.basename(new URL(route.request().url()).pathname)), contentType: 'image/png' }));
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
  await pg.waitForFunction(() => { const i = document.querySelector('#ph-gate .ph-logo img'); return i && i.complete && i.naturalWidth > 0; }, null, { timeout: 5000 }).catch(() => { });
  let lg = await logoInfo(pg);
  ok(lg && lg.nat >= 500, 'the request page shows the large logo file');
  ok(lg && lg.w >= 120 && Math.abs(lg.w - lg.h) < 2 && lg.inside && lg.fit === 'contain', 'the whole logo is drawn: square, at least 120 px, nothing outside its frame');
  ok(lg && lg.opacity === 1, 'the logo is not faded');
  ok(lg && lg.radiusShare < 0.25, 'the frame is a rounded square, not a circle that cuts the lettering');
  const share = await lettering(pg); ok(share > 0.08, 'the orange lettering under the frog shows (' + share.toFixed(3) + ' of its band)');
  await pg.setViewportSize({ width: 390, height: 800 }); await pg.waitForTimeout(300); lg = await logoInfo(pg);
  ok(lg && lg.left >= 0 && lg.right <= lg.vw && lg.w >= 100 && lg.inside, 'on a phone the whole logo fits the screen (' + (lg && Math.round(lg.w)) + ' px)');
  await pg.setViewportSize({ width: 1500, height: 1000 }); await pg.waitForTimeout(300);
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
  // 4. Phantom on, the run failed for Phantom only
  ({ b, pg } = await run({ hermit: true, phantom: true, requested: { hermit: false, phantom: false } }, bad, errs, posts));
  await pg.evaluate(() => { const d = JSON.parse(document.getElementById('demo-result').textContent); window.setPatternResult({ ...d, family: 'both', phantom: { status: 'failed', message: 'The reader stopped answering.' } }, { source: 'test' }, []); });
  await pg.locator('#ph-tabs button').nth(1).click(); await pg.waitForTimeout(400);
  ok(/could not read this chat/.test(await pg.locator('#ph-gate').textContent()) && /reader stopped answering/.test(await pg.locator('#ph-gate').textContent()) && /Hermit results are complete/.test(await pg.locator('#ph-gate').textContent()), 'a failed Phantom run says why and that Hermit is complete');
  await b.close();
  ok(errs.length === 0, 'no script errors: ' + errs.join(' | '));
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
