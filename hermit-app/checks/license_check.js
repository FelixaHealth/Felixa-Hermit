// Checks the licence layer of hermit-app/index.html (and the strict loader in hermit-app/loader/) against a tiny fake master (made-up data, in memory)
// that follows docs/LICENSE_API.md as a state machine: trial / active / locked, caps per week, month and year, codes, access requests, the app file.
// It drives the real page in a headless browser. The built-in reader is stood in for by checks/mock_claude.js (made-up answers), so an analysis can run without an engine.
// Run: node hermit-app/checks/license_check.js        (one line per step and a JSON summary; exit code 1 if a step failed; ONLY=<text> runs the steps whose name has that text)
// Screenshots go to $LICENSE_SHOTS (default: a folder in the temp directory). Needs: node and playwright (with its chromium).
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), crypto = require('crypto');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const MOCK = fs.readFileSync(path.join(__dirname, 'mock_claude.js'), 'utf8');
const SAMPLE = path.join(ROOT, 'demo', 'sample_raid_night.txt');
const LOADER_DIR = path.join(ROOT, 'loader');
const SHOTS = process.env.LICENSE_SHOTS || path.join(os.tmpdir(), 'hermit-license-shots');
fs.mkdirSync(SHOTS, { recursive: true });

/* ---------- the fake master ---------- */
const M = {};
const DAY = 86400;
function resetMaster() {
  Object.assign(M, { noFeatures: false, terms: false, log: [], enabled: true, selfSignup: true, trialDays: 14, orgs: {}, tokens: {}, codes: {}, reqs: {}, emails: {}, n: 0, forced: [], down: false, skew: 0, payNote: 'Pay the invoice by bank transfer.\nUse the organisation name as the reference.', checkAgain: 3600, appFile: '<!doctype html><html><head><title>Fake Hermit app</title></head><body><h1 id="fake">Fake Hermit app, version 1</h1></body></html>', appVersion: 'v1', limits: { week: 10, month: 30, year: 200 } });
}
const FEATS_ALL = Object.fromEntries(['analysis', 'upload', 'live', 'stage', 'escalation', 'toxic', 'deescalation', 'patternmap', 'results', 'predictive', 'tension', 'decipher', 'chat', 'teach'].map(k => [k, true]));
const nowS = () => Math.floor(Date.now() / 1000) + M.skew;
const usedIn = (o, days) => o.uses.filter(u => u.ts > nowS() - days * DAY).reduce((a, u) => a + u.n, 0);
function stateOf(o) {
  const t = nowS();
  if (o.suspended) return { state: 'locked', reason: 'suspended' };
  if (o.paid_until && t <= o.paid_until) return { state: 'active', reason: null };
  if (t <= o.trial_ends) return { state: 'trial', reason: null };
  return { state: 'locked', reason: o.paid_until ? 'payment_overdue' : 'trial_ended' };
}
function statusOf(o) {
  const s = stateOf(o), used = { week: usedIn(o, 7), month: usedIn(o, 30), year: usedIn(o, 365) }, rem = {};
  for (const k of ['week', 'month', 'year']) rem[k] = o.limits[k] == null ? null : Math.max(0, o.limits[k] - used[k]);
  return { org_id: o.id, org_name: o.name, state: s.state, reason: s.reason, trial_ends: o.trial_ends, paid_until: o.paid_until || null, limits: o.limits, used, remaining: rem,
    message: s.state === 'locked' ? 'Hermit is locked: ' + s.reason.replace('_', ' ') + '.' : s.state === 'trial' ? 'Free trial.' : 'Active.', pay_note: M.payNote, server_time: nowS(), check_again_s: M.checkAgain, app_version: M.appVersion, ...(M.noFeatures ? {} : { features: Object.assign({}, FEATS_ALL, o.features || {}) }) };
}
function newOrg(name, extra) {
  const o = Object.assign({ id: 'org-' + (++M.n), name, trial_ends: nowS() + M.trialDays * DAY, paid_until: 0, suspended: false, limits: Object.assign({}, M.limits), uses: [] }, extra || {});
  M.orgs[o.id] = o; return o;
}
function newToken(o) { const t = crypto.randomBytes(32).toString('base64url'); M.tokens[t] = { org: o.id, revoked: false }; return t; }
function newCode(o, max) { const c = crypto.randomBytes(6).toString('hex').toUpperCase(); M.codes[c] = { org: o.id, uses: 0, max: max || 5 }; return c; }
const lastOrg = () => Object.values(M.orgs).slice(-1)[0];
const callsOf = (route, method) => M.log.filter(r => r.path === '/api/license/' + route && (!method || r.method === method));

const master = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x'), origin = req.headers.origin || '';
  const cors = { 'Access-Control-Allow-Origin': /^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(origin) ? origin : 'null', 'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Cache-Control': 'no-store' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); return res.end(); }
  if (M.down) { req.socket.destroy(); return; }
  let raw = ''; req.on('data', c => raw += c); req.on('end', () => {
    let body = null; try { body = raw ? JSON.parse(raw) : null; } catch (e) { /* kept null */ }
    const auth = (req.headers.authorization || '').replace(/^Bearer /, '');
    M.log.push({ method: req.method, path: u.pathname, search: u.search, auth, body, origin, raw });
    const send = (code, obj, type) => { res.writeHead(code, { ...cors, 'Content-Type': type || 'application/json' }); res.end(type ? obj : JSON.stringify(obj)); };
    if (M.terms && u.pathname === '/api/contribute/terms') return send(200, { version: '1', text: 'Made-up terms for the check.', hash: crypto.createHash('sha256').update('1\nMade-up terms for the check.').digest('hex') });
    if (!u.pathname.startsWith('/api/license/')) return send(404, { error: 'nope' });
    const route = u.pathname.slice('/api/license/'.length);
    const f = M.forced.find(x => x.route === route); if (f) { M.forced.splice(M.forced.indexOf(f), 1); return send(f.status, f.body || {}); }
    if (!M.enabled) return send(404, { error: 'off' });
    const tok = M.tokens[auth], org = tok && !tok.revoked ? M.orgs[tok.org] : null;
    if (route === 'config' && req.method === 'GET') return send(200, { enabled: true, self_signup: M.selfSignup, trial_days: M.trialDays, terms_note: '' });
    if (route === 'signup' && req.method === 'POST') {
      if (!M.selfSignup) return send(403, { error: 'self_signup_off' });
      const b = body || {}; if (!b.org_name || !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(b.contact_email || '') || !b.contact_name) return send(400, { error: 'bad' });
      if (M.emails[b.contact_email]) return send(409, { error: 'exists' });
      const o = newOrg(b.org_name); o.contact = b; o.workplace = b.workplace || null; M.emails[b.contact_email] = o.id; M.notice = (M.notice || []).concat([{ kind: 'signup', org: o.id }]);
      if (b.want_code === true) return send(201, { org_id: o.id, code: newCode(o, 1), state: 'trial', trial_ends: o.trial_ends });
      return send(201, { org_id: o.id, token: newToken(o), state: 'trial', trial_ends: o.trial_ends });
    }
    if (route === 'member/setup' && req.method === 'POST') { M.log.push('member/setup'); return org ? send(200, { ok: true, email: 'x@example.org' }) : send(401, { error: 'Not allowed' }); }
    if (route === 'activate' && req.method === 'POST') {
      const c = M.codes[String((body || {}).code || '')]; if (!c || c.uses >= c.max) return send(404, { error: 'code' });
      c.uses++; const o = M.orgs[c.org]; return send(200, Object.assign({ org_id: o.id, token: newToken(o) }, statusOf(o)));
    }
    if (route === 'request' && req.method === 'POST') {
      const b = body || {}; if (!b.name || !b.email || !b.org_name) return send(400, { error: 'bad' });
      const id = 'req-' + (++M.n), secret = crypto.randomBytes(8).toString('hex'); M.reqs[id] = { id, secret, status: 'pending', body: b, code: null }; return send(201, { request_id: id, poll_secret: secret });
    }
    if (route.startsWith('request/') && req.method === 'GET') {
      const r = M.reqs[route.slice(8)]; if (!r || r.secret !== u.searchParams.get('secret')) return send(404, { error: 'no' });
      return send(200, r.status === 'approved' ? { status: 'approved', code: r.code } : { status: r.status });
    }
    if (!org) return send(401, { error: 'token' });
    if (route === 'status' && req.method === 'GET') { org.lastSeen = nowS(); return send(200, statusOf(org)); }
    if (route === 'use' && req.method === 'POST') {
      const b = body || {}, n = b.n;
      if (!Number.isInteger(n) || n < 1 || n > 50) return send(400, { error: 'n' });
      const s = statusOf(org);
      if (s.state === 'locked') return send(402, Object.assign({ allowed: false }, s, { reason: s.reason }));
      if (b.ref && org.uses.some(x => x.ref === b.ref)) return send(200, Object.assign({ allowed: true }, s));
      for (const k of ['week', 'month', 'year']) if (s.remaining[k] != null && s.remaining[k] < n) return send(402, Object.assign({ allowed: false }, s, { reason: 'limit_' + k }));
      org.uses.push({ ts: nowS(), n, ref: b.ref || null }); return send(200, Object.assign({ allowed: true }, statusOf(org)));
    }
    if (route === 'workplace' && req.method === 'POST') {
      const w = (body || {}).workplace; const keys = ['environment', 'workplace_name', 'members', 'time_zone', 'area', 'channel', 'role', 'goals'];
      if (!w || typeof w !== 'object' || Object.keys(w).some(k => !keys.includes(k)) || Object.values(w).some(v => typeof v === 'string' && v.length > 200)) return send(400, { error: 'workplace' });
      org.workplace = w; return send(200, { ok: true });
    }
    if (route === 'app' && req.method === 'GET') {
      const s = statusOf(org); if (s.state === 'locked') return send(402, Object.assign({ allowed: false }, s));
      if (!M.appFile) return send(404, { error: 'no app file' });
      return send(200, M.appFile, 'text/html; charset=utf-8');
    }
    send(404, { error: 'nope' });
  });
});

/* ---------- the page server (like a hosted copy; the page's own CSP allows the master origin) ---------- */
const app = { csp: '', config404: true };
function pageServer(dir, extra) {
  return http.createServer((req, res) => {
    const u = new URL(req.url, 'http://x');
    const csp = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'" + (app.csp ? ' ' + app.csp : '') + "; frame-src 'self' data: blob:; frame-ancestors 'none'";
    if (u.pathname === '/api/contribute/config') { res.writeHead(404, { 'Content-Type': 'application/json' }); return res.end('{}'); }
    if (extra && extra(u, req, res, csp)) return;
    if (!dir) {
      if (u.pathname === '/' || u.pathname === '/index.html') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': csp }); return res.end(HTML); }
      res.writeHead(404); return res.end();
    }
    let p = u.pathname === '/' ? '/index.html' : u.pathname; const f = path.join(dir, p);
    if (!f.startsWith(dir) || !fs.existsSync(f) || !fs.statSync(f).isFile()) { res.writeHead(404); return res.end('not here'); }
    const type = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.png': 'image/png', '.webmanifest': 'application/manifest+json' }[path.extname(f)] || 'application/octet-stream';
    res.writeHead(200, { 'Content-Type': type, 'Content-Security-Policy': csp, 'Cache-Control': 'no-store' }); res.end(fs.readFileSync(f));
  });
}
const appServer = pageServer(null);
const listen = s => new Promise(r => s.listen(0, '127.0.0.1', () => r(s.address().port)));

/* ---------- little helpers ---------- */
const results = []; let current = '';
async function step(name, fn) {
  current = name; if (process.env.ONLY && !name.includes(process.env.ONLY)) return;
  try { await Promise.race([fn(), new Promise((_, rej) => setTimeout(() => rej(new Error('step took longer than 120 s')), 120000))]); results.push({ name, ok: true }); console.log('PASS  ' + name); }
  catch (e) { results.push({ name, ok: false, error: String(e && e.message || e).split('\n').slice(0, 4).join(' | ') }); console.log('FAIL  ' + name + '\n      ' + String(e && e.stack || e).split('\n').slice(0, 5).join('\n      ')); }
}
function ok(c, m) { if (!c) throw new Error(m || 'assertion failed'); }
function eq(a, b, m) { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error((m || 'not equal') + ': got ' + JSON.stringify(a) + ' expected ' + JSON.stringify(b)); }
let browser, APP, MASTER;
async function open(opts = {}) {
  const ctx = await browser.newContext({ viewport: opts.viewport || { width: 1440, height: 900 } }), page = await ctx.newPage();
  page.errors = []; page.extern = []; page.on('pageerror', e => page.errors.push(String(e)));
  page.on('request', r => { const o = new URL(r.url()); if (/^https?:$/.test(o.protocol) && o.origin !== APP && o.origin !== MASTER) page.extern.push(r.url()); });
  await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
  if (opts.mock !== false) await page.addInitScript(MOCK);
  page.ctx = ctx; return page;
}
async function go(page, url) { await page.goto(APP + url); await page.waitForTimeout(700); }
const gom = (page, extra) => go(page, '/?master=' + encodeURIComponent(MASTER) + (extra || ''));
const stored = page => page.evaluate(() => { try { return JSON.parse(localStorage.getItem('hermit.license')); } catch (e) { return 'bad'; } });
const open1 = (page, id) => page.locator('dialog#' + id + '[open]');
const shot = (page, name) => page.screenshot({ path: path.join(SHOTS, name + '.png'), fullPage: false });
const anyOpen = page => page.evaluate(() => [...document.querySelectorAll('dialog')].some(d => d.open));
async function waitIdle(page, ms) { await page.waitForTimeout(ms || 400); }
async function openSettings(page) { await page.click('#sx2-set'); await page.getByRole('menuitem', { name: 'Licence' }).click(); await page.locator('dialog#lc-set[open]').waitFor(); }
async function signUp(page, org, email) {       // the whole first-run path: Start a free trial, fill, confirm
  await open1(page, 'lc-setup').waitFor({ timeout: 6000 });
  await page.getByRole('button', { name: /Start a free trial/ }).click();
  await page.getByLabel('Organisation name').fill(org || 'Night Owls'); await page.getByLabel('Your name').fill('Ana Example'); await page.getByLabel('Your e-mail').fill(email || 'ana@example.org');
  await page.getByRole('button', { name: 'Continue' }).click(); await page.getByRole('button', { name: 'Yes, create it' }).click();
  await page.waitForFunction(() => !document.querySelector('dialog#lc-setup')); await waitIdle(page, 500);
}
async function withToken(page, org) {            // a device that already belongs to an organisation: made through the master's own routes, then kept like the app keeps it
  org = org || newOrg('Night Owls'); const token = newToken(org);
  await page.addInitScript(([master, tk, id]) => { try { if (!localStorage.getItem('hermit.license')) localStorage.setItem('hermit.license', JSON.stringify({ master, org_id: id, token: tk })); } catch (e) { /* none */ } }, [MASTER, token, org.id]);
  return org;
}
async function pmAnalyse(page) { await page.evaluate(() => show('pmap')); await page.waitForTimeout(300); await page.setInputFiles('#pm-file', [SAMPLE]); }
async function wizardToRun(page) {       // Source -> Run with the built-in reader (needs the mock answers)
  await page.locator('#sbar button', { hasText: '+' }).nth(1).click(); await page.waitForTimeout(700);
  await page.locator('button:visible', { hasText: 'Uploaded' }).first().click({ timeout: 2500 }).catch(() => {}); /* the Live or Uploaded buttons are gone: New analysis is for uploaded files only */ await page.waitForTimeout(1200);
  await page.locator('#so-v9 .v9-acts [data-v="u"][data-n="Email"]').click(); await page.waitForTimeout(800);
  await page.setInputFiles('#fz-in', [SAMPLE]); await page.waitForTimeout(1500);
  await page.locator('text=Skip to Run').first().click(); await page.waitForTimeout(600);
}
const runBtn = page => page.locator('button[aria-label="Analyse this file"]').first();

(async () => {
  resetMaster();
  MASTER = 'http://127.0.0.1:' + await listen(master); APP = 'http://127.0.0.1:' + await listen(appServer); app.csp = MASTER;
  browser = await chromium.launch();

  /* ===== the layer is off ===== */
  await step('no master address: nothing shown, no master asked, no Licence item, the analysis runs as before', async () => {
    resetMaster(); const p = await open(); await go(p, '/'); await waitIdle(p, 800);
    ok(!(await anyOpen(p)), 'a dialog is open'); eq(M.log.length, 0, 'the master was called');
    eq(await p.evaluate(() => [window.HermitLicense.on(), window.HermitLicense.gate()]), [false, false]);
    eq(await p.evaluate(() => localStorage.getItem('hermit.license')), null, 'something stored');
    await p.click('#sx2-set'); ok(!(await p.getByRole('menuitem', { name: 'Licence' }).count()), 'menu item shown'); await p.keyboard.press('Escape');
    await pmAnalyse(p); await p.waitForFunction(() => /Live result for/.test(document.getElementById('pm-src').textContent), null, { timeout: 15000 });
    eq(M.log.length, 0, 'the master was called by an analysis'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('the master answers 404 on the config route: layer off, one question asked, nothing shown', async () => {
    resetMaster(); M.enabled = false; const p = await open(); await gom(p); await waitIdle(p, 800);
    ok(!(await anyOpen(p)), 'a dialog is open'); eq(M.log.filter(r => r.path.startsWith('/api/license/')).map(r => r.path), ['/api/license/config'], 'what was asked');
    eq(await p.evaluate(() => window.HermitLicense.on()), false); await p.click('#sx2-set'); ok(!(await p.getByRole('menuitem', { name: 'Licence' }).count())); await p.keyboard.press('Escape');
    await pmAnalyse(p); await p.waitForFunction(() => /Live result for/.test(document.getElementById('pm-src').textContent), null, { timeout: 15000 });
    eq(callsOf('use').length, 0, 'use asked while off'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('an address that is not https (and not this computer) is refused: layer off', async () => {
    resetMaster(); const p = await open(); await go(p, '/?master=' + encodeURIComponent('http://master.example.com')); await waitIdle(p, 800);
    ok(!(await anyOpen(p))); eq(p.extern, [], 'something outside was asked'); eq(await p.evaluate(() => window.HermitLicense.on()), false); await p.ctx.close();
  });

  /* ===== first run: the set-up window ===== */
  await step('no token: a set-up window that cannot be dismissed, with the three ways in', async () => {
    resetMaster(); const p = await open(); await gom(p); const d = open1(p, 'lc-setup'); await d.waitFor({ timeout: 6000 });
    eq(await d.getAttribute('role'), 'dialog'); eq(await d.getAttribute('aria-modal'), 'true');
    eq(await d.locator('#lc-setup-t').textContent(), 'Set up Hermit');
    const names = await d.locator('button.lc-big b').allTextContents(); eq(names, ['Start a free trial', 'I have a code', 'Ask for access']);
    ok((await d.locator('button.lc-big').first().textContent()).includes('14 days free'), 'trial length missing');
    ok(!(await d.locator('[aria-label="Close"], button:has-text("Close")').count()), 'a close button exists');
    await p.keyboard.press('Escape'); await waitIdle(p); ok(await d.isVisible(), 'Escape closed the window');
    await p.mouse.click(5, 5); await waitIdle(p); ok(await d.isVisible(), 'a click outside closed the window');
    ok(await p.evaluate(() => window.HermitLicense.on()), 'layer not on'); eq(callsOf('config').length, 1);
    await shot(p, 'setup-choose'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('the set-up window waits for the Welcome window, then opens', async () => {
    resetMaster(); const p = await open(); await p.addInitScript(() => { try { sessionStorage.removeItem('hermit-welcomed'); } catch (e) { /* none */ } });
    await gom(p); await p.waitForTimeout(1200); ok(await p.locator('#welcome').isVisible(), 'Welcome not shown'); ok(!(await p.locator('dialog#lc-setup').count()), 'the set-up window opened over the Welcome window');
    await p.locator('#wl-start').waitFor({ state: 'visible', timeout: 9000 }); await p.click('#wl-start'); await open1(p, 'lc-setup').waitFor({ timeout: 8000 }); await p.ctx.close();
  });

  await step('free trial: checks the fields, asks before creating, "No" sends nothing, "Yes" signs up and stores the token', async () => {
    resetMaster(); const p = await open(); await gom(p); const d = open1(p, 'lc-setup'); await d.waitFor({ timeout: 6000 });
    await p.getByRole('button', { name: /Start a free trial/ }).click();
    ok((await p.getByLabel('Organisation name').inputValue()).length > 0, 'the workspace name is not the default');
    await p.getByLabel('Organisation name').fill(''); await p.getByRole('button', { name: 'Continue' }).click(); ok(/organisation name/i.test(await d.locator('.cb-msg').textContent()), 'no message for an empty name');
    await p.getByLabel('Organisation name').fill('Night Owls'); await p.getByRole('button', { name: 'Continue' }).click(); ok(/your name/i.test(await d.locator('.cb-msg').textContent()));
    await p.getByLabel('Your name').fill('Ana Example'); await p.getByLabel('Your e-mail').fill('not-an-address'); await p.getByRole('button', { name: 'Continue' }).click(); ok(/valid e-mail/i.test(await d.locator('.cb-msg').textContent()));
    await p.getByLabel('Your e-mail').fill('ana@example.org'); await p.getByLabel('Region').selectOption('US'); await p.getByLabel('First workplace (optional)').fill('Main office');
    await p.getByRole('button', { name: 'Continue' }).click(); ok(/Create the organisation "Night Owls"/.test(await d.locator('.lc-ask').textContent()), 'no question before creating');
    eq(callsOf('signup').length, 0, 'signed up before the question was answered');
    await p.getByRole('button', { name: 'No, go back' }).click(); eq(callsOf('signup').length, 0, '"No" sent something'); ok(await d.isVisible());
    await p.getByRole('button', { name: 'Continue' }).click(); await p.getByRole('button', { name: 'Yes, create it' }).click();
    await p.waitForFunction(() => !document.querySelector('dialog#lc-setup')); await waitIdle(p, 600);
    const sg = callsOf('signup'); eq(sg.length, 1); eq(sg[0].body, { org_name: 'Night Owls', contact_email: 'ana@example.org', contact_name: 'Ana Example', region: 'US', workplace: 'Main office' }); eq(sg[0].auth, '', 'a token was sent to sign-up');
    const s = await stored(p); ok(s.token && s.org_id && s.master === MASTER, 'token not stored: ' + JSON.stringify(s)); ok(s.status && s.status.state === 'trial', 'status not read after sign-up');
    ok(callsOf('status').length >= 1 && callsOf('status')[0].auth === s.token, 'status was not asked with the token');
    ok(!(await anyOpen(p)), 'a window is still open'); eq(M.notice.length, 1, 'the master was not told'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('free trial: the master\'s refusals are said in plain words (409, 403, 429, 400, unreachable)', async () => {
    resetMaster(); const p = await open(); await gom(p); await open1(p, 'lc-setup').waitFor({ timeout: 6000 });
    const attempt = async () => { const d = p.locator('dialog#lc-setup'); if (!(await p.getByLabel('Organisation name').count())) await p.getByRole('button', { name: /Start a free trial/ }).click(); await p.getByLabel('Organisation name').fill('Night Owls'); await p.getByLabel('Your name').fill('Ana'); await p.getByLabel('Your e-mail').fill('ana@example.org'); await p.getByRole('button', { name: 'Continue' }).click(); await p.getByRole('button', { name: 'Yes, create it' }).click(); await p.waitForTimeout(500); return (await d.locator('.cb-msg').textContent()); };
    M.forced.push({ route: 'signup', status: 409 }); ok(/already has an organisation/.test(await attempt()), '409');
    M.forced.push({ route: 'signup', status: 403, body: { error: 'self_signup_off' } }); ok(/switched off self set-up/.test(await attempt()), '403');
    M.forced.push({ route: 'signup', status: 429 }); ok(/Too many tries/.test(await attempt()), '429');
    M.forced.push({ route: 'signup', status: 400 }); ok(/did not accept/.test(await attempt()), '400');
    M.down = true; ok(/Cannot reach Felixa/.test(await attempt()), 'unreachable'); M.down = false;
    ok(await p.locator('dialog#lc-setup').isVisible(), 'window gone'); eq((await stored(p)), null, 'something stored after refusals'); await p.ctx.close();
  });

  await step('self sign-up switched off at the master: no trial button, the other two ways stay', async () => {
    resetMaster(); M.selfSignup = false; const p = await open(); await gom(p); const d = open1(p, 'lc-setup'); await d.waitFor({ timeout: 6000 });
    eq(await d.locator('button.lc-big b').allTextContents(), ['I have a code', 'Ask for access']); ok(/administrator creates organisations/.test(await d.textContent())); await p.ctx.close();
  });

  await step('the sign-up form starts with the workspace name already typed in the app', async () => {
    resetMaster(); const p = await open(); await gom(p); await open1(p, 'lc-setup').waitFor({ timeout: 6000 });
    const ws = (await p.evaluate(() => document.getElementById('wp-name').textContent)).trim(); ok(ws.length > 0);
    await p.getByRole('button', { name: /Start a free trial/ }).click(); eq(await p.getByLabel('Organisation name').inputValue(), ws); await p.ctx.close();
  });

  await step('code: a wrong or used-up code is refused in plain words, a good code joins the organisation', async () => {
    resetMaster(); const o = newOrg('Night Owls'), code = newCode(o, 1); const p = await open(); await gom(p); const d = open1(p, 'lc-setup'); await d.waitFor({ timeout: 6000 });
    await p.getByRole('button', { name: /I have a code/ }).click(); await p.getByLabel('Code').fill('NOPE'); await p.getByRole('button', { name: 'Activate' }).click(); await p.waitForTimeout(400);
    ok(/12 letters and numbers/.test(await d.locator('.cb-msg').textContent()), 'a short code gets no hint about the length'); ok(await d.isVisible());
    await p.getByLabel('Code').fill('abcd-efgh-jklm'); await p.getByRole('button', { name: 'Activate' }).click(); await p.waitForTimeout(400);
    { const t = await d.locator('.cb-msg').textContent(); ok(/not valid, or it is used up/.test(t) && !/12 letters/.test(t), 'no message for a wrong code of the right length'); }
    M.forced.push({ route: 'activate', status: 429 }); await p.getByRole('button', { name: 'Activate' }).click(); await p.waitForTimeout(400); ok(/Too many tries/.test(await d.locator('.cb-msg').textContent()));
    await p.getByLabel('Code').fill('  ' + code.slice(0, 6) + ' ' + code.slice(6) + ' '); await p.getByRole('button', { name: 'Activate' }).click();
    await p.waitForFunction(() => !document.querySelector('dialog#lc-setup')); await waitIdle(p, 500);
    const act = callsOf('activate').pop(); eq(act.body, { code }, 'the code is sent without spaces'); const s = await stored(p); ok(s.token && s.org_id === o.id && s.status.org_name === 'Night Owls'); eq(M.codes[code].uses, 1);
    await p.ctx.close();
    const p2 = await open(); await gom(p2); await open1(p2, 'lc-setup').waitFor({ timeout: 6000 }); await p2.getByRole('button', { name: /I have a code/ }).click(); await p2.getByLabel('Code').fill(code); await p2.getByRole('button', { name: 'Activate' }).click(); await p2.waitForTimeout(500);
    ok(/not valid, or it is used up/.test(await p2.locator('dialog#lc-setup .cb-msg').textContent()), 'a used-up code worked'); await p2.ctx.close();
  });

  await step('ask for access: asks before sending, keeps waiting after a reload, approval fills the code in, then it joins', async () => {
    resetMaster(); const o = newOrg('Night Owls'); const p = await open(); await gom(p); const d = open1(p, 'lc-setup'); await d.waitFor({ timeout: 6000 });
    await p.getByRole('button', { name: /Ask for access/ }).click(); await p.getByLabel('Your name').fill('Ben Sample'); await p.getByLabel('Your e-mail').fill('ben@example.org'); await p.getByLabel('Organisation').fill('Night Owls'); await p.getByLabel('Note (optional)').fill('I coach the Tuesday group.');
    await p.getByRole('button', { name: 'Continue' }).click(); ok(/Send your request/.test(await d.locator('.lc-ask').textContent())); eq(callsOf('request', 'POST').length, 0, 'sent before the question');
    await p.getByRole('button', { name: 'No, go back' }).click(); eq(callsOf('request', 'POST').length, 0);
    await p.getByRole('button', { name: 'Continue' }).click(); await p.getByRole('button', { name: 'Yes, send it' }).click(); await p.waitForSelector('text=Waiting for the Felixa team');
    const rq = callsOf('request', 'POST')[0]; eq(rq.body, { name: 'Ben Sample', email: 'ben@example.org', org_name: 'Night Owls', note: 'I coach the Tuesday group.' });
    ok((await stored(p)).req && (await stored(p)).req.id, 'the request was not kept');
    await p.reload(); await p.waitForTimeout(900); await p.waitForSelector('text=Waiting for the Felixa team'); ok(/ben@example\.org/.test(await p.locator('dialog#lc-setup').textContent()), 'the waiting window forgot the request');
    await p.getByRole('button', { name: 'Check now' }).click(); await p.waitForTimeout(400); ok(/Still waiting/.test(await p.locator('dialog#lc-setup .cb-msg').textContent()));
    const r = Object.values(M.reqs)[0]; r.status = 'approved'; r.code = newCode(o, 3);
    await p.getByRole('button', { name: 'Check now' }).click(); await p.waitForFunction(() => document.querySelector('#lc-setup input.lc-code'));
    eq(await p.getByLabel('Code').inputValue(), r.code, 'the code was not filled in'); ok(!(await stored(p)).req, 'the request is still kept');
    await p.getByRole('button', { name: 'Activate' }).click(); await p.waitForFunction(() => !document.querySelector('dialog#lc-setup')); const s = await stored(p); ok(s.token && s.org_id === o.id); await p.ctx.close();
  });

  await step('ask for access: a denial is said, the request can be cancelled after a question, an unknown request is dropped', async () => {
    resetMaster(); newOrg('Night Owls'); const p = await open(); await gom(p); await open1(p, 'lc-setup').waitFor({ timeout: 6000 });
    const ask = async () => { await p.getByRole('button', { name: /Ask for access/ }).click(); await p.getByLabel('Your name').fill('Ben'); await p.getByLabel('Your e-mail').fill('ben@example.org'); await p.getByLabel('Organisation').fill('Night Owls'); await p.getByRole('button', { name: 'Continue' }).click(); await p.getByRole('button', { name: 'Yes, send it' }).click(); await p.waitForSelector('text=Waiting for the Felixa team'); };
    await ask(); Object.values(M.reqs)[0].status = 'denied'; await p.getByRole('button', { name: 'Check now' }).click(); await p.waitForSelector('text=did not approve'); ok(!(await stored(p)) || !(await stored(p)).req, 'denied request kept');
    await ask(); await p.getByRole('button', { name: 'Cancel the request' }).click(); ok(/Cancel your request\?/.test(await p.locator('dialog#lc-setup .lc-ask').textContent()), 'no question before cancelling');
    await p.getByRole('button', { name: 'No, keep waiting' }).click(); ok((await stored(p)).req, 'kept request lost after "No"'); await p.getByRole('button', { name: 'Cancel the request' }).click(); await p.getByRole('button', { name: 'Yes, cancel it' }).click();
    await p.getByRole('button', { name: /Start a free trial/ }).waitFor(); ok(!(await stored(p)) || !(await stored(p)).req);
    await ask(); M.reqs = {}; await p.getByRole('button', { name: 'Check now' }).click(); await p.waitForSelector('text=no longer known'); await p.ctx.close();
  });

  /* ===== the status, Settings and Leave ===== */
  await step('a device with a token asks for its status at start and shows no window; Settings has the Licence block with three bars', async () => {
    resetMaster(); const o = newOrg('Night Owls'); o.uses.push({ ts: nowS() - 1000, n: 4, ref: 'x1' }, { ts: nowS() - 9 * DAY, n: 3, ref: 'x2' }); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 900);
    ok(!(await anyOpen(p)), 'a window is open'); ok(callsOf('status').length >= 1); eq(callsOf('config').length, 1);
    await openSettings(p); const d = p.locator('dialog#lc-set'); const t = await d.textContent();
    ok(/Night Owls/.test(t) && /Free trial/.test(t) && /Trial ends/.test(t) && /13 days left|14 days left/.test(t), 'state not shown: ' + t.slice(0, 200));
    eq(await d.locator('.lc-use').allTextContents(), ['This week (7 days)4 of 10', 'This month (30 days)7 of 30', 'This year (365 days)7 of 200']);
    eq(await d.locator('[role=progressbar]').evaluateAll(a => a.map(x => [x.getAttribute('aria-valuenow'), x.getAttribute('aria-valuemax')])), [['4', '10'], ['7', '30'], ['7', '200']]);
    eq(await d.locator('button').allTextContents(), ['Check now', 'Leave this organisation', 'Close']); await shot(p, 'settings');
    const n0 = callsOf('status').length; await p.getByRole('button', { name: 'Check now' }).click(); await p.waitForTimeout(500); ok(callsOf('status').length > n0, 'Check now asked nothing'); await p.ctx.close();
  });

  await step('the app tells the master its workplace (labels and numbers only), once, and again only when it changes; a refusal never blocks anything', async () => {
    resetMaster(); const o = newOrg('Night Owls'); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 900);
    await p.waitForTimeout(8500);
    const w1 = callsOf('workplace', 'POST'); eq(w1.length, 1, 'workplace sent ' + w1.length + ' times');
    const wp = w1[0].body.workplace; ok(wp && typeof wp === 'object', 'no workplace object');
    const allowed = ['environment', 'workplace_name', 'members', 'time_zone', 'area', 'channel', 'role', 'goals']; ok(Object.keys(wp).every(k => allowed.includes(k)), 'unknown keys: ' + Object.keys(wp));
    ok(wp.workplace_name && wp.time_zone, 'name or zone missing: ' + JSON.stringify(wp)); const here = await p.evaluate(() => ({ kinds: [...new Set(ENVAPI.info().flatMap(e => e.frames || []))].join(', '), names: [...new Set(ENVAPI.info().map(e => e.name))].join(', '), ws: document.getElementById('wp-name').textContent.trim() }));
    eq(wp.environment, here.kinds, 'environment kind'); eq(wp.area, here.names, 'environment names'); eq(wp.workplace_name, here.ws, 'workplace name');
    eq(o.workplace, wp, 'the master did not keep it'); ok(w1[0].auth && w1[0].auth.length >= 20, 'no bearer token');
    await p.evaluate(() => window.dispatchEvent(new Event('hermit-license-change'))); await p.waitForTimeout(3600); eq(callsOf('workplace', 'POST').length, 1, 'sent again without a change');
    await p.evaluate(() => { document.getElementById('wp-name').textContent = 'Raid Night Guild 2'; window.dispatchEvent(new Event('hermit-license-change')); }); await p.waitForTimeout(3600);
    eq(callsOf('workplace', 'POST').length, 2, 'not sent after a change'); eq(o.workplace.workplace_name, 'Raid Night Guild 2'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('Settings: Check for updates says so when the app is current, and loads the newest copy when the master has a newer one', async () => {
    resetMaster(); const o = newOrg('Night Owls'); const p = await open(); await withToken(p, o);
    await gom(p); await waitIdle(p, 900); await p.evaluate(v => { const s = JSON.parse(localStorage.getItem('hermit.license') || '{}'); s.app_version = v; localStorage.setItem('hermit.license', JSON.stringify(s)); }, M.appVersion || 'v0');   /* this copy is the master's current one */
    await p.evaluate(() => document.getElementById('sbf-set').click()); await p.waitForTimeout(300);
    const row = p.locator('.sbm .sbm-i', { hasText: 'Check for updates' }); eq(await row.count(), 1, 'no Check for updates row');
    const n0 = callsOf('status').length; await row.click(); await p.waitForTimeout(900); ok(callsOf('status').length > n0, 'asked nothing');
    ok(/up to date/.test(await p.evaluate(() => (document.getElementById('lc-toast') || {}).textContent || '')), 'did not say it is up to date: ' + await p.evaluate(() => typeof window.HermitLicense + ' keys ' + Object.keys(window.HermitLicense || {}).join(',') + ' | ' + [...document.querySelectorAll('[id*=toast],[class*=toast]')].map(x => x.id + ':' + x.textContent).join(';')));
    M.appVersion = 'v2'; await p.evaluate(() => document.getElementById('sbf-set').click());   /* the master's v2 is newer than the stored copy */ await p.waitForTimeout(300);
    const nav = p.waitForEvent('framenavigated', { timeout: 4000 }).then(() => true, () => false);
    await p.locator('.sbm .sbm-i', { hasText: 'Check for updates' }).click(); ok(await nav, 'the page was not reloaded for a newer version'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('Settings: Leave this organisation asks first; "No" keeps it, "Yes" forgets the token and opens the set-up window', async () => {
    resetMaster(); const o = newOrg('Night Owls'); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 800); await openSettings(p);
    await p.getByRole('button', { name: 'Leave this organisation' }).click(); ok(/Leave "Night Owls" on this device\?/.test(await p.locator('dialog#lc-set .lc-ask').textContent()));
    await p.getByRole('button', { name: 'No, stay' }).click(); ok((await stored(p)).token, 'No removed the token'); ok(await p.locator('dialog#lc-set').isVisible());
    await p.getByRole('button', { name: 'Leave this organisation' }).click(); await p.getByRole('button', { name: 'Yes, leave' }).click();
    await open1(p, 'lc-setup').waitFor({ timeout: 4000 }); eq(await stored(p), null, 'the token is still kept'); eq(M.tokens[Object.keys(M.tokens)[0]].revoked, false, 'the organisation itself was changed'); await p.ctx.close();
  });

  await step('a token the master no longer knows (401): the device is told and the set-up window opens', async () => {
    resetMaster(); const o = newOrg('Night Owls'); const p = await open(); await withToken(p, o); Object.values(M.tokens).forEach(t => t.revoked = true); await gom(p);
    await open1(p, 'lc-setup').waitFor({ timeout: 6000 }); ok(/no longer connected/.test(await p.locator('dialog#lc-setup').textContent())); eq(await stored(p), null); await p.ctx.close();
  });

  /* ===== before an analysis ===== */
  await step('Pattern Map analysis: the master is asked first, one use of 1 with a ref, then the analysis runs', async () => {
    resetMaster(); const o = newOrg('Night Owls'); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 800);
    await pmAnalyse(p); await p.waitForFunction(() => /Live result for/.test(document.getElementById('pm-src').textContent), null, { timeout: 15000 });
    const u = callsOf('use'); eq(u.length, 1); eq(u[0].body.n, 1); ok(typeof u[0].body.ref === 'string' && u[0].body.ref.length >= 8 && u[0].body.ref.length <= 40, 'ref: ' + u[0].body.ref); eq(u[0].auth, (await stored(p)).token);
    eq(o.uses.length, 1); eq((await stored(p)).status.used.week, 1, 'the used count was not updated'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('wizard Run: the master is asked first (not for the choices before it), the run counts one use', async () => {
    resetMaster(); const o = newOrg('Night Owls'); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 800);
    await wizardToRun(p); eq(callsOf('use').length, 0, 'asked before Run was pressed'); await runBtn(p).click(); await p.waitForFunction(() => /Done/.test((document.getElementById('fl-rt') || {}).textContent || ''), null, { timeout: 20000 });
    eq(callsOf('use').length, 1); eq(o.uses.length, 1); ok(await p.evaluate(() => PTB.meta && PTB.meta.source === 'live'), 'no result'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('a second click on Run while the master is asked counts one use only', async () => {
    resetMaster(); const o = newOrg('Night Owls'); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 800);
    await wizardToRun(p); await runBtn(p).dblclick(); await p.waitForTimeout(2500); eq(o.uses.length, 1); await p.ctx.close();
  });

  await step('a cap reached (week): nothing starts, a plain message says why, "Check again" works after the master raises the cap', async () => {
    resetMaster(); const o = newOrg('Night Owls', { limits: { week: 2, month: 30, year: 200 } }); o.uses.push({ ts: nowS() - 100, n: 2, ref: 'a' }); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 800);
    await pmAnalyse(p); const d = open1(p, 'lc-note'); await d.waitFor({ timeout: 6000 }); const t = await d.textContent();
    ok(/Limit reached/.test(t) && /every analysis for this week/.test(t), 'message: ' + t); ok(/Not started: This organisation has used every analysis for this week/.test(await p.locator('#pm-src').textContent()), 'no message in the Pattern Map');
    ok(!(await p.evaluate(() => PTB.meta && PTB.meta.source === 'live')), 'an analysis started'); eq(o.uses.length, 1, 'a use was written although refused'); eq((await stored(p)).status.state, 'trial', 'a cap must not lock the app');
    await p.getByRole('button', { name: 'Check again' }).click(); await p.waitForTimeout(500); ok(await d.isVisible(), 'closed although still over the cap');
    o.limits.week = 5; await p.getByRole('button', { name: 'Check again' }).click(); await p.waitForFunction(() => !document.querySelector('dialog#lc-note'));
    await pmAnalyse(p); await p.waitForFunction(() => /Live result for/.test(document.getElementById('pm-src').textContent), null, { timeout: 15000 }); await p.ctx.close();
  });

  await step('the month and year caps give their own words', async () => {
    resetMaster(); const o = newOrg('Night Owls', { limits: { week: null, month: 1, year: 200 } }); o.uses.push({ ts: nowS() - 3 * DAY, n: 1, ref: 'a' }); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 600);
    await pmAnalyse(p); await open1(p, 'lc-note').waitFor({ timeout: 6000 }); ok(/for this month/.test(await p.locator('dialog#lc-note').textContent())); await p.ctx.close();
    resetMaster(); const o2 = newOrg('Night Owls', { limits: { week: null, month: null, year: 1 } }); o2.uses.push({ ts: nowS() - 100 * DAY, n: 1, ref: 'a' }); const p2 = await open(); await withToken(p2, o2); await gom(p2); await waitIdle(p2, 600);
    await pmAnalyse(p2); await open1(p2, 'lc-note').waitFor({ timeout: 6000 }); ok(/for this year/.test(await p2.locator('dialog#lc-note').textContent())); await p2.ctx.close();
  });

  /* ===== locked ===== */
  await step('trial ended: a full-window locked screen with the master\'s pay note, nothing can be dismissed, data stays', async () => {
    resetMaster(); const o = newOrg('Night Owls', { trial_ends: nowS() - 60 }); const p = await open(); await withToken(p, o); await p.addInitScript(() => { try { localStorage.setItem('hermit.look', 'plain'); localStorage.setItem('keepme', 'my data'); } catch (e) { /* none */ } }); await gom(p);
    const d = open1(p, 'lc-lock'); await d.waitFor({ timeout: 6000 }); ok(/Your trial has ended/.test(await d.locator('h2').textContent()));
    ok(/Hermit is locked: trial ended/.test(await d.textContent()), 'the master\'s message is missing'); eq(await d.locator('.lc-pay').textContent(), M.payNote, 'pay note'); ok(/Nothing was deleted/.test(await d.textContent()));
    const box = await d.boundingBox(); eq([Math.round(box.width), Math.round(box.height)], [1440, 900], 'not the whole window');
    await p.keyboard.press('Escape'); await waitIdle(p); ok(await d.isVisible(), 'Escape closed the locked screen'); eq(await p.evaluate(() => localStorage.getItem('keepme')), 'my data', 'data deleted'); ok((await stored(p)).token, 'token dropped');
    await shot(p, 'locked'); await p.getByRole('button', { name: 'I have paid, check again' }).click(); await p.waitForTimeout(500); ok(/Still locked/.test(await d.locator('.cb-msg').textContent()), 'no "still locked"');
    o.paid_until = nowS() + 30 * DAY; await p.getByRole('button', { name: 'I have paid, check again' }).click(); await p.waitForFunction(() => !document.querySelector('dialog#lc-lock'));
    eq(await p.evaluate(() => window.HermitLicense.status().state), 'active'); await pmAnalyse(p); await p.waitForFunction(() => /Live result for/.test(document.getElementById('pm-src').textContent), null, { timeout: 15000 });
    eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('locked: an analysis is refused with 402 and writes nothing; payment overdue and suspended have their own words', async () => {
    resetMaster(); const o = newOrg('Night Owls'); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 700); ok(!(await anyOpen(p)));
    o.trial_ends = nowS() - 10; o.paid_until = nowS() - 5;      // trial and paid period over: payment overdue
    await pmAnalyse(p); const d = open1(p, 'lc-lock'); await d.waitFor({ timeout: 6000 }); ok(/Payment is overdue/.test(await d.locator('h2').textContent())); eq(o.uses.length, 0, 'a use was written when locked');
    ok(!(await p.evaluate(() => PTB.meta && PTB.meta.source === 'live')), 'an analysis started while locked');
    o.paid_until = nowS() + DAY; o.suspended = true; await p.getByRole('button', { name: 'I have paid, check again' }).click(); await p.waitForTimeout(600); ok(/This organisation is paused/.test(await p.locator('dialog#lc-lock h2').textContent()), 'suspended words');
    o.suspended = false; await p.getByRole('button', { name: 'I have paid, check again' }).click(); await p.waitForFunction(() => !document.querySelector('dialog#lc-lock')); await p.ctx.close();
  });

  await step('locked: "Use a different code" joins another organisation, "Back" returns to the locked screen', async () => {
    resetMaster(); const o = newOrg('Night Owls', { trial_ends: nowS() - 60 }), o2 = newOrg('Day Owls'), code = newCode(o2); const p = await open(); await withToken(p, o); await gom(p); await open1(p, 'lc-lock').waitFor({ timeout: 6000 });
    await p.getByRole('button', { name: 'Use a different code' }).click(); await open1(p, 'lc-setup').waitFor(); await p.getByRole('button', { name: 'Back', exact: true }).click(); await p.getByRole('button', { name: 'Back', exact: true }).click(); await p.waitForTimeout(300); ok(await p.locator('dialog#lc-lock').isVisible(), 'the locked screen is gone after Back');
    await p.getByRole('button', { name: 'Use a different code' }).click(); await p.getByLabel('Code').fill(code); await p.getByRole('button', { name: 'Activate' }).click();
    await p.waitForFunction(() => !document.querySelector('dialog#lc-setup') && !document.querySelector('dialog#lc-lock')); eq((await stored(p)).org_id, o2.id); await p.ctx.close();
  });

  await step('a locked app opened with the master not reachable stays locked from the last answer', async () => {
    resetMaster(); const o = newOrg('Night Owls', { trial_ends: nowS() - 60 }); const p = await open(); await withToken(p, o); await gom(p); await open1(p, 'lc-lock').waitFor({ timeout: 6000 });
    M.down = true; await p.reload(); await open1(p, 'lc-lock').waitFor({ timeout: 8000 }); M.down = false; await p.ctx.close();
  });

  /* ===== time: polling, offline trust ===== */
  await step('the status is asked again after check_again_s (the master\'s value, never under 60 s)', async () => {
    resetMaster(); M.checkAgain = 120; const o = newOrg('Night Owls'); const p = await open(); await p.clock.install(); await withToken(p, o); await gom(p); await p.waitForTimeout(900);
    const n0 = callsOf('status').length; ok(n0 >= 1);
    await p.clock.fastForward(60 * 1000); await p.waitForTimeout(400); eq(callsOf('status').length, n0, 'asked too early');
    M.checkAgain = 5; await p.clock.fastForward(70 * 1000); await p.waitForTimeout(500); eq(callsOf('status').length, n0 + 1, 'not asked after check_again_s');
    await p.clock.fastForward(30 * 1000); await p.waitForTimeout(400); eq(callsOf('status').length, n0 + 1, 'a value under 60 s was used as given');
    await p.clock.fastForward(40 * 1000); await p.waitForTimeout(500); eq(callsOf('status').length, n0 + 2, 'not asked after the 60 s floor'); await p.ctx.close();
  });

  await step('a trial that ends while the app is open locks it at the next check', async () => {
    resetMaster(); M.checkAgain = 60; const o = newOrg('Night Owls'); const p = await open(); await p.clock.install(); await withToken(p, o); await gom(p); await p.waitForTimeout(900); ok(!(await anyOpen(p)));
    o.trial_ends = nowS() - 1; await p.clock.fastForward(65 * 1000); await open1(p, 'lc-lock').waitFor({ timeout: 4000 }); await p.ctx.close();
  });

  await step('master not reachable: the last answer is trusted for 72 hours, uses are kept and sent later (same ref), after 72 hours new analyses wait', async () => {
    resetMaster(); const o = newOrg('Night Owls'); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 800); ok((await stored(p)).checked, 'no checked time');
    M.down = true; await pmAnalyse(p); await p.waitForFunction(() => /Live result for/.test(document.getElementById('pm-src').textContent), null, { timeout: 15000 }); ok(!(await anyOpen(p)), 'a window opened while trusted');
    const kept = (await stored(p)).pending; eq(kept.length, 1, 'the offline use was not kept'); eq(o.uses.length, 0);
    M.down = false; await p.evaluate(() => window.HermitLicense.check()); await p.waitForTimeout(600); eq(o.uses.length, 1, 'the kept use was not sent'); eq(o.uses[0].ref, kept[0], 'a different ref'); ok(!(await stored(p)).pending, 'the kept use was not cleared');
    M.down = true; await p.evaluate(() => { const s = JSON.parse(localStorage.getItem('hermit.license')); s.checked = Date.now() - 73 * 3600 * 1000; localStorage.setItem('hermit.license', JSON.stringify(s)); });
    await p.evaluate(() => { document.getElementById('pm-src').textContent = ''; }); await pmAnalyse(p); const d = open1(p, 'lc-note'); await d.waitFor({ timeout: 8000 }); ok(/Cannot check the licence/.test(await d.locator('h2').textContent())); ok(/Not started: Hermit cannot reach/.test(await p.locator('#pm-src').textContent()));
    await p.getByRole('button', { name: 'Check again' }).click(); await p.waitForTimeout(600); ok(await d.isVisible(), 'closed although unreachable'); M.down = false; await p.getByRole('button', { name: 'Check again' }).click(); await p.waitForFunction(() => !document.querySelector('dialog#lc-note')); await p.ctx.close();
  });

  await step('offline use respects the caps it knows: with 1 left, one offline use passes, the next is refused', async () => {
    resetMaster(); const o = newOrg('Night Owls', { limits: { week: 1, month: 30, year: 200 } }); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 800);
    M.down = true; await pmAnalyse(p); await p.waitForFunction(() => /Live result for/.test(document.getElementById('pm-src').textContent), null, { timeout: 15000 });
    await p.evaluate(() => { document.getElementById('pm-src').textContent = ''; }); await pmAnalyse(p); await open1(p, 'lc-note').waitFor({ timeout: 6000 }); ok(/for this week/.test(await p.locator('dialog#lc-note').textContent())); M.down = false; await p.ctx.close();
  });


  /* ===== options (features) the master approves ===== */
  const MSG = 'This option is not part of your plan. Ask the Felixa team.';
  const OPT = {      // key -> nav items that must go, pages that must be refused, controls that must be hidden (computed display), selectors that must be in the generated hide rule
    analysis: { nav: ['flow'], pages: ['flow', 'source'] },
    upload: { hidden: ['#pm-drop'], css: ['#fz', '.so-tab[data-t="up"]'], note: true },
    live: { nav: ['radar'], pages: ['radar', 'moderation'], gone: ['#lv-fold', '#lv-items'], css: ['.so-tab[data-t="live"]'] },
    stage: { nav: ['hermit', 'profiles', 'man-chart'], pages: ['hermit', 'profiles', 'man-chart'], gone: ['#hm-fold', '#hm-items'] },
    escalation: { nav: ['fem', 'traction', 'man-fem'], pages: ['fem', 'traction', 'man-fem'], gone: ['#rf-fold', '#rf-items'], css: ['.an-chip[data-fk="an-fem"]'] },
    toxic: { nav: ['tem', 'temtrac', 'man-tem', 'man-hr'], pages: ['tem', 'temtrac', 'hr', 'man-tem', 'man-hr'], gone: ['#rm-fold', '#rm-items'], css: ['.an-chip[data-fk="an-tem"]', '.an-chip[data-fk="an-hr"]'] },
    deescalation: { nav: ['dem', 'demtrac', 'man-dem'], pages: ['dem', 'demtrac', 'man-dem'], gone: ['#rd-fold', '#rd-items'], css: ['.an-chip[data-fk="an-dem"]'] },
    patternmap: { nav: ['pmap', 'man-map'], pages: ['pmap', 'man-map'] },
    results: { nav: ['results', 'insights'], pages: ['results', 'insights', 'flags'], hidden: ['#rp-tools'], css: ['#rp-tools'] },
    predictive: { gone: ['#h-pred'], css: ['.an-chip[data-fk="an-pred"]'] },
    tension: { css: ['.an-chip[data-fk="an-tension"]'] },
    decipher: { nav: ['deciphier'], pages: ['deciphier'] },
    chat: { nav: ['man-chat'], pages: ['man-chat'], hidden: ['#fc-open'] },
    teach: { hidden: ['#pm-share', '#pm-teach'] }
  };
  async function withFeatures(features, extra) { resetMaster(); const o = newOrg('Night Owls', Object.assign({ features }, extra || {})); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 900); return { p, o }; }
  const navOff = (p, id) => p.evaluate(i => { const b = document.querySelector('#sbar .nv[data-s="' + i + '"]'); return !!b && b.classList.contains('lc-off'); }, id);
  const shown = (p, sel) => p.evaluate(s => { const e = document.querySelector(s); return !!e && getComputedStyle(e).display !== 'none' && !e.closest('.lc-off'); }, sel);
  const sectionNow = p => p.evaluate(() => { const s = document.querySelector('main > section:not(.hide)'); return s && s.id; });

  await step('a device set up for an organisation reads Logout, and Logout makes it leave and goes back to the sign-in page', async () => {
    const { p } = await withFeatures({});
    await p.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); }); await p.waitForTimeout(600);
    eq(await p.evaluate(() => document.getElementById('sbf-login').querySelector('.sbf-l').textContent), 'Logout', 'a set-up device: the last row reads Logout');
    await p.evaluate(() => { window.__still = 1; });
    await p.evaluate(() => { const L = window.HermitLicense, o = L.signOut; L.signOut = function () { try { return o.apply(this, arguments); } finally { try { sessionStorage.setItem('after-signout', localStorage.getItem('hermit.license') || 'none'); } catch (e) {} } }; });   // the stand-in seeds the token on every load, so what Logout left behind is read right after it ran
    await p.click('#sbf-login'); await p.waitForTimeout(1500);
    eq(await p.evaluate(() => sessionStorage.getItem('after-signout')), 'none', 'Logout forgot the organisation on this device');
    ok(await p.evaluate(() => !window.__still) && !/app\.html/.test(p.url()), 'and the page leaves the app for the folder of the loader (the sign-in page), not a set-up dialog (' + p.url() + ')');
    await p.ctx.close();
  });

  await step('every option on, and an old answer with no features at all: nothing is hidden, no page is refused', async () => {
    for (const noF of [false, true]) {
      resetMaster(); M.noFeatures = noF; const o = newOrg('Night Owls'); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 900);
      eq(await p.evaluate(() => [...document.querySelectorAll('.lc-off')].map(e => e.dataset.s || e.id).sort()), ['man-fem', 'man-map', 'man-run', 'man-tem'], 'only the four manual pages that explain the reading are hidden from a licensed customer, nothing else (noFeatures=' + noF + ')'); eq(await p.evaluate(() => (document.getElementById('lc-feat-css') || { textContent: '' }).textContent.replace('#usage .grid.g2{display:none!important}', '')), '');   // the only rule under a licence with every option on: the model and price cards of the Usage page are hidden (docs/REQUEST_OPTIONS_API.md rule 1)
      for (const id of ['radar', 'hermit', 'fem', 'tem', 'dem', 'pmap', 'results', 'deciphier', 'man-chat', 'flow']) { await p.evaluate(i => show(i), id); await p.waitForTimeout(150); ok(await p.evaluate(() => !document.getElementById('lc-toast') || !document.getElementById('lc-toast').classList.contains('on')), 'a toast for ' + id); }
      eq(await p.evaluate(() => Object.values(window.HermitLicense.features()).every(Boolean)), true); eq(p.errors, [], 'page errors'); await p.ctx.close();
    }
  });

  for (const k of Object.keys(OPT)) {
    await step('option "' + k + '" off: ' + [OPT[k].nav ? 'menu items gone' : '', OPT[k].pages ? 'pages refused' : '', OPT[k].gone || OPT[k].hidden || OPT[k].css ? 'controls hidden' : ''].filter(Boolean).join(', '), async () => {
      const { p, o } = await withFeatures({ [k]: false }), c = OPT[k];
      eq(await p.evaluate(x => window.HermitLicense.feat(x), k), false); eq(await p.evaluate(() => window.HermitLicense.feat('analysis') && window.HermitLicense.feat('results')), k === 'analysis' || k === 'results' ? false : true);
      for (const id of c.nav || []) ok(await navOff(p, id), 'menu item ' + id + ' still offered');
      for (const sel of c.gone || []) ok(await p.evaluate(s => { const e = document.querySelector(s); return !!e && (e.classList.contains('lc-off') || !!e.closest('.lc-off') || getComputedStyle(e).display === 'none'); }, sel), sel + ' still there');
      for (const sel of c.hidden || []) ok(!(await shown(p, sel)), sel + ' still shown');
      const css = await p.evaluate(() => (document.getElementById('lc-feat-css') || { textContent: '' }).textContent); for (const sel of c.css || []) ok(css.includes(sel), 'rule missing for ' + sel);
      if (c.note) ok(await p.evaluate(t => { const n = document.getElementById('lc-pm-off'); return !!n && n.textContent === t; }, MSG), 'no note where the upload box was');
      await p.evaluate(() => show('overview')); await p.waitForTimeout(200);
      for (const id of c.pages || []) { await p.evaluate(() => { const t = document.getElementById('lc-toast'); if (t) t.classList.remove('on'); }); await p.evaluate(i => show(i), id); await p.waitForTimeout(150);
        eq(await sectionNow(p), 'overview', 'page ' + id + ' opened'); eq(await p.evaluate(() => (document.getElementById('lc-toast') || { textContent: '' }).textContent), MSG, 'no message for ' + id); }
      for (const other of ['pmap', 'radar', 'hermit']) { const kk = { pmap: 'patternmap', radar: 'live', hermit: 'stage' }[other]; if (kk === k) continue; await p.evaluate(i => show(i), other); await p.waitForTimeout(150); ok((await sectionNow(p)) !== 'overview', other + ' refused although on'); }
      eq(p.errors, [], 'page errors'); await p.ctx.close();
    });
  }

  await step('teach off: the first-run "Help improve Hermit?" window is not opened; with teach on it is (same master address)', async () => {
    for (const on of [true, false]) {
      resetMaster(); M.terms = true; const o = newOrg('Night Owls', { features: { teach: on } }); const p = await open(); await withToken(p, o); await gom(p); await p.waitForTimeout(9000);
      eq(await p.evaluate(() => !!document.querySelector('dialog#cb-consent')), on, 'the agreement window with teach=' + on); await p.ctx.close();
    }
  });

  await step('upload off: choosing or dropping a file starts nothing, asks the master for no use, shows the message', async () => {
    const { p, o } = await withFeatures({ upload: false }); await p.evaluate(() => show('pmap')); await p.waitForTimeout(300); await p.setInputFiles('#pm-file', [SAMPLE]); await p.waitForTimeout(1500);
    eq(callsOf('use').length, 0, 'the master was asked for a use'); ok(!/Live result for/.test(await p.evaluate(() => document.getElementById('pm-src').textContent)), 'an analysis ran'); eq(await p.evaluate(() => (document.getElementById('lc-toast') || { textContent: '' }).textContent), MSG);
    eq(await p.evaluate(() => document.getElementById('pm-file').value), '', 'the chosen file was kept'); await p.ctx.close();
  });

  await step('live change while open: the master switches live off, the open Radar page is left for the first page, the item goes; switching on brings it back', async () => {
    resetMaster(); M.checkAgain = 60; const o = newOrg('Night Owls'); const p = await open(); await withToken(p, o); await gom(p); await waitIdle(p, 900);
    await p.evaluate(() => show('radar')); await p.waitForTimeout(250); eq(await sectionNow(p), 'radar'); ok(!(await navOff(p, 'radar')));
    o.features = { live: false }; await p.evaluate(() => window.HermitLicense.check()); await p.waitForTimeout(700);
    eq(await sectionNow(p), 'overview', 'still on the Radar'); ok(await navOff(p, 'radar')); ok(await p.evaluate(() => document.getElementById('lv-fold').classList.contains('lc-off')), 'empty group still shown');
    eq(await p.evaluate(() => document.getElementById('lc-toast').textContent), MSG); await p.evaluate(() => show('radar')); await p.waitForTimeout(200); eq(await sectionNow(p), 'overview');
    o.features = { live: true }; await p.evaluate(() => window.HermitLicense.check()); await p.waitForTimeout(600); ok(!(await navOff(p, 'radar'))); ok(!(await p.evaluate(() => document.getElementById('lv-fold').classList.contains('lc-off'))));
    await p.evaluate(() => show('radar')); await p.waitForTimeout(250); eq(await sectionNow(p), 'radar'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('a group goes when every item in it is off (Reports, which holds Stage Chart and Profiles too) and the page you were on is left', async () => {
    const { p } = await withFeatures({ results: false, patternmap: false, escalation: false, toxic: false, deescalation: false, stage: false });
    ok(await p.evaluate(() => document.getElementById('rp-fold').classList.contains('lc-off') && document.getElementById('rp-items').classList.contains('lc-off')), 'the Reports group is still shown');
    await p.ctx.close();
  });

  await step('Reports stays while Stage Chart and Profiles are on, even with its other pages off', async () => {
    const { p } = await withFeatures({ results: false, patternmap: false, escalation: false, toxic: false, deescalation: false });
    ok(!(await p.evaluate(() => document.getElementById('rp-fold').classList.contains('lc-off'))), 'the Reports group went although Stage Chart and Profiles are on');
    ok(await p.evaluate(() => [...document.querySelectorAll('#rp-items > .nv[data-s]')].filter(b => !b.classList.contains('lc-off')).map(b => b.dataset.s).join() === 'hermit,profiles'), 'Stage chart and Profiles are the pages left in Reports'); await p.ctx.close();
  });

  await step('offline: the last answer\'s options still apply after a reload while the master cannot be reached', async () => {
    const { p } = await withFeatures({ chat: false, predictive: false }); ok(!(await shown(p, '#fc-open'))); M.down = true; await gom(p); await waitIdle(p, 900);
    ok(!(await shown(p, '#fc-open')), 'Felixa Chat came back offline'); eq(await p.evaluate(() => [window.HermitLicense.feat('chat'), window.HermitLicense.feat('predictive'), window.HermitLicense.feat('live')]), [false, false, true]); await p.ctx.close();
  });

  await step('Settings > Licence lists what the plan includes, and what it does not (greyed, not included)', async () => {
    const { p } = await withFeatures({ predictive: false, chat: false }); await openSettings(p);
    const items = await p.locator('dialog#lc-set .lc-feat li').evaluateAll(l => l.map(x => ({ t: x.textContent, off: x.classList.contains('off') }))); eq(items.length, 14); eq(items.filter(x => x.off).map(x => x.t).sort(), ['–Felixa Chat (not included)', '–Predictive forecast (not included)']);
    ok(items.filter(x => !x.off).every(x => /^✓/.test(x.t)), 'a mark is missing'); eq(await p.locator('dialog#lc-set .lc-feat h3').textContent(), 'Included in your plan'); await shot(p, 'settings-options'); await p.ctx.close();
  });

  await step('the layer off: no option is hidden or refused, show() is not wrapped', async () => {
    resetMaster(); const p = await open(); await go(p, '/'); await waitIdle(p, 800);
    eq(await p.evaluate(() => [document.querySelectorAll('.lc-off').length, !!document.getElementById('lc-feat-css'), !!window.show.__lc, window.HermitLicense.feat('chat'), window.HermitLicense.on()]), [0, false, false, true, false]); eq(M.log.length, 0); await p.ctx.close();
  });

  /* ===== quiet and safe ===== */
  await step('only the master is contacted, no chat text goes to any licence route, nothing is written to the page with innerHTML from the master', async () => {
    resetMaster(); M.payNote = '<img src=x onerror="window.__xss=1">Pay by transfer'; const o = newOrg('<b id="bad">Night Owls</b>', { trial_ends: nowS() - 60 }); const p = await open(); await withToken(p, o); await gom(p); const d = open1(p, 'lc-lock'); await d.waitFor({ timeout: 6000 });
    eq(await d.locator('.lc-pay').textContent(), M.payNote); eq(await p.evaluate(() => window.__xss || 0), 0, 'master text ran as code'); eq(await d.locator('img, #bad').count(), 0, 'master text became markup'); eq(p.extern, [], 'a request went outside the master');
    o.trial_ends = nowS() + DAY; await p.getByRole('button', { name: 'I have paid, check again' }).click(); await p.waitForFunction(() => !document.querySelector('dialog#lc-lock'));
    await pmAnalyse(p); await p.waitForFunction(() => /Live result for/.test(document.getElementById('pm-src').textContent), null, { timeout: 15000 });
    const text = fs.readFileSync(SAMPLE, 'utf8').split('\n').filter(l => l.length > 25).slice(0, 5).map(l => l.slice(-18));
    for (const r of M.log) for (const t of text) ok(!(r.raw || '').includes(t) && !r.search.includes(t), 'chat words went to ' + r.path); await p.ctx.close();
  });

  await step('phone width (375 px): the windows fit, the buttons are at least 44 px high, no sideways scroll', async () => {
    resetMaster(); const o = newOrg('Night Owls', { trial_ends: nowS() - 60 }); const base = await open({ viewport: { width: 375, height: 700 } }); await go(base, '/'); const w0 = await base.evaluate(() => document.documentElement.scrollWidth); await base.ctx.close();
    const p = await open({ viewport: { width: 375, height: 700 } }); await gom(p); const d = open1(p, 'lc-setup'); await d.waitFor({ timeout: 6000 });
    const fits = (sel, pg) => (pg || p).locator(sel).evaluate(e => { const r = e.getBoundingClientRect(); return r.left >= 0 && r.right <= 375.5 && r.width > 200; });
    ok(await fits('dialog#lc-setup'), 'set-up window wider than the screen'); for (const b of await d.locator('button').all()) ok((await b.boundingBox()).height >= 44, 'button too small');
    await shot(p, 'setup-mobile'); await p.getByRole('button', { name: /Start a free trial/ }).click(); ok(await fits('dialog#lc-setup')); for (const b of await d.locator('button').all()) ok((await b.boundingBox()).height >= 44, 'form button too small');
    ok(await p.evaluate(() => document.documentElement.scrollWidth) <= Math.max(w0, 375), 'sideways scroll'); await p.ctx.close();
    const p2 = await open({ viewport: { width: 375, height: 700 } }); await withToken(p2, o); await gom(p2); await open1(p2, 'lc-lock').waitFor({ timeout: 6000 }); ok(await fits('dialog#lc-lock .cb-in', p2), 'locked screen content wider than the screen'); await shot(p2, 'locked-mobile');
    for (const b of await p2.locator('dialog#lc-lock button').all()) ok((await b.boundingBox()).height >= 44, 'locked button too small'); await p2.ctx.close();
  });

  /* ===== the strict loader ===== */
  await require('./license_loader_check.js')({ step, ok, eq, M, resetMaster, newOrg, newToken, newCode, statusOf, nowS, DAY, callsOf, pageServer, listen, open, shot, get browser() { return browser; }, get MASTER() { return MASTER; }, app, ROOT, LOADER_DIR, SAMPLE, HTML });

  await browser.close(); master.close(); appServer.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: SHOTS, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
