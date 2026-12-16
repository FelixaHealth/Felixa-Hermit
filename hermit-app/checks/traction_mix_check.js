// Checks the mix card and the table on the three Traction pages (FEM, TEM, DEM) of hermit-app/index.html.
// Before: the mix card was a large 3D ring (about 260 px high, mostly empty) with its words inside the ring, and on a phone the table below it ran past its card (the Messages column was cut off).
// Now: a slim flat ring with a legend beside it (up to four rows, names on at most two lines, and shares, nothing written over the ring but the number in its hole), and on a phone every row of the table is a small card that fits.
// The plain copy of the app, no Master. Run: node hermit-app/checks/traction_mix_check.js
// (needs Playwright; one line per step and a JSON summary; exit code 1 if a step failed; MIX_SHOTS=<dir> keeps the screenshots)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..'), HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const SHOTS = process.env.MIX_SHOTS || path.join(os.tmpdir(), 'hermit-traction-mix-shots'); if (process.env.MIX_SHOTS) fs.mkdirSync(SHOTS, { recursive: true });
const results = [];
async function step(name, fn) {
  try { await fn(); results.push({ name, ok: true }); console.log('PASS  ' + name); }
  catch (e) { results.push({ name, ok: false, error: String(e && e.message || e).split('\n').slice(0, 3).join(' | ') }); console.log('FAIL  ' + name + '\n      ' + String(e && e.message || e).split('\n').slice(0, 3).join('\n      ')); }
}
const ok = (c, m) => { if (!c) throw new Error(m || 'assertion failed'); };
const PAGES = ['traction', 'temtrac', 'demtrac'];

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
  const read = async (p, id) => { await p.evaluate(i => show(i), id); await p.waitForTimeout(1200); return p.evaluate(id => {
    const root = document.getElementById(id), pie = root.querySelector('.pie-fx'), tab = root.querySelector('.tox-t'), b = e => e.getBoundingClientRect();
    const out = { id, hasPie: !!pie, hasTable: !!tab };
    if (pie) {
      const pr = b(pie), svg = pie.querySelector('svg'), sr = b(svg), lg = [...pie.querySelectorAll('.pie-lr')];
      const texts = [...svg.querySelectorAll('text')], hole = sr.width / 120 * 34; // hole radius on the screen (viewBox 120 wide, hole radius 34)
      const cx = sr.left + sr.width / 2, cy = sr.top + sr.height / 2;
      out.pieH = Math.round(pr.height); out.legend = lg.length; out.svgTexts = texts.length;
      out.textOutside = texts.filter(t => { const r = b(t); return Math.hypot(Math.max(Math.abs(r.left - cx), Math.abs(r.right - cx)), Math.max(Math.abs(r.top - cy), Math.abs(r.bottom - cy))) > hole * 1.02; }).length;
      out.rowWrap = lg.filter(l => b(l).height > 46).length; out.rowOut = lg.filter(l => b(l).right > pr.right - 8 || b(l).left < pr.left).length;
      out.pieRight = Math.round(pr.right); out.pieLeft = Math.round(pr.left);
    }
    if (tab) { const card = tab.closest('.esc-card'); out.tableScroll = card.scrollWidth - card.clientWidth; const cr = b(card); out.cellsOut = [...tab.querySelectorAll('td, th')].filter(e => { const r = b(e); return r.width && (r.right > cr.right + 1 || r.left < cr.left - 1); }).length; out.rows = tab.querySelectorAll('tr.pie-r').length; }
    return out; }, id); };
  const shot = async (p, id, name) => { if (!process.env.MIX_SHOTS) return; const el = await p.$('#' + id + ' .tr-two'); if (el) { await el.scrollIntoViewIfNeeded(); await p.waitForTimeout(300); await p.screenshot({ path: path.join(SHOTS, name + '-' + id + '-top.png') }); } const t = await p.$('#' + id + ' .tox-t'); if (t) { await (await t.evaluateHandle(e => e.closest('.esc-card'))).asElement().scrollIntoViewIfNeeded(); await p.waitForTimeout(300); await p.screenshot({ path: path.join(SHOTS, name + '-' + id + '-table.png') }); } };

  for (const width of [360, 390, 430]) {
    for (const id of PAGES) {
      await step('phone ' + width + ' px, ' + id + ': a slim mix card with a legend, a table that fits', async () => {
        const p = await open(width, true), r = await read(p, id); await shot(p, id, 'phone-' + width);
        ok(r.hasPie && r.hasTable, 'the mix card or the table is missing');
        ok(r.pieH <= 230, 'the mix card is ' + r.pieH + ' px high (at most 230)');
        ok(r.legend >= 1, 'no legend rows beside the ring');
        ok(r.svgTexts <= 1 && r.textOutside === 0, 'text over the ring: ' + r.svgTexts + ' texts, ' + r.textOutside + ' outside the hole');
        ok(r.rowWrap === 0 && r.rowOut === 0, 'legend rows wrap (' + r.rowWrap + ') or run out of the card (' + r.rowOut + ')');
        ok(r.tableScroll <= 1 && r.cellsOut === 0, 'the table runs past its card: scroll ' + r.tableScroll + ' px, ' + r.cellsOut + ' cells outside');
        ok(!p.errors.length, 'page errors: ' + p.errors.join(' | '));
        await p.context().close();
      });
    }
  }

  await step('phone 390 px: a legend row and the ring answer each other, and a second tap lets go', async () => {
    const p = await open(390, true); await p.evaluate(() => show('traction')); await p.waitForTimeout(1200);
    const c1 = () => p.evaluate(() => document.getElementById('f-c1').textContent);
    const total = await c1(); ok(/^\d+$/.test(total), 'the hole shows the total, got ' + total);
    await p.click('.pie-lr[data-k]'); await p.waitForTimeout(200);
    const sel = await c1(); ok(/^\d+%$/.test(sel), 'a tapped legend row shows its share in the hole, got ' + sel);
    ok(await p.evaluate(() => document.querySelectorAll('.pie-lr.on').length) === 1, 'the tapped legend row is marked');
    await p.click('.pie-lr[data-k]'); await p.waitForTimeout(200);
    ok(await c1() === total, 'a second tap goes back to the total');
    await p.context().close();
  });

  for (const id of PAGES) {
    await step('wide screen 1440 px, ' + id + ': a slim mix card beside the chart, the table fits', async () => {
      const p = await open(1440, false), r = await read(p, id); await shot(p, id, 'wide-1440');
      ok(r.hasPie && r.hasTable, 'the mix card or the table is missing');
      ok(r.pieH <= 230, 'the mix card is ' + r.pieH + ' px high (at most 230)');
      ok(r.svgTexts <= 1 && r.textOutside === 0, 'text over the ring');
      ok(r.rowWrap === 0 && r.rowOut === 0, 'legend rows wrap or run out of the card');
      ok(r.tableScroll <= 1 && r.cellsOut === 0, 'the table runs past its card');
      await p.context().close();
    });
  }

  await browser.close(); srv.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: process.env.MIX_SHOTS ? SHOTS : null, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
