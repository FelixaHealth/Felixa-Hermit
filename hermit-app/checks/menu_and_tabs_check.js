// Checks the bottom of the side menu of hermit-app/index.html in a real headless Chromium.
// Menu: three rows: Settings, Dark mode, and Login or Logout. Everybody who is signed in (the access code, a passkey, e-mail and password; a member or not)
//   gets Logout, and one press signs them out. Everybody else gets Login. The row stays hidden until the gateway has answered, so a signed-in person never sees Login flash by.
// The gateway is a stand-in here (page.route); the real one is checked in login_button_check.js.
// Run: node hermit-app/checks/menu_and_tabs_check.js   (needs Playwright; one line per step and a JSON summary; exit code 1 when a step failed)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path');
const APP = path.join(__dirname, '..'), PORT = 20400 + Math.floor(Math.random() * 400);
const bad = [], errs = []; let steps = 0;
const ok = (c, w) => { steps++; if (!c) { bad.push(w); console.log('FAIL  ' + w); } else console.log('ok    ' + w); };
const JSONR = (status, body) => ({ status, contentType: 'application/json', body: JSON.stringify(body) });
const WHO = {
  member: r => r.fulfill(JSONR(200, { members: [], can_manage: false, can_admin: false, you: 'ann@example.com', passcode: true })),          // signed in as a person
  code: r => r.fulfill(JSONR(200, { members: [], can_manage: true, can_admin: false, you: null, passcode: true })),                          // signed in with the access code: names nobody
  out: r => r.fulfill(JSONR(401, { code: 'locked', message: 'Enter your access code first.' })),                                              // the session has ended
  demo: r => r.fulfill(JSONR(404, {})),                                                                                                       // a plain demo page: nothing answers
};
// A page with the stand-in gateway. who: member | code | out | demo | slow (a member, after a pause). look: plain | gold.
async function open(browser, { who = 'member', look = 'plain', w = 1280, h = 800, logout = 'ok' } = {}) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, serviceWorkers: 'block', hasTouch: w < 500 }), pg = await ctx.newPage(), seen = { logout: 0, members: 0 };
  await ctx.addInitScript(look => {
    try { sessionStorage.setItem('hermit-welcomed', '1'); localStorage.setItem('hermit.look', look); } catch (e) { /* no storage */ }
    window.__rows = [];                                                   // every state the last row of the menu was in: 'wait' (hidden), or the word it showed
    const iv = setInterval(() => { const r = document.getElementById('sbf-login'); if (!r) return; clearInterval(iv); const note = () => window.__rows.push(r.classList.contains('sbf-wait') ? 'wait' : r.querySelector('.sbf-l').textContent); note(); new MutationObserver(note).observe(r, { attributes: true, childList: true, subtree: true, characterData: true }); }, 4);
  }, look);
  pg.on('pageerror', e => errs.push(e.message));
  const state = { who, logout };
  await pg.route('**/api/**', async route => { const u = new URL(route.request().url()), m = route.request().method();
    if (u.pathname === '/api/gate/members') { seen.members++; if (state.who === 'slow') { await new Promise(r => setTimeout(r, 900)); return WHO.member(route); } if (state.who === 'drop') return route.abort(); return WHO[state.who](route); }
    if (u.pathname === '/api/gate/logout' && m === 'POST') { seen.logout++; return state.logout === 'ok' ? route.fulfill(JSONR(200, { ok: true })) : route.fulfill(JSONR(500, {})); }
    if (u.pathname === '/api/gate/products') return route.fulfill(JSONR(200, { hermit: true, phantom: true, requested: { hermit: false, phantom: false } }));
    return route.fulfill(JSONR(404, {})); });
  await pg.goto('http://127.0.0.1:' + PORT + '/index.html');
  await pg.waitForSelector('#sbf-login', { state: 'attached' });
  return { ctx, pg, seen, state };
}
const drawer = async pg => { if (!(await pg.locator('.sb .sbf').isVisible())) { await pg.click('#menubtn'); await pg.waitForFunction(() => document.getElementById('sbar').classList.contains('open')); await pg.waitForTimeout(300); } };
const reads = (pg, word, ms = 8000) => pg.waitForFunction(w => { const r = document.getElementById('sbf-login'); return r && !r.classList.contains('sbf-wait') && r.querySelector('.sbf-l').textContent === w; }, word, { timeout: ms }).then(() => true, () => false);
const rows = pg => pg.evaluate(() => [...document.querySelectorAll('.sb .sbf .sbf-b')].filter(b => b.offsetParent && getComputedStyle(b).visibility !== 'hidden').map(b => b.querySelector('.sbf-l').textContent.trim()));
// the geometry of the rows: icon size and left edge, label left edge, row height and the step from one row to the next
const geometry = pg => pg.evaluate(() => [...document.querySelectorAll('.sb .sbf .sbf-b')].filter(b => b.offsetParent).map(b => { const s = b.querySelector('svg').getBoundingClientRect(), l = b.querySelector('.sbf-l').getBoundingClientRect(), r = b.getBoundingClientRect(); return { iw: s.width, ih: s.height, il: Math.round(s.left), ll: Math.round(l.left), top: r.top, h: r.height, right: r.right, bottom: r.bottom, lab: b.querySelector('.sbf-l').textContent.trim() }; }));

(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: APP, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  const browser = await chromium.launch();
  try {
    // ------------------------------------------------------------------ the menu, in both looks, on a computer
    for (const look of ['plain', 'gold']) {
      const { ctx, pg } = await open(browser, { look });
      ok(await reads(pg, 'Logout'), '[' + look + '] a signed-in person gets a last row that reads Logout');
      ok(JSON.stringify(await rows(pg)) === JSON.stringify(['Settings', 'Dark mode', 'Logout']), '[' + look + '] the rows are Settings, Dark mode, Logout, in that order');
      const g = await geometry(pg), step = g.length > 1 ? g[1].top - g[0].top : 0;
      ok(g.length === 3 && g.every(x => Math.abs(x.iw - 22) < .6 && Math.abs(x.ih - 22) < .6), '[' + look + '] all three icons are the same size (22 px)');
      ok(g.every(x => x.il === g[0].il && x.ll === g[0].ll), '[' + look + '] the icons line up in one column and the words in another');
      ok(g.every(x => x.h >= 44 && Math.abs(x.h - g[0].h) < 1) && g.every((x, i) => i === 0 || Math.abs(x.top - g[i - 1].top - step) < 1.5), '[' + look + '] the rows are equally tall (at least 44 px) and equally spaced');
      ok(await pg.evaluate(() => window.__rows.every(x => x !== 'Login') && window.__rows[window.__rows.length - 1] === 'Logout'), '[' + look + '] Login never showed while the page loaded');
      // Dark mode: the words stay, the state is in aria-pressed
      const lab = () => pg.textContent('#sbf-look .sbf-l'), pressed = () => pg.getAttribute('#sbf-look', 'aria-pressed'), dark = () => pg.evaluate(() => document.documentElement.classList.contains('hm'));
      const was = await dark(); ok((await lab()) === 'Dark mode', '[' + look + '] the row says Dark mode');
      await pg.click('#sbf-look'); await pg.waitForTimeout(250);
      ok((await dark()) === !was && (await pressed()) === String(!was) && (await lab()) === 'Dark mode', '[' + look + '] pressing it switches the look and the row still says Dark mode');
      await pg.click('#sbf-look'); await pg.waitForTimeout(250);
      ok((await dark()) === was && (await pressed()) === String(was) && (await lab()) === 'Dark mode', '[' + look + '] pressing it again switches back');
      await ctx.close();
    }
    // ------------------------------------------------------------------ who gets Logout and who gets Login
    { const { ctx, pg } = await open(browser, { who: 'member' });
      ok(await reads(pg, 'Logout') && (await pg.getAttribute('#sbf-login', 'title')).includes('ann@example.com') && (await pg.getAttribute('#sbf-login', 'aria-label')).startsWith('Logout'), 'a member who signed in gets Logout, and it says who they are');
      ok(await pg.getAttribute('#sbf-login', 'aria-haspopup') === null, 'Logout is an action, not a pop-up');
      await ctx.close(); }
    { const { ctx, pg } = await open(browser, { who: 'code' });
      ok(await reads(pg, 'Logout') && (await pg.getAttribute('#sbf-login', 'title')).includes('access code'), 'somebody who typed the access code gets Logout too');
      await ctx.close(); }
    { const { ctx, pg, seen } = await open(browser, { who: 'demo' });
      ok(await reads(pg, 'Login') && (await pg.getAttribute('#sbf-login', 'aria-haspopup')) === 'dialog', 'a demo page, where nothing answers, reads Login');
      await pg.click('#sbf-login');
      ok(await pg.waitForSelector('#login-d[open]', { timeout: 4000 }).then(() => true, () => false) && /not set up in this demo/.test(await pg.textContent('#lg-m')), 'and Login opens the demo dialog');
      ok(seen.logout === 0, 'which sends nothing to the gateway');
      await ctx.close(); }
    { const { ctx, pg } = await open(browser, { who: 'out' });
      ok(await reads(pg, 'Login') && (await pg.getAttribute('#sbf-login', 'aria-haspopup')) === null, 'when the session has ended the row reads Login');
      await Promise.all([pg.waitForURL('**/login.html**', { timeout: 6000 }).then(() => true, () => false).then(v => ok(v, 'and Login leads to the sign-in page')), pg.click('#sbf-login')]);
      await ctx.close(); }
    // ------------------------------------------------------------------ the row waits for the answer
    { const { ctx, pg } = await open(browser, { who: 'slow' });
      await pg.waitForTimeout(300);
      ok(await pg.evaluate(() => getComputedStyle(document.getElementById('sbf-login')).visibility) === 'hidden', 'while the gateway has not answered the last row is hidden');
      ok(await reads(pg, 'Logout'), 'then it appears as Logout');
      ok(await pg.evaluate(() => window.__rows.every(x => x !== 'Login')), 'and it never read Login on the way');
      await ctx.close(); }
    { const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, javaScriptEnabled: false }), pg = await ctx.newPage();           // the page's script cannot run at all
      await pg.goto('http://127.0.0.1:' + PORT + '/index.html'); await pg.waitForTimeout(5600);
      ok(await pg.evaluate(() => { const r = document.getElementById('sbf-login'); return getComputedStyle(r).visibility === 'visible' && r.querySelector('.sbf-l').textContent === 'Login'; }), 'if the page script cannot run, the last row still shows up after five seconds, reading Login');
      await ctx.close(); }
    // ------------------------------------------------------------------ one press signs out
    { const { ctx, pg, seen } = await open(browser, { who: 'member' }); await reads(pg, 'Logout');
      await Promise.all([pg.waitForURL('**/login.html', { timeout: 6000 }).then(() => true, () => false).then(v => ok(v, 'one press on Logout goes to the sign-in page')), pg.click('#sbf-login')]);
      ok(seen.logout === 1, 'after one request to sign out');
      ok(await pg.evaluate(() => !document.getElementById('login-d') || !document.getElementById('login-d').open), 'and no box was in the way');
      await ctx.close(); }
    { const { ctx, pg, seen, state } = await open(browser, { who: 'member', logout: 'fail' }); await reads(pg, 'Logout');
      await pg.click('#sbf-login');
      ok(await pg.waitForSelector('#login-d[open]', { timeout: 4000 }).then(() => true, () => false) && /Could not sign out/.test(await pg.textContent('#lg-m')) && (await pg.textContent('.lg-go')) === 'Sign out', 'when signing out fails, a box says so and offers Sign out');
      ok(await pg.evaluate(() => !document.getElementById('sbf-login').disabled) && (await pg.textContent('#sbf-login .sbf-l')) === 'Logout', 'and the row stays Logout, ready for another try');
      state.logout = 'ok';
      await Promise.all([pg.waitForURL('**/login.html', { timeout: 6000 }).then(() => true, () => false).then(v => ok(v, 'Sign out in the box finishes the job')), pg.click('.lg-go')]);
      ok(seen.logout === 2, 'with a second request');
      await ctx.close(); }
    // ------------------------------------------------------------------ the row follows the session
    { const { ctx, pg, state } = await open(browser, { who: 'member' }); await reads(pg, 'Logout');
      state.who = 'drop'; await pg.evaluate(() => document.dispatchEvent(new Event('visibilitychange'))); await pg.waitForTimeout(500);
      ok(await reads(pg, 'Logout', 1500), 'a short loss of the connection leaves Logout in place');
      state.who = 'out'; await pg.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
      ok(await reads(pg, 'Login', 3000), 'when the person comes back and the session has ended, the row reads Login');
      state.who = 'member'; await pg.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
      ok(await reads(pg, 'Logout', 3000), 'and Logout again when they have signed in elsewhere');
      await ctx.close(); }
    // ------------------------------------------------------------------ a phone: the menu is a drawer
    for (const look of ['plain', 'gold']) {
      const { ctx, pg } = await open(browser, { look, w: 390, h: 844 });
      await drawer(pg); ok(await reads(pg, 'Logout'), '[phone ' + look + '] the last row reads Logout');
      const g = await geometry(pg);
      ok(JSON.stringify(g.map(x => x.lab)) === JSON.stringify(['Settings', 'Dark mode', 'Logout']), '[phone ' + look + '] the rows are Settings, Dark mode, Logout');
      ok(g.every(x => x.right <= 390 && x.bottom <= 844 && Math.abs(x.iw - 22) < .6 && x.h >= 44), '[phone ' + look + '] every row is on the screen, 22 px icons, at least 44 px tall');
      await ctx.close();
    }
    // (the Hermit|Phantom tab bar is gone: Phantom is the Community group of the side menu, checked in phantom_page_check.js and phantom_tab_check.js)
  } catch (e) { bad.push('the check itself broke: ' + String(e).split('\n')[0]); console.log('FAIL  the check itself broke: ' + String(e).split('\n').slice(0, 3).join(' | ')); }
  ok(errs.length === 0, 'no script errors' + (errs.length ? ': ' + errs.slice(0, 3).join(' | ') : ''));
  await browser.close(); srv.kill();
  console.log(JSON.stringify({ steps, failed: bad.length, failures: bad }));
  process.exit(bad.length ? 1 : 0);
})();
