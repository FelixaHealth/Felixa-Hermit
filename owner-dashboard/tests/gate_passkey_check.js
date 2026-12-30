// Checks the passkey sign-in on the Hermit page (web/gate-login.html and gate-login.js) in a real headless Chromium with a virtual Face ID device.
// It starts the dashboard as the Hermit app's gateway (HERMIT_APP_HOST=localhost, a temporary data folder) and a stand-in engine, makes one organization
// (access code 1111) and one account, drives the page, and stops everything again. tests/test_zgatepasskey.py covers the server side without a browser.
// Run: node owner-dashboard/tests/gate_passkey_check.js     (one line per step; exit code 1 if a step failed; screenshots go to $GATE_SHOTS, default a folder in the temp directory).
// Needs: python3 with the cryptography package, node and playwright (with its chromium).
const fs = require('fs'), os = require('os'), path = require('path'), net = require('net'), http = require('http'), { spawn, spawnSync } = require('child_process');
const { chromium } = require('playwright');

const DASH = path.join(__dirname, '..');
const SHOTS = process.env.GATE_SHOTS || path.join(os.tmpdir(), 'hermit-gate-shots');
const EMAIL = 'check@example.com', PASSWORD = 'correct horse battery';
let pass = 0, fail = 0, current = null;                        // current: the phone being driven, so that a failed step can say what its page showed
const notes = [];
const step = (ok, name) => {
  ok ? pass++ : fail++; console.log((ok ? 'ok    ' : 'FAIL  ') + name);
  if (!ok && current) notes.push(current.page.evaluate(() => location.href + ' | ' + document.body.innerText.replace(/\s+/g, ' ').slice(0, 160)).then(t => console.log('      the page showed: ' + t), () => {}));
};
// n different free ports: all of them are held open until every one is known, so that two of them can never be the same
const freePorts = n => Promise.all(Array.from({ length: n }, () => new Promise(r => { const s = net.createServer(); s.listen(0, '127.0.0.1', () => r(s)); })))
  .then(servers => { const ports = servers.map(s => s.address().port); return Promise.all(servers.map(s => new Promise(r => s.close(r)))).then(() => ports); });

(async () => {
  fs.mkdirSync(SHOTS, { recursive: true });
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'hermit-gate-'));
  const [port, eport] = await freePorts(2);
  const BASE = 'http://localhost:' + port;
  const engine = http.createServer((req, res) => {          // the stand-in engine only has to answer for the app page behind the gate
    const page = req.url.split('?')[0] === '/';
    res.writeHead(200, { 'Content-Type': page ? 'text/html' : 'application/json' }); res.end(page ? '<!doctype html><title>Felixa Hermit</title><h1 id="app">the Hermit app</h1>' : '{}');
  });
  await new Promise(r => engine.listen(eport, '127.0.0.1', r));
  const env = { ...process.env, PYTHONDONTWRITEBYTECODE: '1', HERMIT_DATA: data, HERMIT_PORT: String(port), HERMIT_HOST: '127.0.0.1', HERMIT_APP_HOST: 'localhost', HERMIT_ENGINE_URL: 'http://127.0.0.1:' + eport, HERMIT_APP_CODE: 'Check Co=1111' };
  delete env.HERMIT_PASSKEY_DOMAIN; delete env.HERMIT_NO_2FA;
  const seed = spawnSync('python3', ['-c', `import store, auth
oid = store.create_org("Check Co", "US", "Team", "Active")
store.put_owner(${JSON.stringify(EMAIL)}, auth.hash_password(${JSON.stringify(PASSWORD)}), None, is_owner=False)
with store.db() as c: c.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", (${JSON.stringify(EMAIL)}, oid, "admin"))`], { cwd: DASH, env, encoding: 'utf8' });
  if (seed.status !== 0) { console.error(seed.stderr); process.exit(2); }
  const log = path.join(data, 'server.log');                  // the dashboard's own messages, shown if it does not start
  const dash = spawn('python3', ['server.py'], { cwd: DASH, env, stdio: ['ignore', 'ignore', fs.openSync(log, 'a')] });
  let stopped = false;
  const stop = () => { if (stopped) return; stopped = true; try { dash.kill(); } catch (e) { /* already gone */ } engine.close(); try { fs.rmSync(data, { recursive: true, force: true }); } catch (e) { /* already gone */ } };
  process.on('exit', stop);                                   // whatever ends the check, the dashboard and its temporary folder go with it
  for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(sig, () => process.exit(130));
  process.stdout.on('error', () => {});                       // a reader that stops listening (for example | head) must not skip the clean-up
  for (let i = 0; ; i++) {                                    // wait until the dashboard answers with the Hermit page itself, not just with something
    if (await fetch(BASE + '/login.html').then(r => r.text(), () => '').then(t => t.includes('id="toAccount"'))) break;
    if (dash.exitCode !== null || i > 80) { console.error('the dashboard did not start' + (dash.exitCode !== null ? ' (it stopped)' : '') + '\n' + fs.readFileSync(log, 'utf8').split('\n').slice(-12).join('\n')); process.exit(2); }
    await new Promise(r => setTimeout(r, 250));
  }

  const browser = await chromium.launch();
  const problems = [];
  // A phone: its own cookies and storage, and a virtual Face ID that holds the passkeys. `verified: false` is a face that does not match.
  // The test device answers the browser's autofill (conditional) request by itself, which a real browser does not (it waits for the person to pick the passkey);
  // so that is switched off unless a step is about it, and the BUTTON is what gets tested.
  const phone = async ({ verified = true, autofill = false } = {}) => {
    const ctx = await browser.newContext({ viewport: { width: 660, height: 700 }, deviceScaleFactor: 2 });
    if (!autofill) await ctx.addInitScript(() => { if (window.PublicKeyCredential) PublicKeyCredential.isConditionalMediationAvailable = () => Promise.resolve(false); });
    const page = await ctx.newPage(); current = { page };
    page.on('pageerror', e => problems.push(String(e).slice(0, 200)));
    const cdp = await ctx.newCDPSession(page); await cdp.send('WebAuthn.enable');
    const { authenticatorId } = await cdp.send('WebAuthn.addVirtualAuthenticator', { options: { protocol: 'ctap2', transport: 'internal', hasResidentKey: true, hasUserVerification: true, isUserVerified: verified, automaticPresenceSimulation: true } });
    return { ctx, page, cdp, authenticatorId, keys: async () => (await cdp.send('WebAuthn.getCredentials', { authenticatorId })).credentials, cookies: async () => (await ctx.cookies()).map(c => c.name) };
  };
  const open = async p => { await p.page.goto(BASE + '/login.html'); await p.page.waitForLoadState('networkidle'); };
  const typePassword = async p => { await p.page.click('#toAccount'); await p.page.fill('#email', EMAIL); await p.page.fill('#pw', PASSWORD); await p.page.click('#goa'); };
  const reaches = (p, url, ms = 10000) => p.page.waitForURL(url, { timeout: ms }).then(() => true, () => false);
  const shows = (p, sel) => p.page.waitForSelector(sel, { timeout: 15000 }).then(() => true, () => false);
  const APP = BASE + '/';

  try {
    // 1. the first screen, a passkey added right after the password, and sign-in with it
    let p = await phone(); await open(p);
    step(await shows(p, '#f .face:not([hidden])'), 'the passkey button shows on the access code screen');
    step(await p.page.locator('#fa').isHidden(), 'the account form stays out of the way until asked for');
    await p.page.screenshot({ path: path.join(SHOTS, '1-access-code-screen.png') });
    await typePassword(p);
    step(await shows(p, '#offer:not([hidden])'), 'after the password the page offers a passkey');
    step(await p.page.locator('#f').isHidden() && await p.page.locator('#fa').isHidden(), 'the sign-in forms step aside for the offer');
    step((await p.cookies()).includes('hg_member'), 'the person is already signed in behind the offer, by name');
    await p.page.screenshot({ path: path.join(SHOTS, '2-offer.png') });
    await p.page.click('#offerGo');
    step(await shows(p, '#msg.ok'), 'Set up says Done');
    step(await reaches(p, APP) && await p.page.locator('#app').count() === 1, 'then the Hermit app opens');
    let keys = await p.keys();
    step(keys.length === 1 && keys[0].rpId === 'localhost' && keys[0].isResidentCredential, 'the device holds one discoverable passkey for the page');
    step(await p.page.evaluate(() => localStorage.getItem('hermit.face')) === '1', 'the device remembers that it has one');
    await p.ctx.clearCookies(); await p.page.goto(APP);
    step(p.page.url().endsWith('/login.html'), 'signed out, the app sends the visitor to the sign-in page');
    await p.page.waitForLoadState('networkidle'); await p.page.waitForSelector('#f .face:not([hidden])'); await p.page.click('#f .face');
    step(await reaches(p, APP) && (await p.cookies()).includes('hg_member'), 'the passkey button on the access code screen signs in, by name');
    await p.ctx.clearCookies(); await open(p); await p.page.click('#toAccount'); await p.page.waitForSelector('#fa .face:not([hidden])'); await p.page.click('#fa .face');
    step(await reaches(p, APP) && (await p.cookies()).includes('hg_member'), 'the passkey button on the account screen signs in too');

    // 2. a phone that holds the passkey but forgot that it does: no second key
    await p.ctx.clearCookies(); await open(p); await p.page.evaluate(() => localStorage.removeItem('hermit.face'));
    await typePassword(p); await p.page.waitForSelector('#offer:not([hidden])'); await p.page.click('#offerGo');
    step(await reaches(p, APP) && (await p.keys()).length === 1, 'it goes on to the app instead of making a second key');
    await p.ctx.close();

    // 3. Not now: the question comes back in a week, and not at the next sign-in
    p = await phone(); await open(p); await typePassword(p);
    await p.page.waitForSelector('#offer:not([hidden])'); await p.page.click('#offerLater');
    step(await reaches(p, APP), 'Not now opens the app');
    const later = Number(await p.page.evaluate(() => localStorage.getItem('hermit.face.later')));
    step(later > Date.now() + 6 * 864e5 && later < Date.now() + 8 * 864e5, 'and the question comes back in about a week');
    await p.ctx.clearCookies(); await open(p); await typePassword(p);
    step(await reaches(p, APP) && (await p.keys()).length === 0, 'the next sign-in goes straight to the app and makes no passkey');
    await p.ctx.close();

    // 4. the Face ID check fails, then works on the second try without typing the password again
    p = await phone({ verified: false }); await open(p); await typePassword(p);
    await p.page.waitForSelector('#offer:not([hidden])'); await p.page.click('#offerGo');
    step(await p.page.waitForFunction(() => /cancelled|not set up/i.test(document.getElementById('msg').textContent), null, { timeout: 8000 }).then(() => true, () => false), 'a failed check says so');
    step(await p.page.locator('#offerGo').isEnabled(), 'and Set up can be pressed again');
    await p.page.screenshot({ path: path.join(SHOTS, '3-failed-check.png') });
    await p.cdp.send('WebAuthn.setUserVerified', { authenticatorId: p.authenticatorId, isUserVerified: true }); await p.page.click('#offerGo');
    step(await reaches(p, APP, 9000) && (await p.keys()).length === 1, 'the second try makes the passkey');
    await p.ctx.close();

    // 5. the access code is untouched
    p = await phone(); const asked = []; p.page.on('request', r => { if (/\/passkey\/register/.test(r.url())) asked.push(r.url()); });
    await open(p); await p.page.fill('#code', '1111'); await p.page.click('#go');
    step(await reaches(p, APP) && (await p.cookies()).includes('hg_session'), 'code 1111 signs in and opens the app');
    step(asked.length === 0 && (await p.keys()).length === 0 && await p.page.evaluate(() => localStorage.getItem('hermit.face')) === null, 'a code names nobody, so no passkey is offered or made');
    await p.ctx.close();

    // 6. the browser's own autofill request (conditional mediation) signs in as well
    p = await phone({ autofill: true }); await open(p); await typePassword(p);
    await p.page.waitForSelector('#offer:not([hidden])'); await p.page.click('#offerGo'); await reaches(p, APP);
    await p.ctx.clearCookies(); await p.page.goto(BASE + '/login.html');
    step(await reaches(p, APP), 'the browser-autofill request completes a sign-in');
    await p.ctx.close();
  } catch (e) { fail++; console.log('FAIL  the check itself broke: ' + String(e).split('\n')[0]); if (current) notes.push(current.page.evaluate(() => location.href + ' | ' + document.body.innerText.replace(/\s+/g, ' ').slice(0, 160)).then(t => console.log('      the page showed: ' + t), () => {})); }
  await Promise.all(notes);
  await browser.close(); stop();
  console.log(JSON.stringify({ passed: pass, failed: fail, pageErrors: problems }));
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
