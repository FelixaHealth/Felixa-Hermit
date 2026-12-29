// Checks that an installed copy of the app (no gateway, only the licence of the device) draws the Community group from the products the licence says:
// pale with "Request access" when Phantom is off, open when it is on; and Request access goes through the licence route.
// Run: node hermit-app/checks/community_licence_check.js   (needs Playwright; prints one JSON line and exits 1 on a failed check)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path');
const APP = path.join(__dirname, '..'), PORT = 19400 + Math.floor(Math.random() * 400), MASTER = 'https://www.felixahealth.com/master';
const FEATS = Object.fromEntries(['analysis', 'upload', 'live', 'stage', 'escalation', 'toxic', 'deescalation', 'patternmap', 'results', 'predictive', 'tension', 'decipher', 'chat', 'teach'].map(k => [k, true]));
(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: APP, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  const b = await chromium.launch(), bad = [], ok = (c, w) => { if (!c) bad.push(w); };
  const run = async (products, label) => {
    const cx = await b.newContext({ viewport: { width: 1300, height: 1000 } }), pg = await cx.newPage(), calls = [], errs = []; pg.on('pageerror', e => errs.push(e.message));
    await pg.addInitScript(([m]) => { try { sessionStorage.setItem('hermit-welcomed', '1'); localStorage.setItem('hermit.license', JSON.stringify({ master: m, org_id: 'org-1', token: 'tok-test' })); } catch (e) { /* none */ } }, [MASTER]);
    const now = Math.floor(Date.now() / 1000), status = { org_id: 'org-1', org_name: 'Night Owls', state: 'trial', reason: null, trial_ends: now + 9 * 86400, paid_until: null, limits: { week: 10, month: 30, year: 200 }, used: { week: 0, month: 0, year: 0 }, remaining: { week: 10, month: 30, year: 200 }, features: FEATS, engine: 'builtin', product: 'hermit', message: 'Trial: 9 days left.', server_time: now, check_again_s: 3600 };
    await pg.route('**/api/gate/**', r => r.fulfill({ status: 404, body: '{}' }));
    await pg.route(MASTER + '/api/license/**', async r => { const u = new URL(r.request().url()), p = u.pathname.replace('/master', ''); calls.push(r.request().method() + ' ' + p);
      const j = x => r.fulfill({ status: 200, contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: JSON.stringify(x) });
      if (r.request().method() === 'OPTIONS') return r.fulfill({ status: 204, headers: { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': '*' } });
      if (p === '/api/license/status') return j(status); if (p === '/api/license/config') return j({ enabled: true, self_signup: false, trial_days: 14 });
      if (p === '/api/license/products' && r.request().method() === 'GET') return j(products); if (p === '/api/license/products/request') { products.requested = { phantom: true }; return r.fulfill({ status: 201, contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: '{"state":"requested"}' }); }
      return j({}); });
    await pg.route('**/api/**', r => { if (r.request().url().startsWith(MASTER)) return r.fallback(); return r.fulfill({ status: 404, body: '{}' }); });
    await pg.goto(`http://127.0.0.1:${PORT}/index.html?master=${encodeURIComponent(MASTER)}`); await pg.waitForTimeout(3500); await pg.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); });
    return { pg, cx, calls, errs };
  };
  // Phantom off: the group is there, pale, and says Request access
  { const { pg, cx, calls, errs } = await run({ hermit: true, phantom: false, requested: {} });
    ok(await pg.locator('#cm-fold').count() === 1 && await pg.locator('#cm-fold').isVisible(), 'a device without Phantom still shows the Community group: ' + calls.join(' | '));
    ok(await pg.locator('#cm-fold').evaluate(e => e.classList.contains('ph-pale')), 'and it is pale');
    ok(calls.some(c => c === 'GET /api/license/products'), 'the licence of the device was asked which products the organization has');
    await pg.locator('#cm-fold').click(); await pg.locator('#cm-items [data-pk="results"]').click(); await pg.waitForTimeout(500);
    const t = await pg.locator('#ph-gate').textContent().catch(() => ''); ok(/not switched on/.test(t) && await pg.getByRole('button', { name: 'Request access' }).isVisible(), 'its page says it is not switched on and offers Request access: ' + t.slice(0, 80));
    await pg.getByRole('button', { name: 'Request access' }).click(); await pg.waitForTimeout(600);
    ok(calls.includes('POST /api/license/products/request') && await pg.getByRole('button', { name: 'Access requested' }).isVisible(), 'Request access goes through the licence and the button then says Access requested: ' + calls.join(' | '));
    ok(errs.length === 0, 'no script errors: ' + errs.join(' | ')); await cx.close(); }
  // Phantom on: the group is there and not pale
  { const { pg, cx, errs } = await run({ hermit: true, phantom: true, requested: {} });
    ok(await pg.locator('#cm-fold').isVisible() && !(await pg.locator('#cm-fold').evaluate(e => e.classList.contains('ph-pale'))), 'a device with Phantom shows the Community group, not pale');
    await pg.locator('#cm-fold').click(); await pg.waitForTimeout(500); ok(await pg.locator('#cm-items').isVisible() && (await pg.locator('#cm-items > .nv:not([hidden])').allTextContents()).map(x => x.trim()).join('|') === 'Overview|Vibe Check|Sentiment|Empathy|Badges & Alerts', 'its pages are listed');
    ok(errs.length === 0, 'no script errors: ' + errs.join(' | ')); await cx.close(); }
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
