// Checks the Login button in the sidebar of hermit-app/index.html in a real headless Chromium, against a REAL Master (owner-dashboard/server.py) acting as the app's gateway.
// A stand-in engine serves the app page and nothing else. The button has three jobs:
//   on a plain demo page (nothing answers /api/gate/members) it opens the demo dialog and says nothing was sent;
//   for somebody who came in with the access code it opens the real sign-in page (the one with the passkey button);
//   for a person who signed in with an account it says who they are, and Sign out ends the session.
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
    const pg = await ctx.newPage(); page = pg;
    pg.on('pageerror', e => problems.push(String(e).slice(0, 200)));
    return { ctx, pg, cookies: async () => (await ctx.cookies()).map(c => c.name) };
  };
  const dialogOpen = pg => pg.waitForSelector('#login-d[open]', { timeout: 5000 }).then(() => true, () => false);
  const dialogClosed = pg => pg.waitForSelector('#login-d:not([open])', { state: 'attached', timeout: 5000 }).then(() => true, () => false);
  const reaches = (pg, test, ms = 10000) => pg.waitForURL(test, { timeout: ms }).then(() => true, () => false);
  const shot = (pg, name) => pg.screenshot({ path: path.join(SHOTS, name) });

  try {
    // 1. a plain demo page: nothing answers for the gateway, so the dialog is the demo one
    let p = await phone(); const d = p.pg;
    await d.goto(DEMO + '/'); await d.waitForSelector('#sbf-login', { state: 'attached' }); await d.click('#sbf-login');
    step(await dialogOpen(d), 'on a demo page the Login button opens the dialog');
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

    // 2. behind the gateway, somebody who typed the access code: the button leads to the real sign-in page
    p = await phone(); const a = p.pg;
    await a.goto(BASE + '/login.html'); await a.fill('#code', CODE); await a.click('#go');
    step(await reaches(a, BASE + '/') && await a.waitForSelector('#sbf-login', { state: 'attached', timeout: 15000 }).then(() => true, () => false), 'the access code opens the app');
    step((await p.cookies()).includes('hg_session') && !(await p.cookies()).includes('hg_member'), 'the visitor is not named');
    await a.click('#sbf-login');
    step(await reaches(a, BASE + '/login.html#account'), 'Login opens the real sign-in page, on its account form');
    step(await a.waitForSelector('#fa:not([hidden])', { timeout: 5000 }).then(() => true, () => false), 'the e-mail and password form is showing');
    await a.waitForLoadState('networkidle');
    step(await a.waitForSelector('#fa .face:not([hidden])', { timeout: 5000 }).then(() => true, () => false), 'with the passkey button on it');
    await shot(a, '2-sign-in-page.png');

    // 3. the same visitor signs in with an account: the app now knows who they are
    await a.fill('#email', EMAIL); await a.fill('#pw', PASSWORD); await a.click('#goa');
    step(await reaches(a, BASE + '/') && await a.waitForSelector('#sbf-login', { state: 'attached', timeout: 15000 }).then(() => true, () => false), 'e-mail and password open the app again');
    step((await p.cookies()).includes('hg_member'), 'this time the visitor is named');
    await a.click('#sbf-login');
    step(await dialogOpen(a), 'Login now opens the dialog instead of the sign-in page');
    step((await a.textContent('#lg-t')) === 'Signed in' && (await a.textContent('#lg-m')).includes(EMAIL), 'it says who is signed in');
    step(await a.isHidden('#lg-e') && await a.isHidden('#lg-p') && (await a.textContent('.lg-go')) === 'Sign out', 'it has no password fields, only Sign out');
    await shot(a, '3-signed-in-dialog.png');
    await a.click('#lg-c');
    step(await dialogClosed(a) && (await p.cookies()).includes('hg_member'), 'Close leaves them signed in');

    // 4. Sign out ends the session
    await a.click('#sbf-login'); await dialogOpen(a); await a.click('.lg-go');
    step(await reaches(a, BASE + '/login.html'), 'Sign out goes to the sign-in page');
    step(!(await p.cookies()).includes('hg_member') && !(await p.cookies()).includes('hg_session'), 'and the session is gone');
    await a.goto(BASE + '/');
    step(await reaches(a, BASE + '/login.html'), 'the app now sends the visitor to the sign-in page');
    await p.ctx.close();

    // 5. the session ended while the page stayed open: Login still leads to the sign-in page, not to the demo dialog
    p = await phone(); const e = p.pg;
    await e.goto(BASE + '/login.html'); await e.fill('#code', CODE); await e.click('#go'); await reaches(e, BASE + '/'); await e.waitForSelector('#sbf-login', { state: 'attached', timeout: 15000 });
    await p.ctx.clearCookies(); await e.click('#sbf-login');
    step(await reaches(e, BASE + '/login.html#account'), 'when the session has ended, Login still opens the sign-in page');
    await p.ctx.close();

    // 6. a copy of the app opened from a disk (a demo): the demo dialog, and the button asks the gateway nothing
    p = await phone(); const g = p.pg; const asked = [];
    g.on('console', m => { if (/api\/gate\/members/.test(m.text())) asked.push(m.text()); });
    await g.goto(require('url').pathToFileURL(path.join(ROOT, 'index.html')).href); await g.waitForSelector('#sbf-login', { state: 'attached' });
    const before = asked.length; await g.click('#sbf-login');
    step(await dialogOpen(g) && /not set up in this demo/.test(await g.textContent('#lg-m')), 'a copy opened from a disk shows the demo dialog');
    step(asked.length === before, 'and the button asks the gateway nothing there');
    await p.ctx.close();
  } catch (e) { fail++; console.log('FAIL  the check itself broke: ' + String(e).split('\n')[0]); if (page) notes.push(page.evaluate(() => location.href + ' | ' + document.body.innerText.replace(/\s+/g, ' ').slice(0, 160)).then(t => console.log('      the page showed: ' + t), () => {})); }
  await Promise.all(notes);
  await browser.close(); stop();
  console.log(JSON.stringify({ passed: pass, failed: fail, pageErrors: problems }));
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
