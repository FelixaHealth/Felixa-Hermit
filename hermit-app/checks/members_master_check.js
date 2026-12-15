// Checks the Members page of hermit-app/index.html in a copy that has NO gateway: the Hermit door (the strict loader, make_site.sh --strict) at /hermit/app/ and a REAL Master (owner-dashboard/server.py,
// HERMIT_LICENSE=1) behind /master on the same address, the way www.felixahealth.com serves them. Made-up data in a throw-away folder. Chromium plays the owner and each invited person.
// The flow: the owner opens the door with the owner code, the app downloads and opens -> the Members page is live and adds a person, who is kept in Master (the invitation holds an access code and a link) -> the person opens the invitation link
//   (Master's own page), chooses a password and gets the authenticator key -> signs in at the door with e-mail, password and the 6-digit passcode -> sees the list read-only -> the owner changes the role and
//   the environments -> removes the person, whose device stops at once. An admin from Master adds a second admin and cannot be the last admin to leave. The owner of this Master signs in at the door with e-mail and password
//   (no customer organisation, no authenticator) and manages the list like an admin, an Admin included. An address that already has a login is added at once and the page says why there is no link; the owner's
//   own address is refused, and an old row in the owner's name leaves them the owner at the door.
// Run: node hermit-app/checks/members_master_check.js     (needs python3 with the Master's requirements; one line per step and a JSON summary; exit code 1 if a step failed; ONLY=<text> runs the steps whose name has that text)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), net = require('net'), crypto = require('crypto');
const { spawn, execFileSync } = require('child_process');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..'), SERVER_DIR = path.join(ROOT, '..', 'owner-dashboard'), MASTER_PY = path.join(SERVER_DIR, 'server.py');
const SHOTS = process.env.MEMBERS_SHOTS || path.join(os.tmpdir(), 'hermit-members-licence-shots');
fs.mkdirSync(SHOTS, { recursive: true });
const OWNER_CODE = 'owner-door-77', PW = 'correct horse battery', PW2 = 'another long password', REAL_DOOR = 'https://www.felixahealth.com/hermit/app/';
const DANA = 'dana.reyes@members-licence.test', SAM = 'sam.okafor@members-licence.test', LEE = 'lee.nakamura@members-licence.test', BOSS = 'owner.boss@members-licence.test', MIA = 'mia.park@members-licence.test', EVE = 'eve.stone@members-licence.test';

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
let browser, DOOR, MASTER, MASTER_PROC, DATA, SITE_DIR;
const S = { owner: null, link: null, secret: null, member: null };       // what one step hands to the next

async function open(viewport) {
  const ctx = await browser.newContext({ viewport: viewport || { width: 1440, height: 1000 } }), page = await ctx.newPage();
  page.errors = []; page.ctx = ctx; page.on('pageerror', e => page.errors.push(String(e)));
  await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
  return page;
}
const shot = (p, name) => p.screenshot({ path: path.join(SHOTS, name + '.png') });
const loaded = p => p.waitForFunction(() => { const l = document.getElementById('mem-list'); return !!l && !/Loading the members/.test(l.textContent); }, null, { timeout: 15000 });
const members = p => p.evaluate(() => {
  const add = document.getElementById('mem-add'), lead = document.querySelector('#people .ovx-d'), em = document.querySelector('#mem-list .rw-empty');
  return {
    count: document.getElementById('mem-count').textContent, addShown: getComputedStyle(add).display !== 'none', lead: lead ? lead.textContent : '', emptyText: em ? em.textContent : '',
    rows: [...document.querySelectorAll('#mem-list .mrow')].map(li => { const sel = li.querySelector('select.mr'); return { name: li.querySelector('.mn b').textContent, sub: li.querySelector('.mn span').textContent, role: sel.value, roleLocked: sel.disabled, pills: [...li.querySelectorAll('.ma .pill')].map(x => x.textContent), tools: li.querySelectorAll('.mx button').length }; })
  };
});
const row = (m, name) => m.rows.find(r => r.name.startsWith(name));
const toast = (p, re) => p.waitForFunction(r => { const t = document.getElementById('ovtoast'); return !!t && !t.hidden && new RegExp(r).test(t.textContent); }, re.source, { timeout: 10000 });
const reopen = async p => { await p.reload(); await inApp(p); };
async function inApp(p) {                       // the page is the app now (the door sent the device on): the Members list is read
  await p.waitForURL(u => u.pathname.endsWith('/app.html'), { timeout: 45000 });
  await p.waitForSelector('#mem-list', { state: 'attached', timeout: 30000 }); await p.evaluate(() => show('overview')); await loaded(p);
  // the licence of the device is known a moment after the page: the list fills in about a second later, so wait for the count (a copy that cannot reach Master never gets one)
  await p.waitForFunction(() => document.getElementById('mem-count').textContent !== '', null, { timeout: 15000 }).catch(() => {});
}
async function doorWithCode(p, code) {
  await p.goto(DOOR + '/hermit/app/'); await p.waitForSelector('main#box button', { timeout: 30000 });
  await p.click('main#box button:has-text("Use a code")'); await p.fill('main#box input', code); await p.click('main#box button:has-text("Activate")'); await inApp(p);
}
async function doorSignIn(p, email, password, secret, wrongFirst) {
  await p.goto(DOOR + '/hermit/app/'); await p.waitForSelector('main#box input[type=email]', { timeout: 30000 });
  await p.fill('main#box input[type=email]', email); await p.fill('#f-pw', password); await p.click('main#box button.pri:has-text("Sign in")');
  await p.waitForSelector('main#box input.code', { timeout: 15000 });
  if (wrongFirst) { await p.fill('main#box input.code', notCode(secret)); await p.click('main#box button.pri:has-text("Continue")'); await p.waitForFunction(() => /passcode is not right/i.test(document.querySelector('main#box .msg').textContent), null, { timeout: 10000 }); }
  const c = totp(secret, 0); await p.fill('main#box input.code', c); await p.click('main#box button.pri:has-text("Continue")');
  const later = p.locator('main#box button:has-text("Not now")'); await Promise.race([later.waitFor({ timeout: 20000 }).then(() => later.click()).catch(() => {}), p.waitForURL(u => u.pathname.endsWith('/app.html'), { timeout: 45000 }).catch(() => {})]);
  await inApp(p);
}
async function doorSignInPassword(p, email, password) {       // an account with no authenticator: the password is the only step
  await p.goto(DOOR + '/hermit/app/'); await p.waitForSelector('main#box input[type=email]', { timeout: 30000 });
  await p.fill('main#box input[type=email]', email); await p.fill('#f-pw', password); await p.click('main#box button.pri:has-text("Sign in")');
  const later = p.locator('main#box button:has-text("Not now")'); await Promise.race([later.waitFor({ timeout: 20000 }).then(() => later.click()).catch(() => {}), p.waitForURL(u => u.pathname.endsWith('/app.html'), { timeout: 45000 }).catch(() => {})]);
  await inApp(p);
}
async function addPerson(p, name, email, role) {
  await p.click('#mem-add'); await p.fill('#mem-list input[aria-label="Name"]', name); await p.fill('#mem-list input[aria-label="Email"]', email); if (role) await p.selectOption('#mem-list select[aria-label="Role"]', role);
  await p.click('#mem-list button[aria-label="Add the member"]'); await toast(p, /added as/); await p.waitForSelector('li.minvite textarea');
  const text = await p.inputValue('li.minvite textarea'), note = await p.textContent('li.minvite .note'); const link = (text.match(/https?:\/\/\S+\/accept\.html\?token=[A-Za-z0-9_-]+&app=hermit/) || [])[0]; return { text, link, note };
}
const py = (code, ...args) => execFileSync('python3', ['-W', 'ignore', '-c', code, SERVER_DIR, ...args], { env: { ...process.env, HERMIT_DATA: DATA }, encoding: 'utf8' }).trim();
const masterPeople = () => JSON.parse(py('import sys, json; sys.path.insert(0, sys.argv[1]); import store; print(json.dumps(store.app_members(store.find_org("Master"))))'));
function masterInvite(email, role) {            // an invitation made in Master itself, which is where admins come from: the owner code cannot make one
  const t = py('import sys; sys.path.insert(0, sys.argv[1]); import auth, store; t = auth.new_token(); store.create_invite(sys.argv[2], store.find_org("Master"), sys.argv[3], auth.token_hash(t)); print(t)', email, role);
  return DOOR + '/master/accept.html?token=' + t + '&app=hermit';
}
async function accept(link, password) {        // a fresh browser: the person opens Master's page, chooses a password and reads the authenticator key
  const p = await open(); await p.goto(link); await p.waitForSelector('#f1:not([hidden])', { timeout: 10000 }); await p.fill('#pw', password); await p.click('#f1 button');
  await p.waitForSelector('#done:not([hidden])', { timeout: 10000 }); const out = { key: await p.inputValue('#key'), who: await p.textContent('#who'), title: await p.textContent('#title'), signin: await p.getAttribute('#signin', 'href'), signinText: await p.textContent('#signin'), tab: await p.title() };
  await shot(p, 'licence-accept-page'); await p.ctx.close(); return out;
}

(async () => {
  DATA = fs.mkdtempSync(path.join(os.tmpdir(), 'hermit-members-licence-data-')); SITE_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'hermit-members-licence-site-'));
  const masterPort = await freePort(), doorPort = await freePort(); DOOR = 'http://127.0.0.1:' + doorPort; MASTER = DOOR + '/master';
  execFileSync('bash', [path.join(ROOT, 'make_site.sh'), '--strict', SITE_DIR], { env: { ...process.env, HERMIT_MASTER_URL: MASTER }, stdio: 'pipe' });
  const site = website(SITE_DIR, masterPort); await listen(site, doorPort);
  MASTER_PROC = spawn('python3', ['-W', 'ignore', MASTER_PY], {
    stdio: ['ignore', fs.openSync(path.join(DATA, 'master.log'), 'a'), fs.openSync(path.join(DATA, 'master.log'), 'a')],
    env: { ...process.env, HERMIT_DATA: DATA, HERMIT_PORT: String(masterPort), HERMIT_HOST: '127.0.0.1', HERMIT_LICENSE: '1', HERMIT_OWNER_CODE: OWNER_CODE, HERMIT_APP_FILE: path.join(ROOT, 'index.html'), HERMIT_CONTRIB_ORIGINS: DOOR, HERMIT_PUBLIC_URL: MASTER, HERMIT_SECURE: '0', HERMIT_NO_2FA: '', HERMIT_APP_HOST: '', HERMIT_APP_CODE: '' }
  });
  const stop = () => { try { MASTER_PROC.kill('SIGTERM'); } catch (e) { /* gone */ } };
  process.on('exit', stop);
  for (let i = 0; ; i++) { try { const r = await fetch(MASTER + '/api/license/config'); if (r.ok) break; } catch (e) { /* not up yet */ } if (i > 100) throw new Error('Master did not start; see ' + path.join(DATA, 'master.log')); await new Promise(r => setTimeout(r, 200)); }
  browser = await chromium.launch();

  await step('the owner code opens the door, the app downloads from Master, and the Members page is live with no gateway on this address', async () => {
    const p = S.owner = await open(); await doorWithCode(p, OWNER_CODE);
    const lic = await p.evaluate(() => JSON.parse(localStorage.getItem('hermit.license') || 'null')); ok(lic && lic.token && lic.master === MASTER, 'the device is not set up for this Master: ' + JSON.stringify(lic && lic.master));
    eq(await p.evaluate(async () => (await fetch('/api/gate/members')).status), 404, 'this address has a gateway');
    const m = await members(p); eq(m.rows, [], 'rows'); eq(m.count, '0 people'); ok(m.addShown, 'no Add button: ' + m.emptyText); ok(!/not available here/.test(m.emptyText), 'the page says members are not available: ' + m.emptyText);
    ok(/No members yet/.test(m.emptyText), m.emptyText); ok(/Only an admin adds or changes admins/.test(m.lead), 'the limit of a code is not said: ' + m.lead); ok(!/Only an admin can change them/.test(m.lead), 'the code was told it is read-only');
    await p.click('#mem-add'); eq(await p.$$eval('#mem-list select[aria-label="Role"] option', o => o.map(x => x.value)), ['Collaborator', 'Guest'], 'a code is offered the Admin role'); await p.click('#mem-list button[aria-label="Cancel"]');
    eq(p.errors, [], 'page errors');
  });

  await step('adding a person keeps them in Master and writes an invitation with Master\'s own link; they are still there after a reload', async () => {
    const p = S.owner, r = await addPerson(p, 'Dana Reyes', DANA, 'Collaborator'); S.link = r.link;
    ok(r.link, 'no link in the invitation: ' + r.text); ok(r.link.startsWith(MASTER + '/accept.html?token='), 'the link does not point at Master: ' + r.link);
    for (const w of ['Hello Dana Reyes', 'Collaborator', 'choose "Use a code"', 'Type this access code:', 'Prefer a link? This one sets up the same login', 'works once', '72 hours', 'authenticator app', '6-digit passcode', 'sign in at ' + DOOR + '/hermit/app/ with ' + DANA]) ok(r.text.includes(w), 'the invitation lacks "' + w + '": ' + r.text);
    ok(/Type this access code:\n[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}\n/.test(r.text), 'the access code is not in three groups of four: ' + r.text);              // typing the code at the door has its own check: members_code_check.js
    ok(!r.text.includes('/login.html'), 'the invitation sends them to a gateway page');
    const kept = masterPeople().find(x => x.email === DANA); ok(kept, 'Master does not hold the person'); eq([kept.role, kept.status, kept.name], ['Collaborator', 'invited', 'Dana Reyes']); ok(Array.isArray(kept.envs) && kept.envs.length === 1, 'environments not kept: ' + JSON.stringify(kept.envs));
    let m = await members(p); eq(m.count, '1 person'); ok(/Invited, not accepted yet/.test(row(m, 'Dana Reyes').sub), row(m, 'Dana Reyes').sub); await shot(p, 'licence-members-owner-invitation');
    await reopen(p); m = await members(p); eq(m.count, '1 person', 'the person was not kept'); eq(row(m, 'Dana Reyes').role, 'Collaborator'); eq(p.errors, [], 'page errors');
  });

  await step('the invited person opens the link: the page says Hermit, takes a password and shows the authenticator key; the link works once', async () => {
    const r = await accept(S.link, PW); ok(/^[A-Z2-7]{16,}$/.test(r.key), 'no authenticator key: ' + r.key); ok(r.who.includes(DANA), 'the page does not name them: ' + r.who); S.secret = r.key;
    eq(r.title, 'Account created'); ok(/Felixa Hermit/.test(r.tab), 'the tab is not Hermit\'s: ' + r.tab); eq(r.signin, REAL_DOOR, 'the page does not end at the Hermit sign-in'); eq(r.signinText, 'Go to Hermit sign in');
    const p = await open(); await p.goto(S.link); await p.waitForFunction(() => /not valid/i.test(document.body.innerText), null, { timeout: 10000 }); await p.ctx.close();
  });

  await step('the person signs in at the door with e-mail, password and passcode (a wrong passcode is refused) and the app opens with the list read-only', async () => {
    const p = S.member = await open(); await doorSignIn(p, DANA, PW, S.secret, true);
    const m = await members(p), me = row(m, 'Dana Reyes'); eq(m.count, '1 person'); ok(me, 'the member does not see themselves');
    ok(/\(you\)/.test(me.name), 'not marked: ' + me.name); ok(!m.addShown, 'Add button shown to a Collaborator'); ok(/Only an admin can change them/.test(m.lead), 'no reason given: ' + m.lead);
    for (const r of m.rows) { ok(r.roleLocked, r.name + ': role can be changed'); eq(r.tools, 0, r.name + ': tools shown'); }
    ok(/Last signed in/.test(me.sub), 'sign-in not noted: ' + me.sub); await shot(p, 'licence-members-member-readonly');
    const code = await p.evaluate(async () => { const t = JSON.parse(localStorage.getItem('hermit.license')).token; const r = await fetch('/master/api/license/members', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + t }, body: JSON.stringify({ name: 'Eve Hacker', email: 'eve@members-licence.test', role: 'Guest', envs: 'all' }) }); return r.status; });
    eq(code, 403, 'Master let a Collaborator add somebody'); eq(p.errors, [], 'page errors');
  });

  await step('the owner sees the person as signed in, changes the role and the environments, and both stay after a reload', async () => {
    const p = S.owner; await reopen(p); let m = await members(p); ok(/Last signed in/.test(row(m, 'Dana Reyes').sub), 'still shown as invited: ' + row(m, 'Dana Reyes').sub);
    await p.selectOption('#mem-list select[aria-label="Role of Dana Reyes"]', 'Guest'); await p.click('.rwp button[aria-label="Change"]'); await toast(p, /Dana Reyes is now Guest/);
    m = await members(p); eq(row(m, 'Dana Reyes').role, 'Guest');
    await p.click('#mem-list button[aria-label="Edit environments for Dana Reyes"]'); await p.click('#mem-list li.mred button:has-text("All environments")'); await p.click('#mem-list button[aria-label="Save access"]'); await p.click('.rwp button[aria-label="Save"]'); await toast(p, /Access for Dana Reyes saved/);
    await reopen(p); m = await members(p); eq(row(m, 'Dana Reyes').role, 'Guest', 'role not kept'); eq(row(m, 'Dana Reyes').pills, ['All environments'], 'environments not kept');
    const kept = masterPeople().find(x => x.email === DANA); eq([kept.role, kept.envs], ['Guest', 'all'], 'Master does not hold the change'); eq(p.errors, [], 'page errors');
  });

  await step('a new link for somebody who has not accepted stops the old one; removing a member ends their access at once and the account goes with them', async () => {
    const p = S.owner, r = await addPerson(p, 'Kim Ito', 'kim.ito@members-licence.test', 'Guest'); await p.click('li.minvite button[aria-label="Done"]');
    await p.click('#mem-list button[aria-label="New invitation for Kim Ito (the old link stops working)"]'); await p.waitForSelector('li.minvite textarea'); const again = (await p.inputValue('li.minvite textarea')).match(/https?:\/\/\S+\/accept\.html\?token=[A-Za-z0-9_-]+&app=hermit/)[0];
    ok(again !== r.link, 'the new invitation has the old link'); const q = await open(); await q.goto(r.link); await q.waitForFunction(() => /not valid/i.test(document.body.innerText), null, { timeout: 10000 }); await q.goto(again); await q.waitForSelector('#f1:not([hidden])', { timeout: 10000 }); await q.ctx.close();
    await p.click('li.minvite button[aria-label="Done"]'); await p.click('#mem-list button[aria-label="Remove Kim Ito"]'); await p.click('.rwp button[aria-label="Remove"]'); await toast(p, /Kim Ito removed/);
    await reopen(p); let m = await members(p); ok(!row(m, 'Kim Ito'), 'Kim is still listed'); ok(row(m, 'Dana Reyes'), 'Dana Reyes is not listed');
    await p.click('#mem-list button[aria-label="Remove Dana Reyes"]'); await p.click('.rwp button[aria-label="Remove"]'); await toast(p, /Dana Reyes removed/);
    m = await members(p); ok(!row(m, 'Dana Reyes'), 'still listed'); eq(m.count, '0 people'); ok(!masterPeople().some(x => x.email === DANA), 'Master still holds the person');
    const st = await S.member.evaluate(async () => { const t = JSON.parse(localStorage.getItem('hermit.license')).token; return (await fetch('/master/api/license/members', { headers: { Authorization: 'Bearer ' + t } })).status; }); eq(st, 401, 'the removed member still reads the list');
    await S.member.ctx.close();
    const x = await open(); await x.goto(DOOR + '/hermit/app/'); await x.waitForSelector('main#box input[type=email]', { timeout: 30000 }); await x.fill('main#box input[type=email]', DANA); await x.fill('#f-pw', PW); await x.click('main#box button.pri:has-text("Sign in")');
    await x.waitForFunction(() => /not right|could not be signed in/i.test(document.querySelector('main#box .msg').textContent), null, { timeout: 10000 }); ok(!(await x.$('main#box input.code')), 'the removed account still gets a passcode step'); await x.ctx.close();
    eq(p.errors, [], 'page errors');
  });

  await step('an admin from Master signs in at the door: adds a second Admin, cannot be the last admin to leave, can leave once the other has joined; the owner code cannot touch the Admin rows', async () => {
    const p = S.owner, link = masterInvite(SAM, 'admin'), a = await accept(link, PW2), q = await open(); await doorSignIn(q, SAM, PW2, a.key, false);
    let m = await members(q); ok(m.addShown, 'an Admin has no Add button'); ok(!/Only an admin/.test(m.lead), m.lead); eq(row(m, 'sam.okafor').role, 'Admin'); ok(row(m, 'sam.okafor').tools >= 2, 'no tools on their own row'); eq(row(m, 'sam.okafor').pills, ['All environments']);
    await q.click('#mem-add'); ok((await q.$$eval('#mem-list select[aria-label="Role"] option', o => o.map(x => x.value))).includes('Admin'), 'an Admin is not offered the Admin role'); await q.click('#mem-list button[aria-label="Cancel"]');
    const lee = await addPerson(q, 'Lee Nakamura', LEE, 'Admin'); ok(lee.link, 'an Admin could not invite');
    m = await members(q); ok(/Invited, not accepted yet/.test(row(m, 'Lee Nakamura').sub), 'Lee is not listed as invited'); eq(row(m, 'Lee Nakamura').pills, ['All environments']);
    await q.click('#mem-list button[aria-label="Remove sam.okafor"]'); await toast(q, /At least one admin must stay/); ok(!(await q.$('.rwp')), 'a confirmation was offered to the only admin');
    const st = await q.evaluate(async () => { const t = JSON.parse(localStorage.getItem('hermit.license')).token; const r = await fetch('/master/api/license/members/remove', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + t }, body: JSON.stringify({ email: 'sam.okafor@members-licence.test' }) }); return { s: r.status, j: await r.json() }; });
    eq(st.s, 400, 'Master let the only admin go'); ok(/at least one admin/i.test(st.j.message || st.j.error), st.j.error);
    await accept(lee.link, PW2);               // Lee joins as the second admin
    await reopen(q); m = await members(q); ok(/Has not signed in yet/.test(row(m, 'Lee Nakamura').sub), 'Lee is not listed as joined: ' + row(m, 'Lee Nakamura').sub);
    await reopen(p); m = await members(p); eq(row(m, 'Lee Nakamura').role, 'Admin'); ok(row(m, 'Lee Nakamura').roleLocked && row(m, 'Lee Nakamura').tools === 0, 'the owner code can change an Admin row'); ok(row(m, 'sam.okafor').roleLocked && row(m, 'sam.okafor').tools === 0, 'the owner code can change the first Admin');
    await shot(p, 'licence-members-owner-list');
    await q.click('#mem-list button[aria-label="Remove sam.okafor"]'); ok(/Remove yourself/.test(await q.textContent('.rwp')), 'self-removal is not called by its name'); await q.click('.rwp button[aria-label="Remove"]'); await toast(q, /sam.okafor removed/);
    await q.waitForFunction(() => /not available here/.test(document.getElementById('mem-list').textContent), null, { timeout: 10000 }); ok(!(await members(q)).addShown, 'the removed admin kept the Add button');
    await reopen(p); m = await members(p); ok(!row(m, 'sam.okafor'), 'sam.okafor is still listed'); eq(m.count, '1 person'); eq(q.errors, [], 'page errors'); eq(p.errors, [], 'page errors');
  });

  await step('the owner of this Master signs in at the door with e-mail and password: the Members page lets them add and change people, an Admin included, and the list does not name them', async () => {
    py('import sys; sys.path.insert(0, sys.argv[1]); import auth, store; store.put_owner(sys.argv[2], auth.hash_password(sys.argv[3]), None, is_owner=True)', BOSS, PW);      // the owner right, no authenticator, no customer organisation
    const o = await open(); await doorSignInPassword(o, BOSS, PW);
    let m = await members(o); ok(m.addShown, 'the owner has no Add button: ' + m.lead); ok(!/Only an admin/.test(m.lead), 'the owner was told the list is read-only: ' + m.lead);
    ok(!m.rows.some(r => /\(you\)/.test(r.name)), 'the owner is listed as a member'); eq(row(m, 'Lee Nakamura').role, 'Admin'); ok(!row(m, 'Lee Nakamura').roleLocked && row(m, 'Lee Nakamura').tools >= 1, 'the owner cannot change an Admin row');
    await o.click('#mem-add'); ok((await o.$$eval('#mem-list select[aria-label="Role"] option', x => x.map(y => y.value))).includes('Admin'), 'the owner is not offered the Admin role'); await o.click('#mem-list button[aria-label="Cancel"]');
    const mia = await addPerson(o, 'Mia Park', MIA, 'Admin'); ok(mia.link, 'the owner could not invite an Admin'); await shot(o, 'licence-members-owner-by-email');
    const kept = masterPeople().find(x => x.email === MIA); ok(kept, 'Master does not hold the Admin'); eq([kept.role, kept.status, kept.envs], ['Admin', 'invited', 'all']);
    await o.click('li.minvite button[aria-label="Done"]'); await o.click('#mem-list button[aria-label="Remove Mia Park"]'); await o.click('.rwp button[aria-label="Remove"]'); await toast(o, /Mia Park removed/);
    ok(!masterPeople().some(x => x.email === MIA), 'Master still holds the Admin'); eq(o.errors, [], 'page errors'); await o.ctx.close();
  });

  await step('an address that already has a login is added at once and the page says why there is no link; the owner\'s own address is refused; an old row in the owner\'s name leaves them the owner', async () => {
    py('import sys; sys.path.insert(0, sys.argv[1]); import auth, store; store.put_owner(sys.argv[2], auth.hash_password(sys.argv[3]), None, is_owner=False)', EVE, PW);          // somebody with a login of their own, from another organisation
    const o = await open(); await doorSignInPassword(o, BOSS, PW);
    const ex = await addPerson(o, 'Eve Stone', EVE, 'Guest');
    ok(!ex.link, 'an address with a login got a link: ' + ex.text); ok(/You now have access/.test(ex.text) && ex.text.includes('Sign in at ' + DOOR + '/hermit/app/ with ' + EVE + ', your password'), 'the message does not tell them to use the login they have: ' + ex.text);
    ok(ex.note.includes(EVE + ' already has a Felixa login') && /no link/.test(ex.note), 'the page does not say why there is no link: ' + ex.note); await shot(o, 'licence-members-existing-login');
    const kept = masterPeople().find(x => x.email === EVE); ok(kept, 'Master does not hold the person'); eq([kept.role, kept.status], ['Guest', 'active']);
    await o.click('li.minvite button[aria-label="Done"]'); await o.click('#mem-list button[aria-label="Remove Eve Stone"]'); await o.click('.rwp button[aria-label="Remove"]'); await toast(o, /Eve Stone removed/);
    // the owner's own address: nothing is made, and the page says what to do
    await o.click('#mem-add'); await o.fill('#mem-list input[aria-label="Name"]', 'Mikolaj'); await o.fill('#mem-list input[aria-label="Email"]', BOSS); await o.click('#mem-list button[aria-label="Add the member"]');
    await o.waitForFunction(() => /your own address/.test((document.querySelector('#mem-list li.mred span.note[role=status]') || {}).textContent || ''), null, { timeout: 10000 });
    ok(!(await o.$('li.minvite')), 'an invitation was written for the owner\'s own address'); ok(!masterPeople().some(x => x.email === BOSS), 'Master holds a row for the owner'); await shot(o, 'licence-members-own-address'); await o.click('#mem-list button[aria-label="Cancel"]');
    // an old row in the owner's name (made before the own address was refused): a fresh sign-in is still the owner's, and taking the row away keeps the owner signed in
    py('import sys; sys.path.insert(0, sys.argv[1]); import auth, store; org = store.find_org("Master"); store.create_invite(sys.argv[2], org, "viewer", auth.token_hash(auth.new_token())); store.app_member_put(org, sys.argv[2], "Mikolaj", "Collaborator", "all")', BOSS);
    const o2 = await open(); await doorSignInPassword(o2, BOSS, PW);
    let m = await members(o2); ok(m.addShown, 'a row in their name took the owner\'s Add button: ' + m.lead); ok(!/Only an admin/.test(m.lead), 'the owner was told the list is read-only: ' + m.lead);
    ok(row(m, 'Mikolaj') && !row(m, 'Mikolaj').roleLocked && row(m, 'Mikolaj').tools >= 1, 'the owner cannot change their own old row'); await shot(o2, 'licence-members-owner-with-old-row');
    await o2.click('#mem-list button[aria-label="Remove Mikolaj"]'); await o2.click('.rwp button[aria-label="Remove"]'); await toast(o2, /Mikolaj removed/);
    m = await members(o2); ok(m.addShown && !row(m, 'Mikolaj'), 'removing the row signed the owner out: ' + JSON.stringify({ add: m.addShown, empty: m.emptyText }));
    ok(!masterPeople().some(x => x.email === BOSS), 'Master still holds the row'); eq(o.errors, [], 'page errors'); eq(o2.errors, [], 'page errors'); await o.ctx.close(); await o2.ctx.close();
  });

  await step('a copy of Hermit with no gateway and no sign-in still says plainly that members cannot be reached, and offers no way to add', async () => {
    const HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8'), plain = http.createServer((req, res) => {
      if (new URL(req.url, 'http://x').pathname === '/') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); return res.end(HTML); }
      res.writeHead(404, { 'Content-Type': 'application/json' }); res.end('{}');
    }), base = 'http://127.0.0.1:' + await listen(plain);
    const q = await open(); await q.goto(base + '/'); await q.waitForSelector('#mem-list', { state: 'attached', timeout: 20000 }); await q.evaluate(() => show('overview')); await loaded(q);
    const m = await members(q); eq(m.rows, [], 'rows'); ok(/not available here/.test(m.emptyText), 'no plain note: ' + m.emptyText); ok(!m.addShown, 'the Add button is shown'); eq(m.count, ''); eq(q.errors, [], 'page errors'); await q.ctx.close(); plain.close();
  });

  await browser.close(); site.close(); MASTER_PROC.kill('SIGTERM');
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: SHOTS, failures: failed }));
  if (failed.length) console.log('Master log: ' + path.join(DATA, 'master.log'));
  else try { fs.rmSync(DATA, { recursive: true, force: true }); fs.rmSync(SITE_DIR, { recursive: true, force: true }); } catch (e) { /* left in the temp folder */ }
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); try { MASTER_PROC && MASTER_PROC.kill('SIGTERM'); } catch (x) { /* gone */ } process.exit(2); });
