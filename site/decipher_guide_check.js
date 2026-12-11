// Checks the picture in step 1 of the Decipher guide (site/pages/deciphier.html, built with site/build_site.sh).
// The picture is a capture of the Install button, the guide button and the price at twice their size. It shows at about half its pixel width,
// so the Install button in it is no bigger than the Install button on the page. That holds on the page and in the dialog, on a 1280 px, a 1920 px and a 390 px screen,
// and the ring and the cursor stay on the picture. The other pictures of the guide keep their own size.
// Run: node site/decipher_guide_check.js   (one line per step and a JSON summary; exit code 1 if a step failed)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), cp = require('child_process');
const { chromium } = require('playwright');
const REPO = path.join(__dirname, '..');
const SHOTS = process.env.DECIPHER_GUIDE_SHOTS || path.join(os.tmpdir(), 'decipher-guide-shots');
fs.mkdirSync(SHOTS, { recursive: true });
const PIC = 1200, PILL = 290; // assets/guide/dc-site.png is 1200 px wide and its Install button is 290 px wide
const GUIDE = '[data-guide-inline="deciphier"]', DIALOG = '.dcm';

const master = http.createServer((req, res) => { // a tiny fake master: the page only asks whether licences are on
  const u = new URL(req.url, 'http://x'), origin = req.headers.origin || '';
  const cors = { 'Access-Control-Allow-Origin': /^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(origin) ? origin : 'null', 'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); return res.end(); }
  const send = (code, obj) => { res.writeHead(code, { ...cors, 'Content-Type': 'application/json' }); res.end(JSON.stringify(obj)); };
  if (u.pathname === '/api/license/config') return send(200, { enabled: true, self_signup: false, trial_days: 14 });
  send(404, { error: 'nope' });
});
const MIME = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.png': 'image/png', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.json': 'application/json' };
const folder = dir => http.createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, 'http://x').pathname); if (p.endsWith('/')) p += 'index.html'; const f = path.join(dir, p);
  if (!f.startsWith(dir) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream' }); res.end(fs.readFileSync(f));
});
const listen = s => new Promise(r => s.listen(0, '127.0.0.1', () => r(s.address().port)));
const results = [];
async function step(name, fn) { try { await fn(); results.push({ name, ok: true }); console.log('PASS  ' + name); } catch (e) { results.push({ name, ok: false, err: String(e && e.message || e) }); console.log('FAIL  ' + name + '\n      ' + String(e && e.message || e)); } }
const ok = (c, m) => { if (!c) throw new Error(m || 'not true'); };

(async () => {
  const mp = await listen(master), www = fs.mkdtempSync(path.join(os.tmpdir(), 'decipher-www-'));
  cp.execFileSync('bash', [path.join(REPO, 'site', 'build_site.sh'), '--master', 'http://127.0.0.1:' + mp, www], { stdio: 'pipe' });
  const sp = await listen(folder(www)), SITE = 'http://127.0.0.1:' + sp;
  const browser = await chromium.launch();
  const loaded = page => page.waitForFunction(() => { const i = document.querySelector('.dc-sa img'); return !!i && i.complete && i.naturalWidth > 0; });
  const open = async w => {
    const ctx = await browser.newContext({ viewport: { width: w, height: 900 }, hasTouch: w < 500 }), page = await ctx.newPage(), errs = [];
    page.on('pageerror', e => errs.push(String(e)));
    await page.goto(SITE + '/hermit/deciphier/'); await page.waitForSelector(GUIDE + ' .dc-sa img');
    await page.locator(GUIDE).evaluate(el => el.scrollIntoView({ block: 'start' })); await loaded(page);
    return { ctx, page, errs };
  };
  // the picture, the ring and the cursor inside one root (the page's guide or the dialog), with the ring and the cursor held at the moment both show
  const measure = async (page, root) => {
    await loaded(page);
    await page.evaluate(() => document.getAnimations().forEach(a => { if (/^sa(Ring|Cur)/.test(a.animationName || '')) { a.pause(); a.currentTime = 2700; } }));
    return page.evaluate(root => {
      const r = document.querySelector(root), f = r.querySelector('.dc-sa'), i = f.querySelector('img');
      const box = e => { const b = e.getBoundingClientRect(); return { l: b.left, t: b.top, r: b.right, b: b.bottom, w: b.width, h: b.height }; };
      return { cls: f.className, nat: i.naturalWidth, img: box(i), wrap: box(f.querySelector('.w')), ring: box(f.querySelector('.rg')), cursor: box(f.querySelector('.cu')), root: box(r), sideways: document.documentElement.scrollWidth > document.documentElement.clientWidth };
    }, root);
  };
  const inside = (a, b, tol = 1) => a.l >= b.l - tol && a.t >= b.t - tol && a.r <= b.r + tol && a.b <= b.b + tol;

  await step('both copies of the guide (the page and the dialog) mark the step 1 picture small', async () => {
    for (const f of ['guide.js', 'deciphier.js']) {
      const s = fs.readFileSync(path.join(REPO, 'site', 'assets', f), 'utf8');
      ok(s.includes('<figure class="dc-sa sm"><div class="w"><img src="/assets/guide/dc-site.png"'), f + ' shows the step 1 picture without the small class');
    }
  });

  await step('on a 1280 px screen the step 1 picture is no wider than half its pixels, so its Install button is no bigger than the one on the page', async () => {
    const { ctx, page, errs } = await open(1280);
    const m = await measure(page, GUIDE), hero = await page.$eval('.dc-buy [data-deciphier-install]', e => e.getBoundingClientRect().width);
    ok(m.cls.split(/\s+/).includes('sm'), 'figure class is ' + m.cls);
    ok(m.img.w <= m.nat / 2 + 0.5, 'the picture is ' + Math.round(m.img.w) + ' px wide, its pixels are ' + m.nat + ' px wide');
    ok(m.img.w >= 300, 'the picture is only ' + Math.round(m.img.w) + ' px wide');
    ok(m.img.w * PILL / PIC <= hero + 0.5, 'the Install button in the picture is ' + Math.round(m.img.w * PILL / PIC) + ' px wide, the one on the page ' + Math.round(hero) + ' px');
    await page.screenshot({ path: path.join(SHOTS, 'guide-1280.png') });
    ok(!errs.length, errs.join(' | ')); await ctx.close();
  });

  await step('on a 1920 px screen the picture keeps that size instead of growing with the screen', async () => {
    const { ctx, page, errs } = await open(1920); const m = await measure(page, GUIDE);
    ok(m.img.w <= m.nat / 2 + 0.5, 'the picture is ' + Math.round(m.img.w) + ' px wide');
    ok(!errs.length, errs.join(' | ')); await ctx.close();
  });

  await step('on a 390 px phone the picture fits inside the guide and the page does not scroll sideways', async () => {
    const { ctx, page, errs } = await open(390); const m = await measure(page, GUIDE);
    ok(m.img.r <= m.root.r + 0.5 && m.img.l >= m.root.l - 0.5, 'the picture runs from ' + Math.round(m.img.l) + ' to ' + Math.round(m.img.r) + ' px, the guide from ' + Math.round(m.root.l) + ' to ' + Math.round(m.root.r));
    ok(!m.sideways, 'the page scrolls sideways');
    await page.screenshot({ path: path.join(SHOTS, 'guide-390.png') });
    ok(!errs.length, errs.join(' | ')); await ctx.close();
  });

  await step('the ring and the cursor stay on the picture on a 1280 px and a 390 px screen', async () => {
    for (const w of [1280, 390]) {
      const { ctx, page } = await open(w); const m = await measure(page, GUIDE);
      ok(inside(m.ring, m.wrap), w + ' px: the ring leaves the picture');
      ok(inside(m.cursor, m.wrap), w + ' px: the cursor leaves the picture');
      ok(m.ring.w > 20 && m.ring.h > 20, w + ' px: the ring has no size');
      await ctx.close();
    }
  });

  await step('step 2 keeps the natural size of its own picture, and step 1 is small again after going back', async () => {
    const { ctx, page } = await open(1280);
    await page.locator(GUIDE + ' [data-n="1"]').click(); await page.waitForSelector(GUIDE + ' .gd-b h3:has-text("Step 2 of")'); await loaded(page);
    const two = await page.$eval(GUIDE + ' .dc-sa img', i => ({ w: Math.round(i.getBoundingClientRect().width), nat: i.naturalWidth, src: i.getAttribute('src') }));
    ok(/dc-installer/.test(two.src) && two.w === two.nat, 'step 2 picture ' + two.src + ' shows at ' + two.w + ' px, its own size is ' + two.nat + ' px');
    await page.locator(GUIDE + ' [data-n="-1"]').click(); await page.waitForSelector(GUIDE + ' .gd-b h3:has-text("Step 1 of")');
    const m = await measure(page, GUIDE); ok(m.img.w <= m.nat / 2 + 0.5, 'back on step 1 the picture is ' + Math.round(m.img.w) + ' px wide');
    await ctx.close();
  });

  await step('the dialog opened by "Already downloaded? Open the guide" shows the same small picture', async () => {
    const { ctx, page, errs } = await open(1280);
    await page.locator('.dc-buy [data-deciphier-guide]').click(); await page.waitForSelector(DIALOG + ' .dc-sa img');
    const m = await measure(page, DIALOG);
    ok(m.cls.split(/\s+/).includes('sm'), 'figure class is ' + m.cls);
    ok(m.img.w <= m.nat / 2 + 0.5, 'the picture is ' + Math.round(m.img.w) + ' px wide');
    ok(inside(m.img, m.root), 'the picture leaves the dialog');
    await page.screenshot({ path: path.join(SHOTS, 'dialog-1280.png') });
    ok(!errs.length, errs.join(' | ')); await ctx.close();
  });

  await browser.close(); master.close(); fs.rmSync(www, { recursive: true, force: true });
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, passed: results.length - failed.length, failed: failed.length, shots: SHOTS }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
