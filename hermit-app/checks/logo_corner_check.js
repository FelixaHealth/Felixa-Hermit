// Checks that the Felixa logo sits at the top left of the Hermit app (hermit-app/index.html): in the side menu on a wide screen (the video logo flush left at the top, light and dark), in the open menu on a phone,
// and the phone's top bar, which has no logo: the menu button (three lines) sits at the left and the page title still has room. The plain copy of the app, no Master.
// Run: node hermit-app/checks/logo_corner_check.js     (needs Playwright; one line per step and a JSON summary; exit code 1 if a step failed; LOGO_SHOTS=<dir> keeps the screenshots)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..'), HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const SHOTS = process.env.LOGO_SHOTS || path.join(os.tmpdir(), 'hermit-logo-corner-shots'); fs.mkdirSync(SHOTS, { recursive: true });
const results = [];
async function step(name, fn) {
  try { await fn(); results.push({ name, ok: true }); console.log('PASS  ' + name); }
  catch (e) { results.push({ name, ok: false, error: String(e && e.message || e).split('\n').slice(0, 3).join(' | ') }); console.log('FAIL  ' + name + '\n      ' + String(e && e.message || e).split('\n').slice(0, 3).join('\n      ')); }
}
const ok = (c, m) => { if (!c) throw new Error(m || 'assertion failed'); };
const rect = (p, sel) => p.evaluate(s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) }; }, sel);

(async () => {
  const srv = http.createServer((req, res) => {
    if (new URL(req.url, 'http://x').pathname === '/') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); return res.end(HTML); }
    res.writeHead(404, { 'Content-Type': 'application/json' }); res.end('{}');
  });
  await new Promise(r => srv.listen(0, '127.0.0.1', r)); const base = 'http://127.0.0.1:' + srv.address().port + '/';
  const browser = await chromium.launch();
  const open = async (viewport, mobile) => {
    const ctx = await browser.newContext({ viewport, isMobile: !!mobile, hasTouch: !!mobile, deviceScaleFactor: 1, serviceWorkers: 'block' }), page = await ctx.newPage();
    page.errors = []; page.ctx = ctx; page.on('pageerror', e => page.errors.push(String(e)));
    await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
    await page.goto(base); await page.waitForSelector('#sbx-logo', { state: 'attached', timeout: 30000 }); await page.waitForTimeout(800); return page;
  };

  await step('wide screen: the logo is flush left at the top of the side menu, not in the middle, light and dark', async () => {
    const p = await open({ width: 1440, height: 900 });
    for (const look of ['light', 'dark']) {
      await p.evaluate(l => document.documentElement.classList.toggle('hm', l === 'dark'), look);
      const logo = await rect(p, '#sbar .sbx-logo'), bar = await rect(p, '#sbar'), row = await rect(p, '#sbar .wprow');
      ok(logo && bar && row, look + ': the logo or the menu is not there');
      ok(logo.w >= 80 && logo.h >= 80, look + ': the logo is smaller than before: ' + JSON.stringify(logo));
      ok(logo.x >= bar.x && logo.x <= bar.x + 24, look + ': the logo does not sit at the left edge of the menu: ' + JSON.stringify({ logo, bar }));
      ok(logo.y >= 0 && logo.y <= 24, look + ': the logo does not sit at the top: ' + JSON.stringify(logo));
      ok(logo.x + logo.w / 2 < bar.x + bar.w / 2 - 40, look + ': the logo is still in the middle of the menu: ' + JSON.stringify({ logo, bar }));
      ok(logo.y + logo.h <= row.y, look + ': the logo overlaps the workspace row: ' + JSON.stringify({ logo, row }));
      if (look === 'light') await p.screenshot({ path: path.join(SHOTS, 'wide-light.png') });
    }
    await p.screenshot({ path: path.join(SHOTS, 'wide-dark.png') });
    const v = await p.evaluate(() => { const e = document.getElementById('sbx-logo'); return { tag: e.tagName, paused: e.paused }; }); ok(v.tag === 'VIDEO', 'the logo is not the video any more: ' + v.tag);
    await p.click('#sbx-logo', { force: true }); await p.waitForTimeout(250); ok((await p.evaluate(() => document.getElementById('sbx-logo').paused)) !== v.paused, 'pressing the logo no longer pauses or plays it');
    ok(p.errors.length === 0, 'page errors: ' + p.errors.join(' | ')); await p.ctx.close();
  });

  await step('phone: the top bar has no logo; the menu button (three lines) comes first at the left, then the title, which is in view', async () => {
    const p = await open({ width: 390, height: 844 }, true);
    const bar = await rect(p, '#mbar'), btn = await rect(p, '#menubtn'), title = await rect(p, '#mtitle');
    ok(bar && btn && title, 'the top bar, the button or the title is not shown: ' + JSON.stringify({ bar, btn, title }));
    const shown = await p.evaluate(() => [...document.querySelectorAll('#mbar img')].filter(i => { const r = i.getBoundingClientRect(); return r.width > 0 && r.height > 0; }).length);
    ok(shown === 0, 'the top bar still shows ' + shown + ' logo image(s)');
    ok(btn.x <= bar.x + 24, 'the menu button is not at the left edge of the top bar: ' + JSON.stringify({ bar, btn }));
    ok(await p.evaluate(() => document.querySelectorAll('#menubtn svg path').length === 1 && /M4 7h16M4 12h16M4 17h16/.test(document.querySelector('#menubtn svg path').getAttribute('d'))), 'the menu button does not show three lines');
    ok(btn.x + btn.w <= title.x && title.w > 40 && title.x + title.w <= bar.x + bar.w, 'the title has no room: ' + JSON.stringify({ btn, title, bar }));
    await p.screenshot({ path: path.join(SHOTS, 'phone-bar.png') });
    ok(p.errors.length === 0, 'page errors: ' + p.errors.join(' | ')); await p.ctx.close();
  });

  await step('phone: the open menu shows the logo at its top left too, and the menu button still opens it', async () => {
    const p = await open({ width: 390, height: 844 }, true);
    await p.click('#menubtn:visible, #rail button.more:visible'); await p.waitForFunction(() => document.getElementById('sbar').classList.contains('open'), null, { timeout: 5000 }); await p.waitForTimeout(500);
    const logo = await rect(p, '#sbar .sbx-logo'), bar = await rect(p, '#sbar');
    ok(logo && bar && logo.w > 0, 'the logo is not shown in the open menu: ' + JSON.stringify({ logo, bar }));
    ok(logo.x >= bar.x && logo.x <= bar.x + 24 && logo.y <= 40, 'the logo is not at the top left of the open menu: ' + JSON.stringify({ logo, bar }));
    await p.screenshot({ path: path.join(SHOTS, 'phone-menu.png') });
    ok(p.errors.length === 0, 'page errors: ' + p.errors.join(' | ')); await p.ctx.close();
  });

  await browser.close(); srv.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: SHOTS, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
