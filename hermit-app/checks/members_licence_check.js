// Checks the Members list on an installed copy of the app (no gateway, only the licence of the device): the people are read through /api/license/members, an admin sees the Add button,
// and a copy with no licence and no gateway still says the members are not available there.
// Run: node hermit-app/checks/members_licence_check.js   (needs Playwright; prints one JSON line and exits 1 on a failed check)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path');
const APP = path.join(__dirname, '..'), PORT = 19600 + Math.floor(Math.random() * 300), MASTER = 'https://www.felixahealth.com/master';
const FEATS = Object.fromEntries(['analysis', 'upload', 'live', 'stage', 'escalation', 'toxic', 'deescalation', 'patternmap', 'results', 'predictive', 'tension', 'decipher', 'chat', 'teach'].map(k => [k, true]));
(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: APP, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  const b = await chromium.launch(), bad = [], ok = (c, w) => { if (!c) bad.push(w); };
  const open = async licensed => { const cx = await b.newContext({ viewport: { width: 1300, height: 1000 } }), pg = await cx.newPage(), calls = [], errs = []; pg.on('pageerror', e => errs.push(e.message));
    const now = Math.floor(Date.now() / 1000), status = { org_id: 'org-1', org_name: 'Night Owls', state: 'trial', reason: null, trial_ends: now + 9 * 86400, paid_until: null, limits: { week: 10, month: 30, year: 200 }, used: { week: 0, month: 0, year: 0 }, remaining: { week: 10, month: 30, year: 200 }, features: FEATS, engine: 'builtin', product: 'hermit', message: 'Trial: 9 days left.', server_time: now, check_again_s: 3600 };
    await pg.addInitScript(([m, lic]) => { try { sessionStorage.setItem('hermit-welcomed', '1'); if (lic) localStorage.setItem('hermit.license', JSON.stringify({ master: m, org_id: 'org-1', token: 'tok-test' })); } catch (e) { /* none */ } }, [MASTER, licensed]);
    await pg.route('**/api/**', r => r.fulfill({ status: 404, body: '{}' }));
    await pg.route(MASTER + '/api/license/**', async r => { const u = new URL(r.request().url()), p = u.pathname.replace('/master', ''), m = r.request().method(); calls.push(m + ' ' + p + (r.request().headers().authorization ? ' (token)' : ''));
      const j = x => r.fulfill({ status: 200, contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: JSON.stringify(x) });
      if (m === 'OPTIONS') return r.fulfill({ status: 204, headers: { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': '*' } });
      if (p === '/api/license/status') return j(status); if (p === '/api/license/config') return j({ enabled: true, self_signup: false, trial_days: 14 });
      if (p === '/api/license/members' && m === 'GET') return j({ members: [{ name: 'Ana Example', email: 'ana@example.org', role: 'Admin', status: 'active', envs: 'all', last_active: now - 600 }, { name: 'Bo Guest', email: 'bo@example.org', role: 'Guest', status: 'invited', envs: 'all', expires: now + 86400 }], can_manage: true, can_admin: true, you: null, passcode: true });
      return j({}); });
    await pg.goto(`http://127.0.0.1:${PORT}/index.html?master=${encodeURIComponent(MASTER)}`); await pg.waitForTimeout(3800); await pg.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); show('overview'); }); await pg.waitForTimeout(1500);
    return { pg, cx, calls, errs }; };
  { const { pg, cx, calls, errs } = await open(true); const t = await pg.locator('#mem-list').innerText().catch(() => '');
    ok(/Ana Example/.test(t) && /Bo Guest/.test(t), 'an installed copy lists the people of the organisation: ' + t.replace(/\s+/g, ' ').slice(0, 120));
    ok(!/not available here/.test(t), 'and does not say the members are not available');
    ok(await pg.locator('#mem-add').isVisible(), 'an admin sees the Add button');
    ok(/2 people/.test(await pg.locator('#mem-count').innerText()), 'the count reads 2 people');
    ok(calls.some(c => c === 'GET /api/license/members (token)'), 'the list was read through the licence of the device: ' + calls.join(' | '));
    ok(errs.length === 0, 'no script errors: ' + errs.join(' | ')); await cx.close(); }
  { const { pg, cx } = await open(false); ok(/not available here/.test(await pg.locator('#mem-list').innerText()), 'a copy with no licence and no gateway still says the members are not available'); await cx.close(); }
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
