// Checks the Community demo of hermit-app/index.html: while the app shows its demo chat, Community opens Phantom's own pages for that chat from inside the file (no engine),
// every page of the menu has content, links and filters inside a page open the next demo page, and a real result takes over from the demo.
// Run: node hermit-app/checks/community_demo_check.js   (needs Playwright; prints one JSON line and exits 1 on a failed check)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path');
const APP = path.join(__dirname, '..'), PORT = 19200 + Math.floor(Math.random() * 400);
(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: APP, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  const b = await chromium.launch(), bad = [], ok = (c, w) => { if (!c) bad.push(w); };
  const open = async phantom => { const cx = await b.newContext({ serviceWorkers: 'block', viewport: { width: 1400, height: 1000 } }), pg = await cx.newPage(), errs = [], reqs = []; pg.on('pageerror', e => errs.push(e.message)); pg.on('request', r => { if (/\/phantom\//.test(r.url())) reqs.push(r.url()); });
    await pg.route('**/api/**', r => r.fulfill({ status: 404, body: '{}' })); await pg.route('**/api/gate/products', r => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ hermit: true, phantom, requested: {} }) }));      // (the route made last answers first)
    await pg.goto(`http://127.0.0.1:${PORT}/index.html`); await pg.waitForTimeout(2500); await pg.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); }); return { pg, cx, errs, reqs }; };
  const frame = pg => pg.frames().find(f => f !== pg.mainFrame() && f.url() === 'about:srcdoc');
  const text = async pg => { const f = frame(pg); return f ? f.evaluate(() => ({ h1: (document.querySelector('h1') || {}).textContent || '', sig: (document.querySelector('#main') || document.body).innerText.replace(/\s+/g, ' ').slice(0, 160), len: document.body.innerText.length, svg: document.querySelectorAll('svg').length, note: /A sample chat: the numbers are an example/.test(document.body.innerText), pw: /Phantom|Vibe|Sentiment|Heated|Empathy|Health Score|Badges/.test(document.body.innerText) })) : null; };
  { const { pg, cx, errs, reqs } = await open(true);
    ok(await pg.locator('#cm-fold').isVisible(), 'the Community group is there on the demo chat');
    await pg.locator('#cm-fold').click(); await pg.locator('#cm-items [data-pk="results"]').click(); await pg.waitForTimeout(2500); let t = await text(pg);
    ok(t && t.len > 400 && t.svg > 5 && t.note && t.pw, 'the Overview row opens the overview of the demo chat with content and the demo note: ' + JSON.stringify(t));
    ok(await pg.locator('#phantom').evaluate(e => !e.classList.contains('hide')), 'and the Community page is the one in view');
    const seen = new Set();
    for (const name of ['Vibe Check', 'Sentiment', 'Badges & Alerts', 'Heated Language']) { await pg.locator('#cm-items .nv, #rp-items [data-pk]', { hasText: name }).first().click(); await pg.waitForTimeout(1300); t = await text(pg); seen.add(t && t.sig);
      ok(t && t.len > 500 && t.svg > 3 && t.note, name + ' has content: ' + JSON.stringify(t)); ok(await pg.locator('#cm-items .nv.on, #rp-items [data-pk].on').first().textContent().then(x => x.trim() === name).catch(() => false), name + ' is marked in the menu'); }
    ok(seen.size === 4, 'the four pages are four different pages: ' + seen.size);
    // a link inside a page opens the next demo page; a tab or filter of a page opens its variant
    await pg.locator('#cm-fold').click(); await pg.waitForTimeout(100);
    await pg.locator('#rp-items [data-pk]', { hasText: 'Heated Language' }).first().click(); await pg.waitForTimeout(1200); const f = frame(pg);
    const before = await f.evaluate(() => document.querySelector('h1').textContent); const hrefs = await f.evaluate(() => [...document.querySelectorAll('a[href^="#ph:"]')].map(a => a.getAttribute('href')).filter(h => h !== '#ph:~'));
    ok(hrefs.length > 5, 'a demo page links to other demo pages: ' + hrefs.length);
    const target = await f.evaluate(() => { const a = [...document.querySelectorAll('a[href^="#ph:"]')].find(a => a.getAttribute('href') !== '#ph:~' && a.offsetParent && /results|tone|category|safety/.test(a.getAttribute('href'))); if (!a) return null; const h = a.getAttribute('href'); a.click(); return h; });
    await pg.waitForTimeout(1200); const after = await text(pg); ok(target && after && after.len > 300, 'clicking a link inside a page opens another demo page: ' + target + ' ' + JSON.stringify(after));
    ok(reqs.length === 0, 'no request went to an engine for the demo: ' + reqs.join(' | '));
    ok(errs.length === 0, 'no script errors: ' + errs.join(' | ')); await cx.close(); }
  // an organization without Phantom does not get the demo
  { const { pg, cx } = await open(false); await pg.locator('#cm-fold').click(); await pg.locator('#cm-items [data-pk="results"]').click(); await pg.waitForTimeout(800); { const g = await pg.locator('#ph-gate').textContent(); ok(!frame(pg) && /not switched on/.test(g), 'without Phantom the page asks for access, no demo: frame=' + !!frame(pg) + ' gate=' + g.slice(0, 80)); } await cx.close(); }
  // a real result with Phantom pages takes over from the demo
  { const { pg, cx } = await open(true); await pg.locator('#cm-fold').click(); await pg.locator('#cm-items [data-pk="results"]').click(); await pg.waitForTimeout(2200);
    await pg.route('**/api/jobs/jobZ/phantom/**', r => r.fulfill({ status: 200, contentType: 'text/html', body: '<html><body><h1>Real page</h1></body></html>' }));
    await pg.evaluate(() => { const d = JSON.parse(document.getElementById('demo-result').textContent); window.setPatternResult({ ...d, family: 'both', phantom: { status: 'complete', pages_base: '/api/jobs/jobZ/phantom/', page_keys: ['results', 'results/vibe'], read: 5 } }, { source: 'live' }, []); });
    await pg.waitForTimeout(1500); ok(await pg.locator('#ph-frame').evaluate(e => !e.hasAttribute('srcdoc') && /jobZ\/phantom\//.test(e.getAttribute('src') || '')), 'a real result replaces the demo pages with its own'); await cx.close(); }
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
