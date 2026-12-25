// Checks which window the Decipher page opens when a person has a request kept in this browser (site/pages/deciphier.html, built with site/build_site.sh).
// The right window opens at once: an approved request shows "Your code is ready", a denied or unknown one shows "Download Decipher", a pending one shows "Your request was sent".
// The waiting window never flashes up first. A slow answer shows "Checking your request" after a quarter of a second. With no request kept, "Ask for access" opens.
// Every frame is recorded with requestAnimationFrame, so a window that shows for a fraction of a second is seen.
// Run: node site/decipher_window_check.js   (one line per step and a JSON summary; exit code 1 if a step failed)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), cp = require('child_process');
const { chromium } = require('playwright');
const REPO = path.join(__dirname, '..');
const MIME = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.png': 'image/png', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.json': 'application/json' };
const M = { verdict: 'approved', delay: 120, asked: 0 };
const master = http.createServer((req, res) => { // a tiny fake master (made-up data)
  const u = new URL(req.url, 'http://x'), cors = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); return res.end(); }
  const send = (c, o, ms) => setTimeout(() => { res.writeHead(c, { ...cors, 'Content-Type': 'application/json' }); res.end(JSON.stringify(o)); }, ms || 0);
  if (u.pathname === '/api/license/config') return send(200, { enabled: true, self_signup: false, trial_days: 14 });
  if (u.pathname.startsWith('/api/license/request/')) { M.asked++; return send(M.verdict === 'unknown' ? 404 : 200, M.verdict === 'approved' ? { status: 'approved', code: 'DEMO-CODE' } : M.verdict === 'denied' ? { status: 'denied' } : { status: 'pending' }, M.delay); }
  send(404, {});
});
const folder = dir => http.createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, 'http://x').pathname); if (p.endsWith('/')) p += 'index.html'; const f = path.join(dir, p);
  if (!f.startsWith(dir) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream' }); res.end(fs.readFileSync(f));
});
const listen = s => new Promise(r => s.listen(0, '127.0.0.1', () => r(s.address().port)));
const results = [];
async function step(name, fn) { try { await fn(); results.push({ name, ok: true }); console.log('PASS  ' + name); } catch (e) { results.push({ name, ok: false, err: String(e && e.message || e) }); console.log('FAIL  ' + name + '\n      ' + String(e && e.message || e)); } }
const ok = (c, m) => { if (!c) throw new Error(m || 'not true'); };
const FRAMES = () => { window.__seen = []; (function f() { const h = document.querySelector('.dcm h2'), t = h ? h.textContent : ''; if (t && t !== window.__seen[window.__seen.length - 1]) window.__seen.push(t); requestAnimationFrame(f); })(); };

(async () => {
  const mp = await listen(master), www = fs.mkdtempSync(path.join(os.tmpdir(), 'decipher-window-www-'));
  cp.execFileSync('bash', [path.join(REPO, 'site', 'build_site.sh'), '--master', 'http://127.0.0.1:' + mp, www], { stdio: 'pipe' });
  const SITE = 'http://127.0.0.1:' + await listen(folder(www)), browser = await chromium.launch();
  // opens the page with (or without) a request kept in the browser, presses "Ask for my code" and returns the titles of the windows seen, in order
  const click = async (kept, verdict, delay) => {
    M.verdict = verdict; M.delay = delay == null ? 120 : delay; M.asked = 0;
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } }), page = await ctx.newPage(), errs = [];
    page.on('pageerror', e => errs.push(String(e)));
    if (kept) await page.addInitScript(() => localStorage.setItem('dc-req', JSON.stringify({ id: 'R1', secret: 's', email: 'me@example.com' })));
    await page.goto(SITE + '/hermit/deciphier/'); await page.waitForSelector('.dc-card [data-deciphier-setup]'); await page.evaluate(FRAMES);
    await page.locator('.dc-card [data-deciphier-setup]').first().click(); await page.waitForTimeout(1600);
    const seen = await page.evaluate(() => window.__seen), left = await page.evaluate(() => localStorage.getItem('dc-req'));
    ok(!errs.length, errs.join(' | ')); await ctx.close(); return { seen, left };
  };
  const never = (seen, t) => ok(!seen.includes(t), '"' + t + '" showed on the way: ' + JSON.stringify(seen));

  await step('an approved request opens "Your code is ready" at once, with no waiting window first, and the request is dropped', async () => {
    const { seen, left } = await click(true, 'approved'); never(seen, 'Your request was sent'); ok(seen[seen.length - 1] === 'Your code is ready', JSON.stringify(seen)); ok(left === null, 'the request is still kept');
  });
  await step('a denied request opens "Download Decipher" at once and a request the master does not know does the same', async () => {
    for (const v of ['denied', 'unknown']) { const { seen, left } = await click(true, v); never(seen, 'Your request was sent'); ok(seen[seen.length - 1] === 'Download Decipher', v + ': ' + JSON.stringify(seen)); ok(left === null, v + ': the request is still kept'); }
  });
  await step('a pending request opens "Your request was sent" and keeps the request', async () => {
    const { seen, left } = await click(true, 'pending'); ok(seen[seen.length - 1] === 'Your request was sent', JSON.stringify(seen)); ok(left !== null, 'the request was dropped');
  });
  await step('a fast answer shows no window in between, a slow one shows "Checking your request" first', async () => {
    const fast = await click(true, 'approved', 50); ok(JSON.stringify(fast.seen) === JSON.stringify(['Your code is ready']), 'fast: ' + JSON.stringify(fast.seen));
    const slow = await click(true, 'approved', 700); ok(JSON.stringify(slow.seen) === JSON.stringify(['Checking your request', 'Your code is ready']), 'slow: ' + JSON.stringify(slow.seen));
  });
  await step('with no request kept, "Ask for access" opens at once and the master is not asked', async () => {
    const { seen } = await click(false, 'approved'); ok(JSON.stringify(seen) === JSON.stringify(['Ask for access']), JSON.stringify(seen)); ok(M.asked === 0, 'the master was asked about a request');
  });

  await browser.close(); master.close(); fs.rmSync(www, { recursive: true, force: true });
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, passed: results.length - failed.length, failed: failed.length }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
