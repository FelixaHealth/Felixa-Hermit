// Checks the last row of the sidebar menu of hermit-app/index.html (Login, or Logout) in a real headless Chromium, against a REAL Master (owner-dashboard/server.py) acting as the app's gateway.
// A stand-in engine serves the app page and nothing else. The row has three jobs:
//   on a plain demo page (nothing answers /api/gate/members) it reads Login and opens the demo dialog, which says nothing was sent;
//   for everybody who is signed in (the access code, e-mail and password; a passkey gives the same cookie) it reads Logout, and one press signs them out;
//   when the session has ended while the page stayed open it reads Login again and leads to the real sign-in page, which also takes a passkey.
// Run: node hermit-app/checks/login_button_check.js     (one line per step and a JSON summary; exit code 1 if a step failed; screenshots go to $LOGIN_SHOTS, default a folder in the temp directory).
// Needs: python3 with the Master's requirements, node and playwright (with its chromium).
const fs = require('fs'), os = require('os'), path = require('path'), net = require('net'), http = require('http'), { spawn, spawnSync } = require('child_process');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..'), DASH = path.join(ROOT, '..', 'owner-dashboard');
const HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const SHOTS = process.env.LOGIN_SHOTS || path.join(os.tmpdir(), 'hermit-login-shots');
const EMAIL = 'check@example.com', PASSWORD = 'correct horse battery', CODE = '1111';
const CSP = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; frame-src 'self' data: blob:; frame-ancestors 'none'";
let pass = 0, fail = 0, page = null;                          // page: the one being driven, so that a failed step can say what it showed
const notes = [];
const step = (ok, name) => {
  ok ? pass++ : fail++; console.log((ok ? 'ok    ' : 'FAIL  ') + name);
  if (!ok && page) notes.push(page.evaluate(() => location.href + ' | ' + document.body.innerText.replace(/\s+/g, ' ').slice(0, 160)).then(t => console.log('      the page showed: ' + t), () => {}));
};
const freePorts = n => Promise.all(Array.from({ length: n }, () => new Promise(r => { const s = net.createServer(); s.listen(0, '127.0.0.1', () => r(s)); })))
  .then(servers => { const ports = servers.map(s => s.address().port); return Promise.all(servers.map(s => new Promise(r => s.close(r)))).then(() => ports); });

(async () => {
  fs.mkdirSync(SHOTS, { recursive: true });
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'hermit-login-'));
  const [port, eport] = await freePorts(2);
  const BASE = 'http://localhost:' + port, DEMO = 'http://127.0.0.1:' + eport;
  const engine = http.createServer((req, res) => {            // the app page, and a plain 404 for everything else (so, on its own, it is a demo page)
    const u = req.url.split('?')[0];
    if (u === '/' || u === '/index.html') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': CSP }); return res.end(HTML); }
    res.writeHead(404, { 'Content-Type': 'application/json' }); res.end('{}');
  });
  await new Promise(r => engine.listen(eport, '127.0.0.1', r));
  const env = { ...process.env, PYTHONDONTWRITEBYTECODE: '1', HERMIT_DATA: data, HERMIT_PORT: String(port), HERMIT_HOST: '127.0.0.1', HERMIT_APP_HOST: 'localhost', HERMIT_ENGINE_URL: DEMO, HERMIT_APP_CODE: 'Check Co=' + CODE };
  delete env.HERMIT_PASSKEY_DOMAIN; delete env.HERMIT_NO_2FA;
  const seed = spawnSync('python3', ['-c', `import store, auth
oid = store.create_org("Check Co", "US", "Team", "Active")
store.put_owner(${JSON.stringify(EMAIL)}, auth.hash_password(${JSON.stringify(PASSWORD)}), None, is_owner=False)
with store.db() as c: c.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", (${JSON.stringify(EMAIL)}, oid, "admin"))`], { cwd: DASH, env, encoding: 'utf8' });
  if (seed.status !== 0) { console.error(seed.stderr); process.exit(2); }
  const log = path.join(data, 'server.log');
  const dash = spawn('python3', ['server.py'], { cwd: DASH, env, stdio: ['ignore', 'ignore', fs.openSync(log, 'a')] });
  let stopped = false;
  const stop = () => { if (stopped) return; stopped = true; try { dash.kill(); } catch (e) { /* already gone */ } engine.close(); try { fs.rmSync(data, { recursive: true, force: true }); } catch (e) { /* already gone */ } };
  process.on('exit', stop);                                   // whatever ends the check, the dashboard and its temporary folder go with it
  for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(sig, () => process.exit(130));
  process.stdout.on('error', () => {});
  for (let i = 0; ; i++) {                                    // wait until the dashboard answers with the sign-in page itself
    if (await fetch(BASE + '/login.html').then(r => r.text(), () => '').then(t => t.includes('id="toAccount"'))) break;
    if (dash.exitCode !== null || i > 80) { console.error('the dashboard did not start' + (dash.exitCode !== null ? ' (it stopped)' : '') + '\n' + fs.readFileSync(log, 'utf8').split('\n').slice(-12).join('\n')); process.exit(2); }
    await new Promise(r => setTimeout(r, 250));
  }

  const browser = await chromium.launch();
  const problems = [];
  const phone = async () => {                                 // a fresh browser profile; the Welcome screen is already clicked away, and the Face ID offer is not what is tested here, so the device says it has a passkey already
    const ctx = await browser.newContext({ viewport: { width: 1000, height: 760 }, deviceScaleFactor: 2 });
    await ctx.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); localStorage.setItem('hermit.face', '1'); } catch (e) { /* no storage */ } if (window.PublicKeyCredential) PublicKeyCredential.isConditionalMediationAvailable = () => Promise.resolve(false); });
    await ctx.addInitScript(() => { window.__rows = []; const iv = setInterval(() => { const r = document.getElementById('sbf-login'); if (!r) return; clearInterval(iv); const note = () => window.__rows.push(r.classList.contains('sbf-wait') ? 'wait' : r.querySelector('.sbf-l').textContent); note(); new MutationObserver(note).observe(r, { attributes: true, childList: true, subtree: true, characterData: true }); }, 4); });   // every state the row was in: hidden, or the word it showed
    const pg = await ctx.newPage(); page = pg;
    pg.on('pageerror', e => problems.push(String(e).slice(0, 200)));
    return { ctx, pg, cookies: async () => (await ctx.cookies()).map(c => c.name) };
  };
  const dialogOpen = pg => pg.waitForSelector('#login-d[open]', { timeout: 5000 }).then(() => true, () => false);
  const dialogClosed = pg => pg.waitForSelector('#login-d:not([open])', { state: 'attached', timeout: 5000 }).then(() => true, () => false);
  const reaches = (pg, test, ms = 10000) => pg.waitForURL(test, { timeout: ms }).then(() => true, () => false);
  const shot = (pg, name) => pg.screenshot({ path: path.join(SHOTS, name) });
  const reads = (pg, word, ms = 15000) => pg.waitForFunction(w => { const r = document.getElementById('sbf-login'); return r && !r.classList.contains('sbf-wait') && r.querySelector('.sbf-l').textContent === w; }, word, { timeout: ms }).then(() => true, () => false);

  try {
    // 1. a plain demo page: nothing answers for the gateway, so the row reads Login and the dialog is the demo one
    let p = await phone(); const d = p.pg;
    await d.goto(DEMO + '/'); await d.waitForSelector('#sbf-login', { state: 'attached' });
    step(await reads(d, 'Logout'), 'on a demo page the last row of the menu reads Logout');
    await d.click('#sbf-login');
    step(await dialogOpen(d), 'and the row opens the dialog');
    step(await d.isVisible('#lg-e') && await d.isVisible('#lg-p') && (await d.textContent('#lg-t')) === 'Sign in', 'the dialog asks for an e-mail and a password');
    step(/not set up in this demo/.test(await d.textContent('#lg-m')), 'and says accounts are not set up in this demo');
    await d.fill('#lg-e', EMAIL); await d.fill('#lg-p', 'whatever'); await d.click('.lg-go');
    step(/not connected in this demo, so nothing was sent/.test(await d.textContent('#lg-m')), 'Sign in says nothing was sent');
    await shot(d, '1-demo-dialog.png');
    await d.click('#lg-c');
    step(await dialogClosed(d), 'Cancel closes it');
    await d.click('#sbf-login'); await dialogOpen(d);
    step(/not set up in this demo/.test(await d.textContent('#lg-m')) && !(await d.getAttribute('#lg-m', 'class')).includes('bad'), 'opened again, the old answer is gone');
    await p.ctx.close();

    // 2. behind the gateway, somebody who typed the access code is signed in: the row reads Logout, and one press signs them out
    p = await phone(); const a = p.pg;
    await a.goto(BASE + '/login.html'); await a.fill('#code', CODE); await a.click('#go');
    step(await reaches(a, BASE + '/') && await reads(a, 'Logout'), 'the access code opens the app and the last row of the menu reads Logout');
    step((await p.cookies()).includes('hg_session') && !(await p.cookies()).includes('hg_member'), 'the visitor is not named');
    step((await a.getAttribute('#sbf-login', 'title')).includes('access code'), 'and the row says they came in with the access code');
    step(await a.evaluate(() => window.__rows.length > 0 && window.__rows.every(x => x !== 'Login') && window.__rows[window.__rows.length - 1] === 'Logout'), 'Login never showed while the page loaded');
    await shot(a, '2-signed-in-with-the-code.png');
    await a.click('#sbf-login');
    step(await reaches(a, BASE + '/login.html'), 'one press on Logout goes to the sign-in page');
    step(!(await p.cookies()).includes('hg_member') && !(await p.cookies()).includes('hg_session'), 'and the session is gone');
    await a.goto(BASE + '/');
    step(await reaches(a, BASE + '/login.html'), 'the app now sends the visitor to the sign-in page');

    // 3. the same visitor signs in with an account (the sign-in page also has the passkey button): the app knows who they are, and the row reads Logout too
    await a.click('#toAccount');                                    // from the access code screen, the link a person would press
    step(await a.waitForSelector('#fa:not([hidden])', { timeout: 5000 }).then(() => true, () => false), 'the sign-in page shows the e-mail and password form');
    await a.waitForLoadState('networkidle');
    step(await a.waitForSelector('#fa .face:not([hidden])', { timeout: 5000 }).then(() => true, () => false), 'with the passkey button on it');
    await shot(a, '3-sign-in-page.png');
    await a.fill('#email', EMAIL); await a.fill('#pw', PASSWORD); await a.click('#goa');
    step(await reaches(a, BASE + '/') && await reads(a, 'Logout'), 'e-mail and password open the app, and the row reads Logout');
    step((await p.cookies()).includes('hg_member'), 'this time the visitor is named');
    step((await a.getAttribute('#sbf-login', 'title')).includes(EMAIL), 'and the row says who is signed in');
    step(await a.evaluate(() => window.__rows.every(x => x !== 'Login')), 'Login never showed here either');
    await shot(a, '4-signed-in-with-an-account.png');
    await a.click('#sbf-login');
    step(await reaches(a, BASE + '/login.html') && !(await p.cookies()).includes('hg_member') && !(await p.cookies()).includes('hg_session'), 'one press on Logout signs them out');
    await p.ctx.close();

    // 4. the session ended while the page stayed open
    p = await phone(); const e = p.pg;
    await e.goto(BASE + '/login.html'); await e.fill('#code', CODE); await e.click('#go'); await reaches(e, BASE + '/'); await reads(e, 'Logout');
    await p.ctx.clearCookies(); await e.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));       // the person comes back to the page
    step(await reads(e, 'Logout', 8000), 'when the person comes back to the page and the session has ended, the row reads Logout');
    await e.click('#sbf-login');
    step(await reaches(e, BASE + '/login.html'), 'and it leads to the sign-in page (the access-code form, as this person used the code), not to the demo dialog');
    await p.ctx.close();
    p = await phone(); const e2 = p.pg;                           // the page was not told yet: Logout still ends in the sign-in page
    await e2.goto(BASE + '/login.html'); await e2.fill('#code', CODE); await e2.click('#go'); await reaches(e2, BASE + '/'); await reads(e2, 'Logout');
    await p.ctx.clearCookies(); await e2.click('#sbf-login');
    step(await reaches(e2, BASE + '/login.html'), 'a Logout that was already stale still ends in the sign-in page');
    await p.ctx.close();

    // 5. signing out fails (the connection drops): a box says so, and Sign out in it finishes the job
    p = await phone(); const f = p.pg; let fails = true;
    await f.goto(BASE + '/login.html'); await f.fill('#code', CODE); await f.click('#go'); await reaches(f, BASE + '/'); await reads(f, 'Logout');
    await f.route('**/api/gate/logout', r => fails ? r.abort() : r.continue());
    await f.click('#sbf-login');
    step(await dialogOpen(f) && /Could not sign out/.test(await f.textContent('#lg-m')) && (await f.textContent('.lg-go')) === 'Sign out', 'when signing out does not go through, a box says so and offers Sign out');
    step((await p.cookies()).includes('hg_session'), 'and the visitor is still signed in');
    fails = false; await f.click('.lg-go');
    step(await reaches(f, BASE + '/login.html') && !(await p.cookies()).includes('hg_session'), 'Sign out in the box ends the session');
    await p.ctx.close();

    // 6. a copy of the app opened from a disk (a demo): the demo dialog, and the row asks the gateway nothing
    p = await phone(); const g = p.pg; const asked = [];
    g.on('console', m => { if (/api\/gate\/members/.test(m.text())) asked.push(m.text()); });
    await g.goto(require('url').pathToFileURL(path.join(ROOT, 'index.html')).href); await g.waitForSelector('#sbf-login', { state: 'attached' });
    step(await reads(g, 'Logout', 8000), 'a copy opened from a disk reads Logout');
    const before = asked.length; await g.click('#sbf-login');
    step(await dialogOpen(g) && /not set up in this demo/.test(await g.textContent('#lg-m')), 'and shows the demo dialog');
    step(asked.length === before, 'and the row asks the gateway nothing there');
    await p.ctx.close();
  } catch (e) { fail++; console.log('FAIL  the check itself broke: ' + String(e).split('\n')[0]); if (page) notes.push(page.evaluate(() => location.href + ' | ' + document.body.innerText.replace(/\s+/g, ' ').slice(0, 160)).then(t => console.log('      the page showed: ' + t), () => {})); }
  await Promise.all(notes);
  await browser.close(); stop();
  console.log(JSON.stringify({ passed: pass, failed: fail, pageErrors: problems }));
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
