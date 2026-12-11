// Checks the Phantom tab of hermit-app/index.html when Master says what the organization has (GET /api/gate/products).
// No Phantom: the tab is pale, opens a page with the whole Phantom logo and "Request access", and one click sends the request. A person who has a code types it on the same page: a wrong code, too many tries,
// an ended session and a lost connection each say so in plain words and keep what was typed; the right code switches Phantom on and the page says so. Phantom on but no result yet: the tab is normal and says to run an analysis.
// Opened from the website, where the products come through the licence token and there is no gateway code route, the request page offers no code box.
// Run: node hermit-app/checks/phantom_tab_check.js   (needs Playwright; prints one JSON line and exits 1 on a failed check)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path');
const APP = path.join(__dirname, '..'), STATIC = path.join(__dirname, '..', '..', 'engine', 'phantom', 'static'), PORT = 19900 + Math.floor(Math.random() * 400);
// How the logo on the request page is drawn: the whole picture (square, nothing cut off, not faded, not clipped to a circle) and, by pixels, the orange lettering under the frog.
const logoInfo = pg => pg.evaluate(() => { const c = document.querySelector('#ph-gate .ph-logo'), i = c && c.querySelector('img'); if (!i) return null;
  const cr = c.getBoundingClientRect(), ir = i.getBoundingClientRect(); let o = 1; for (let e = i; e && e.id !== 'phantom'; e = e.parentElement) o *= +getComputedStyle(e).opacity;
  return { nat: i.naturalWidth, w: ir.width, h: ir.height, fit: getComputedStyle(i).objectFit, opacity: o, radiusShare: (parseFloat(getComputedStyle(c).borderRadius) || 0) / cr.width, left: cr.left, right: cr.right, vw: innerWidth,
    inside: ir.left >= cr.left - 1 && ir.top >= cr.top - 1 && ir.right <= cr.right + 1 && ir.bottom <= cr.bottom + 1 }; });
const lettering = async pg => { const b64 = (await pg.locator('#ph-gate .ph-logo').screenshot()).toString('base64');
  return pg.evaluate(async b64 => { const im = new Image(); im.src = 'data:image/png;base64,' + b64; await im.decode(); const c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
    const x = c.getContext('2d'); x.drawImage(im, 0, 0); const d = x.getImageData(0, Math.floor(im.height * 0.62), im.width, Math.floor(im.height * 0.34)).data; let n = 0;
    for (let k = 0; k < d.length; k += 4) if (d[k] > 220 && d[k + 1] > 90 && d[k + 1] < 195 && d[k + 2] < 90) n++; return n / (d.length / 4); }, b64); };
// Where the code box and its Activate button sit, and whether the request page's own content is wider than the page it sits in (the app as a whole already scrolls sideways below 380 px: the closed chat panel waits outside the screen).
const boxInfo = pg => pg.evaluate(() => { const r = e => { const b = document.querySelector(e).getBoundingClientRect(); return { l: b.left, r: b.right, w: b.width, t: b.top, b: b.bottom }; };
  const g = document.getElementById('ph-gate'); const i = document.getElementById('ph-code-in'); return { inp: r('#ph-code-in'), act: r('#ph-code button'), vw: innerWidth, fits: i.scrollWidth <= i.clientWidth, more: r('#ph-gate .ph-req'), gate: { sw: g.scrollWidth, cw: g.clientWidth } }; });
// answers: what Master says to each typed code, in turn: a status number, or 'abort' when the connection drops. 200 also switches Phantom on in the mocked product list.
async function run(prod, bad, errs, posts, codes = [], answers = [], viaLicence = false) {
  const b = await chromium.launch(), ctx = await b.newContext({ viewport: { width: 1500, height: 1000 }, serviceWorkers: 'block' }), pg = await ctx.newPage();   // no service worker: its own fetches would skip the routes below
  pg.setDefaultTimeout(4000); pg.on('pageerror', e => errs.push(e.message));
  await pg.route('**/api/**', route => { const u = new URL(route.request().url()), r = route.request();
    if (u.pathname === '/api/gate/products') return viaLicence ? route.fulfill({ status: 404, contentType: 'application/json', body: '{}' }) : route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(prod) });
    if (u.pathname === '/api/gate/products/request' && r.method() === 'POST') { posts.push(r.postData()); return route.fulfill({ status: 201, contentType: 'application/json', body: '{"state":"requested"}' }); }
    if (u.pathname === '/api/gate/products/code' && r.method() === 'POST') { codes.push(r.postData()); const a = answers.shift(); if (a === 'abort') return route.abort('failed'); if (a === 200) prod.phantom = true;
      return route.fulfill({ status: a || 404, contentType: 'application/json', body: a === 200 ? '{"state":"ready"}' : JSON.stringify({ code: a === 429 ? 'too_many' : 'bad_code', message: 'x' }) }); }
    return route.fulfill({ status: 404, contentType: 'application/json', body: '{}' }); });
  await pg.route('**/phantom-static/icon-*.png', route => route.fulfill({ path: path.join(STATIC, path.basename(new URL(route.request().url()).pathname)), contentType: 'image/png' }));
  if (viaLicence) await ctx.addInitScript(p => {   // the app opened from the website: no gateway on its host, the product list comes through the licence token (HermitLicense.products)
    const stub = { on: () => false, paid: () => true, gate: () => true, feat: () => true, features: () => ({}), refuseOption: () => { }, use: () => true, reasonText: () => '', openSettings: () => { }, products: async () => ({ status: 200, ok: true, json: p }) };
    Object.defineProperty(window, 'HermitLicense', { configurable: true, get() { return stub; }, set() { } }); }, prod);
  await ctx.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { } });   // a person past the welcome page; a removed welcome page would still swallow every Enter key (its handler listens on the document)
  await pg.goto(`http://127.0.0.1:${PORT}/index.html`); await pg.waitForTimeout(1500);
  return { b, pg };
}
(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: APP, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  const bad = [], errs = [], posts = []; const ok = (c, w) => { if (!c) bad.push(w); }; let b = null;
  try {
    // 1. no Phantom
    let pg; ({ b, pg } = await run({ hermit: true, phantom: false, requested: { hermit: false, phantom: false } }, bad, errs, posts));
    ok(await pg.locator('#ph-tabs').isVisible() && await pg.locator('#ph-tabs button').count() === 2, 'both tabs show without any result');
    const tabP = pg.locator('#ph-tabs button').nth(1);
    ok(await tabP.evaluate(e => e.classList.contains('ph-pale') && +getComputedStyle(e).opacity < 0.6), 'the Phantom tab is pale without Phantom');
    await tabP.click(); await pg.waitForTimeout(400);
    ok(await pg.locator('#ph-gate').isVisible() && await pg.locator('#ph-frame').isHidden(), 'the tab opens the request page, not the frame');
    ok(await pg.locator('#ph-gate .ph-req').textContent() === 'Request access', 'the button says Request access');
    ok(await pg.locator('#ph-menu').isHidden(), 'no Phantom menu without Phantom');
    await pg.waitForFunction(() => { const i = document.querySelector('#ph-gate .ph-logo img'); return i && i.complete && i.naturalWidth > 0; }, null, { timeout: 5000 }).catch(() => { });
    let lg = await logoInfo(pg);
    ok(lg && lg.nat >= 500, 'the request page shows the large logo file');
    ok(lg && lg.w >= 120 && Math.abs(lg.w - lg.h) < 2 && lg.inside && lg.fit === 'contain', 'the whole logo is drawn: square, at least 120 px, nothing outside its frame');
    ok(lg && lg.opacity === 1, 'the logo is not faded');
    ok(lg && lg.radiusShare < 0.25, 'the frame is a rounded square, not a circle that cuts the lettering');
    const share = await lettering(pg); ok(share > 0.08, 'the orange lettering under the frog shows (' + share.toFixed(3) + ' of its band)');
    await pg.setViewportSize({ width: 390, height: 800 }); await pg.waitForTimeout(300); lg = await logoInfo(pg);
    ok(lg && lg.left >= 0 && lg.right <= lg.vw && lg.w >= 100 && lg.inside, 'on a phone the whole logo fits the screen (' + (lg && Math.round(lg.w)) + ' px)');
    await pg.setViewportSize({ width: 1500, height: 1000 }); await pg.waitForTimeout(300);
    await pg.locator('#ph-gate .ph-req').click(); await pg.waitForTimeout(400);
    ok(posts.length === 1 && JSON.parse(posts[0]).product === 'phantom', 'one click sends one request for Phantom');
    ok((await pg.locator('#ph-gate .ph-req').textContent()) === 'Access requested' && await pg.locator('#ph-gate .ph-req').isDisabled(), 'the button then says Access requested and stays off');
    await pg.locator('#ph-tabs button').first().click(); await pg.waitForTimeout(400);
    ok(await pg.locator('#phantom').isHidden(), 'the Hermit tab brings Hermit back');
    await b.close();
    // 2. already asked: the button is off, a code still works
    ({ b, pg } = await run({ hermit: true, phantom: false, requested: { hermit: false, phantom: true } }, bad, errs, posts));
    await pg.locator('#ph-tabs button').nth(1).click(); await pg.waitForTimeout(400);
    ok((await pg.locator('#ph-gate .ph-req').textContent()) === 'Access requested' && await pg.locator('#ph-gate .ph-req').isDisabled(), 'an earlier request shows Access requested');
    ok(await pg.locator('#ph-gate .ph-more').isVisible(), 'a person who already asked can still open the code box');
    await b.close();
    // 3. Phantom on, no result yet
    ({ b, pg } = await run({ hermit: true, phantom: true, requested: { hermit: false, phantom: false } }, bad, errs, posts));
    ok(await pg.locator('#ph-tabs button').nth(1).evaluate(e => !e.classList.contains('ph-pale')), 'the Phantom tab is normal with Phantom');
    await pg.locator('#ph-tabs button').nth(1).click(); await pg.waitForTimeout(400);
    ok(/Run an analysis/.test(await pg.locator('#ph-gate').textContent()) && await pg.locator('#ph-gate button').count() === 0, 'with Phantom and no result the page says to run an analysis');
    ok(await pg.locator('#ph-code').count() === 0, 'with Phantom there is no code box');
    await b.close();
    // 4. Phantom on, the run failed for Phantom only
    ({ b, pg } = await run({ hermit: true, phantom: true, requested: { hermit: false, phantom: false } }, bad, errs, posts));
    await pg.evaluate(() => { const d = JSON.parse(document.getElementById('demo-result').textContent); window.setPatternResult({ ...d, family: 'both', phantom: { status: 'failed', message: 'The reader stopped answering.' } }, { source: 'test' }, []); });
    await pg.locator('#ph-tabs button').nth(1).click(); await pg.waitForTimeout(400);
    ok(/could not read this chat/.test(await pg.locator('#ph-gate').textContent()) && /reader stopped answering/.test(await pg.locator('#ph-gate').textContent()) && /Hermit results are complete/.test(await pg.locator('#ph-gate').textContent()), 'a failed Phantom run says why and that Hermit is complete');
    await b.close();
    // 5. the app opened from the website: the products come through the licence token and the code route belongs to the gateway, so the request page keeps Request access and offers no code box
    ({ b, pg } = await run({ hermit: true, phantom: false, requested: { hermit: false, phantom: false } }, bad, errs, posts, [], [], true));
    await pg.locator('#ph-tabs button').nth(1).click(); await pg.waitForTimeout(400);
    ok(await pg.locator('#ph-gate .ph-req').textContent() === 'Request access' && await pg.locator('#ph-gate .ph-more').count() === 0 && await pg.locator('#ph-code').count() === 0, 'read through the licence token the request page keeps Request access and offers no code box');
    await b.close();
    // 6. the code box: a person who has a code types it, and Master answers
    const codes = [], answers = [404, 429, 401, 500, 'abort', 200];
    ({ b, pg } = await run({ hermit: true, phantom: false, requested: { hermit: false, phantom: false } }, bad, errs, posts, codes, answers));
    const tab = pg.locator('#ph-tabs button').nth(1), more = pg.locator('#ph-gate .ph-more'), box = pg.locator('#ph-code'), inp = pg.locator('#ph-code-in'), act = pg.locator('#ph-code button'), msg = pg.locator('#ph-gate .ph-msg');
    await tab.click(); await pg.waitForTimeout(400);
    ok(await more.isVisible() && await more.textContent() === 'Have a code?' && await box.isHidden(), 'the request page offers "Have a code?" and keeps the field out of the way');
    ok(await pg.locator('#ph-gate .ph-req').isVisible() && await more.getAttribute('aria-expanded') === 'false', 'the request button stays the main action');
    const mb = await more.boundingBox(), rb = await pg.locator('#ph-gate .ph-req').boundingBox(); ok(mb && rb && mb.y >= rb.y + rb.height && Math.abs((mb.x + mb.width / 2) - (rb.x + rb.width / 2)) < 3, 'the link sits under the request button, centred on it');
    await more.click();
    ok(await box.isVisible() && await more.isHidden() && await inp.isVisible() && await act.isVisible() && await act.textContent() === 'Activate', 'the link opens a field and an Activate button');
    ok(await inp.evaluate(e => e === document.activeElement && e.autocomplete === 'off' && e.type === 'text' && e.labels.length === 1 && e.labels[0].textContent === 'Have a code?'), 'the field has focus, a label, and is not offered to the browser for autofill');
    let bx = await boxInfo(pg);
    ok(Math.abs(bx.inp.t - bx.act.t) < 2 && Math.abs((bx.inp.b - bx.inp.t) - (bx.act.b - bx.act.t)) < 2 && bx.act.l > bx.inp.r, 'on a wide screen the field and the button sit in one row at the same height: ' + JSON.stringify(bx));
    await act.click(); await pg.waitForTimeout(200);
    ok(codes.length === 0 && /Type your code first/.test(await msg.textContent()), 'an empty field sends nothing and says what to do');
    await inp.fill('abcd efgh jkmn'); await inp.press('Enter'); await pg.waitForTimeout(400);
    ok(codes.length === 1 && JSON.stringify(JSON.parse(codes[0])) === JSON.stringify({ product: 'phantom', code: 'abcd efgh jkmn' }), 'Enter sends the code to Master with the product');
    ok(/not valid/.test(await msg.textContent()) && await msg.evaluate(e => e.classList.contains('bad')), 'a wrong code is called not valid');
    ok(await inp.inputValue() === 'abcd efgh jkmn' && await inp.isEnabled() && await inp.evaluate(e => !e.readOnly && e === document.activeElement) && await act.isEnabled() && await act.textContent() === 'Activate', 'the typed code stays, ready for another try');
    ok(await pg.locator('#ph-gate .ph-title').textContent() === 'Phantom is not switched on for your organization' && await tab.evaluate(e => e.classList.contains('ph-pale')), 'a wrong code leaves the request page as it was');
    let n = 1; for (const [want, why] of [[/Too many tries/, 'too many tries'], [/session ended/, 'a session that ended'], [/did not go through/, 'a server error'], [/did not go through/, 'a lost connection']]) {
      await act.click(); await pg.waitForTimeout(400); n++; const t = await msg.textContent(); ok(codes.length === n && want.test(t) && await msg.evaluate(e => e.classList.contains('bad')), why + ' is said in plain words: "' + t + '"'); }
    await pg.setViewportSize({ width: 390, height: 800 }); await pg.waitForTimeout(300); bx = await boxInfo(pg);
    ok(bx.inp.l >= 0 && bx.inp.r <= bx.vw && bx.act.l >= 0 && bx.act.r <= bx.vw && bx.gate.sw <= bx.gate.cw + 1 && bx.act.t > bx.inp.b - 1 && bx.inp.w >= 250 && bx.fits, 'on a phone the field takes the width, shows the whole code, and the button sits under it: ' + JSON.stringify(bx));
    await pg.setViewportSize({ width: 320, height: 700 }); await pg.waitForTimeout(300); bx = await boxInfo(pg);
    ok(bx.inp.l >= 0 && bx.inp.r <= bx.vw && bx.act.l >= 0 && bx.act.r <= bx.vw && bx.gate.sw <= bx.gate.cw + 1 && bx.act.t > bx.inp.b - 1 && bx.inp.w >= 220 && bx.fits, 'on a very narrow screen the field and the button still fit: ' + JSON.stringify(bx));
    await pg.setViewportSize({ width: 1500, height: 1000 }); await pg.waitForTimeout(300);
    await pg.locator('#ph-tabs button').first().click(); await pg.waitForTimeout(300); await tab.click(); await pg.waitForTimeout(400);
    ok(await box.isVisible() && await inp.inputValue() === 'abcd efgh jkmn', 'leaving the page and coming back keeps the field open with the code in it');
    await act.click(); await pg.waitForTimeout(500);
    ok(codes.length === 6 && JSON.parse(codes[5]).code === 'abcd efgh jkmn' && posts.length === 1, 'the sixth try sends the same code again');
    ok(await pg.locator('#ph-gate .ph-title').textContent() === 'Phantom is switched on' && /Run an analysis/.test(await pg.locator('#ph-gate').textContent()) && await pg.locator('#ph-gate button').count() === 0, 'the right code switches Phantom on at once: the page says so and asks for an analysis');
    ok(await tab.evaluate(e => !e.classList.contains('ph-pale')), 'the Phantom tab is no longer pale');
    ok(await pg.evaluate(() => !!document.activeElement && document.activeElement.classList.contains('ph-title')), 'focus moves to the new heading');
    await pg.locator('#ph-tabs button').first().click(); await pg.waitForTimeout(300); await tab.click(); await pg.waitForTimeout(400);
    ok(await pg.locator('#ph-gate .ph-title').textContent() === 'Phantom is switched on' && await pg.locator('#ph-code').count() === 0, 'coming back later the page still shows Phantom on, and the code box is gone');
    await b.close(); b = null;
    ok(errs.length === 0, 'no script errors: ' + errs.join(' | '));
  } catch (e) { bad.push('the check stopped: ' + String(e && e.message).split('\n')[0]); }
  finally { if (b) await b.close().catch(() => { }); srv.kill(); }
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); process.exit(bad.length ? 1 : 0);
})();
