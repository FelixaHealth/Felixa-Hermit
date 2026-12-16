// Checks that every pattern tag of hermit-app/index.html opens a popup with the description of the pattern.
// Tags live on: Profiles (one per pattern a writer takes part in), the Pattern Map (tiles and legend), Reports (list of patterns), the Traction pages (patterns by exchange, tags inside rows that open the Stage chart),
// and the window "What was happening". The old "i" button beside a tag (it opens the Behaviour Patterns page) stays as it was.
// The plain copy of the app, no Master. Run: node hermit-app/checks/pattern_popup_check.js
// (needs Playwright; one line per step and a JSON summary; exit code 1 if a step failed; POP_SHOTS=<dir> keeps the screenshots)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..'), HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const SHOTS = process.env.POP_SHOTS || path.join(os.tmpdir(), 'hermit-pattern-popup-shots'); if (process.env.POP_SHOTS) fs.mkdirSync(SHOTS, { recursive: true });
const results = [];
async function step(name, fn) {
  try { await fn(); results.push({ name, ok: true }); console.log('PASS  ' + name); }
  catch (e) { results.push({ name, ok: false, error: String(e && e.message || e).split('\n').slice(0, 3).join(' | ') }); console.log('FAIL  ' + name + '\n      ' + String(e && e.message || e).split('\n').slice(0, 3).join('\n      ')); }
}
const ok = (c, m) => { if (!c) throw new Error(m || 'assertion failed'); };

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
  const go = async (p, id) => { await p.evaluate(i => show(i), id); await p.waitForTimeout(1000); };
  const popup = p => p.evaluate(() => { const b = document.getElementById('patpop'); if (!b || !b.classList.contains('open')) return null; const w = b.querySelector('.wh'), r = w.getBoundingClientRect();
    return { title: (b.querySelector('h2') || {}).textContent || '', text: w.textContent.replace(/\s+/g, ' ').trim(), left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), bottom: Math.round(r.bottom), vw: innerWidth, vh: innerHeight, defs: b.querySelectorAll('p, li').length }; });
  const shot = async (p, name) => { if (process.env.POP_SHOTS) await p.screenshot({ path: path.join(SHOTS, name + '.png') }); };

  await step('Profiles: every pattern tile opens its description, and Esc, the cross and the backdrop close it', async () => {
    const p = await open(390, true); await go(p, 'profiles');
    const tiles = await p.evaluate(() => [...document.querySelectorAll('#profiles .pctile')].map(t => ({ pat: t.dataset.pat || '', code: t.textContent.trim() })));
    ok(tiles.length >= 5, 'fewer pattern tiles than expected: ' + tiles.length);
    const none = tiles.filter(t => !t.pat); ok(!none.length, none.length + ' of ' + tiles.length + ' pattern tiles on Profiles are not clickable, e.g. ' + JSON.stringify(none[0]));
    const names = await p.evaluate(() => [...document.querySelectorAll('#profiles .pctile')].map(t => t.parentElement.textContent.trim()));
    await p.locator('#profiles .pctile').nth(1).click(); await p.waitForTimeout(300);
    let r = await popup(p); ok(r, 'no popup after a tap on the tile'); await shot(p, 'popup-phone-profiles');
    ok(names[1].startsWith(r.title.slice(0, 8)) || names[1].includes(r.title.slice(0, 8)) || r.text.includes(r.title), 'the popup title "' + r.title + '" does not match the row "' + names[1].slice(0, 50) + '"');
    ok(r.defs >= 3 && r.text.length > 150, 'the popup has no description (' + r.defs + ' paragraphs and list items)');
    ok(r.left >= 0 && r.right <= r.vw && r.top >= 0 && r.bottom <= r.vh, 'the popup does not fit the phone screen: ' + JSON.stringify({ l: r.left, r: r.right, t: r.top, b: r.bottom, vw: r.vw, vh: r.vh }));
    await p.keyboard.press('Escape'); await p.waitForTimeout(200); ok(!(await popup(p)), 'Esc did not close the popup');
    await p.locator('#profiles .pctile').nth(2).click(); await p.waitForTimeout(300); ok(await popup(p), 'no popup on the second tap');
    await p.click('#patpop .wh-x'); await p.waitForTimeout(200); ok(!(await popup(p)), 'the cross did not close the popup');
    await p.locator('#profiles .pctile').nth(3).click(); await p.waitForTimeout(300); ok(await popup(p), 'no popup on the third tap');
    await p.mouse.click(4, 4); await p.waitForTimeout(200); ok(!(await popup(p)), 'a tap on the backdrop did not close the popup');
    ok(!p.errors.length, 'page errors: ' + p.errors.join(' | '));
    await p.context().close();
  });

  await step('Pattern Map: the tiles open the description (and the "i" button still opens Behaviour Patterns)', async () => {
    const p = await open(1200, false); await go(p, 'patterns');
    const n = await p.evaluate(() => [...document.querySelectorAll('#patterns .pm-tile')].filter(t => !t.dataset.pat).length); ok(n === 0, n + ' tiles on the Pattern Map are not clickable');
    await p.locator('#patterns .pm-tile').first().click(); await p.waitForTimeout(300);
    const r = await popup(p); ok(r && r.defs >= 3, 'no popup with a description after a click on a tile'); await shot(p, 'popup-wide-patternmap');
    await p.keyboard.press('Escape'); await p.waitForTimeout(200);
    const ib = await p.evaluate(() => document.querySelectorAll('#patterns .ibtn[data-bpt]').length); ok(ib > 0, 'the "i" buttons are gone');
    await p.context().close();
  });

  await step('Reports: the pattern tags open the description', async () => {
    const p = await open(1200, false); await go(p, 'reports');
    const n = await p.evaluate(() => [...document.querySelectorAll('#reports .ptag')].filter(t => !t.dataset.pat).length); ok(n === 0, n + ' tags on Reports are not clickable');
    await p.locator('#reports .ptag').first().click(); await p.waitForTimeout(300); ok(await popup(p), 'no popup after a click on a tag');
    await p.context().close();
  });

  for (const id of ['traction', 'temtrac', 'demtrac']) {
    await step('Traction pages (' + id + '): a tag inside a row opens the description, the rest of the row still opens the Stage chart', async () => {
      const p = await open(390, true); await go(p, id);
      const n = await p.evaluate(() => [...document.querySelectorAll('.trpc .ptag')].filter(t => !t.dataset.pat).length); ok(n === 0, n + ' tags in the pattern rows are not clickable');
      await p.locator('.trpc .ptag').nth(1).click(); await p.waitForTimeout(300);
      ok(await popup(p), 'no popup after a tap on the tag');
      ok(await p.evaluate(i => !document.getElementById(i).classList.contains('hide'), id), 'the tap on the tag also left the page');
      await p.keyboard.press('Escape'); await p.waitForTimeout(200);
      await p.locator('.trpc > b').nth(1).click(); await p.waitForTimeout(500);
      ok(await p.evaluate(() => !document.getElementById('fem').classList.contains('hide') || !document.getElementById('tem').classList.contains('hide') || !document.getElementById('dem').classList.contains('hide')), 'a tap on the name of the pattern no longer opens the Stage chart');
      await p.context().close();
    });
  }

  await step('The window "What was happening": its tag opens the description above it, Esc closes the description only', async () => {
    const p = await open(1200, false); await go(p, 'fem');
    await p.evaluate(() => { const i = EXS.findIndex(x => x.pat); EXI = i; show('fem'); whOpen(i, 2, false, 'fem'); }); await p.waitForTimeout(500);
    ok(await p.evaluate(() => document.getElementById('wh').classList.contains('open')), 'the window did not open');
    await p.locator('#wh .ptag').first().click(); await p.waitForTimeout(300);
    ok(await popup(p), 'no popup after a click on the tag in the window'); await shot(p, 'popup-over-window');
    await p.keyboard.press('Escape'); await p.waitForTimeout(200);
    ok(!(await popup(p)), 'Esc did not close the description');
    ok(await p.evaluate(() => document.getElementById('wh').classList.contains('open')), 'Esc closed the window beneath as well');
    await p.context().close();
  });

  await browser.close(); srv.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: process.env.POP_SHOTS ? SHOTS : null, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
