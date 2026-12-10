// Checks the options list on the three request forms (docs/REQUEST_OPTIONS_API.md, section 6): the in-app "Ask for access" step (hermit-app/index.html), the strict loader
// (hermit-app/loader/, built with make_site.sh --strict) and the website page (site/hermit/, built with site/build_site.sh), all against a tiny fake master (made-up data, in memory).
// The fake master answers config, options, request and the request poll. Price list, labels and items are made up here, not the owner's.
// Run: node hermit-app/checks/request_options_check.js     (one line per step and a JSON summary; exit code 1 if a step failed; ONLY=<text> runs the steps whose name has that text)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), cp = require('child_process');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..'), REPO = path.join(ROOT, '..');
const HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const SHOTS = process.env.REQUEST_OPTIONS_SHOTS || path.join(os.tmpdir(), 'hermit-request-options-shots');
fs.mkdirSync(SHOTS, { recursive: true });
const READER_WORDS = /claude login|claude\.ai|ollama|hermit engine|word rules|your reader/i;
const ITEMS = [
  { key: 'analysis', label: 'New analysis', description: 'Read a chat and see how it moves. Part of every plan.', included: true, price_cents: null, period: null },
  { key: 'upload', label: 'Upload chats and screenshots', description: 'Bring your own chats into Hermit.', included: true, price_cents: null, period: null },
  { key: 'live', label: 'Live (Radar, live sources)', description: 'Watch a conversation while it happens.', included: false, price_cents: 1500, period: 'month' },
  { key: 'predictive', label: 'Predictive forecast', description: 'A forecast of the next stretch of a chat.', included: false, price_cents: 900, period: 'year' },
  { key: 'tension', label: '<img src=x onerror="window.__xss=1">Tension layer', description: 'A view of where tension builds.', included: true, price_cents: 0, period: 'once' },
  { key: 'decipher', label: 'Deciphier', description: 'Plain-language reading of what a message means.', included: false, price_cents: 250, period: 'once' },
  { key: 'phantom', label: 'Felixa Phantom', description: 'Reads a group chat and follows how it moves: who gets targeted, where the tone turns and what tends to come next, so a team can step in early.', included: false, price_cents: 4900, period: 'month' },
];

/* ---------- the fake master ---------- */
const M = { log: [], options: 'ok', n: 0, currency: 'USD' };   // currency: what the list says ('USD' by default, 'EUR' to prove the list's own currency is shown, null = none given: the page falls back to USD)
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
    if (route === 'options') { if (M.options === 'down') { req.socket.destroy(); return; } if (M.options === '500') return send(500, { error: 'x' }); if (M.options === 'junk') return send(200, { items: 'no' }); const body = { items: ITEMS }; if (M.currency) body.currency = M.currency; return send(200, body); }
    if (route === 'request' && req.method === 'POST') return send(201, { request_id: 'REQ-' + (++M.n), poll_secret: 'secret' + M.n });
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
  const ctx = await browser.newContext({ viewport: viewport || { width: 1280, height: 900 } }), page = await ctx.newPage();
  page.errors = []; page.ctx = ctx; page.on('pageerror', e => page.errors.push(String(e)));
  await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
  return page;
}
const shot = (p, name) => p.screenshot({ path: path.join(SHOTS, name + '.png') });

/* one adapter per form, so every check runs on all three */
const forms = {
  app: {
    root: 'dialog#lc-setup', fs: 'dialog#lc-setup fieldset.lc-opts', row: 'label.lc-opt', price: '.lc-op', title: '.lc-ot b',
    async go(p) { await p.goto(APP + '/?master=' + encodeURIComponent(MASTER)); await p.locator('dialog#lc-setup[open]').waitFor({ timeout: 10000 }); await p.getByRole('button', { name: /Ask for access/ }).click(); await p.getByLabel('Your name').waitFor(); await p.waitForTimeout(500); },
    async fill(p) { await p.getByLabel('Your name').fill('Eva Example'); await p.getByLabel('Your e-mail').fill('eva@example.org'); await p.getByLabel('Organisation').fill('Night Owls Gaming'); },
    async send(p) { await p.getByRole('button', { name: 'Continue' }).click(); const t = await p.locator('dialog#lc-setup .lc-ask').textContent(); await p.getByRole('button', { name: 'Yes, send it' }).click(); await p.waitForTimeout(500); return t; },
  },
  loader: {
    root: 'main#box', fs: 'main#box fieldset.opts', row: 'label.opt', price: '.op', title: '.ot b',
    async go(p) { await p.goto(LOADER + '/'); await p.waitForSelector('button.big'); await p.getByRole('button', { name: /Ask for access/ }).click(); await p.getByLabel('Your name').waitFor(); await p.waitForTimeout(500); },
    async fill(p) { await p.getByLabel('Your name').fill('Eva Example'); await p.getByLabel('Your e-mail').fill('eva@example.org'); await p.getByLabel('Organisation').fill('Night Owls Gaming'); },
    async send(p) { await p.getByRole('button', { name: 'Continue' }).click(); const t = await p.locator('.ask').textContent(); await p.getByRole('button', { name: 'Yes, send it' }).click(); await p.waitForTimeout(500); return t; },
  },
  site: {
    root: 'form#rq', fs: 'fieldset#opts', row: 'label.opt', price: '.op', title: '.ot b',
    async go(p) { await p.goto(SITE + '/hermit/'); await p.waitForTimeout(900); await p.locator('#globe').click(); await p.waitForTimeout(500);   /* the request form opens from the floating globe */ },
    async fill(p) { await p.fill('#f-name', 'Eva Example'); await p.fill('#f-mail', 'eva@example.org'); await p.fill('#f-org', 'Night Owls Gaming'); },
    async send(p) { const t = await p.locator('#opt-sum').textContent().catch(() => ''); await p.click('#f-go'); await p.waitForTimeout(700); return t; },
  },
};
const rowsOf = (p, f) => p.locator(f.fs + ' ' + f.row);
const pick = async (p, f, label) => { await p.locator(f.fs + ' ' + f.row, { hasText: label }).locator('input').check(); };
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
    await step(name + ': the list shows every item with the owner\'s price, "Included" for no price or zero, analysis ticked and fixed, nothing else ticked', async () => {
      M.options = 'ok'; const p = await open(); await f.go(p);
      const r = await texts(p, f); eq(r.map(x => x.t), ITEMS.map(i => i.label), name + ' rows');
      eq(r.map(x => x.p), ['Part of every plan', 'Included', '$15.00 per month', '$9.00 per year', 'Included', '$2.50 one time', '$49.00 per month'], 'prices');
      eq(r.map(x => x.checked), [true, false, false, false, false, false, false], 'ticked'); eq(r.map(x => x.disabled), [true, false, false, false, false, false, false], 'disabled');
      ok(await p.locator(f.fs + ' legend').textContent() === 'What would you like to use?', 'legend'); ok(/The price shown is for the option on its own\. We confirm everything before you pay\./.test(await p.locator(f.fs).textContent()), 'note');
      eq(await p.evaluate(() => window.__xss), undefined, 'markup in a label ran'); ok((await p.locator(f.fs).textContent()).includes('<img src=x onerror='), 'label markup is not shown as text');
      await shot(p, name + '-options-1280'); eq(p.errors, [], 'page errors'); await p.ctx.close();
    });

    await step(name + ': the list\'s own currency is shown (EUR), and with no currency in the answer the page shows USD', async () => {
      M.currency = 'EUR'; let p = await open(); await f.go(p); eq((await texts(p, f)).map(x => x.p).slice(2, 4), ['15.00 EUR per month', '9.00 EUR per year']); await p.ctx.close();
      M.currency = null; p = await open(); await f.go(p); eq((await texts(p, f)).map(x => x.p).slice(2, 4), ['$15.00 per month', '$9.00 per year']); await p.ctx.close(); M.currency = 'USD';
    });

    await step(name + ': a choice goes in `options` (no analysis), and the confirm names it', async () => {
      M.options = 'ok'; const p = await open(); await f.go(p); await f.fill(p); await pick(p, f, 'Live'); await pick(p, f, 'Felixa Phantom'); const before = requests().length;
      const t = await f.send(p); ok(/Live \(Radar, live sources\), Felixa Phantom/.test(t), 'the confirm does not name the choice: ' + t);
      const rq = requests(); eq(rq.length, before + 1, 'no request sent'); eq(rq[rq.length - 1].options, ['live', 'phantom']); eq(rq[rq.length - 1].org_name, 'Night Owls Gaming'); eq(p.errors, [], 'page errors'); await p.ctx.close();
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

    await step(name + ': phone width (375 px): rows fit, no sideways scroll, targets are tall enough, keyboard works (Tab to a box, Space ticks it)', async () => {
      M.options = 'ok'; const p = await open({ width: 375, height: 760 }); await f.go(p);
      const m = await p.evaluate(([fs, row]) => { const rows = [...document.querySelectorAll(fs + ' ' + row)], b = document.querySelector(fs).getBoundingClientRect(); return { sw: document.documentElement.scrollWidth, left: b.left, right: b.right, minH: Math.min.apply(null, rows.map(r => r.getBoundingClientRect().height)), over: rows.filter(r => r.scrollWidth > r.clientWidth + 1).length }; }, [f.fs, f.row]);
      ok(m.sw <= 376, 'sideways scroll ' + JSON.stringify(m)); ok(m.left >= 0 && m.right <= 375.5, 'group wider than the screen ' + JSON.stringify(m)); ok(m.minH >= 44, 'a row is under 44 px: ' + m.minH); eq(m.over, 0, 'a row overflows');
      for (const w of [375, 390, 430]) {          // every row looks the same: box left of the text, level with its title; the price under the description, aligned with the text
        await p.setViewportSize({ width: w, height: 760 }); await p.waitForTimeout(150);
        const g = await p.evaluate(([fs, row, price, title]) => [...document.querySelectorAll(fs + ' ' + row)].map(r => { const c = r.querySelector('input').getBoundingClientRect(), t = r.querySelector(title).getBoundingClientRect(), q = r.querySelector(price).getBoundingClientRect(); return { dTop: Math.abs(c.top - t.top), boxLeftOfText: c.right <= t.left + 0.5, priceLeft: Math.abs(q.left - t.left), priceBelow: q.top >= t.bottom - 1 }; }), [f.fs, f.row, f.price, f.title]);
        ok(g.length === 7, 'rows: ' + g.length); g.forEach((x, i) => { ok(x.dTop <= 6, w + ' px row ' + i + ': the box is ' + x.dTop + ' px from the title top'); ok(x.boxLeftOfText, w + ' px row ' + i + ': the box is not left of the text'); ok(x.priceBelow && x.priceLeft <= 2, w + ' px row ' + i + ': the price is not under the text, aligned with it ' + JSON.stringify(x)); });
      }
      await p.setViewportSize({ width: 375, height: 760 }); await p.waitForTimeout(150);
      const box = rowsOf(p, f).nth(2).locator('input'); await box.focus(); await p.keyboard.press('Space'); ok(await box.isChecked(), 'Space did not tick'); await p.keyboard.press('Space'); ok(!(await box.isChecked()), 'Space did not untick');
      eq(await p.evaluate(fs => document.querySelectorAll(fs + ' input[type=checkbox]').length, f.fs), 7, 'checkboxes'); eq(await p.evaluate(fs => !!document.querySelector(fs).closest('form,dialog,main'), f.fs), true);
      eq(await p.evaluate(fs => [...document.querySelectorAll(fs + ' label')].every(l => l.control && l.control.type === 'checkbox'), f.fs), true, 'a row is not a real label');
      await shot(p, name + '-options-375'); eq(p.errors, [], 'page errors'); await p.ctx.close();
    });

    await step(name + ': the form names no reader', async () => {
      M.options = 'ok'; const p = await open(); await f.go(p); const t = await p.locator(f.root).innerText(); ok(!READER_WORDS.test(t), 'a reader is named: ' + t.match(READER_WORDS)); await p.ctx.close();
    });
  }

  await step('site: the live summary line lists the choice and the page has no confirm step', async () => {
    M.options = 'ok'; const p = await open(); await forms.site.go(p); await pick(p, forms.site, 'Felixa Phantom'); await pick(p, forms.site, 'Predictive'); await p.waitForTimeout(100);
    eq(await p.locator('#opt-sum').textContent(), 'You chose: Predictive forecast, Felixa Phantom.'); await shot(p, 'site-options-1280-summary'); await p.ctx.close();
  });

  await browser.close(); master.close(); appServer.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: SHOTS, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
