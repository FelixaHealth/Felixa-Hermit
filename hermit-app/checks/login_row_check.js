// Checks the Login / Logout row at the bottom of the side menu of hermit-app/index.html, with the gateway's answers stubbed:
// Logout sends POST /api/gate/logout and goes to the sign-in page; when the session has ended the row says Login and opens the form the person used last (access code, or e-mail and password).
// Run: node hermit-app/checks/login_row_check.js   (needs Playwright; prints one JSON line and exits 1 on a failed check)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path');
const APP = path.join(__dirname, '..'), PORT = 19000 + Math.floor(Math.random() * 500);
(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: APP, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  const b = await chromium.launch(), bad = [], errs = []; const ok = (c, w) => { if (!c) bad.push(w); };
  async function open(state) {                                    // state.in: who answers Members; state.you: e-mail or null (access code)
    const cx = await b.newContext({ serviceWorkers: 'block', viewport: { width: 1400, height: 900 } }), pg = await cx.newPage(), posts = [];
    pg.on('pageerror', e => errs.push(e.message));
    await pg.route('**/*', r => { const u = new URL(r.request().url()); if (u.pathname === '/login.html') return r.fulfill({ status: 200, contentType: 'text/html', body: '<html><body>sign in</body></html>' }); return r.fallback(); });
    await pg.route('**/api/**', r => { const u = new URL(r.request().url());
      if (u.pathname === '/api/gate/members') return state.in ? r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ members: [], you: state.you }) }) : r.fulfill({ status: 401, contentType: 'application/json', body: '{"code":"locked","message":"x"}' });
      if (u.pathname === '/api/gate/logout') { posts.push(r.request().method()); return r.fulfill({ status: 200, contentType: 'application/json', body: '{"ok":true}' }); }
      return r.fulfill({ status: 404, contentType: 'application/json', body: '{}' }); });
    await pg.goto(`http://127.0.0.1:${PORT}/index.html`); await pg.waitForTimeout(1500); await pg.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); });
    return { cx, pg, posts };
  }
  const label = pg => pg.evaluate(() => document.getElementById('sbf-login').querySelector('.sbf-l').textContent);
  const ended = async pg => { await pg.unroute('**/api/**'); await pg.route('**/api/**', r => { const u = new URL(r.request().url()); return u.pathname === '/api/gate/members' ? r.fulfill({ status: 401, contentType: 'application/json', body: '{"code":"locked"}' }) : r.fulfill({ status: 404, body: '{}' }); }); await pg.evaluate(() => { Object.defineProperty(document, 'hidden', { value: false, configurable: true }); document.dispatchEvent(new Event('visibilitychange')); }); await pg.waitForTimeout(1200); };
  // 1. signed in with the access code: Logout
  let { cx, pg, posts } = await open({ in: true, you: null });
  ok(await label(pg) === 'Logout', 'signed in: the row says Logout');
  await pg.click('#sbf-login'); await pg.waitForTimeout(1200);
  ok(posts.join() === 'POST', 'Logout sends one POST to /api/gate/logout'); ok(new URL(pg.url()).pathname === '/login.html', 'then the sign-in page opens');
  await cx.close();
  // 2. access code, then the session ends: Login opens the code form (no #account)
  ({ cx, pg } = await open({ in: true, you: null })); await ended(pg);
  ok(await label(pg) === 'Logout', 'session ended: the row still says Logout'); await pg.click('#sbf-login'); await pg.waitForTimeout(1000);
  ok(pg.url().endsWith('/login.html'), 'an access-code user lands on the code form: ' + pg.url()); await cx.close();
  // 3. a member (e-mail), then the session ends: Login opens the account form
  ({ cx, pg } = await open({ in: true, you: 'a@example.com' })); await ended(pg);
  await pg.click('#sbf-login'); await pg.waitForTimeout(1000);
  ok(pg.url().endsWith('/login.html#account'), 'a member lands on the e-mail and password form: ' + pg.url()); await cx.close();
  // 4. signed in, but the organization is paused or its trial has ended: the session answer says signed in, so the row says Logout
  { const cx = await b.newContext({ serviceWorkers: 'block', viewport: { width: 1400, height: 900 } }), pg = await cx.newPage();
    await pg.route('**/api/**', r => { const u = new URL(r.request().url());
      if (u.pathname === '/api/gate/session') return r.fulfill({ status: 200, contentType: 'application/json', body: '{"in":true,"you":null,"blocked":"This organization is paused"}' });
      if (u.pathname === '/api/gate/members') return r.fulfill({ status: 403, contentType: 'application/json', body: '{"code":"not_allowed","message":"This organization is paused. Please contact Felixa."}' });
      return r.fulfill({ status: 404, contentType: 'application/json', body: '{}' }); });
    await pg.goto(`http://127.0.0.1:${PORT}/index.html`); await pg.waitForTimeout(1500);
    ok(await label(pg) === 'Logout', 'a paused organization: a signed-in person still sees Logout'); await cx.close(); }
  // 5. an older gateway without /api/gate/session: the Members list says not_allowed, which still means signed in
  { const cx = await b.newContext({ serviceWorkers: 'block', viewport: { width: 1400, height: 900 } }), pg = await cx.newPage();
    await pg.route('**/api/**', r => { const u = new URL(r.request().url());
      if (u.pathname === '/api/gate/members') return r.fulfill({ status: 403, contentType: 'application/json', body: '{"code":"not_allowed"}' });
      return r.fulfill({ status: 403, contentType: 'application/json', body: '{"code":"not_in_pilot"}' }); });
    await pg.goto(`http://127.0.0.1:${PORT}/index.html`); await pg.waitForTimeout(1500);
    ok(await label(pg) === 'Logout', 'an older gateway, paused organization: Logout'); await cx.close(); }
  // 7. a device set up for an organisation (the licence, no gateway cookie): Logout, and it makes the device leave; not set up: Login opens the set-up screen
  for (const linked of [true, false]) {
    const cx = await b.newContext({ serviceWorkers: 'block', viewport: { width: 1400, height: 900 } }), pg = await cx.newPage();
    await pg.route('**/api/**', r => r.fulfill({ status: 404, contentType: 'application/json', body: '{}' }));
    await pg.goto(`http://127.0.0.1:${PORT}/index.html`); await pg.waitForTimeout(1500); await pg.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); });
    await pg.evaluate(l => { const L = window.HermitLicense; window.__calls = []; L.on = () => true; L.masterReady = () => Promise.resolve('m'); L.signedIn = () => window.__linked !== false; window.__linked = l;
      L.signOut = () => { window.__calls.push('signOut'); window.__linked = false; }; L.setup = () => window.__calls.push('setup'); window.dispatchEvent(new Event('hermit-license-change')); }, linked);
    await pg.waitForTimeout(800);
    if (linked) { ok(await label(pg) === 'Logout', 'a device set up for an organisation: the row says Logout');
      await pg.click('#sbf-login'); await pg.waitForTimeout(500);
      ok((await pg.evaluate(() => window.__calls.join())) === 'signOut' && await label(pg) === 'Logout', 'Logout makes the device leave the organisation, and the row still says Logout'); }
    else { ok(await label(pg) === 'Logout', 'a device not set up: the row says Logout');
      await pg.click('#sbf-login'); await pg.waitForTimeout(500);
      ok((await pg.evaluate(() => window.__calls.join())) === 'setup', 'Login opens the set-up screen'); }
    await cx.close();
  }
  // 6. the Help row is gone
  { const cx = await b.newContext({ serviceWorkers: 'block', viewport: { width: 1400, height: 900 } }), pg = await cx.newPage();
    await pg.goto(`http://127.0.0.1:${PORT}/index.html`); await pg.waitForTimeout(1200);
    ok(await pg.evaluate(() => !document.getElementById('sbf-help') && [...document.querySelectorAll('.sbf-in .sbf-l')].filter(e => e.offsetParent).map(e => e.textContent).join() === 'Logout' && !!document.getElementById('mbar-look')), 'the only footer row is Logout (Settings sits above it; Dark mode is beside the microphone)'); await cx.close(); }
  ok(errs.length === 0, 'no script errors: ' + errs.join(' | '));
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
