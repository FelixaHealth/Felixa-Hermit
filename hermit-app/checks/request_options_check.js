// Checks the options list on the three request forms (docs/REQUEST_OPTIONS_API.md, section 6): the in-app "Ask for access" step (hermit-app/index.html), the strict loader
// (hermit-app/loader/, built with make_site.sh --strict) and the website page (site/hermit/, built with site/build_site.sh), all against a tiny fake master (made-up data, in memory).
// The fake master answers config, options, request and the request poll. Price list, labels and items are made up here, not the owner's.
// Every form sends on its own button, with a line under the list that says what was chosen (no question stands in between); a refused or lost send is said and can be pressed again.
// Run: node hermit-app/checks/request_options_check.js     (one line per step and a JSON summary; exit code 1 if a step failed; ONLY=<text> runs the steps whose name has that text)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), cp = require('child_process');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..'), REPO = path.join(ROOT, '..');
const HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const SHOTS = process.env.REQUEST_OPTIONS_SHOTS || path.join(os.tmpdir(), 'hermit-request-options-shots');
fs.mkdirSync(SHOTS, { recursive: true });
const READER_WORDS = /claude login|claude\.ai|ollama|hermit engine|word rules|your reader/i;
const ITEMS = [
  { key: 'escalation', label: 'FEM', description: 'Follow how a conversation heats up.', kind: 'function', included: true, price_cents: null, period: null },
  { key: 'toxic', label: 'TEM', description: 'Mark toxic moments and High Risk messages.', kind: 'function', included: false, price_cents: 1500, period: 'month' },
  { key: 'deescalation', label: 'DEM', description: 'See what calms a conversation down.', kind: 'function', included: false, price_cents: 900, period: 'year' },
  { key: 'tension', label: '<img src=x onerror="window.__xss=1">Tension', description: 'A view of where tension builds.', kind: 'function', included: true, price_cents: 0, period: 'once' },
  { key: 'predictive', label: 'Predictive', description: 'A forecast of the next stretch of a chat.', kind: 'function', included: true, price_cents: null, period: null },
  { key: 'results', label: 'Insights and Recommendations', description: 'Summaries of what a chat showed.', kind: 'function', included: true, price_cents: null, period: null },
  { key: 'decipher', label: 'Deciphier', description: 'Mac app for downloading Messages.', kind: 'function', included: false, price_cents: 250, period: 'once' },
  { key: 'phantom', label: 'Felixa Phantom', description: 'Felixa Phantom monitors your community to keep people safe online.', kind: 'product', included: false, price_cents: 4900, period: 'month', parts: [
    { key: 'communityhealth', label: 'Community health', description: '', kind: 'part', included: true, price_cents: null, period: null },
    { key: 'vibecheck', label: 'Vibe check', description: '', kind: 'part', included: false, price_cents: 300, period: 'month' },
    { key: 'badges', label: '<svg onload="window.__xss=2">Badges', description: '', kind: 'part', included: true, price_cents: null, period: null },
    { key: 'alerts', label: 'Alerts', description: '', kind: 'part', included: true, price_cents: null, period: null },
  ] },
];
const PARTS = ITEMS[7].parts;
/* the list an older master still sends (before the short list): it has New analysis, which every form shows ticked and fixed and never sends */
const OLD_ITEMS = [
  { key: 'analysis', label: 'New analysis', description: 'Read a chat and see how it moves. Part of every plan.', included: true, price_cents: null, period: null },
  { key: 'upload', label: 'Upload chats and screenshots', description: 'Bring your own chats into Hermit.', included: true, price_cents: null, period: null },
  { key: 'live', label: 'Live (Radar, live sources)', description: 'Watch a conversation while it happens.', included: false, price_cents: 1500, period: 'month' },
  { key: 'predictive', label: 'Predictive forecast', description: 'A forecast of the next stretch of a chat.', included: false, price_cents: 900, period: 'year' },
  { key: 'tension', label: '<img src=x onerror="window.__xss=1">Tension layer', description: 'A view of where tension builds.', included: true, price_cents: 0, period: 'once' },
  { key: 'decipher', label: 'Deciphier', description: 'Plain-language reading of what a message means.', included: false, price_cents: 250, period: 'once' },
  { key: 'phantom', label: 'Felixa Phantom', description: 'Reads a group chat and follows how it moves: who gets targeted, where the tone turns and what tends to come next, so a team can step in early.', included: false, price_cents: 4900, period: 'month' },
];

/* ---------- the fake master ---------- */
/* fail: a status code to answer every request with ('drop' cuts the connection); delay: milliseconds to hold the answer to a request */
const M = { log: [], options: 'ok', n: 0, currency: 'USD', list: 'new', fail: null, delay: 0 };      // list: 'new' is the short list with the dropdown under Felixa Phantom, 'old' is the list of an older master   // currency: what the list says ('USD' by default, 'EUR' to prove the list's own currency is shown, null = none given: the page falls back to USD)
const master = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x'), origin = req.headers.origin || '';
  const cors = { 'Access-Control-Allow-Origin': /^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(origin) ? origin : 'null', 'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Cache-Control': 'no-store' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); return res.end(); }
  let raw = ''; req.on('data', c => raw += c); req.on('end', () => {
    let body = null; try { body = raw ? JSON.parse(raw) : null; } catch (e) { /* kept null */ }
    M.log.push({ method: req.method, path: u.pathname, body });
    const send = (code, obj) => { res.writeHead(code, { ...cors, 'Content-Type': 'application/json' }); res.end(JSON.stringify(obj)); };
    const route = u.pathname.startsWith('/api/license/') ? u.pathname.slice('/api/license/'.length) : null;
    if (route === 'config') return send(200, { enabled: true, self_signup: true, trial_days: 14, terms_note: '' });
    if (route === 'options') { if (M.options === 'down') { req.socket.destroy(); return; } if (M.options === '500') return send(500, { error: 'x' }); if (M.options === 'junk') return send(200, { items: 'no' }); const body = { items: M.list === 'old' ? OLD_ITEMS : ITEMS }; if (M.currency) body.currency = M.currency; return send(200, body); }
    if (route === 'request' && req.method === 'POST') {
      const answer = () => { if (M.fail === 'drop') { req.socket.destroy(); return; } if (M.fail) return send(M.fail, { error: 'x' }); send(201, { request_id: 'REQ-' + (++M.n), poll_secret: 'secret' + M.n }); };
      return M.delay ? setTimeout(answer, M.delay) : answer();
    }
    if (route && route.startsWith('request/')) return send(200, { status: 'pending' });
    send(404, { error: 'nope' });
  });
});
const requests = () => M.log.filter(r => r.path === '/api/license/request' && r.method === 'POST').map(r => r.body);

/* ---------- the three pages ---------- */
const csp = m => "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self' " + m + "; frame-src 'self' data: blob:; frame-ancestors 'none'";
let MASTER;
const MIME = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.png': 'image/png', '.webp': 'image/webp', '.webmanifest': 'application/manifest+json' };
const folderServer = dir => http.createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, 'http://x').pathname); if (p.endsWith('/')) p += 'index.html'; const f = path.join(dir, p);
  if (!f.startsWith(dir) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream' }); res.end(fs.readFileSync(f));
});
const appServer = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  if (u.pathname === '/api/contribute/config') { res.writeHead(404, { 'Content-Type': 'application/json' }); return res.end('{}'); }
  if (u.pathname === '/' || u.pathname === '/index.html') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': csp(MASTER) }); return res.end(HTML); }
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
let browser, APP, LOADER, SITE;
async function open(viewport) {
  M.fail = null; M.delay = 0;
  const ctx = await browser.newContext({ viewport: viewport || { width: 1280, height: 900 } }), page = await ctx.newPage();
  page.errors = []; page.ctx = ctx; page.on('pageerror', e => page.errors.push(String(e)));
  await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
  return page;
}
const shot = (p, name) => p.screenshot({ path: path.join(SHOTS, name + '.png') });

/* what each form says when a send fails */
const SAID_APP = { 429: /Too many requests/, 400: /did not accept these details/, 500: /error 500/, drop: /Cannot reach Felixa/ };
const SAID_SITE = { 429: /Too many requests/, 400: /not sent/, 500: /not sent/, drop: /Cannot reach the Felixa team/ };
/* the line under the list is what a person reads before pressing the button; then one press */
async function sendOn(f, p, wait) { const t = await p.locator(f.sum).textContent({ timeout: 1000 }).catch(() => ''); await f.btn(p).click(); await p.waitForTimeout(wait || 500); return t; }

/* one adapter per form, so every check runs on all three */
const forms = {
  app: {
    root: 'dialog#lc-setup', fs: 'dialog#lc-setup fieldset.lc-opts', row: 'label.lc-opt', price: '.lc-op', title: '.lc-ot b', sub: 'button.lc-subt', subp: '.lc-subp',
    sum: 'dialog#lc-setup .lc-osum', msg: 'dialog#lc-setup .cb-msg', ask: 'dialog#lc-setup .lc-ask', said: SAID_APP, btn: p => p.getByRole('button', { name: 'Send my request' }), name: p => p.getByLabel('Your name'),
    async go(p) { await p.goto(APP + '/?master=' + encodeURIComponent(MASTER)); await p.locator('dialog#lc-setup[open]').waitFor({ timeout: 10000 }); await p.getByRole('button', { name: /Ask for access/ }).click(); await p.getByLabel('Your name').waitFor(); await p.waitForTimeout(500); },
    async fill(p) { await p.getByLabel('Your name').fill('Eva Example'); await p.getByLabel('Your e-mail').fill('eva@example.org'); await p.getByLabel('Organisation').fill('Night Owls Gaming'); },
    async send(p) { return sendOn(this, p); },
  },
  loader: {
    root: 'main#box', fs: 'main#box fieldset.opts', row: 'label.opt', price: '.op', title: '.ot b', sub: 'button.optsubt', subp: '.optsubp',
    sum: '.osum', msg: '.msg', ask: '.ask', said: SAID_APP, btn: p => p.getByRole('button', { name: 'Send my request' }), name: p => p.getByLabel('Your name'),
    async go(p) { await p.goto(LOADER + '/'); await p.waitForSelector('button.big'); await p.getByRole('button', { name: /Ask for access/ }).click(); await p.getByLabel('Your name').waitFor(); await p.waitForTimeout(500); },
    async fill(p) { await p.getByLabel('Your name').fill('Eva Example'); await p.getByLabel('Your e-mail').fill('eva@example.org'); await p.getByLabel('Organisation').fill('Night Owls Gaming'); },
    async send(p) { return sendOn(this, p); },
  },
  site: {
    root: 'form#rq', fs: 'fieldset#opts', row: 'label.opt', price: '.op', title: '.ot b', sub: 'button.optsubt', subp: '.optsubp',
    sum: '#opt-sum', msg: '#rq-out', ask: '.ask', said: SAID_SITE, btn: p => p.locator('#f-go'), name: p => p.locator('#f-name'),
    async go(p) { await p.goto(SITE + '/hermit/'); await p.waitForTimeout(900); await p.locator('#globe').click(); await p.waitForTimeout(500);   /* the request form opens from the floating globe */ },
    async fill(p) { await p.fill('#f-name', 'Eva Example'); await p.fill('#f-mail', 'eva@example.org'); await p.fill('#f-org', 'Night Owls Gaming'); },
    async send(p) { return sendOn(this, p, 700); },
  },
};
const rowsOf = (p, f) => p.locator(f.fs + ' ' + f.row);
const exact = s => new RegExp('^' + s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '$');
const rowOf = (p, f, label) => p.locator(f.fs + ' ' + f.row).filter({ has: p.locator(f.title, { hasText: exact(label) }) });
const pick = async (p, f, label) => { await rowOf(p, f, label).locator('input').check(); };
const visible = (p, f) => p.evaluate(([fs, row, title]) => [...document.querySelectorAll(fs + ' ' + row)].filter(r => r.getClientRects().length).map(r => r.querySelector(title).textContent), [f.fs, f.row, f.title]);
const pn_checked = (p, f) => p.evaluate(([fs, row, title, sub]) => [...document.querySelectorAll(fs + ' ' + sub + ' + * ' + row)].filter(r => r.querySelector('input').checked).map(r => r.querySelector(title).textContent), [f.fs, f.row, f.title, f.sub]);
const toggle = (p, f) => p.locator(f.fs + ' ' + f.sub), panel = (p, f) => p.locator(f.fs + ' ' + f.subp);
const openDrop = async (p, f) => { if ((await toggle(p, f).getAttribute('aria-expanded')) !== 'true') await toggle(p, f).click(); await panel(p, f).waitFor({ state: 'visible' }); };
const texts = (p, f) => p.evaluate(([fs, row, price, title]) => [...document.querySelectorAll(fs + ' ' + row)].map(r => ({ t: r.querySelector(title).textContent, p: r.querySelector(price).textContent, checked: r.querySelector('input').checked, disabled: r.querySelector('input').disabled })), [f.fs, f.row, f.price, f.title]);

(async () => {
  MASTER = 'http://127.0.0.1:' + await listen(master);
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'hermit-reqopt-'));
  const loaderDir = path.join(tmp, 'loader'), siteDir = path.join(tmp, 'site');
  cp.execFileSync('bash', [path.join(ROOT, 'make_site.sh'), '--strict', loaderDir], { env: Object.assign({}, process.env, { HERMIT_MASTER_URL: MASTER }), stdio: 'pipe' });
  cp.execFileSync('bash', [path.join(REPO, 'site', 'build_site.sh'), '--master', MASTER, siteDir], { stdio: 'pipe' });
  APP = 'http://127.0.0.1:' + await listen(appServer); LOADER = 'http://127.0.0.1:' + await listen(folderServer(loaderDir)); SITE = 'http://127.0.0.1:' + await listen(folderServer(siteDir));
  browser = await chromium.launch();

  for (const [name, f] of Object.entries(forms)) {
    await step(name + ': the list shows every item with the owner\'s price, "Included" for no price or zero, nothing ticked, and the parts of Felixa Phantom in a closed dropdown under it', async () => {
      M.options = 'ok'; M.list = 'new'; const p = await open(); await f.go(p);
      const r = await texts(p, f); eq(r.map(x => x.t), ITEMS.map(i => i.label).concat(PARTS.map(i => i.label)), name + ' rows');
      eq(r.map(x => x.p), ['Included', '$15.00 per month', '$9.00 per year', 'Included', 'Included', 'Included', '$2.50 one time', '$49.00 per month', 'Included', '$3.00 per month', 'Included', 'Included'], 'prices');
      ok(r.every(x => !x.checked && !x.disabled), 'something is ticked or fixed at the start: ' + JSON.stringify(r.filter(x => x.checked || x.disabled)));
      eq(await visible(p, f), ITEMS.map(i => i.label), 'the rows in sight: the parts wait in the closed dropdown');
      ok(await p.locator(f.fs + ' legend').textContent() === 'What would you like to use?', 'legend'); ok(/The price shown is for the option on its own\. We confirm everything before you pay\./.test(await p.locator(f.fs).textContent()), 'note');
      const all = await p.locator(f.fs).textContent(); ok(all.includes('Mac app for downloading Messages.') && all.includes('Felixa Phantom monitors your community to keep people safe online.'), 'descriptions');
      for (const gone of ['New analysis', 'Upload chats', 'Live (Radar', 'Stage chart', 'Pattern Map', 'Felixa Chat', 'Toxic (TEM)', 'Predictive forecast']) ok(!all.includes(gone), 'an old row is still listed: ' + gone);
      eq(await p.evaluate(() => window.__xss), undefined, 'markup in a label ran'); ok(all.includes('<img src=x onerror=') && all.includes('<svg onload='), 'label markup is not shown as text');
      await shot(p, name + '-options-1280'); eq(p.errors, [], 'page errors'); await p.ctx.close();
    });

    await step(name + ': the list\'s own currency is shown (EUR), and with no currency in the answer the page shows USD', async () => {
      M.currency = 'EUR'; let p = await open(); await f.go(p); eq((await texts(p, f)).map(x => x.p).slice(1, 3), ['15.00 EUR per month', '9.00 EUR per year']); await p.ctx.close();
      M.currency = null; p = await open(); await f.go(p); eq((await texts(p, f)).map(x => x.p).slice(1, 3), ['$15.00 per month', '$9.00 per year']); await p.ctx.close(); M.currency = 'USD';
    });

    await step(name + ': a choice goes in `options` with the product row and its parts, and the line under the list names the parts inside the row', async () => {
      M.options = 'ok'; M.list = 'new'; const p = await open(); await f.go(p); await f.fill(p); await pick(p, f, 'FEM'); await pick(p, f, 'Felixa Phantom'); await openDrop(p, f); await pick(p, f, 'Vibe check'); await pick(p, f, 'Alerts'); const before = requests().length;
      const t = await f.send(p); ok(/FEM, Felixa Phantom \(Vibe check, Alerts\)/.test(t), 'the line under the list does not name the choice: ' + t);
      const rq = requests(); eq(rq.length, before + 1, 'no request sent'); eq(rq[rq.length - 1].options, ['escalation', 'phantom', 'vibecheck', 'alerts']); eq(rq[rq.length - 1].org_name, 'Night Owls Gaming'); eq(p.errors, [], 'page errors'); await p.ctx.close();
    });

    await step(name + ': a part alone sends its product row with it; a row without parts sends only itself', async () => {
      M.options = 'ok'; M.list = 'new'; let p = await open(); await f.go(p); await f.fill(p); await openDrop(p, f); await pick(p, f, PARTS[2].label); let before = requests().length; let t = await f.send(p);      // the made-up label of this part is markup: it is picked and read as text
      ok(t.includes('Felixa Phantom (' + PARTS[2].label + ')'), 'the line under the list: ' + t); let rq = requests(); eq(rq.length, before + 1); eq(rq[rq.length - 1].options, ['phantom', 'badges']); await p.ctx.close();
      p = await open(); await f.go(p); await f.fill(p); await pick(p, f, 'DEM'); await pick(p, f, 'Deciphier'); before = requests().length; t = await f.send(p); ok(/DEM, Deciphier/.test(t) && !/Phantom/.test(t), 'the line under the list: ' + t);
      rq = requests(); eq(rq.length, before + 1); eq(rq[rq.length - 1].options, ['deescalation', 'decipher']); eq(p.errors, [], 'page errors'); await p.ctx.close();
    });

    await step(name + ': the dropdown under Felixa Phantom: closed at first, opens and closes with the button (mouse and keyboard), says so in aria-expanded, parts are real tick boxes', async () => {
      M.options = 'ok'; M.list = 'new'; const p = await open(); await f.go(p); const tg = toggle(p, f), pn = panel(p, f);
      eq(await tg.count(), 1, 'one dropdown'); eq((await tg.textContent()).trim(), 'Pick what you want from Felixa Phantom'); eq(await tg.getAttribute('aria-expanded'), 'false'); ok(!(await pn.isVisible()), 'open at the start');
      eq(await tg.getAttribute('aria-controls'), await pn.getAttribute('id'), 'aria-controls'); eq(await pn.getAttribute('role'), 'group'); ok(/Felixa Phantom/.test(await pn.getAttribute('aria-label')), 'the group has no name');
      await tg.click(); ok(await pn.isVisible(), 'a click did not open it'); eq(await tg.getAttribute('aria-expanded'), 'true');
      eq(await pn.locator(f.row + ' ' + f.title).allTextContents(), PARTS.map(x => x.label), 'parts'); eq(await pn.locator(f.row + ' ' + f.price).allTextContents(), ['Included', '$3.00 per month', 'Included', 'Included'], 'part prices');
      eq(await pn.locator(f.row + ' small').count(), 0, 'a part with no description shows an empty line');
      eq(await p.evaluate(([sel]) => [...document.querySelectorAll(sel + ' label')].every(l => l.control && l.control.type === 'checkbox'), [f.fs + ' ' + f.subp]), true, 'a part is not a real label with a tick box');
      await tg.click(); ok(!(await pn.isVisible()), 'a click did not close it'); eq(await tg.getAttribute('aria-expanded'), 'false');
      await tg.focus(); await p.keyboard.press('Enter'); ok(await pn.isVisible(), 'Enter did not open it'); await p.keyboard.press('Space'); ok(!(await pn.isVisible()), 'Space did not close it');
      eq(await p.evaluate(() => window.__xss), undefined, 'markup in a part label ran'); eq(p.errors, [], 'page errors'); await p.ctx.close();
    });

    await step(name + ': ticking a part ticks Felixa Phantom, ticking Felixa Phantom opens the dropdown, clearing it clears the parts and closes it; the button counts the parts', async () => {
      M.options = 'ok'; M.list = 'new'; const p = await open(); await f.go(p); const ph = rowOf(p, f, 'Felixa Phantom').locator('input'), tg = toggle(p, f), pn = panel(p, f), label = async () => (await tg.textContent()).trim();
      await ph.check(); ok(await pn.isVisible(), 'ticking Felixa Phantom did not open the dropdown'); eq(await pn.locator('input:checked').count(), 0, 'a part is ticked by itself');
      await ph.uncheck(); ok(!(await pn.isVisible()), 'clearing Felixa Phantom did not close the dropdown');
      await tg.click(); await pick(p, f, 'Vibe check'); ok(await ph.isChecked(), 'a part did not tick Felixa Phantom'); eq(await label(), 'Pick what you want from Felixa Phantom (1)');
      await pick(p, f, 'Alerts'); eq(await label(), 'Pick what you want from Felixa Phantom (2)');
      await rowOf(p, f, 'Alerts').locator('input').uncheck(); ok(await ph.isChecked(), 'clearing one part cleared Felixa Phantom'); eq(await label(), 'Pick what you want from Felixa Phantom (1)');
      await ph.uncheck(); eq(await pn.locator('input:checked').count(), 0, 'parts stayed ticked after Felixa Phantom was cleared'); ok(!(await pn.isVisible()), 'the dropdown stayed open'); eq(await label(), 'Pick what you want from Felixa Phantom');
      await ph.check(); await f.fill(p); const before = requests().length; await f.send(p); const rq = requests(); eq(rq[rq.length - 1].options, ['phantom'], 'a cleared part was still sent'); eq(rq.length, before + 1);
      eq(p.errors, [], 'page errors'); await p.ctx.close();
    });

    await step(name + ': keyboard only: Tab goes from the Felixa Phantom box to the dropdown button and into its parts', async () => {
      M.options = 'ok'; M.list = 'new'; const p = await open(); await f.go(p); const ph = rowOf(p, f, 'Felixa Phantom').locator('input'); await ph.focus();
      await p.keyboard.press('Tab'); eq(await p.evaluate(() => document.activeElement.getAttribute('aria-controls') ? 'toggle' : document.activeElement.tagName), 'toggle', 'Tab from the product box does not reach the button');
      await p.keyboard.press('Enter'); await p.keyboard.press('Tab'); await p.keyboard.press('Space'); ok(await ph.isChecked(), 'Space on the first part did not tick it and its product');
      eq(await pn_checked(p, f), ['Community health'], 'the first part is ticked'); eq(p.errors, [], 'page errors'); await p.ctx.close();
    });

    await step(name + ': a list from an older master still works: New analysis ticked and fixed and never sent, no dropdown', async () => {
      M.options = 'ok'; M.list = 'old'; const p = await open(); await f.go(p); await f.fill(p); const r = await texts(p, f);
      eq(r.map(x => x.t), OLD_ITEMS.map(i => i.label), 'rows'); eq(r.map(x => x.p), ['Part of every plan', 'Included', '$15.00 per month', '$9.00 per year', 'Included', '$2.50 one time', '$49.00 per month'], 'prices');
      eq(r.map(x => x.checked), [true, false, false, false, false, false, false], 'ticked'); eq(r.map(x => x.disabled), [true, false, false, false, false, false, false], 'disabled'); eq(await toggle(p, f).count(), 0, 'a dropdown without parts');
      await pick(p, f, 'Live (Radar, live sources)'); await pick(p, f, 'Felixa Phantom'); const before = requests().length; const t = await f.send(p);
      ok(/Live \(Radar, live sources\), Felixa Phantom/.test(t), 'the line under the list does not name the choice: ' + t); const rq = requests(); eq(rq.length, before + 1); eq(rq[rq.length - 1].options, ['live', 'phantom']);
      eq(p.errors, [], 'page errors'); M.list = 'new'; await p.ctx.close();
    });

    await step(name + ': no choice means no `options` key at all', async () => {
      M.options = 'ok'; const p = await open(); await f.go(p); await f.fill(p); const before = requests().length; await f.send(p);
      const rq = requests(); eq(rq.length, before + 1); ok(!('options' in rq[rq.length - 1]), 'options present: ' + JSON.stringify(rq[rq.length - 1])); await p.ctx.close();
    });

    for (const mode of ['500', 'down', 'junk']) await step(name + ': options call fails (' + mode + '): the form still works, no list, request goes without options', async () => {
      M.options = mode; const p = await open(); await f.go(p); await f.fill(p);
      eq(await p.locator(f.fs + ' ' + f.row).count(), 0, 'rows without a list'); ok(!(await p.locator(f.fs).isVisible()), 'an empty group is shown');
      const before = requests().length; await f.send(p); const rq = requests(); eq(rq.length, before + 1); ok(!('options' in rq[rq.length - 1])); eq(p.errors, [], 'page errors'); M.options = 'ok'; await p.ctx.close();
    });

    await step(name + ': phone width (375 px): rows and the open dropdown fit, no sideways scroll, targets are tall enough, keyboard works (Tab to a box, Space ticks it)', async () => {
      M.options = 'ok'; M.list = 'new'; const p = await open({ width: 375, height: 760 }); await f.go(p);
      const fit = async (n, what) => {
        const m = await p.evaluate(([fs, row, sub]) => { const rows = [...document.querySelectorAll(fs + ' ' + row)].filter(r => r.getClientRects().length), b = document.querySelector(fs).getBoundingClientRect(), tg = document.querySelector(fs + ' ' + sub).getBoundingClientRect();
          return { n: rows.length, sw: document.documentElement.scrollWidth, left: b.left, right: b.right, minH: Math.min.apply(null, rows.map(r => r.getBoundingClientRect().height)), toggleH: tg.height, toggleRight: tg.right, over: rows.filter(r => r.scrollWidth > r.clientWidth + 1).length }; }, [f.fs, f.row, f.sub]);
        eq(m.n, n, what + ': rows in sight'); ok(m.sw <= 376, what + ': sideways scroll ' + JSON.stringify(m)); ok(m.left >= 0 && m.right <= 375.5, what + ': group wider than the screen ' + JSON.stringify(m)); ok(m.toggleRight <= 375.5, what + ': the dropdown button runs off the screen');
        ok(m.minH >= 44, what + ': a row is under 44 px: ' + m.minH); ok(m.toggleH >= 44, what + ': the dropdown button is under 44 px: ' + m.toggleH); eq(m.over, 0, what + ': a row overflows');
      };
      await fit(8, 'closed'); await openDrop(p, f); await fit(12, 'open');
      for (const w of [375, 390, 430]) {          // every row looks the same: box left of the text, level with its title; the price under the description, aligned with the text
        await p.setViewportSize({ width: w, height: 760 }); await p.waitForTimeout(150);
        const g = await p.evaluate(([fs, row, price, title]) => [...document.querySelectorAll(fs + ' ' + row)].filter(r => r.getClientRects().length).map(r => { const c = r.querySelector('input').getBoundingClientRect(), t = r.querySelector(title).getBoundingClientRect(), q = r.querySelector(price).getBoundingClientRect(); return { dTop: Math.abs(c.top - t.top), boxLeftOfText: c.right <= t.left + 0.5, priceLeft: Math.abs(q.left - t.left), priceBelow: q.top >= t.bottom - 1 }; }), [f.fs, f.row, f.price, f.title]);
        ok(g.length === 12, 'rows: ' + g.length); g.forEach((x, i) => { ok(x.dTop <= 6, w + ' px row ' + i + ': the box is ' + x.dTop + ' px from the title top'); ok(x.boxLeftOfText, w + ' px row ' + i + ': the box is not left of the text'); ok(x.priceBelow && x.priceLeft <= 2, w + ' px row ' + i + ': the price is not under the text, aligned with it ' + JSON.stringify(x)); });
      }
      await p.setViewportSize({ width: 375, height: 760 }); await p.waitForTimeout(150);
      const box = rowsOf(p, f).nth(2).locator('input'); await box.focus(); await p.keyboard.press('Space'); ok(await box.isChecked(), 'Space did not tick'); await p.keyboard.press('Space'); ok(!(await box.isChecked()), 'Space did not untick');
      eq(await p.evaluate(fs => document.querySelectorAll(fs + ' input[type=checkbox]').length, f.fs), 12, 'checkboxes'); eq(await p.evaluate(fs => !!document.querySelector(fs).closest('form,dialog,main'), f.fs), true);
      eq(await p.evaluate(fs => [...document.querySelectorAll(fs + ' label')].every(l => l.control && l.control.type === 'checkbox'), f.fs), true, 'a row is not a real label');
      await pick(p, f, 'Vibe check'); await pick(p, f, 'FEM'); await rowOf(p, f, 'Vibe check').scrollIntoViewIfNeeded(); await shot(p, name + '-options-375-dropdown-open'); eq(p.errors, [], 'page errors'); await p.ctx.close();
    });

    await step(name + ': the line under the list says what was chosen, the parts inside Felixa Phantom, and follows every change; no question box stands between the button and the send', async () => {
      M.options = 'ok'; M.list = 'new'; const p = await open(); await f.go(p); const line = () => p.locator(f.sum).textContent();
      eq(await p.locator(f.sum).count(), 1, 'the line is missing'); eq(await line(), '', 'the line says something before anything is ticked');
      await pick(p, f, 'Felixa Phantom'); await pick(p, f, 'Predictive'); eq(await line(), 'You chose: Predictive, Felixa Phantom.');
      await pick(p, f, 'Alerts'); await pick(p, f, 'Community health'); eq(await line(), 'You chose: Predictive, Felixa Phantom (Community health, Alerts).');
      await rowOf(p, f, 'Alerts').locator('input').uncheck(); eq(await line(), 'You chose: Predictive, Felixa Phantom (Community health).', 'clearing one part');
      await rowOf(p, f, 'Felixa Phantom').locator('input').uncheck(); eq(await line(), 'You chose: Predictive.', 'clearing Felixa Phantom clears its parts from the line');
      await rowOf(p, f, 'Predictive').locator('input').uncheck(); eq(await line(), '', 'the line stays after the last tick is cleared');
      await pick(p, f, 'Felixa Phantom'); await pick(p, f, 'Vibe check'); await f.fill(p); await f.btn(p).scrollIntoViewIfNeeded(); await shot(p, name + '-options-1280-summary'); const before = requests().length;
      eq(await p.locator(f.ask).count(), 0, 'a question box stands before the button'); await f.btn(p).click(); eq(await p.locator(f.ask).count(), 0, 'a question box came up after the press'); await p.waitForTimeout(700);
      const rq = requests(); eq(rq.length, before + 1, 'the press did not send'); eq(rq[rq.length - 1].options, ['phantom', 'vibecheck']); eq(p.errors, [], 'page errors'); await p.ctx.close();
    });

    await step(name + ': one press sends one request and the button waits while it sends; a refused or lost send says so, keeps what was typed, and the button works again', async () => {
      M.options = 'ok'; M.list = 'new'; const p = await open(); await f.go(p); await f.fill(p); await pick(p, f, 'FEM');
      for (const fail of [429, 400, 500, 'drop']) {
        M.fail = fail; const before = requests().length; await f.btn(p).click(); await p.waitForTimeout(600); const said = await p.locator(f.msg).textContent();
        const sent = requests().length - before; ok(fail === 'drop' ? sent >= 1 && sent <= 2 : sent === 1, fail + ': one press sent ' + sent + ' requests');      // on a cut connection the browser itself may repeat a request once
        ok(f.said[fail].test(said), fail + ': the message reads "' + said + '"');
        ok(await f.btn(p).isEnabled(), fail + ': the button stayed switched off'); eq(await f.name(p).inputValue(), 'Eva Example', fail + ': what was typed is gone'); ok(await rowOf(p, f, 'FEM').locator('input').isChecked(), fail + ': the tick is gone');
      }
      M.fail = null; M.delay = 700; const before = requests().length; await f.btn(p).click(); await p.waitForTimeout(150);
      ok(await f.btn(p).isDisabled(), 'the button did not wait while sending'); const bb = await f.btn(p).boundingBox(); await p.mouse.click(bb.x + bb.width / 2, bb.y + bb.height / 2); await p.waitForTimeout(1300);
      const rq = requests(); eq(rq.length, before + 1, 'a second press sent a second request'); eq(rq[rq.length - 1].options, ['escalation']); eq(p.errors, [], 'page errors'); await p.ctx.close();
    });

    await step(name + ': the form names no reader', async () => {
      M.options = 'ok'; const p = await open(); await f.go(p); const t = await p.locator(f.root).innerText(); ok(!READER_WORDS.test(t), 'a reader is named: ' + t.match(READER_WORDS)); await p.ctx.close();
    });
  }

  await browser.close(); master.close(); appServer.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: SHOTS, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
