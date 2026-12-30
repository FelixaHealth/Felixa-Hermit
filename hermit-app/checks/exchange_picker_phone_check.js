// Checks the exchange picker above the Stage charts (FEM, TEM, DEM) of hermit-app/index.html.
// The picker is a strip of small pattern tags with a caption under it ("Exchange #5 of 12: ... messages 64 to 75"), drawn in a picture 1000 units wide.
// On a phone that picture is about 320 px wide, so the caption came out at about 4 px and the tags at about 5 px: nobody can read them.
// Now a phone also gets the plain "Exchange" list (readable text, one tap to pick), and the unreadable caption is left out; a wide screen is as before.
// The plain copy of the app, no Master. Run: node hermit-app/checks/exchange_picker_phone_check.js
// (needs Playwright; one line per step and a JSON summary; exit code 1 if a step failed; PICK_SHOTS=<dir> keeps the screenshots)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..'), HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const SHOTS = process.env.PICK_SHOTS || path.join(os.tmpdir(), 'hermit-exchange-picker-shots'); if (process.env.PICK_SHOTS) fs.mkdirSync(SHOTS, { recursive: true });
const results = [];
async function step(name, fn) {
  try { await fn(); results.push({ name, ok: true }); console.log('PASS  ' + name); }
  catch (e) { results.push({ name, ok: false, error: String(e && e.message || e).split('\n').slice(0, 3).join(' | ') }); console.log('FAIL  ' + name + '\n      ' + String(e && e.message || e).split('\n').slice(0, 3).join('\n      ')); }
}
const ok = (c, m) => { if (!c) throw new Error(m || 'assertion failed'); };
const PAGES = [['fem', 'exsel'], ['tem', 'exsel2'], ['dem', 'exsel3']];

(async () => {
  const srv = http.createServer((req, res) => {
    if (new URL(req.url, 'http://x').pathname === '/') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); return res.end(HTML); }
    res.writeHead(404, { 'Content-Type': 'application/json' }); res.end('{}');
  });
  await new Promise(r => srv.listen(0, '127.0.0.1', r)); const base = 'http://127.0.0.1:' + srv.address().port + '/';
  const browser = await chromium.launch();
  const open = async (width, mobile) => {
    const ctx = await browser.newContext({ viewport: { width, height: 900 }, isMobile: !!mobile, hasTouch: !!mobile, deviceScaleFactor: 2, serviceWorkers: 'block' }), page = await ctx.newPage();
    page.errors = []; page.on('pageerror', e => page.errors.push(String(e)));
    await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
    await page.goto(base); await page.waitForSelector('#sbx-logo', { state: 'attached', timeout: 30000 }); await page.waitForTimeout(800);
    return page;
  };
  const read = async (p, page, box) => { await p.evaluate(i => { EXI = 4; show(i); }, page); await p.waitForTimeout(1500); return p.evaluate(box => {
    const el = document.getElementById(box), vis = e => { if (!e) return false; const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0; };
    const sel = el.querySelector('.exsl'), cap = [...el.querySelectorAll('svg text')].filter(t => /^Exchange #/.test(t.textContent.trim())), card = el.closest('.chart') || el, cr = card.getBoundingClientRect();
    const sr = sel && sel.getBoundingClientRect();
    return { select: !!sel && vis(sel.closest('label') || sel), selFont: sel ? parseFloat(getComputedStyle(sel).fontSize) : 0, selOut: sr ? Math.max(0, Math.round(sr.right - cr.right), Math.round(cr.left - sr.left)) : 0, selText: sel ? sel.options[sel.selectedIndex].text.slice(0, 40) : '', capShown: cap.filter(vis).length, capCount: cap.length, strip: vis(el.querySelector('svg')) };
  }, box); };
  const shot = async (p, name) => { if (!process.env.PICK_SHOTS) return; await p.screenshot({ path: path.join(SHOTS, name + '.png') }); };

  for (const width of [360, 390, 430]) {
    for (const [page, box] of PAGES) {
      await step('phone ' + width + ' px, ' + page + ': a readable list picks the exchange, no 4 px caption', async () => {
        const p = await open(width, true), r = await read(p, page, box); await shot(p, 'phone-' + width + '-' + page);
        ok(r.strip, 'the strip of exchanges is gone');
        ok(r.select, 'no readable "Exchange" list on the phone');
        ok(r.selFont >= 14, 'the list text is ' + r.selFont + ' px (at least 14)');
        ok(r.selOut <= 1, 'the list runs ' + r.selOut + ' px past its panel');
        ok(/^#5:/.test(r.selText), 'the list should show exchange #5, shows "' + r.selText + '"');
        ok(r.capShown === 0, 'the caption inside the strip (about 4 px on a phone) is still shown');
        const before = await p.evaluate(() => EXI);
        await p.selectOption('#' + box + ' .exsl', '1'); await p.waitForTimeout(800);
        ok(before === 4 && await p.evaluate(() => EXI) === 1, 'picking exchange #2 in the list did not switch the chart');
        ok(!p.errors.length, 'page errors: ' + p.errors.join(' | '));
        await p.context().close();
      });
    }
  }

  for (const [page, box] of PAGES) {
    await step('wide screen 1440 px, ' + page + ': the strip with its caption as before, no extra list', async () => {
      const p = await open(1440, false), r = await read(p, page, box); await shot(p, 'wide-1440-' + page);
      ok(r.strip && r.capShown === 1, 'the strip or its caption is missing (' + r.capShown + ' captions)');
      ok(!r.select, 'the extra list shows on a wide screen');
      await p.context().close();
    });
  }

  await browser.close(); srv.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: process.env.PICK_SHOTS ? SHOTS : null, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
