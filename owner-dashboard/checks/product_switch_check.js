// Checks the Engine page of Master (web/master.js): "Who has Hermit and Phantom" lists every organization with one On/Off per product, asks before changing, and sends the switch to /api/addons.
// The page runs on a static copy of web/ with its API answers stubbed. Run: node owner-dashboard/checks/product_switch_check.js   (needs Playwright; prints one JSON line, exits 1 on a failed check)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path');
const WEB = path.join(__dirname, '..', 'web'), PORT = 18200 + Math.floor(Math.random() * 700);
(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: WEB, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  const addons = [{ org_id: 'o1', organization: 'Alpha Guild', environment: false, hermit: true, phantom: true, hermit_switch: true, phantom_switch: false, trial: true, trial_end: 1 },
                  { org_id: 'o2', organization: 'Beta Club', environment: false, hermit: true, phantom: false, hermit_switch: true, phantom_switch: false, trial: false, trial_end: null }];
  const b = await chromium.launch(), pg = await b.newPage({ viewport: { width: 1300, height: 1000 } }), errs = [], bad = [], posts = [], dialogs = [];
  const ok = (c, w) => { if (!c) bad.push(w); };
  pg.on('pageerror', e => errs.push(e.message)); pg.on('dialog', d => { dialogs.push(d.message()); d.accept(); });
  await pg.route('**/api/**', route => { const u = new URL(route.request().url()), p = u.pathname.replace(/^\//, ''), json = x => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(x) });
    if (p === 'api/addons' && route.request().method() === 'POST') { const body = JSON.parse(route.request().postData() || '{}'); posts.push(body); const o = addons.find(x => x.org_id === body.org_id); o[body.addon + '_switch'] = !!body.enabled; return json({ ok: true }); }
    if (p === 'api/addons') return json({ addons });
    if (p === 'api/me') return json({ is_owner: true, email: 'owner@example.com', name: 'Owner', apps: [] });
    if (p === 'api/overview') return json({ orgs: [], totals: {}, totals_by: {}, activity: [], runs: [] });
    return json({}); });
  await pg.goto(`http://127.0.0.1:${PORT}/index.html#engine`); await pg.waitForTimeout(1500);
  const rows = pg.locator('#prodsw .envrow'); ok(await rows.count() === 2, 'one row per organization');
  ok(/Trial: everything is open/.test(await rows.nth(0).textContent()) && !/Trial/.test(await rows.nth(1).textContent()), 'a trial organization says its trial is open');
  const ph = rows.nth(1).locator('button', { hasText: 'Phantom' }); ok((await ph.textContent()) === 'Phantom: Off', 'Phantom shows Off where it is not switched on');
  await ph.click(); await pg.waitForTimeout(500);
  ok(dialogs.some(d => /Turn on Phantom for Beta Club/.test(d)), 'it asks before it switches');
  ok(posts.length === 1 && posts[0].org_id === 'o2' && posts[0].addon === 'phantom' && posts[0].enabled === true, 'one click sends one switch: ' + JSON.stringify(posts));
  ok((await pg.locator('#prodsw .envrow').nth(1).locator('button', { hasText: 'Phantom' }).textContent()) === 'Phantom: On', 'the button then shows On');
  ok(errs.length === 0, 'no script errors: ' + errs.join(' | '));
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
