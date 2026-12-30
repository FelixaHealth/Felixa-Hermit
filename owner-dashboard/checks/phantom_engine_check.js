// Checks the organization page of Master (web/organization.js): each engine is one button,
// and a tap on Phantom saves engine_models with or without "phantom". The page runs on a static copy of web/ with its API answers stubbed from a real overview.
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
  const btn = name => box.getByRole('button', { name, exact: true });
  const tap = async name => { posts.length = 0; await btn(name).click(); await pg.waitForTimeout(500); return (posts.find(x => x.p === 'api/license/admin/set') || {}).body; };
  ok(await box.isVisible(), 'the Engine folder opens');
  ok(await btn('Phantom').getAttribute('aria-pressed') === 'true', 'the Phantom engine button is on for an organization that has it');
  let sent = await tap('Phantom'); ok(sent && !sent.engine_models.includes('phantom') && sent.engine_models.includes('openai_login'), 'one tap switches Phantom off, keeps the OpenAI login and saves');
  sent = await tap('Phantom'); ok(sent && sent.engine_models.includes('phantom'), 'one tap switches Phantom on and saves');
  ok(await box.locator('.eng-set button.eng').count() >= 4 + data.price.price_list.models.length - 1, 'every engine has a button');
  ok(!/Retired/.test(await box.textContent()), 'phantom is not listed as a retired engine');
  posts.length = 0; await btn('Testing').click(); await pg.waitForTimeout(500);
  const t = posts.find(x => /appaccess$/.test(x.p)); ok(t && t.body.action === 'testing' && t.body.on === true, 'one tap marks the organization as testing');
  ok(errs.length === 0, 'no script errors: ' + errs.join(' | '));
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
