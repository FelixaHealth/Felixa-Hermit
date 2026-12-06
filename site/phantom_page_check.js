// Checks the request page of Felixa Phantom (site/phantom/index.html, built with site/build_site.sh) against a tiny fake master (made-up data, in memory):
// it asks for the Phantom list (`?product=phantom`), shows the rows with USD prices, sends `product:'phantom'` and the chosen `options`, keeps working when the list is missing,
// lays the rows out the same way at 375 px, and shows no reader word. The Hermit page is checked for the same request without a product.
// Run: node site/phantom_page_check.js   (one line per step and a JSON summary; exit code 1 if a step failed)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), cp = require('child_process');
const { chromium } = require('playwright');
const REPO = path.join(__dirname, '..');
const SHOTS = process.env.PHANTOM_PAGE_SHOTS || path.join(os.tmpdir(), 'phantom-page-shots');
fs.mkdirSync(SHOTS, { recursive: true });
const READER = /claude|anthropic|ollama|engine|reader|model/i;
const LISTS = {
  phantom: { currency: 'USD', items: [
    { key: 'analysis', label: 'New analysis', description: 'Read a chat and see how it moves. Part of every plan.', included: true, price_cents: null, period: null, kind: 'function' },
    { key: 'upload', label: 'Upload chats', description: 'Bring your own chat files into Phantom.', included: true, price_cents: null, period: null, kind: 'function' },
    { key: 'tracks', label: 'Track graphs', description: 'Graphs that follow how a conversation moves, by message or by incident.', included: true, price_cents: null, period: null, kind: 'function' },
    { key: 'highrisk', label: 'High Risk', description: 'Points to the most serious moments for a person to look at.', included: false, price_cents: 1900, period: 'month', kind: 'function' },
    { key: 'pdf', label: 'PDF reports', description: 'Save the findings of a check as a PDF.', included: false, price_cents: 900, period: 'year', kind: 'function' }] },
  hermit: { currency: 'USD', items: [
    { key: 'analysis', label: 'New analysis', description: 'Read a chat and see how it moves. Part of every plan.', included: true, price_cents: null, period: null, kind: 'function' },
    { key: 'live', label: 'Live (Radar, live sources)', description: 'Watch a conversation while it happens.', included: false, price_cents: 1500, period: 'month', kind: 'function' }] },
};
const M = { log: [], list: 'ok', n: 0 };
const master = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x'), origin = req.headers.origin || '';
  const cors = { 'Access-Control-Allow-Origin': /^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(origin) ? origin : 'null', 'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); return res.end(); }
  let raw = ''; req.on('data', c => raw += c); req.on('end', () => {
    let body = null; try { body = raw ? JSON.parse(raw) : null; } catch (e) { /* kept null */ }
    M.log.push({ method: req.method, path: u.pathname, product: u.searchParams.get('product'), body });
    const send = (code, obj) => { res.writeHead(code, { ...cors, 'Content-Type': 'application/json' }); res.end(JSON.stringify(obj)); };
    if (u.pathname === '/api/license/config') return send(200, { enabled: true, self_signup: false, trial_days: 14 });
    if (u.pathname === '/api/license/options') { if (M.list === 'down') { req.socket.destroy(); return; } return send(200, LISTS[u.searchParams.get('product') || 'hermit']); }
    if (u.pathname === '/api/license/request' && req.method === 'POST') return send(201, { request_id: 'REQ-' + (++M.n), poll_secret: 's' + M.n });
    if (u.pathname.startsWith('/api/license/request/')) return send(200, { status: 'pending' });
    send(404, { error: 'nope' });
  });
});
const MIME = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.png': 'image/png', '.webp': 'image/webp' };
const folder = dir => http.createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, 'http://x').pathname); if (p.endsWith('/')) p += 'index.html'; const f = path.join(dir, p);
  if (!f.startsWith(dir) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream' }); res.end(fs.readFileSync(f));
});
const listen = s => new Promise(r => s.listen(0, '127.0.0.1', () => r(s.address().port)));
const results = [];
async function step(name, fn) { try { await fn(); results.push({ name, ok: true }); console.log('PASS  ' + name); } catch (e) { results.push({ name, ok: false, err: String(e && e.message || e) }); console.log('FAIL  ' + name + '\n      ' + String(e && e.message || e).split('\n')[0]); } }
const eq = (a, b, m) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error((m || 'not equal') + ': got ' + JSON.stringify(a) + ', want ' + JSON.stringify(b)); };
const ok = (c, m) => { if (!c) throw new Error(m || 'not true'); };

(async () => {
  const mp = await listen(master), MASTER = 'http://127.0.0.1:' + mp, www = fs.mkdtempSync(path.join(os.tmpdir(), 'phantom-www-'));
  cp.execFileSync('bash', [path.join(REPO, 'site', 'build_site.sh'), '--master', MASTER, '--phantom-app', 'https://phantom.example.com', www], { stdio: 'pipe' });
  const sp = await listen(folder(www)), SITE = 'http://127.0.0.1:' + sp;
  const browser = await chromium.launch();
  const open = async (url, w) => { const ctx = await browser.newContext({ viewport: { width: w || 1280, height: 900 }, hasTouch: (w || 1280) < 500 }); const page = await ctx.newPage(); const errs = []; page.on('pageerror', e => errs.push(e.message)); await page.goto(url); await page.waitForTimeout(700); return { ctx, page, errs }; };

  await step('the Phantom page asks for the Phantom list and shows its five rows with USD prices', async () => {
    M.log.length = 0; const { ctx, page, errs } = await open(SITE + '/phantom/');
    eq(M.log.filter(r => r.path === '/api/license/options').map(r => r.product), ['phantom']);
    const rows = await page.$$eval('#opts .opt', ls => ls.map(l => ({ t: l.querySelector('.ot b').textContent, p: l.querySelector('.op').textContent, d: l.querySelector('input').disabled })));
    eq(rows.map(r => r.t), ['New analysis', 'Upload chats', 'Track graphs', 'High Risk', 'PDF reports']);
    eq(rows.map(r => r.p), ['Part of every plan', 'Included', 'Included', '19.00 USD per month', '9.00 USD per year']); eq(rows.map(r => r.d), [true, false, false, false, false]);
    ok(!/Felixa Phantom/.test(await page.locator('#opts').innerText()), 'the Hermit product row must not be on the Phantom page'); eq(errs, []); await ctx.close();
  });
  await step('a request carries product phantom and the chosen options, and the note under the list names the choice', async () => {
    M.log.length = 0; const { ctx, page } = await open(SITE + '/phantom/');
    await page.fill('#f-name', 'Pia Test'); await page.fill('#f-mail', 'pia@example.org'); await page.fill('#f-org', 'Pixel Club');
    await page.check('#opts label:has-text("PDF reports") input'); await page.check('#opts label:has-text("High Risk") input');
    ok(/You chose: High Risk, PDF reports|You chose: PDF reports, High Risk/.test(await page.locator('#opt-sum').innerText()), 'summary line');
    await page.click('#f-go'); await page.waitForTimeout(500);
    const r = M.log.filter(x => x.path === '/api/license/request' && x.method === 'POST'); eq(r.length, 1);
    eq({ p: r[0].body.product, o: r[0].body.options.slice().sort() }, { p: 'phantom', o: ['highrisk', 'pdf'] }); await ctx.close();
  });
  await step('without a choice no options key is sent', async () => {
    M.log.length = 0; const { ctx, page } = await open(SITE + '/phantom/');
    await page.fill('#f-name', 'Pia Test'); await page.fill('#f-mail', 'pia@example.org'); await page.fill('#f-org', 'Pixel Club'); await page.click('#f-go'); await page.waitForTimeout(500);
    const r = M.log.filter(x => x.path === '/api/license/request' && x.method === 'POST')[0]; eq(r.body.product, 'phantom'); ok(!('options' in r.body), 'options sent'); await ctx.close();
  });
  await step('a missing list leaves a working form', async () => {
    M.list = 'down'; M.log.length = 0; const { ctx, page, errs } = await open(SITE + '/phantom/');
    eq(await page.locator('#opts').isVisible(), false);
    await page.fill('#f-name', 'Pia Test'); await page.fill('#f-mail', 'pia@example.org'); await page.fill('#f-org', 'Pixel Club'); await page.click('#f-go'); await page.waitForTimeout(500);
    eq(M.log.filter(x => x.path === '/api/license/request' && x.method === 'POST').length, 1); eq(errs, []); await ctx.close(); M.list = 'ok';
  });
  await step('375 px: every row has the checkbox left of the title, the price under the text, and nothing scrolls sideways', async () => {
    const { ctx, page } = await open(SITE + '/phantom/', 375);
    const m = await page.$$eval('#opts .opt', ls => ls.map(l => { const c = l.querySelector('input').getBoundingClientRect(), t = l.querySelector('.ot b').getBoundingClientRect(), p = l.querySelector('.op').getBoundingClientRect(); return { dy: Math.abs(c.top - t.top), left: c.right <= t.left + 1, below: p.top >= t.bottom - 1, h: c.height }; }));
    ok(m.length === 5 && m.every(r => r.dy <= 6 && r.left && r.below && r.h >= 22), JSON.stringify(m));
    ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'sideways scroll');
    await page.locator('#rq').screenshot({ path: path.join(SHOTS, 'phantom-375.png') }); await ctx.close();
  });
  await step('1280 px screenshot of the Phantom request form', async () => { const { ctx, page } = await open(SITE + '/phantom/'); await page.locator('#rq').screenshot({ path: path.join(SHOTS, 'phantom-1280.png') }); await ctx.close(); });
  await step('no reader word anywhere in the options group, the note or the page text', async () => {
    const { ctx, page } = await open(SITE + '/phantom/'); const t = await page.locator('#opts').innerText(); ok(!READER.test(t), t.match(READER) && t.match(READER)[0]);
    const all = await page.locator('main, body').first().innerText(); ok(!/claude|anthropic|ollama|engine/i.test(all), 'a reader word on the page'); await ctx.close();
  });
  await step('the Hermit page still asks for the Hermit list (no product) and sends no product key', async () => {
    M.log.length = 0; const { ctx, page } = await open(SITE + '/hermit/');
    eq(M.log.filter(r => r.path === '/api/license/options').map(r => r.product), [null]);
    await page.fill('#f-name', 'Hal Test'); await page.fill('#f-mail', 'hal@example.org'); await page.fill('#f-org', 'Hex Club'); await page.check('#opts label:has-text("Live") input'); await page.click('#f-go'); await page.waitForTimeout(500);
    const r = M.log.filter(x => x.path === '/api/license/request' && x.method === 'POST')[0]; eq(r.body.options, ['live']); ok(!('product' in r.body), 'product sent from the Hermit page'); await ctx.close();
  });

  await browser.close(); master.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: SHOTS, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
