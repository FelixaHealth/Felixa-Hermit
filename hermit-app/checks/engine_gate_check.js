// Checks the reader the master assigns (docs/SETUP_GATE_API.md, "App") in hermit-app/index.html against a tiny fake master (made-up data, in memory).
// The fake master answers config, signup, status and use; its status carries `engine` (claude_login | engine | engine_claude), or no `engine` at all (an old master).
// The built-in Claude reader is stood in for by checks/mock_claude.js (made-up answers). The page server can also stand in for an engine (/api/options, /api/upload).
// Run: node hermit-app/checks/engine_gate_check.js     (one line per step and a JSON summary; exit code 1 if a step failed; ONLY=<text> runs the steps whose name has that text)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), crypto = require('crypto');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const MOCK = fs.readFileSync(path.join(__dirname, 'mock_claude.js'), 'utf8');
const SAMPLE = path.join(ROOT, 'demo', 'sample_raid_night.txt');
const SHOTS = process.env.ENGINE_GATE_SHOTS || path.join(os.tmpdir(), 'hermit-engine-gate-shots');
fs.mkdirSync(SHOTS, { recursive: true });
const MSG = 'Reading chats is not available in this copy of Hermit. Open Hermit from the link in your approval e-mail, or contact us if you need help.';   // names no reader (docs/REQUEST_OPTIONS_API.md rule 1)
const READER_WORDS = /claude|engine|ollama|anthropic|reader/i;

/* ---------- the fake master ---------- */
const DAY = 86400, M = { orgs: {}, tokens: {}, log: [], down: false, n: 0 };
const nowS = () => Math.floor(Date.now() / 1000);
function newOrg(name, engine) { const o = { id: 'org-' + (++M.n), name, engine, trial_ends: nowS() + 14 * DAY, uses: 0 }; M.orgs[o.id] = o; return o; }
function newToken(o) { const t = crypto.randomBytes(32).toString('base64url'); M.tokens[t] = o.id; return t; }
function statusOf(o) {
  return Object.assign({ org_id: o.id, org_name: o.name, state: 'trial', reason: null, trial_ends: o.trial_ends, paid_until: null, limits: { week: 10, month: 30, year: 200 }, used: { week: o.uses, month: o.uses, year: o.uses }, remaining: { week: 10 - o.uses, month: 30 - o.uses, year: 200 - o.uses },
    message: 'Free trial.', server_time: nowS(), check_again_s: 3600 }, o.engine === undefined ? {} : { engine: o.engine });
}
const master = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x'), origin = req.headers.origin || '';
  const cors = { 'Access-Control-Allow-Origin': /^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(origin) ? origin : 'null', 'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Cache-Control': 'no-store' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); return res.end(); }
  if (M.down) { req.socket.destroy(); return; }
  let raw = ''; req.on('data', c => raw += c); req.on('end', () => {
    let body = null; try { body = raw ? JSON.parse(raw) : null; } catch (e) { /* kept null */ }
    const auth = (req.headers.authorization || '').replace(/^Bearer /, '');
    M.log.push({ method: req.method, path: u.pathname, body });
    const send = (code, obj) => { res.writeHead(code, { ...cors, 'Content-Type': 'application/json' }); res.end(JSON.stringify(obj)); };
    if (!u.pathname.startsWith('/api/license/')) return send(404, { error: 'nope' });
    const route = u.pathname.slice('/api/license/'.length), org = M.orgs[M.tokens[auth]];
    if (route === 'config') return send(200, { enabled: true, self_signup: true, trial_days: 14, terms_note: '' });
    if (!org) return send(401, { error: 'token' });
    if (route === 'status') return send(200, statusOf(org));
    if (route === 'use') { org.uses++; return send(200, Object.assign({ allowed: true }, statusOf(org))); }
    send(404, { error: 'nope' });
  });
});

/* ---------- the page server; `eng` makes it answer like an engine (options + a failing upload) ---------- */
const site = { eng: false };
const appServer = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  const csp = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self' " + MASTER + "; frame-src 'self' data: blob:; frame-ancestors 'none'";
  if (u.pathname === '/api/contribute/config') { res.writeHead(404, { 'Content-Type': 'application/json' }); return res.end('{}'); }
  if (site.eng && u.pathname === '/api/options') { res.writeHead(200, { 'Content-Type': 'application/json' }); return res.end(JSON.stringify({ patterns: [{ key: 'x' }] })); }
  if (site.eng && u.pathname === '/api/upload') { res.writeHead(500, { 'Content-Type': 'application/json' }); return res.end(JSON.stringify({ message: 'stand-in engine' })); }
  if (u.pathname === '/' || u.pathname === '/index.html') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': csp }); return res.end(HTML); }
  res.writeHead(404); res.end();
});
const listen = s => new Promise(r => s.listen(0, '127.0.0.1', () => r(s.address().port)));

/* ---------- helpers ---------- */
const results = [];
async function step(name, fn) {
  if (process.env.ONLY && !name.includes(process.env.ONLY)) return;
  try { await Promise.race([fn(), new Promise((_, rej) => setTimeout(() => rej(new Error('step took longer than 120 s')), 120000))]); results.push({ name, ok: true }); console.log('PASS  ' + name); }
  catch (e) { results.push({ name, ok: false, error: String(e && e.message || e).split('\n').slice(0, 4).join(' | ') }); console.log('FAIL  ' + name + '\n      ' + String(e && e.stack || e).split('\n').slice(0, 5).join('\n      ')); }
}
function ok(c, m) { if (!c) throw new Error(m || 'assertion failed'); }
function eq(a, b, m) { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error((m || 'not equal') + ': got ' + JSON.stringify(a) + ' expected ' + JSON.stringify(b)); }
let browser, APP, MASTER;
async function open(engine, opts = {}) {            // a device that already belongs to an organisation whose reader is `engine` (undefined = an old master with no `engine`)
  const ctx = await browser.newContext({ viewport: opts.viewport || { width: 1440, height: 900 } }), page = await ctx.newPage();
  page.errors = []; page.ctx = ctx; page.on('pageerror', e => page.errors.push(String(e)));
  await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
  await page.addInitScript(MOCK);
  if (engine !== null) {
    const o = newOrg('Night Owls', engine), token = newToken(o);
    await page.addInitScript(([master, tk, id]) => { try { if (!localStorage.getItem('hermit.license')) localStorage.setItem('hermit.license', JSON.stringify({ master, org_id: id, token: tk })); } catch (e) { /* none */ } }, [MASTER, token, o.id]);
    page.org = o;
  }
  return page;
}
const gom = async (p, withMaster = true) => { await p.goto(APP + (withMaster ? '/?master=' + encodeURIComponent(MASTER) : '/')); await p.waitForTimeout(1500); };
const shot = (p, name) => p.screenshot({ path: path.join(SHOTS, name + '.png') });
const builtin = p => p.evaluate(() => window.__builtinOk === true);
const pmSrc = p => p.evaluate(() => document.getElementById('pm-src').textContent);
async function pmAnalyse(p) { await p.evaluate(() => show('pmap')); await p.waitForTimeout(300); await p.setInputFiles('#pm-file', [SAMPLE]); }
const claudeCalls = p => p.evaluate(() => (window.__calls || []).length);
const engOpen = p => p.evaluate(() => { const d = document.getElementById('eng-d'); return !!d && d.open; });
const engText = p => p.evaluate(() => { const d = document.getElementById('eng-d'); return { title: document.getElementById('eng-t').textContent, plan: (document.getElementById('eng-msg') || {}).textContent || null, visible: [...d.querySelectorAll('form > *')].filter(e => !e.hidden).map(e => e.textContent).join(' | ') }; });
async function openSettings(p) { await p.click('#sx2-set'); await p.getByRole('menuitem', { name: 'Licence' }).click(); await p.locator('dialog#lc-set[open]').waitFor(); }
const readerRow = p => p.evaluate(() => { const dts = [...document.querySelectorAll('dialog#lc-set dt')], i = dts.findIndex(x => x.textContent === 'Reader'); return i < 0 ? null : dts[i].nextElementSibling.textContent; });
const settingsText = p => p.evaluate(() => document.querySelector('dialog#lc-set').innerText);
const addTeachBox = p => p.evaluate(() => { const w = document.createElement('div'); w.id = 'pt-app-w'; w.innerHTML = '<label><input type="checkbox" id="pt-app"> Read with my Claude login</label>'; document.getElementById('pm-teach').parentNode.appendChild(w); });
const teachShown = p => p.evaluate(() => getComputedStyle(document.getElementById('pt-app-w')).display !== 'none');

(async () => {
  MASTER = 'http://127.0.0.1:' + await listen(master); APP = 'http://127.0.0.1:' + await listen(appServer);
  browser = await chromium.launch();

  await step('claude_login: the built-in reader works as today, no message, Settings names no reader', async () => {
    const p = await open('claude_login'); await gom(p);
    eq(await p.evaluate(() => [window.HermitLicense.reader(), window.HermitLicense.claudeBlocked()]), ['claude_login', false]); ok(await builtin(p), 'built-in reader off');
    eq(await p.evaluate(() => window.__planMsg()), '');
    await pmAnalyse(p); await p.waitForFunction(() => /Live result for/.test(document.getElementById('pm-src').textContent), null, { timeout: 15000 });
    ok(!(await engOpen(p)), 'the engine screen opened'); ok(M.log.some(r => r.path === '/api/license/use'), 'the master was not asked for the use');
    await addTeachBox(p); ok(await teachShown(p), 'Claude-login Teach choice hidden');
    await openSettings(p); eq(await readerRow(p), null); ok(!READER_WORDS.test(await settingsText(p)), 'Settings names a reader: ' + await settingsText(p)); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('engine: the built-in reader is off, the chosen chat shows the plain message and opens the engine screen, nothing is read by Claude, no use is counted', async () => {
    const p = await open('engine'); await gom(p);
    eq(await p.evaluate(() => [window.HermitLicense.reader(), window.HermitLicense.claudeBlocked(), window.HermitReader.available()]), ['engine', true, false]); ok(!(await builtin(p)), 'built-in reader still on');
    eq(await p.evaluate(() => window.__planMsg()), MSG);
    const uses0 = M.orgs[p.org.id].uses; await pmAnalyse(p); await p.waitForFunction(() => document.getElementById('eng-d').open, null, { timeout: 8000 });
    ok((await pmSrc(p)).includes(MSG), 'message missing: ' + await pmSrc(p)); eq(await claudeCalls(p), 0, 'Claude was called'); eq(M.orgs[p.org.id].uses, uses0, 'a use was counted');
    const t = await engText(p); eq(t.plan, MSG); ok(t.title === 'Reading chats is not available here', t.title); ok(!READER_WORDS.test(t.visible) && !/run\.sh|claude\.ai/i.test(t.visible), 'the screen names a reader or lists steps: ' + t.visible); ok(/Close/.test(t.visible), 'the Close button is hidden');
    await shot(p, 'engine-screen'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('engine: the Source step and the run step also stop at the message (no Claude upload zone, no use counted)', async () => {
    const p = await open('engine'); await gom(p);
    await p.locator('#sbar button', { hasText: '+' }).nth(1).click(); await p.waitForTimeout(700);
    await p.locator('button:visible', { hasText: 'Uploaded' }).first().click({ timeout: 2500 }).catch(() => {}); /* the Live or Uploaded buttons are gone: New analysis is for uploaded files only */ await p.waitForTimeout(1200);
    await p.locator('#so-v9 .v9-acts [data-v="u"][data-n="Email"]').click(); await p.waitForTimeout(800);
    eq(await p.locator('#fz-in').count(), 0, 'the Claude upload zone is offered');
    await p.locator('#nf-go').click(); await p.waitForFunction(() => document.getElementById('eng-d').open, null, { timeout: 5000 });
    const t = await engText(p); eq(t.plan, MSG); ok(!READER_WORDS.test(t.visible), 'names a reader: ' + t.visible);
    eq(await claudeCalls(p), 0, 'Claude was called'); eq(p.errors, [], 'page errors'); await p.ctx.close();
    // a chat that is already in the page (added before the plan changed) cannot be read by Claude either: the run step shows the message and counts nothing
    const p2 = await open('claude_login'); await gom(p2);
    await p2.locator('#sbar button', { hasText: '+' }).nth(1).click(); await p2.waitForTimeout(700);
    await p2.locator('button:visible', { hasText: 'Uploaded' }).first().click({ timeout: 2500 }).catch(() => {}); /* the Live or Uploaded buttons are gone: New analysis is for uploaded files only */ await p2.waitForTimeout(1200);
    await p2.locator('#so-v9 .v9-acts [data-v="u"][data-n="Email"]').click(); await p2.waitForTimeout(800); await p2.setInputFiles('#fz-in', [SAMPLE]); await p2.waitForTimeout(1500);
    await p2.locator('text=Skip to Run').first().click(); await p2.waitForTimeout(600);
    p2.org.engine = 'engine'; await p2.evaluate(() => window.HermitLicense.check()); await p2.waitForTimeout(700); const uses = p2.org.uses;
    await p2.locator('button[aria-label="Analyse this file"]').first().click(); await p2.waitForTimeout(1200);
    ok((await p2.locator('#fl-rt, .fl-err, main').first().innerText()).includes(MSG) || (await p2.evaluate(() => document.body.innerText)).includes(MSG), 'the run step did not show the message');
    eq(p2.org.uses, uses, 'a use was counted'); eq(await claudeCalls(p2), 0, 'Claude was called by the run step'); await p2.ctx.close();
  });

  await step('engine: Settings names no reader; the Claude-login Teach choice is hidden', async () => {
    const p = await open('engine'); await gom(p); await addTeachBox(p); await p.waitForTimeout(400);
    ok(!(await teachShown(p)), 'Claude-login Teach choice shown'); await openSettings(p); eq(await readerRow(p), null); ok(!READER_WORDS.test(await settingsText(p)), 'Settings names a reader'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('engine_claude: both readers work, Claude login is offered, Settings names no reader', async () => {
    const p = await open('engine_claude'); await gom(p); ok(await builtin(p), 'built-in reader off'); eq(await p.evaluate(() => window.__planMsg()), '');
    await pmAnalyse(p); await p.waitForFunction(() => /Live result for/.test(document.getElementById('pm-src').textContent), null, { timeout: 15000 }); ok(!(await engOpen(p)));
    await addTeachBox(p); ok(await teachShown(p)); await openSettings(p); eq(await readerRow(p), null); ok(!READER_WORDS.test(await settingsText(p)), 'Settings names a reader'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('no `engine` in the answer (an old master) and an unknown key: no limit, as today, no Reader line', async () => {
    for (const e of [undefined, 'something_new']) {
      const p = await open(e); await gom(p); eq(await p.evaluate(() => window.HermitLicense.reader()), '', String(e)); ok(await builtin(p), 'built-in reader off for ' + e);
      await pmAnalyse(p); await p.waitForFunction(() => /Live result for/.test(document.getElementById('pm-src').textContent), null, { timeout: 15000 });
      await openSettings(p); eq(await readerRow(p), null); eq(p.errors, [], 'page errors'); await p.ctx.close();
    }
  });

  await step('the layer is off (no master address): the reader is untouched', async () => {
    const p = await open(null); await gom(p, false); ok(await builtin(p)); eq(await p.evaluate(() => [window.HermitLicense.on(), window.HermitLicense.reader(), window.__planMsg ? window.__planMsg() : 'none']), [false, '', '']);
    await pmAnalyse(p); await p.waitForFunction(() => /Live result for/.test(document.getElementById('pm-src').textContent), null, { timeout: 15000 }); ok(!(await engOpen(p))); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('offline: the stored plan still applies (engine stays engine) after a reload with the master down', async () => {
    const p = await open('engine'); await gom(p); ok(!(await builtin(p))); M.down = true; await p.reload(); await p.waitForTimeout(2500);
    eq(await p.evaluate(() => window.HermitLicense.reader()), 'engine'); ok(!(await builtin(p)), 'built-in reader back on while offline');
    await pmAnalyse(p); await p.waitForFunction(() => document.getElementById('eng-d').open, null, { timeout: 8000 }); eq(await claudeCalls(p), 0); M.down = false; await p.ctx.close();
  });

  await step('the plan changes while the page is open: engine -> claude_login -> engine, the screen wording follows', async () => {
    const p = await open('engine'); await gom(p); ok(!(await builtin(p)));
    await p.evaluate(() => window.__engineHelp()); eq((await engText(p)).plan, MSG); await p.keyboard.press('Escape'); await p.waitForTimeout(200);
    p.org.engine = 'claude_login'; await p.evaluate(() => window.HermitLicense.check()); await p.waitForTimeout(700); ok(await builtin(p), 'built-in reader not back');
    await p.evaluate(() => window.__engineHelp()); { const t = await engText(p); eq(t.plan, MSG, 'the help dialog is one neutral text for every reader'); ok(!READER_WORDS.test(t.visible + ' ' + t.title), 'a reader is named: ' + t.visible); } await p.keyboard.press('Escape'); await p.waitForTimeout(200);
    p.org.engine = 'engine'; await p.evaluate(() => window.HermitLicense.check()); await p.waitForTimeout(700); ok(!(await builtin(p)), 'built-in reader still on');
    await p.evaluate(() => window.__engineHelp()); eq((await engText(p)).plan, MSG); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('engine plan on a page that HAS an engine: the engine path is used, no message', async () => {
    site.eng = true; const p = await open('engine'); await gom(p);
    await pmAnalyse(p); await p.waitForFunction(() => /stand-in engine/.test(document.getElementById('pm-src').textContent), null, { timeout: 10000 });
    ok(!(await pmSrc(p)).includes(MSG), 'message shown although an engine is there'); ok(!(await engOpen(p))); eq(await claudeCalls(p), 0); site.eng = false; await p.ctx.close();
  });

  await step('phone width (375 px): the engine screen fits and has no sideways scroll', async () => {
    const p = await open('engine', { viewport: { width: 375, height: 700 } }); await gom(p); await p.evaluate(() => window.__engineHelp()); await p.waitForTimeout(300);
    const r = await p.evaluate(() => { const b = document.querySelector('#eng-d').getBoundingClientRect(); return { l: b.left, r: b.right, sw: document.documentElement.scrollWidth }; });
    ok(r.l >= 0 && r.r <= 375.5, 'engine screen wider than the screen: ' + JSON.stringify(r)); ok(r.sw <= 376, 'sideways scroll'); await shot(p, 'engine-screen-mobile'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await browser.close(); master.close(); appServer.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: SHOTS, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
