// Checks the bottom of the side menu and the Hermit / Phantom tabs of hermit-app/index.html in a real headless Chromium.
// Menu: four rows, the same as in the Phantom app: Settings, Help, Dark mode, and Login or Logout. Everybody who is signed in (the access code, a passkey, e-mail and password; a member or not)
//   gets Logout, and one press signs them out. Everybody else gets Login. The row stays hidden until the gateway has answered, so a signed-in person never sees Login flash by.
// Tabs: the crab and the frog alone, with no words and no lettering, so nothing is cut off (a round tab used to slice "HERMIT" and "FELIXA"; a narrow screen used to cut the note).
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
      ok(JSON.stringify(await rows(pg)) === JSON.stringify(['Settings', 'Help', 'Dark mode', 'Logout']), '[' + look + '] the rows are Settings, Help, Dark mode, Logout, in that order');
      const g = await geometry(pg), step = g.length > 1 ? g[1].top - g[0].top : 0;
      ok(g.length === 4 && g.every(x => Math.abs(x.iw - 22) < .6 && Math.abs(x.ih - 22) < .6), '[' + look + '] all four icons are the same size (22 px)');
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
      // Help: the how-to pages of the Appendix
      await pg.click('#sbf-help'); await pg.waitForTimeout(400);
      ok(await pg.evaluate(() => { const s = [...document.querySelectorAll('main > section')].filter(x => !x.classList.contains('hide')).map(x => x.id), h = document.querySelector('main > section:not(.hide) h1'); return s.length === 1 && s[0] === 'manual' && h && h.textContent.trim() === 'Running an analysis' && document.getElementById('ap-fold').getAttribute('aria-expanded') === 'true'; }), '[' + look + '] Help opens the page Running an analysis, with the Appendix open');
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
      await Promise.all([pg.waitForURL('**/login.html#account', { timeout: 6000 }).then(() => true, () => false).then(v => ok(v, 'and Login leads to the sign-in page')), pg.click('#sbf-login')]);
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
      ok(JSON.stringify(g.map(x => x.lab)) === JSON.stringify(['Settings', 'Help', 'Dark mode', 'Logout']), '[phone ' + look + '] the rows are Settings, Help, Dark mode, Logout');
      ok(g.every(x => x.right <= 390 && x.bottom <= 844 && Math.abs(x.iw - 22) < .6 && x.h >= 44), '[phone ' + look + '] every row is on the screen, 22 px icons, at least 44 px tall');
      await pg.click('#sbf-help'); await pg.waitForTimeout(500);
      ok(await pg.evaluate(() => !document.getElementById('sbar').classList.contains('open') && !!document.querySelector('#manual:not(.hide)')), '[phone ' + look + '] Help opens its page and closes the drawer');
      await ctx.close();
    }

    // ------------------------------------------------------------------ the tabs: the animals alone
    for (const look of ['plain', 'gold']) {
      const { ctx, pg } = await open(browser, { look }); await pg.waitForSelector('#ph-tabs button');
      await pg.waitForFunction(() => [...document.querySelectorAll('#ph-tabs img')].length === 2 && [...document.querySelectorAll('#ph-tabs img')].every(i => i.complete && i.naturalWidth > 0), null, { timeout: 6000 }).catch(() => { });
      const t = await pg.evaluate(() => [...document.querySelectorAll('#ph-tabs button')].map(b => { const i = b.querySelector('img'), br = b.getBoundingClientRect(), ir = i.getBoundingClientRect();
        return { role: b.getAttribute('role'), label: b.getAttribute('aria-label'), title: b.title, text: b.textContent.trim(), imgs: b.querySelectorAll('img').length, alt: i.getAttribute('alt'), nat: [i.naturalWidth, i.naturalHeight], src: i.src.slice(0, 22), w: br.width, h: br.height, selected: b.getAttribute('aria-selected'),
          inside: ir.left >= br.left + 6 && ir.right <= br.right - 6 && ir.top >= br.top + 4 && ir.bottom <= br.bottom - 4, imgw: ir.width, imgh: ir.height }; }));
      ok(t.length === 2 && t[0].label === 'Hermit' && t[1].label === 'Phantom' && t.every(x => x.role === 'tab' && x.title === x.label), '[' + look + '] the two tabs are named Hermit and Phantom for screen readers and the tooltip');
      ok(t.every(x => x.text === '' && x.imgs === 1 && x.alt === ''), '[' + look + '] and show no words, only the animal');
      ok(t.every(x => x.src === 'data:image/webp;base64' && x.nat[0] > 0 && x.nat[0] / x.nat[1] > 1.15), '[' + look + '] the pictures are the crab and the frog alone (landscape crops, no square logo with lettering)');
      ok(t.every(x => x.inside && x.imgh >= 30 && x.imgw >= 38), '[' + look + '] each animal sits whole inside its tab, with room around it');
      ok(t.every(x => x.w >= 44 && x.h >= 44) && t[0].selected === 'true' && t[1].selected === 'false', '[' + look + '] the tabs are big enough to tap, and Hermit is the chosen one');
      await pg.click('#ph-tabs button:nth-of-type(2)'); await pg.waitForTimeout(300);
      ok(await pg.evaluate(() => { const b = [...document.querySelectorAll('#ph-tabs button')]; return b[1].getAttribute('aria-selected') === 'true' && b[0].getAttribute('aria-selected') === 'false'; }), '[' + look + '] pressing the frog chooses Phantom');
      await ctx.close();
    }
    // the strip at every width: nothing sticks out, nothing is covered, the note is whole
    for (const w of [1280, 1024, 901, 900, 768, 414, 390, 375, 360, 320]) {
      const { ctx, pg } = await open(browser, { w, h: 800 }); await pg.waitForSelector('#ph-tabs button'); await pg.waitForTimeout(250);
      const s = await pg.evaluate(() => { const bar = document.getElementById('ph-tabs'), br = bar.getBoundingClientRect(), note = bar.querySelector('.ph-note').getBoundingClientRect(), mb = document.getElementById('mbar'), mr = mb.getBoundingClientRect(), vw = document.documentElement.clientWidth;
        const hit = e => { const r = e.getBoundingClientRect(), x = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!x && (x === e || e.contains(x)); };
        return { vw, scroll: bar.scrollWidth - bar.clientWidth, right: br.right, left: br.left, noteIn: note.left >= br.left - 1 && note.right <= br.right + 1 && note.right <= vw, noteLines: Math.round(note.height / parseFloat(getComputedStyle(bar.querySelector('.ph-note')).lineHeight)),
          pills: [...bar.querySelectorAll('button')].map(b => ({ hit: hit(b), in: b.getBoundingClientRect().right <= vw })), pos: getComputedStyle(bar).position, bar: [br.top, br.bottom], mbar: getComputedStyle(mb).display === 'none' ? null : [mr.top, mr.bottom], pageScroll: document.documentElement.scrollWidth - vw }; });
      ok(s.scroll <= 0 && s.right <= s.vw && s.left >= 0 && s.noteIn, '[' + w + ' px] the tab strip fits the screen: nothing sticks out and the note is whole (' + s.noteLines + ' line' + (s.noteLines > 1 ? 's' : '') + ')');
      ok(s.pills.every(p => p.hit && p.in), '[' + w + ' px] both tabs are fully on the screen and nothing lies over them');
      if (w <= 900) ok(s.mbar && s.bar[0] >= s.mbar[1] - 1 && s.pos === 'static', '[' + w + ' px] on a phone the tabs sit under the top bar and scroll away with the page');
      else ok(!s.mbar && s.pos === 'sticky', '[' + w + ' px] on a computer the tabs stay at the top of the page');
      await ctx.close();
    }
  } catch (e) { bad.push('the check itself broke: ' + String(e).split('\n')[0]); console.log('FAIL  the check itself broke: ' + String(e).split('\n').slice(0, 3).join(' | ')); }
  ok(errs.length === 0, 'no script errors' + (errs.length ? ': ' + errs.slice(0, 3).join(' | ') : ''));
  await browser.close(); srv.kill();
  console.log(JSON.stringify({ steps, failed: bad.length, failures: bad }));
  process.exit(bad.length ? 1 : 0);
})();
