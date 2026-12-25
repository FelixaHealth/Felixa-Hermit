// Checks the Community group of hermit-app/index.html in Chromium: one more folded group of the side menu under Analysis, and the frame that shows Phantom's own pages (served by the engine beside the job).
// Without Master (no /api/gate/products) nothing of it exists until a result carries result.phantom.pages_base. The engine's page and file routes are stubbed; the app is served from a static copy.
// Run: node hermit-app/checks/phantom_page_check.js   (needs Playwright; prints one JSON line and exits 1 on a failed check)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path');
const APP = path.join(__dirname, '..'), PORT = 19500 + Math.floor(Math.random() * 400);
const PHANTOM = { status: 'complete', pages_base: '/api/jobs/jobX/phantom/', page_keys: ['results', 'results/vibe', 'results/alerts', 'safety', 'track/escalation'], read: 12 };
(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: APP, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  const b = await chromium.launch(), cx = await b.newContext({ serviceWorkers: 'block', viewport: { width: 1700, height: 1150 } }), pg = await cx.newPage(), errs = [], bad = [], frames = [];
  const ok = (c, what) => { if (!c) bad.push(what); };
  pg.on('pageerror', e => errs.push(e.message));
  await pg.route('**/api/**', route => { const u = new URL(route.request().url()); const m = u.pathname.match(/^\/api\/jobs\/job[XY]\/phantom\/(.*)$/);
    if (m) { frames.push(m[1]); return route.fulfill({ status: 200, contentType: 'text/html', body: `<html><body style="margin:0;height:900px"><h1>Phantom page: ${m[1]}</h1></body></html>` }); }
    return route.fulfill({ status: 404, contentType: 'application/json', body: '{}' }); });
  await pg.goto(`http://127.0.0.1:${PORT}/index.html`); await pg.waitForTimeout(1500); await pg.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); });
  const has = id => pg.evaluate(i => !!document.getElementById(i), id), off = id => pg.evaluate(i => document.getElementById(i).classList.contains('ph-off'), id);
  const feed = (extra) => pg.evaluate(e => { const d = JSON.parse(document.getElementById('demo-result').textContent); window.setPatternResult({ ...d, ...e }, { source: 'test' }, []); }, extra);
  ok(await has('cm-fold') && await has('phantom'), 'the demo chat already has Community (its demo pages, packed in the file)');
  await feed({}); ok(!(await pg.locator('#cm-fold').isVisible()), 'nothing for a real result without Phantom');
  await feed({ family: 'both', phantom: { status: 'complete', read: 3 } }); ok(!(await pg.locator('#cm-fold').isVisible()), 'nothing while the result has Phantom numbers but no pages');
  await feed({ family: 'both', phantom: PHANTOM });
  ok(await pg.locator('#cm-fold').isVisible() && (await pg.locator('#cm-fold').textContent()).includes('Interactions'), 'the Community group appears');
  ok(await pg.evaluate(() => { const a = document.querySelector('.sb .nv.nvplus'), c = document.getElementById('cm-fold'); return a.nextElementSibling === c.parentNode && !!(c.compareDocumentPosition(document.getElementById('rp-fold')) & 4); }), 'it sits directly under Analysis, above Escalation');
  ok(await pg.locator('#cm-fold').getAttribute('aria-expanded') === 'false' && await pg.locator('#cm-items').isHidden(), 'it starts folded');
  ok(!await off('lv-fold') && !await off('hm-fold') && !await off('rp-fold') && !await off('ap-fold'), 'every Hermit group is still there');
  ok(await pg.locator('#phantom').evaluate(e => e.classList.contains('hide')), 'the Hermit page stays in view');
  await pg.locator('#cm-fold').click(); await pg.waitForTimeout(200);
  ok(await pg.locator('#cm-items').isVisible(), 'a click unfolds it');
  const items = await pg.locator('#cm-items .nv:not(.ph-off)').allTextContents(); ok(items.join('|') === 'Overview|Vibe Check|Badges & Alerts|High Risk|Heated Language', 'the menu lists only the pages this run has, in order: ' + items.join('|'));
  ok(!(await pg.locator('#cm-items').textContent()).match(/Trends|Conflict|De-escalation|Track/), 'no Trends, Conflict, De-escalation or Track');
  await pg.locator('#cm-fold').click(); await pg.waitForTimeout(600);
  ok(await pg.locator('#phantom').isVisible() && await pg.locator('main > section:not(.hide)').count() === 1, 'an item opens the page alone');
  ok((await pg.locator('#ph-frame').getAttribute('src')) === '/api/jobs/jobX/phantom/results', 'the frame loads the overview of this job');
  const f = pg.frameLocator('#ph-frame'); ok(/Phantom page: results/.test(await f.locator('h1').textContent()), 'the frame shows the page the engine sent');
  await pg.locator('#cm-items .nv', { hasText: 'Vibe Check' }).click(); await pg.waitForTimeout(600);
  ok((await pg.locator('#ph-frame').getAttribute('src')) === '/api/jobs/jobX/phantom/results/vibe' && frames.includes('results/vibe'), 'another item opens its page'); ok(await pg.locator('#cm-items .nv.on').count() === 1 && /Vibe/.test(await pg.locator('#cm-items .nv.on').textContent()), 'exactly the open item is marked');
  ok(await pg.locator('#ph-frame').evaluate(e => e.getBoundingClientRect().height) >= 880, 'the frame grows to the height of the page');
  await pg.evaluate(() => document.querySelector('.sb [data-s="radar"]').click()); await pg.waitForTimeout(400);
  ok(await pg.locator('#phantom').isHidden() && await pg.locator('#cm-items .nv.on').count() === 0, 'a Hermit item brings Hermit back and clears the mark');
  ok(await pg.locator('#cm-items').isHidden() && await pg.locator('#cm-fold').getAttribute('aria-expanded') === 'false', 'Community folds again, so the Hermit menu is as long as it was');
  ok(await pg.evaluate(() => ['lv-fold', 'hm-fold', 'rp-fold', 'ap-fold'].every(i => { const e = document.getElementById(i), c = document.getElementById(e.getAttribute('aria-controls')); return !e.classList.contains('ph-off') && !c.classList.contains('ph-off'); })), 'Live, Hermit, Reports and Appendix are all there');
  ok(await pg.evaluate(() => [...document.querySelectorAll('#rp-items > .nv')].map(b => b.dataset.s || b.id).join() === 'results,hermit,pmap,rf-fold,rm-fold,rd-fold,profiles') && /Escalation/.test(await pg.locator('#rp-fold').textContent()), 'Escalation lists its pages in the order: (Review under the title), Stage Chart, Pattern Map, Pre-toxic, Toxic, De-escalation, Individual Profiles (Insights is its own row below)');
  ok(await pg.evaluate(() => { const r = document.getElementById('rp-items'), l = document.getElementById('lv-fold'), a = document.getElementById('ap-fold'); return !!(r.compareDocumentPosition(l) & 4) && !!(l.compareDocumentPosition(a) & 4); }), 'Live sits under Reports, above Appendix');
  for (const [id, sec] of [['hermit', 'hermit'], ['profiles', 'profiles']]) { await pg.evaluate(i => document.querySelector(`#rp-items > .nv[data-s="${i}"]`).click(), id); await pg.waitForTimeout(300); ok(await pg.evaluate(() => document.querySelector('main > section:not(.hide)').id) === sec, id + ' opens from Escalation'); }
  await feed({ family: 'phantom', phantom: { ...PHANTOM, pages_base: '/api/jobs/jobY/phantom/' } }); await pg.waitForTimeout(500);
  ok(await off('hm-fold') && await off('rp-fold') && await pg.locator('#phantom').isVisible(), 'a Community-only result hides the Hermit groups and opens Community');
  await feed({}); await pg.waitForTimeout(500); ok(await pg.locator('#cm-fold').isHidden() && !await off('hm-fold') && await pg.locator('#phantom').isHidden(), 'a result without Phantom pages takes it all away again');
  ok(errs.length === 0, 'no script errors: ' + errs.join(' | '));
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
