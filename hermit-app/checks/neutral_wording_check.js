// Walks the screens a customer can see, with each reader key the master can assign (claude_login, engine, engine_claude, and a master that sends none), and fails if any visible text names or implies the reader
// (docs/REQUEST_OPTIONS_API.md, rule 1 and section 7). Uses a tiny fake master (made-up data, in memory) and checks/mock_claude.js for the built-in reader.
// The fake master answers config, signup, status and use; its status carries `engine` (claude_login | engine | engine_claude), or no `engine` at all (an old master).
// The built-in Claude reader is stood in for by checks/mock_claude.js (made-up answers). The page server can also stand in for an engine (/api/options, /api/upload).
// Run: node hermit-app/checks/engine_gate_check.js     (one line per step and a JSON summary; exit code 1 if a step failed; ONLY=<text> runs the steps whose name has that text)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), crypto = require('crypto');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const MOCK = fs.readFileSync(path.join(__dirname, 'mock_claude.js'), 'utf8');
const SAMPLE = path.join(ROOT, 'demo', 'sample_chat.txt');
const SHOTS = process.env.NEUTRAL_WORDING_SHOTS || path.join(os.tmpdir(), 'hermit-neutral-wording-shots');
fs.mkdirSync(SHOTS, { recursive: true });


/* ---------- the fake master ---------- */
const DAY = 86400, M = { orgs: {}, tokens: {}, log: [], down: false, n: 0 };
const nowS = () => Math.floor(Date.now() / 1000);
function newOrg(name, engine) { const o = { id: 'org-' + (++M.n), name, engine, trial_ends: nowS() + 14 * DAY, uses: 0 }; M.orgs[o.id] = o; return o; }
function newToken(o) { const t = crypto.randomBytes(32).toString('base64url'); M.tokens[t] = o.id; return t; }
function statusOf(o) {
  return Object.assign({ org_id: o.id, org_name: o.name, state: o.locked ? 'locked' : 'trial', reason: o.locked ? 'trial_ended' : null, trial_ends: o.trial_ends, paid_until: null, limits: { week: 10, month: 30, year: 200 }, used: { week: o.uses, month: o.uses, year: o.uses }, remaining: { week: 10 - o.uses, month: 30 - o.uses, year: 200 - o.uses },
    message: o.locked ? 'Your trial has ended.' : 'Free trial.', server_time: nowS(), check_again_s: 3600 }, o.engine === undefined ? {} : { engine: o.engine });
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


const MSG = 'Reading chats is not available in this copy of Hermit. Open Hermit from the link in your approval e-mail, or contact us if you need help.';
const READER_WORDS = /claude|anthropic|ollama|\bengine\b|\blogin\b|word rules|second reader|\bmac\b|run\.sh|terminal/i;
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
async function open(engine, opts = {}) {            // a device that already belongs to an organisation whose reader is `engine` (undefined = a master that sends none, null = no organisation)
  const ctx = await browser.newContext({ viewport: opts.viewport || { width: 1440, height: 900 } }), page = await ctx.newPage();
  page.errors = []; page.ctx = ctx; page.on('pageerror', e => page.errors.push(String(e)));
  await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
  if (opts.mock !== false) await page.addInitScript(MOCK);
  if (engine !== null) {
    const o = newOrg('Night Owls', engine), token = newToken(o);
    await page.addInitScript(([master, tk, id]) => { try { if (!localStorage.getItem('hermit.license')) localStorage.setItem('hermit.license', JSON.stringify({ master, org_id: id, token: tk })); } catch (e) { /* none */ } }, [MASTER, token, o.id]);
    page.org = o;
  }
  return page;
}
const gom = async (p, withMaster = true) => { await p.goto(APP + (withMaster ? '/?master=' + encodeURIComponent(MASTER) : '/')); await p.waitForTimeout(1500); };
const SAMPLE_TXT = SAMPLE;
const seen = [];                                           // every piece of visible text that was checked, for the summary
function clean(where, text) { const t = String(text || '').replace(/\s+/g, ' '); seen.push(where); const m = t.match(READER_WORDS); ok(!m, where + ' names or implies a reader ("' + (m && m[0]) + '"): ' + t.slice(Math.max(0, (m ? m.index : 0) - 60), (m ? m.index : 0) + 80)); }
async function visibleDialogs(p) { return p.evaluate(() => [...document.querySelectorAll('dialog[open]')].map(d => ({ id: d.id, text: d.innerText }))); }
async function openSettings(p) { await p.click('#sbf-set'); await p.getByRole('menuitem', { name: 'Licence' }).click(); await p.locator('dialog#lc-set[open]').waitFor(); }
async function analyse(p) { await p.evaluate(() => show('pmap')); await p.waitForTimeout(300); await p.setInputFiles('#pm-file', [SAMPLE_TXT]); await p.waitForTimeout(3500); }

(async () => {
  MASTER = 'http://127.0.0.1:' + await listen(master); APP = 'http://127.0.0.1:' + await listen(appServer);
  browser = await chromium.launch();

  for (const key of ['claude_login', 'engine', 'engine_claude', undefined]) {
    await step('reader ' + (key === undefined ? '(none sent)' : key) + ': Settings, the help dialog, the plan message, the Teach panel, the Usage page, the analysis messages and the result source line name no reader', async () => {
      const p = await open(key); await gom(p);
      await openSettings(p); clean('Settings', await p.locator('dialog#lc-set').innerText()); await p.keyboard.press('Escape'); await p.waitForTimeout(200);
      await p.evaluate(() => window.__engineHelp()); await p.waitForTimeout(200);
      const eng = (await visibleDialogs(p)).find(d => d.id === 'eng-d'); ok(eng, 'the help dialog did not open'); clean('help dialog', eng.text); ok(eng.text.includes(MSG), 'the help dialog does not carry the one neutral text: ' + eng.text);
      ok(/Close/.test(eng.text), 'no Close button'); await p.keyboard.press('Escape'); await p.waitForTimeout(200);
      const plan = await p.evaluate(() => window.__planMsg()); if (key === 'engine') eq(plan, MSG, 'plan message'); else eq(plan, '', 'plan message');
      clean('plan message', plan);
      clean('Teach panel', await p.evaluate(() => document.getElementById('pm-teach').textContent));
      eq(await p.evaluate(() => { const g = document.querySelector('#usage .grid.g2'); return getComputedStyle(g).display; }), 'none', 'the Usage page still lists models and prices');
      await analyse(p); clean('Pattern Map source line', await p.evaluate(() => document.getElementById('pm-src').textContent));
      for (const d of await visibleDialogs(p)) clean('dialog ' + d.id, d.text);
      clean('Overview source line', await p.evaluate(() => [document.getElementById('ov-src'), document.getElementById('ov-eng-s'), document.getElementById('ov-demo')].map(e => e ? e.textContent : '').join(' ')).then(t => t.replace(/the same engine result|from that result/g, '')));
      eq(p.errors, [], 'page errors'); await p.ctx.close();
    });
  }

  await step('a locked organisation and a device with no organisation yet: the locked screen and every set-up window name no reader', async () => {
    const p = await open('claude_login'); await gom(p); p.org.locked = true; await p.evaluate(() => window.HermitLicense.check()); await p.waitForTimeout(800);
    for (const d of await visibleDialogs(p)) clean('locked dialog ' + d.id, d.text); await p.ctx.close();
    const q = await open(null, { mock: false }); await gom(q); await q.locator('dialog#lc-setup[open]').waitFor({ timeout: 10000 });
    clean('set-up: choose', await q.locator('dialog#lc-setup').innerText());
    for (const b of [/Start a free trial/, /I have a code/, /Ask for access/]) { await q.getByRole('button', { name: b }).click(); await q.waitForTimeout(500); clean('set-up window ' + b, await q.locator('dialog#lc-setup').innerText()); await q.getByRole('button', { name: 'Back', exact: true }).click(); await q.waitForTimeout(300); }
    eq(q.errors, [], 'page errors'); await q.ctx.close();
  });

  await step('a copy that has no reader at all (no Claude, no engine, a master that sends none): the message and the help dialog are the one neutral text', async () => {
    const p = await open(undefined, { mock: false }); await gom(p); await analyse(p);
    const t = await p.evaluate(() => document.getElementById('pm-src').textContent + ' ' + [...document.querySelectorAll('dialog[open]')].map(d => d.innerText).join(' '));
    clean('no-reader message', t); ok(t.includes(MSG), 'the neutral text is not shown: ' + t.slice(0, 300)); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('the wizard Run step on a copy with no reader shows the same neutral text', async () => {
    const p = await open(undefined, { mock: false }); await gom(p);
    await p.locator('#sbar button', { hasText: '+' }).nth(1).click(); await p.waitForTimeout(700);
    await p.locator('button:visible', { hasText: 'Uploaded' }).first().click(); await p.waitForTimeout(1200);
    await p.locator('#nf-go').click({ timeout: 8000 }).catch(() => {}); await p.waitForTimeout(1200);
    const t = await p.evaluate(() => document.body.innerText); const dlg = (await visibleDialogs(p)).map(d => d.text).join(' ');
    clean('wizard Run step', t.includes('Reading chats is not available') ? (dlg + ' ' + t.slice(t.indexOf('Reading chats is not available'), t.indexOf('Reading chats is not available') + 200)) : dlg); await p.ctx.close();
  });

  await browser.close(); master.close(); appServer.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, checkedTexts: seen.length, failed: failed.length, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
