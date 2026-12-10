// Checks the organization page of Master (web/organization.js): the Phantom engine shows as a chip, has its own checkbox under "Change the engines",
// and Save sends engine_models with or without "phantom". The page runs on a static copy of web/ with its API answers stubbed from a real overview.
// Run: node owner-dashboard/checks/phantom_engine_check.js   (needs Playwright; prints one JSON line and exits 1 on a failed check; the fixture is a real overview row, emails made up)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path'), fs = require('fs');
const data = JSON.parse(fs.readFileSync(process.argv[2] || path.join(__dirname, 'phantom_engine_fixture.json'), 'utf8')); const WEB = path.join(__dirname, '..', 'web'); const PORT = 18000 + Math.floor(Math.random() * 1000);
(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: WEB, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  let phantomOn = true;                                                                 // what the stubbed server holds for the organization, changed by each save
  const orgNow = () => { const o = data.overview.orgs.find(x => x.org_id === data.org); return { ...o, engine_models: o.engine_models.filter(m => m !== 'phantom').concat(phantomOn ? ['phantom'] : []) }; };
  const b = await chromium.launch(), pg = await b.newPage({ viewport: { width: 1300, height: 1000 } }), errs = [], bad = [], posts = [];
  const ok = (c, what) => { if (!c) bad.push(what); };
  pg.on('pageerror', e => errs.push(e.message)); pg.on('dialog', d => d.accept());
  await pg.route('**/api/**', route => {
    const u = new URL(route.request().url()), p = u.pathname.replace(/^\//, ''), json = x => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(x) });
    if (route.request().method() === 'POST') { const body = JSON.parse(route.request().postData() || '{}'); posts.push({ p, body }); if (Array.isArray(body.engine_models)) phantomOn = body.engine_models.includes('phantom'); return json(orgNow()); }
    if (p === 'api/license/admin/overview') return json({ ...data.overview, orgs: [orgNow()] }); if (p === 'api/license/admin/options') return json(data.options); if (p === 'api/price') return json(data.price);
    if (p === 'api/license/admin/ledger') return json({ entries: [], balance_cents: 0 }); return json({});
  });
  await pg.goto(`http://127.0.0.1:${PORT}/organization.html?org=${encodeURIComponent(data.org)}#engines`); await pg.waitForTimeout(1200);
  const box = pg.locator('#f-engines');
  ok(await box.isVisible(), 'the Engine folder opens'); ok(/Phantom engine/.test(await box.locator('.chips').textContent()), 'the chip "Phantom engine" shows when Phantom is assigned');
  const open = () => box.locator('details.oengd').evaluate(d => { d.open = true; });
  await open();
  const cb = box.locator('label.chk', { hasText: 'Phantom engine' }).locator('input'); ok(await cb.count() === 1 && await cb.isChecked(), 'the Phantom checkbox is ticked for an organization that has it');
  await open(); await cb.uncheck(); await open(); await box.locator('button', { hasText: 'Save engines' }).click(); await pg.waitForTimeout(500);
  let sent = posts.find(x => x.p === 'api/license/admin/set'); ok(sent && Array.isArray(sent.body.engine_models) && !sent.body.engine_models.includes('phantom') && sent.body.engine_models.includes('openai_login'), 'unticking sends the engines without phantom (and keeps the OpenAI login)');
  posts.length = 0; await open(); await cb.check(); await open(); await box.locator('button', { hasText: 'Save engines' }).click(); await pg.waitForTimeout(500);
  sent = posts.find(x => x.p === 'api/license/admin/set'); ok(sent && sent.body.engine_models.includes('phantom'), 'ticking sends phantom'); 
  ok(!/No longer in the price list/.test(await box.textContent()), 'phantom is not listed as a missing price-list engine');
  ok(errs.length === 0, 'no script errors: ' + errs.join(' | '));
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
