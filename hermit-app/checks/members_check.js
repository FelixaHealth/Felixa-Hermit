// Checks the Members page of hermit-app/index.html against a REAL Master (owner-dashboard/server.py, its sign-in gateway) with made-up data in a throw-away folder.
// A tiny fake engine stands in for the engine: it serves the app page and nothing else. Chromium plays the admin and each invited person.
// The flow: the admin types the access code and adds a person -> the person is still there after a reload -> the person opens the invitation link, chooses a password and gets the authenticator key
//   -> signs in with e-mail, password and the 6-digit passcode -> sees the list read-only -> the admin changes the role and the environments -> removes the person, who is locked out at once.
// Run: node hermit-app/checks/members_check.js     (needs python3 with the Master's requirements; one line per step and a JSON summary; exit code 1 if a step failed; ONLY=<text> runs the steps whose name has that text)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), net = require('net'), crypto = require('crypto');
const { spawn, execFileSync } = require('child_process');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..'), MASTER_PY = path.join(ROOT, '..', 'owner-dashboard', 'server.py');
const HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const SHOTS = process.env.MEMBERS_SHOTS || path.join(os.tmpdir(), 'hermit-members-shots');
fs.mkdirSync(SHOTS, { recursive: true });
const CODE = 'let-me-in-1', ORG = 'Browser Co', PW = 'correct horse battery', PW2 = 'another long password';

/* ---------- the fake engine: the app page, nothing else ---------- */
const CSP = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; frame-src 'self' data: blob:; frame-ancestors 'none'";
const engine = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  if (u.pathname === '/' || u.pathname === '/index.html') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': CSP }); return res.end(HTML); }
  res.writeHead(404, { 'Content-Type': 'application/json' }); res.end('{}');
});
const listen = s => new Promise(r => s.listen(0, '127.0.0.1', () => r(s.address().port)));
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
let browser, GATE, MASTER_PROC, DATA, ENGINE;
const S = { link: null, invite: null, secret: null, admin: null, member: null };       // what one step hands to the next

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
    rows: [...document.querySelectorAll('#mem-list .mrow')].map(li => { const sel = li.querySelector('select.mr'); return { name: li.querySelector('.mn b').textContent, sub: li.querySelector('.mn span').textContent, role: sel.value, roleLocked: sel.disabled, pills: [...li.querySelectorAll('.ma .pill')].map(x => x.textContent), tools: li.querySelectorAll('.mx button, .mx a').length }; })
  };
});
const row = (m, name) => m.rows.find(r => r.name.startsWith(name));
const toast = (p, re) => p.waitForFunction(r => { const t = document.getElementById('ovtoast'); return !!t && !t.hidden && new RegExp(r).test(t.textContent); }, re.source, { timeout: 10000 });
async function openApp(p) { await p.goto(GATE + '/'); await p.waitForSelector('#mem-list', { state: 'attached', timeout: 20000 }); await p.evaluate(() => show('overview')); await loaded(p); }
async function signInWithCode(p) { await p.goto(GATE + '/login.html'); await p.fill('#code', CODE); await p.click('#go'); await p.waitForURL(u => u.pathname === '/', { timeout: 20000 }); await openApp(p); }
async function addPerson(p, name, email, role) {
  await p.click('#mem-add'); await p.fill('#mem-list input[aria-label="Name"]', name); await p.fill('#mem-list input[aria-label="Email"]', email); if (role) await p.selectOption('#mem-list select[aria-label="Role"]', role);
  await p.click('#mem-list button[aria-label="Add the member"]'); await toast(p, /added as/); await p.waitForSelector('li.minvite textarea');
  const text = await p.inputValue('li.minvite textarea'); const link = (text.match(/https?:\/\/\S+\/join\.html\?token=[A-Za-z0-9_-]+/) || [])[0]; return { text, link };
}
function masterInvite(email, role) {         // an invitation made in Master itself, which is where admins come from: the access code cannot make one
  const py = 'import sys; sys.path.insert(0, sys.argv[1]); import auth, store; t = auth.new_token(); store.create_invite(sys.argv[3], store.find_org(sys.argv[2]), sys.argv[4], auth.token_hash(t)); print(t)';
  return GATE + '/join.html?token=' + execFileSync('python3', ['-W', 'ignore', '-c', py, path.dirname(MASTER_PY), ORG, email, role], { env: { ...process.env, HERMIT_DATA: DATA }, encoding: 'utf8' }).trim();
}
async function accept(link, password) {                       // a fresh browser: the person opens the link, chooses a password and reads the authenticator key
  const p = await open(); await p.goto(link); await p.waitForSelector('#f:not([hidden])', { timeout: 10000 }); await p.fill('#pw', password); await p.click('#go');
  await p.waitForSelector('#done:not([hidden])', { timeout: 10000 }); const key = await p.inputValue('#key'); const who = await p.textContent('#who'); await p.ctx.close(); return { key, who };
}
async function signInAccount(p, email, password, secret, step) {
  await p.goto(GATE + '/login.html#account'); await p.waitForSelector('#fa:not([hidden])'); await p.fill('#email', email); await p.fill('#pw', password); await p.click('#goa');
  await p.waitForSelector('#fc:not([hidden])', { timeout: 10000 }); await p.fill('#passcode', totp(secret, step || 0)); await p.click('#goc');
  await p.waitForURL(u => u.pathname === '/', { timeout: 20000 }); await openApp(p);
}

(async () => {
  DATA = fs.mkdtempSync(path.join(os.tmpdir(), 'hermit-members-data-'));
  const enginePort = await listen(engine), port = await freePort(); ENGINE = 'http://127.0.0.1:' + enginePort; GATE = 'http://localhost:' + port;
  MASTER_PROC = spawn('python3', ['-W', 'ignore', MASTER_PY], {
    stdio: ['ignore', fs.openSync(path.join(DATA, 'master.log'), 'a'), fs.openSync(path.join(DATA, 'master.log'), 'a')],
    env: { ...process.env, HERMIT_DATA: DATA, HERMIT_PORT: String(port), HERMIT_HOST: '127.0.0.1', HERMIT_APP_HOST: 'localhost', HERMIT_ENGINE_URL: ENGINE, HERMIT_APP_CODE: ORG + '=' + CODE, HERMIT_SECURE: '0', HERMIT_NO_2FA: '' }
  });
  const stop = () => { try { MASTER_PROC.kill('SIGTERM'); } catch (e) { /* gone */ } };
  process.on('exit', stop);
  for (let i = 0; ; i++) { try { const r = await fetch('http://127.0.0.1:' + port + '/login.html'); if (r.ok) break; } catch (e) { /* not up yet */ } if (i > 100) throw new Error('Master did not start; see ' + path.join(DATA, 'master.log')); await new Promise(r => setTimeout(r, 200)); }
  browser = await chromium.launch();

  await step('a copy of Hermit with no gateway says plainly that members cannot be reached, and offers no way to add', async () => {
    const p = await open(); await p.goto(ENGINE + '/'); await p.evaluate(() => show('overview')); await loaded(p);
    const m = await members(p); eq(m.rows, [], 'rows'); ok(/not available here/.test(m.emptyText), 'no plain note: ' + m.emptyText); ok(!m.addShown, 'the Add button is shown'); eq(m.count, '');
    eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('the access code opens the app: Members starts empty, the code can add people but is not offered the Admin role', async () => {
    const p = S.admin = await open(); await signInWithCode(p);
    const m = await members(p); eq(m.rows, [], 'rows'); eq(m.count, '0 people'); ok(m.addShown, 'no Add button'); ok(!/Only an admin can change them/.test(m.lead), 'read-only note shown to the code'); ok(/No members yet/.test(m.emptyText));
    ok(/Only an admin adds or changes admins/.test(m.lead), 'the limit of the access code is not said: ' + m.lead);
    await p.click('#mem-add'); eq(await p.$$eval('#mem-list select[aria-label="Role"] option', o => o.map(x => x.value)), ['Collaborator', 'Guest'], 'the access code is offered the Admin role'); await p.click('#mem-list button[aria-label="Cancel"]');
    eq(p.errors, [], 'page errors');
  });

  await step('adding a person saves them and writes an invitation with a link; they are still there after a reload', async () => {
    const p = S.admin, r = await addPerson(p, 'Dana Reyes', 'dana.reyes@members-check.test', 'Collaborator'); S.link = r.link; S.invite = r.text;
    ok(r.link, 'no link in the invitation: ' + r.text); ok(r.link.startsWith(GATE + '/join.html?token='), 'link does not point at the app address: ' + r.link);
    for (const w of ['Hello Dana Reyes', 'Collaborator', 'Open this link and choose a password', 'works once', '72 hours', 'authenticator app', '6-digit passcode', GATE + '/login.html#account', 'dana.reyes@members-check.test']) ok(r.text.includes(w), 'the invitation lacks "' + w + '": ' + r.text);
    ok(!/Code:/.test(r.text), 'the made-up Code line is still there');
    let m = await members(p); eq(m.count, '1 person'); eq(row(m, 'Dana Reyes').role, 'Collaborator'); ok(/Invited, not accepted yet/.test(row(m, 'Dana Reyes').sub), row(m, 'Dana Reyes').sub); await shot(p, 'members-admin-invitation');
    await p.reload(); await p.waitForSelector('#mem-list', { state: 'attached' }); await p.evaluate(() => show('overview')); await loaded(p);
    m = await members(p); eq(m.count, '1 person', 'the person was not kept'); ok(/Invited, not accepted yet/.test(row(m, 'Dana Reyes').sub)); eq(row(m, 'Dana Reyes').role, 'Collaborator'); eq(p.errors, [], 'page errors');
  });

  await step('the invited person opens the link, chooses a password and gets the authenticator key; the link works once', async () => {
    const r = await accept(S.link, PW); ok(/^[A-Z2-7]{16,}$/.test(r.key), 'no authenticator key: ' + r.key); ok(/dana\.reyes@members-check\.test/.test(r.who), 'the page does not name them: ' + r.who); S.secret = r.key;
    const p = await open(); await p.goto(S.link); await p.waitForFunction(() => /not valid/i.test(document.body.innerText), null, { timeout: 10000 }); await p.ctx.close();
  });

  await step('sign-in asks for the passcode after the password: a wrong passcode is refused, the right one opens the app', async () => {
    const p = S.member = await open(); await p.goto(GATE + '/login.html#account'); await p.waitForSelector('#fa:not([hidden])');
    await p.fill('#email', 'dana.reyes@members-check.test'); await p.fill('#pw', 'not the password at all'); await p.click('#goa'); await p.waitForFunction(() => /not right/.test(document.getElementById('msg').textContent), null, { timeout: 10000 }); ok(await p.isHidden('#fc'), 'passcode asked after a wrong password');
    await p.fill('#pw', PW); await p.click('#goa'); await p.waitForSelector('#fc:not([hidden])', { timeout: 10000 }); ok(/passcode/i.test(await p.textContent('#fc')), 'the passcode form does not say so');
    await p.fill('#passcode', notCode(S.secret)); await p.click('#goc'); await p.waitForFunction(() => /passcode is not right/.test(document.getElementById('msg').textContent), null, { timeout: 10000 }); ok(new URL(p.url()).pathname !== '/', 'a wrong passcode opened the app');
    const c = totp(S.secret, 0); await p.fill('#passcode', c.slice(0, 3) + ' ' + c.slice(3)); await p.click('#goc'); await p.waitForURL(u => u.pathname === '/', { timeout: 20000 }); await openApp(p);      // typed the way the authenticator app shows it, with a space
    const m = await members(p); eq(m.count, '1 person'); ok(row(m, 'Dana Reyes'), 'the member does not see themselves'); eq(p.errors, [], 'page errors');
  });

  await step('the member sees the list read-only: marked "(you)", no Add, no tools, roles locked, and is told why', async () => {
    const p = S.member, m = await members(p), me = row(m, 'Dana Reyes');
    ok(/\(you\)/.test(me.name), 'not marked: ' + me.name); ok(!m.addShown, 'Add button shown to a Collaborator'); ok(/Only an admin can change them/.test(m.lead), 'no reason given: ' + m.lead);
    for (const r of m.rows) { ok(r.roleLocked, r.name + ': role can be changed'); eq(r.tools, 0, r.name + ': tools shown'); }
    ok(/Last signed in/.test(me.sub), 'sign-in not noted: ' + me.sub); await shot(p, 'members-member-readonly');
    const code = await p.evaluate(async () => { const r = await fetch('/api/gate/members', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: 'Eve Hacker', email: 'eve@members-check.test', role: 'Admin', envs: 'all' }) }); return r.status; });
    eq(code, 403, 'the server let a Collaborator add somebody'); eq(p.errors, [], 'page errors');
  });

  await step('the admin sees the person as signed in, changes the role and the environments, and both stay after a reload', async () => {
    const p = S.admin; await p.reload(); await p.waitForSelector('#mem-list', { state: 'attached' }); await p.evaluate(() => show('overview')); await loaded(p);
    let m = await members(p); ok(/Last signed in/.test(row(m, 'Dana Reyes').sub), 'still shown as invited: ' + row(m, 'Dana Reyes').sub);
    await p.selectOption('#mem-list select[aria-label="Role of Dana Reyes"]', 'Guest'); await p.click('.rwp button[aria-label="Change"]'); await toast(p, /Dana Reyes is now Guest/);
    m = await members(p); eq(row(m, 'Dana Reyes').role, 'Guest');
    await p.click('#mem-list button[aria-label="Edit environments for Dana Reyes"]'); await p.click('#mem-list li.mred button:has-text("All environments")'); await p.click('#mem-list button[aria-label="Save access"]'); await p.click('.rwp button[aria-label="Save"]'); await toast(p, /Access for Dana Reyes saved/);
    await p.reload(); await p.waitForSelector('#mem-list', { state: 'attached' }); await p.evaluate(() => show('overview')); await loaded(p);
    m = await members(p); eq(row(m, 'Dana Reyes').role, 'Guest', 'role not kept'); eq(row(m, 'Dana Reyes').pills, ['All environments'], 'environments not kept'); eq(p.errors, [], 'page errors');
  });

  await step('removing a member ends their access at once and the account goes with them', async () => {
    const p = S.admin; await p.reload(); await p.waitForSelector('#mem-list', { state: 'attached' }); await p.evaluate(() => show('overview')); await loaded(p);
    let m = await members(p); ok(row(m, 'Dana Reyes'), 'Dana Reyes is not listed');
    await p.click('#mem-list button[aria-label="Remove Dana Reyes"]'); await p.click('.rwp button[aria-label="Remove"]'); await toast(p, /Dana Reyes removed/);
    m = await members(p); ok(!row(m, 'Dana Reyes'), 'still listed'); eq(m.count, '0 people');
    const st = await S.member.evaluate(async () => (await fetch('/api/gate/members')).status); eq(st, 401, 'the removed member still reads the list');
    await S.member.goto(GATE + '/'); await S.member.waitForURL(u => /login\.html/.test(u.pathname), { timeout: 10000 }); await S.member.ctx.close();
    const q = await open(); await q.goto(GATE + '/login.html#account'); await q.waitForSelector('#fa:not([hidden])'); await q.fill('#email', 'dana.reyes@members-check.test'); await q.fill('#pw', PW); await q.click('#goa');
    await q.waitForFunction(() => /not right/.test(document.getElementById('msg').textContent), null, { timeout: 10000 }); ok(await q.isHidden('#fc'), 'the removed account still gets a passcode step'); await q.ctx.close();
    eq(p.errors, [], 'page errors');
  });

  await step('an admin from Master manages the members: adds a second Admin, cannot be the last admin to leave, and can leave once another Admin has joined; the access code cannot touch the Admin rows', async () => {
    const p = S.admin, link = masterInvite('sam.okafor@members-check.test', 'admin');          // admins come from Master's own invitations
    const a = await accept(link, PW2), q = await open(); await signInAccount(q, 'sam.okafor@members-check.test', PW2, a.key, 0);
    let m = await members(q); ok(m.addShown, 'an Admin has no Add button'); ok(!/Only an admin/.test(m.lead)); eq(row(m, 'sam.okafor').role, 'Admin'); ok(row(m, 'sam.okafor').tools >= 2, 'no tools on their own row'); eq(row(m, 'sam.okafor').pills, ['All environments']);
    const lee = await addPerson(q, 'Lee Nakamura', 'lee.nakamura@members-check.test', 'Admin'); ok(lee.link, 'an Admin could not invite');
    m = await members(q); ok(/Invited, not accepted yet/.test(row(m, 'Lee Nakamura').sub), 'Lee is not listed as invited');
    await q.click('#mem-list button[aria-label="Remove sam.okafor"]'); await toast(q, /At least one admin must stay/); ok(!(await q.$('.rwp')), 'a confirmation was offered to the only admin');
    const st = await q.evaluate(async () => { const r = await fetch('/api/gate/members/remove', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: 'sam.okafor@members-check.test' }) }); return { s: r.status, j: await r.json() }; });
    eq(st.s, 400, 'the server let the only admin go'); ok(/at least one admin/i.test(st.j.message), st.j.message);
    await accept(lee.link, PW2);                              // Lee joins as the second admin (no sign-in needed to count)
    await q.reload(); await q.waitForSelector('#mem-list', { state: 'attached' }); await q.evaluate(() => show('overview')); await loaded(q);
    m = await members(q); ok(/Has not signed in yet/.test(row(m, 'Lee Nakamura').sub), 'Lee is not listed as joined: ' + row(m, 'Lee Nakamura').sub);
    await q.click('#mem-list button[aria-label="Remove sam.okafor"]'); ok(/Remove yourself/.test(await q.textContent('.rwp')), 'self-removal is not called by its name'); await q.click('.rwp button[aria-label="Remove"]'); await toast(q, /sam.okafor removed/);
    await q.waitForFunction(() => /not available here/.test(document.getElementById('mem-list').textContent), null, { timeout: 10000 }); ok(!(await members(q)).addShown, 'the removed admin kept the Add button');
    await p.reload(); await p.waitForSelector('#mem-list', { state: 'attached' }); await p.evaluate(() => show('overview')); await loaded(p);
    m = await members(p); ok(!row(m, 'sam.okafor'), 'sam.okafor is still listed'); eq(row(m, 'Lee Nakamura').role, 'Admin'); eq(m.count, '1 person'); ok(row(m, 'Lee Nakamura').roleLocked && row(m, 'Lee Nakamura').tools === 0, 'the access code can change an Admin row'); await shot(p, 'members-admin-list'); eq(q.errors, [], 'page errors (second admin)'); eq(p.errors, [], 'page errors'); await q.ctx.close();
  });

  await step('phone width (375 px): the Members section fits without sideways scroll', async () => {
    const p = await open({ width: 375, height: 800 }); await signInWithCode(p); await p.click('#mem-add'); await p.waitForSelector('#mem-list input[aria-label="Name"]');
    const r = await p.evaluate(() => { const b = document.querySelector('#people').getBoundingClientRect(); return { l: b.left, r: b.right, sw: document.documentElement.scrollWidth }; });
    ok(r.l >= -0.5 && r.r <= 375.5, 'Members wider than the screen: ' + JSON.stringify(r)); ok(r.sw <= 376, 'sideways scroll: ' + r.sw); await shot(p, 'members-mobile'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await browser.close(); engine.close(); MASTER_PROC.kill('SIGTERM');
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: SHOTS, failures: failed }));
  if (failed.length) console.log('Master log: ' + path.join(DATA, 'master.log'));
  else try { fs.rmSync(DATA, { recursive: true, force: true }); } catch (e) { /* left in the temp folder */ }
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); try { MASTER_PROC && MASTER_PROC.kill('SIGTERM'); } catch (x) { /* gone */ } process.exit(2); });
