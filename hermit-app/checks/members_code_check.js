// Checks the access code of an invitation at the Hermit door (hermit-app/loader/index.html, the strict loader, make_site.sh --strict) with a REAL Master (owner-dashboard/server.py, HERMIT_LICENSE=1) behind /master
// on the same address, the way www.felixahealth.com serves them. Made-up data in throw-away folders. Chromium plays the owner and the new member.
// The flow: the owner opens the door with the owner code and adds a person -> the invitation message holds an access code (three groups of four) next to the link -> the new member opens the door, chooses "Use a code"
//   and types the code in small letters -> the door asks for a password for the e-mail of the invitation -> they are signed in at once (with an authenticator: after its key and the 6 digits) and the app opens with the
//   list read-only -> the code works once and a wrong code gets the old message -> the next sign-in at the door works with e-mail and password. The owner code still opens the door the way it did.
// It runs twice, each time against its own Master: the hosted setting (HERMIT_NO_2FA=1: the password is the only step) and the setting with an authenticator (the setup key is shown, then the 6 digits are asked).
// Run: node hermit-app/checks/members_code_check.js     (needs python3 with the Master's requirements; one line per step and a JSON summary; exit code 1 if a step failed; CODE_SHOTS=<dir> keeps the screenshots)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), net = require('net'), crypto = require('crypto');
const { spawn, execFileSync } = require('child_process');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..'), SERVER_DIR = path.join(ROOT, '..', 'owner-dashboard'), MASTER_PY = path.join(SERVER_DIR, 'server.py');
const SHOTS = process.env.CODE_SHOTS || path.join(os.tmpdir(), 'hermit-members-code-shots');
fs.mkdirSync(SHOTS, { recursive: true });
const OWNER_CODE = 'owner-door-77', PW = 'correct horse battery', RAE = 'rae.kim@members-code.test', NAME = 'Rae Kim';

/* ---------- the website: the Hermit door at /hermit/app/ and Master behind /master ---------- */
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.png': 'image/png', '.webp': 'image/webp', '.mp4': 'video/mp4', '.svg': 'image/svg+xml', '.webmanifest': 'application/manifest+json', '.css': 'text/css' };
function website(site, masterPort) {
  return http.createServer((req, res) => {
    const u = new URL(req.url, 'http://x');
    if (u.pathname === '/master' || u.pathname.startsWith('/master/')) {
      const up = http.request({ host: '127.0.0.1', port: masterPort, method: req.method, path: (u.pathname.slice('/master'.length) || '/') + u.search, headers: req.headers }, r => { res.writeHead(r.statusCode, r.headers); r.pipe(res); });
      up.on('error', () => { res.writeHead(502); res.end(); }); return req.pipe(up);
    }
    if (u.pathname === '/') { res.writeHead(302, { Location: '/hermit/app/' }); return res.end(); }
    if (u.pathname.startsWith('/hermit/app/')) {
      const f = path.join(site, u.pathname.slice('/hermit/app/'.length) || 'index.html');
      if (!f.startsWith(site) || !fs.existsSync(f) || !fs.statSync(f).isFile()) { res.writeHead(404, { 'Content-Type': 'text/plain' }); return res.end('not here'); }
      res.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' }); return fs.createReadStream(f).pipe(res);
    }
    res.writeHead(404, { 'Content-Type': 'text/plain' }); res.end('not here');
  });
}
const listen = (s, port) => new Promise(r => s.listen(port || 0, '127.0.0.1', () => r(s.address().port)));
const freePort = () => new Promise(r => { const s = net.createServer(); s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });

/* ---------- the authenticator: RFC 6238, 30 seconds, 6 digits ---------- */
function b32(s) { const A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'; let bits = ''; for (const ch of s.replace(/=+$/, '').toUpperCase()) bits += A.indexOf(ch).toString(2).padStart(5, '0'); const o = []; for (let i = 0; i + 8 <= bits.length; i += 8) o.push(parseInt(bits.slice(i, i + 8), 2)); return Buffer.from(o); }
function totp(secret, step = 0) { const c = Math.floor(Date.now() / 30000) + step, b = Buffer.alloc(8); b.writeBigUInt64BE(BigInt(c)); const h = crypto.createHmac('sha1', b32(secret)).update(b).digest(), o = h[h.length - 1] & 15; return String((h.readUInt32BE(o) & 0x7fffffff) % 1000000).padStart(6, '0'); }
const notCode = secret => { const ok = [-1, 0, 1].map(s => totp(secret, s)); for (let n = 111111; ; n += 111111) { const c = String(n % 1000000).padStart(6, '0'); if (!ok.includes(c)) return c; } };

/* ---------- helpers ---------- */
const results = [];
async function step(name, fn) {
  if (process.env.ONLY && !name.includes(process.env.ONLY)) return;
  try { await Promise.race([fn(), new Promise((_, rej) => setTimeout(() => rej(new Error('step took longer than 120 s')), 120000))]); results.push({ name, ok: true }); console.log('PASS  ' + name); }
  catch (e) { results.push({ name, ok: false, error: String(e && e.message || e).split('\n').slice(0, 4).join(' | ') }); console.log('FAIL  ' + name + '\n      ' + String(e && e.stack || e).split('\n').slice(0, 5).join('\n      ')); }
}
function ok(c, m) { if (!c) throw new Error(m || 'assertion failed'); }
function eq(a, b, m) { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error((m || 'not equal') + ': got ' + JSON.stringify(a) + ' expected ' + JSON.stringify(b)); }
let browser; const PROCS = [];
process.on('exit', () => { for (const p of PROCS) { try { p.kill('SIGTERM'); } catch (e) { /* gone */ } } });

async function stack(no2fa) {                     // a website with the door and a Master of its own, in the hosted setting (no authenticator) or with an authenticator
  const T = { no2fa };
  T.DATA = fs.mkdtempSync(path.join(os.tmpdir(), 'hermit-members-code-data-')); T.SITE = fs.mkdtempSync(path.join(os.tmpdir(), 'hermit-members-code-site-'));
  const masterPort = await freePort(), doorPort = await freePort(); T.DOOR = 'http://127.0.0.1:' + doorPort; T.MASTER = T.DOOR + '/master';
  execFileSync('bash', [path.join(ROOT, 'make_site.sh'), '--strict', T.SITE], { env: { ...process.env, HERMIT_MASTER_URL: T.MASTER }, stdio: 'pipe' });
  T.site = website(T.SITE, masterPort); await listen(T.site, doorPort);
  const log = fs.openSync(path.join(T.DATA, 'master.log'), 'a');
  T.proc = spawn('python3', ['-W', 'ignore', MASTER_PY], {
    stdio: ['ignore', log, log],
    env: { ...process.env, HERMIT_DATA: T.DATA, HERMIT_PORT: String(masterPort), HERMIT_HOST: '127.0.0.1', HERMIT_LICENSE: '1', HERMIT_OWNER_CODE: OWNER_CODE, HERMIT_APP_FILE: path.join(ROOT, 'index.html'), HERMIT_CONTRIB_ORIGINS: T.DOOR, HERMIT_PUBLIC_URL: T.MASTER, HERMIT_SECURE: '0', HERMIT_NO_2FA: no2fa ? '1' : '', HERMIT_APP_HOST: '', HERMIT_APP_CODE: '' }
  });
  PROCS.push(T.proc);
  for (let i = 0; ; i++) { try { const r = await fetch(T.MASTER + '/api/license/config'); if (r.ok) break; } catch (e) { /* not up yet */ } if (i > 100) throw new Error('Master did not start; see ' + path.join(T.DATA, 'master.log')); await new Promise(r => setTimeout(r, 200)); }
  T.py = (code, ...args) => execFileSync('python3', ['-W', 'ignore', '-c', code, SERVER_DIR, ...args], { env: { ...process.env, HERMIT_DATA: T.DATA }, encoding: 'utf8' }).trim();
  T.people = () => JSON.parse(T.py('import sys, json; sys.path.insert(0, sys.argv[1]); import store; print(json.dumps(store.app_members(store.find_org("Master"))))'));
  T.stop = () => { try { T.proc.kill('SIGTERM'); } catch (e) { /* gone */ } T.site.close(); };
  return T;
}
async function open() {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } }), page = await ctx.newPage();
  page.errors = []; page.ctx = ctx; page.on('pageerror', e => page.errors.push(String(e)));
  await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
  return page;
}
const shot = (p, name) => p.screenshot({ path: path.join(SHOTS, name + '.png') });
const loaded = p => p.waitForFunction(() => { const l = document.getElementById('mem-list'); return !!l && !/Loading the members/.test(l.textContent); }, null, { timeout: 15000 });
const toast = (p, re) => p.waitForFunction(r => { const t = document.getElementById('ovtoast'); return !!t && !t.hidden && new RegExp(r).test(t.textContent); }, re.source, { timeout: 10000 });
async function inApp(p) {                       // the page is the app now (the door sent the device on): the Members list is read
  await p.waitForURL(u => u.pathname.endsWith('/app.html'), { timeout: 45000 });
  await p.waitForSelector('#mem-list', { state: 'attached', timeout: 30000 }); await p.evaluate(() => show('overview')); await loaded(p);
  await p.waitForFunction(() => document.getElementById('mem-count').textContent !== '', null, { timeout: 15000 }).catch(() => {});
}
const members = p => p.evaluate(() => {
  const add = document.getElementById('mem-add'), lead = document.querySelector('#people .ovx-d');
  return { count: document.getElementById('mem-count').textContent, addShown: getComputedStyle(add).display !== 'none', lead: lead ? lead.textContent : '',
    rows: [...document.querySelectorAll('#mem-list .mrow')].map(li => { const sel = li.querySelector('select.mr'); return { name: li.querySelector('.mn b').textContent, role: sel.value, roleLocked: sel.disabled, tools: li.querySelectorAll('.mx button').length }; }) };
});
async function notNow(p) {                      // after a sign-in the door may offer a passkey: not now
  const later = p.locator('main#box button:has-text("Not now")');
  await Promise.race([later.waitFor({ timeout: 20000 }).then(() => later.click()).catch(() => {}), p.waitForURL(u => u.pathname.endsWith('/app.html'), { timeout: 45000 }).catch(() => {})]);
}
async function toDoor(T, p) { await p.goto(T.DOOR + '/hermit/app/'); await p.waitForSelector('main#box button', { timeout: 30000 }); }
async function typeCode(T, p, code) {           // "Use a code" at the door, the code typed, Activate
  await toDoor(T, p); await p.click('main#box button:has-text("Use a code")'); await p.fill('main#box input', code); await p.click('main#box button:has-text("Activate")');
}
const said = (p, re) => p.waitForFunction(r => new RegExp(r, 'i').test((document.querySelector('main#box .msg') || {}).textContent || ''), re.source, { timeout: 15000 });

async function run(T, label) {
  const name = s => '[' + label + '] ' + s, S = {};

  await step(name('the owner code still opens the door; adding a person writes an invitation with an access code in three groups of four next to the link'), async () => {
    const p = S.owner = await open(); await typeCode(T, p, OWNER_CODE); await inApp(p);
    await p.click('#mem-add'); await p.fill('#mem-list input[aria-label="Name"]', NAME); await p.fill('#mem-list input[aria-label="Email"]', RAE); await p.selectOption('#mem-list select[aria-label="Role"]', 'Collaborator');
    await p.click('#mem-list button[aria-label="Add the member"]'); await toast(p, /added as/); await p.waitForSelector('li.minvite textarea');
    const text = await p.inputValue('li.minvite textarea'), note = await p.textContent('li.minvite .note'); await shot(p, label + '-1-invitation');
    const code = (text.match(/Type this access code:\n([A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4})\n/) || [])[1]; ok(code, 'no access code in the invitation: ' + text);
    for (const w of ['Hello ' + NAME, 'Collaborator', 'choose "Use a code"', 'works once', '72 hours', 'Prefer a link?', 'sign in at ' + T.DOOR + '/hermit/app/ with ' + RAE]) ok(text.includes(w), 'the invitation lacks "' + w + '": ' + text);
    eq(/authenticator/.test(text), !T.no2fa, 'the authenticator lines do not follow the setting: ' + text);
    const link = (text.match(/https?:\/\/\S+\/accept\.html\?token=([A-HJ-NP-Z2-9]{12})&app=hermit/) || [])[1]; eq(link, code.replace(/-/g, ''), 'the link does not carry the same code');
    ok(/code and the link in it are one invitation/.test(note), 'the page does not say that code and link are one invitation: ' + note);
    S.code = code; const kept = T.people().find(x => x.email === RAE); ok(kept, 'Master does not hold the person'); eq([kept.role, kept.status], ['Collaborator', 'invited']); eq(p.errors, [], 'page errors');
  });

  await step(name('the new member types the code in small letters, chooses a password and is signed in; the app opens with the list read-only'), async () => {
    const q = S.member = await open(); await typeCode(T, q, S.code.toLowerCase());
    await q.waitForSelector('main#box h1:has-text("Create your login")', { timeout: 15000 });
    eq(await q.inputValue('main#box input[type=email]'), RAE, 'the e-mail of the invitation is not shown'); ok(await q.$eval('main#box input[type=email]', e => e.readOnly), 'the e-mail can be changed');
    ok(/You are joining Master\./.test(await q.textContent('main#box p')), 'the page does not say where they join: ' + await q.textContent('main#box p')); await shot(q, label + '-2-create-login');
    await q.fill('main#box input[type=password]', 'short'); await q.click('main#box button.pri:has-text("Create my login")'); await said(q, /at least \d+ characters/);
    await q.fill('main#box input[type=password]', PW); await q.click('main#box button.pri:has-text("Create my login")');
    if (!T.no2fa) {                             // with an authenticator: its key is shown once, then the 6 digits are asked (in the hosted setting nothing more is asked, and the app opens below)
      await q.waitForSelector('main#box input.code[readonly]', { timeout: 15000 }); S.secret = await q.inputValue('main#box input.code'); ok(/^[A-Z2-7]{16,}$/.test(S.secret), 'no authenticator key: ' + S.secret);
      ok(await q.$('main#box a[href^="otpauth://"]'), 'no link for the authenticator app'); await shot(q, label + '-3-key');
      await q.click('main#box button.pri:has-text("I added it")'); await q.waitForSelector('main#box input.code:not([readonly])', { timeout: 15000 });
      await q.fill('main#box input.code', notCode(S.secret)); await q.click('main#box button.pri:has-text("Continue")'); await said(q, /passcode is not right/);
      await q.fill('main#box input.code', totp(S.secret, 0)); await q.click('main#box button.pri:has-text("Continue")');
    }
    await notNow(q); await inApp(q);
    const m = await members(q), me = m.rows.find(r => r.name.startsWith(NAME)); ok(me && /\(you\)/.test(me.name), 'the member does not see themselves: ' + JSON.stringify(m.rows)); ok(!m.addShown, 'Add button shown to a Collaborator');
    ok(/Only an admin can change them/.test(m.lead), 'no reason given: ' + m.lead); await shot(q, label + '-4-signed-in');
    const kept = T.people().find(x => x.email === RAE); eq([kept.role, kept.status], ['Collaborator', 'active'], 'Master does not hold them as a member'); eq(q.errors, [], 'page errors');
  });

  await step(name('the code works once; a code nobody was given gets the old message'), async () => {
    const x = await open(); await typeCode(T, x, S.code); await said(x, /That code is not valid, or it is used up\./); ok(!(await x.$('main#box h1:has-text("Create your login")')), 'a used code opened the login page again');
    await x.fill('main#box input', 'abcd-efgh-jklm'); await x.click('main#box button:has-text("Activate")'); await said(x, /That code is not valid, or it is used up\./);
    await x.fill('main#box input', 'abc'); await x.click('main#box button:has-text("Activate")'); await said(x, /Activation codes have 12 letters and numbers\./); eq(x.errors, [], 'page errors'); await x.ctx.close();
  });

  await step(name('the next sign-in at the door works with e-mail and password' + (T.no2fa ? '' : ' and the 6 digits')), async () => {
    const y = await open(); await toDoor(T, y); await y.fill('main#box input[type=email]', RAE); await y.fill('#f-pw', PW); await y.click('main#box button.pri:has-text("Sign in")');
    if (!T.no2fa) { await y.waitForSelector('main#box input.code', { timeout: 15000 }); await y.fill('main#box input.code', totp(S.secret, 1)); await y.click('main#box button.pri:has-text("Continue")'); }
    await notNow(y); await inApp(y); const m = await members(y); ok(m.rows.some(r => /\(you\)/.test(r.name)), 'not signed in as the member'); eq(y.errors, [], 'page errors'); await y.ctx.close();
  });

  await step(name('removing the member ends their access at once'), async () => {
    const p = S.owner; await p.reload(); await inApp(p);
    await p.click('#mem-list button[aria-label="Remove ' + NAME + '"]'); await p.click('.rwp button[aria-label="Remove"]'); await toast(p, new RegExp(NAME + ' removed'));
    ok(!T.people().some(x => x.email === RAE), 'Master still holds the person');
    const st = await S.member.evaluate(async () => { const t = JSON.parse(localStorage.getItem('hermit.license')).token; return (await fetch('/master/api/license/members', { headers: { Authorization: 'Bearer ' + t } })).status; }); eq(st, 401, 'the removed member still reads the list');
    eq(p.errors, [], 'page errors'); await S.member.ctx.close(); await p.ctx.close();
  });
}

(async () => {
  browser = await chromium.launch();
  const hosted = await stack(true), withApp = await stack(false);
  try {
    await run(hosted, 'hosted, password only');
    await run(withApp, 'with an authenticator');
  } finally { hosted.stop(); withApp.stop(); }
  await browser.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: SHOTS, failures: failed }));
  if (failed.length) console.log('Master logs: ' + [hosted, withApp].map(t => path.join(t.DATA, 'master.log')).join(', '));
  else for (const t of [hosted, withApp]) try { fs.rmSync(t.DATA, { recursive: true, force: true }); fs.rmSync(t.SITE, { recursive: true, force: true }); } catch (e) { /* left in the temp folder */ }
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
