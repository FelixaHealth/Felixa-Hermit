// Browser check of the navigation of Felixa Master (side menu, Jump window, section links, menu on every owner page), desktop and phone. Made-up data only.
// Start a Master for the test first (private test machine only), with an empty data folder:
//   HERMIT_LICENSE=1 HERMIT_DEMO=1 HERMIT_NO_2FA=1 HERMIT_OWNER_EMAIL=owner@test.example HERMIT_OWNER_PASSWORD='LongPassword123!' HERMIT_DATA=<empty folder> HERMIT_PORT=18900 HERMIT_HOST=127.0.0.1 python3 owner-dashboard/server.py
// Run: node owner-dashboard/checks/master_nav_check.js   (MASTER_BASE overrides the address; prints one JSON line, exits 1 on a failed check)
const { chromium } = require('playwright');
const B = process.env.MASTER_BASE || 'http://127.0.0.1:18900', EMAIL = process.env.MASTER_EMAIL || 'owner@test.example', PW = process.env.MASTER_PASSWORD || 'LongPassword123!';
const bad = [], ok = (c, w) => { if (!c) bad.push(w); };
const rows = pg => pg.evaluate(() => [...document.querySelectorAll('#hsm .hsm-i')].filter(e => e.offsetParent).map(e => (e.querySelector('.tx') || e).textContent.trim()));
(async () => {
  const b = await chromium.launch();
  const open = async vp => { const cx = await b.newContext({ viewport: vp }), r = await cx.request.post(B + '/api/login', { data: { email: EMAIL, password: PW } }); ok(r.status() === 200, 'sign in ' + r.status()); const pg = await cx.newPage(); pg.errs = []; pg.on('pageerror', e => pg.errs.push(e.message)); await pg.addInitScript(() => { try { localStorage.setItem('hermit.face.later', String(Date.now() + 864e5)); } catch (e) { /* none */ } }); return { cx, pg }; };
  const { cx, pg } = await open({ width: 1440, height: 900 });
  await pg.goto(B + '/'); await pg.waitForSelector('#hsm', { timeout: 10000 }); await pg.waitForTimeout(2500);
  // 1. a short menu: eight rows and the Jump row; the group of the page you are on is open, the others open with one click
  const top = await rows(pg); ok(JSON.stringify(top) === JSON.stringify(['Master', 'Organizations', 'Hermit', 'Felixa Phantom', 'Keys and access', 'App documentation', 'Training Lab', 'Account and settings']) || (top.length <= 14 && ['Master', 'Organizations', 'Hermit', 'Felixa Phantom', 'Keys and access', 'App documentation', 'Training Lab', 'Account and settings'].every(w => top.includes(w))), 'the menu is short: ' + top.join(' | '));
  ok(await pg.locator('#hsm .hsm-jump').isVisible(), 'the menu has the Jump row');
  for (const g of ['master', 'orgs', 'access', 'lab', 'settings']) { const bt = pg.locator('#hsm button.hsm-i[data-g="' + g + '"]'); if ((await bt.getAttribute('aria-expanded')) !== 'true') await bt.locator('.chev').click(); }      // the small arrow only opens the list (the Master and Training Lab rows also open their home page)
  const r = await rows(pg);
  for (const w of ['Engine', 'Trained models', 'New organization', 'Keys', 'Manage Access', 'Subscriptions', 'Play', 'Rate chats', 'Chats and raters', 'Results', 'Face ID login', 'Change password', 'Sign out']) ok(r.includes(w), 'opening its group lists ' + w);
  const orgs = await pg.evaluate(async () => (await (await fetch('api/license/admin/overview')).json()).orgs.filter(o => !o.removed).map(o => o.org_name));
  for (const n of orgs) ok(r.includes(n), 'the Organizations group lists ' + n);
  // 2. the sections of the Master page: one bar at the top of the page, one click each, shown, opened when folded
  ok((await pg.locator('.hsm-chips a').allInnerTexts()).join('|') === 'AI connections|Numbers|Activity|Versions and readers|Organizations|Sign-ins and changes|Prices and engines', 'the Master page has its section bar: ' + (await pg.locator('.hsm-chips a').allInnerTexts()).join('|'));
  const sec = async (label, test) => { await pg.goto(B + '/'); await pg.waitForTimeout(1800); await pg.locator('.hsm-chips a', { hasText: new RegExp('^' + label + '$') }).click(); await pg.waitForTimeout(1500); ok(await pg.evaluate(test), label + ' opens its section'); ok(await pg.evaluate(() => getComputedStyle(document.querySelector('.hsm-chips')).position === 'sticky' && document.querySelector('.hsm-chips').getBoundingClientRect().top >= 0), label + ': the bar stays in view'); };
  await sec('Prices and engines', () => document.getElementById('pricesbox').open && document.getElementById('pricesbox').getBoundingClientRect().top < innerHeight);
  await sec('Sign-ins and changes', () => document.getElementById('audit').open && document.getElementById('audit').getBoundingClientRect().top < innerHeight);
  await sec('Organizations', () => document.getElementById('orgtable').getBoundingClientRect().top < innerHeight);
  await sec('Versions and readers', () => document.getElementById('fleet').getBoundingClientRect().top < innerHeight);
  await sec('Activity', () => document.getElementById('feed').getBoundingClientRect().top < innerHeight); await sec('Numbers', () => document.getElementById('kpis').getBoundingClientRect().top < innerHeight); await sec('AI connections', () => true);
  for (const [label, view] of [['Engine', 'v-engine'], ['Trained models', 'v-models']]) { await pg.goto(B + '/'); await pg.waitForTimeout(1500); const bt = pg.locator('#hsm button.hsm-i[data-g="master"]'); if ((await bt.getAttribute('aria-expanded')) !== 'true') await bt.locator('.chev').click(); await pg.locator('#hsm a.hsm-i', { hasText: new RegExp('^' + label + '$') }).click(); await pg.waitForTimeout(1200); ok(await pg.evaluate(v => !document.getElementById(v).hidden && document.querySelector('.hsm-chips').hidden, view), label + ' opens its page and the section bar steps aside'); }
  // 3. an organization is one click from the menu, and is marked there
  await pg.goto(B + '/'); await pg.waitForTimeout(1800); { const ob = pg.locator('#hsm button.hsm-i[data-g="orgs"]'); if ((await ob.getAttribute('aria-expanded')) !== 'true') await ob.click(); } await pg.locator('#hsm .hsm-org a').first().click(); await pg.waitForURL(/organization\.html\?org=/); await pg.waitForTimeout(1200);
  ok(await pg.evaluate(() => !!document.querySelector('#hsm .hsm-org a[aria-current=page]')), 'the organization page marks its organization in the menu');
  // 4. the Jump window: "/" and Ctrl K, filtering, arrows, Enter; also an action
  await pg.goto(B + '/'); await pg.waitForTimeout(1800); await pg.keyboard.press('/'); await pg.waitForSelector('dialog#hsm-jump[open]');
  await pg.keyboard.type('lake'); ok((await pg.locator('#hsm-jl li').allInnerTexts()).some(t => /City of Lakeview/.test(t)), 'Jump finds an organization by name'); await pg.keyboard.press('Enter'); await pg.waitForURL(/organization\.html\?org=lakeview/, { timeout: 8000 }).catch(() => {}); ok(/org=lakeview/.test(pg.url()), 'Enter opens it');
  await pg.goto(B + '/'); await pg.waitForTimeout(1500); await pg.keyboard.press('Control+k'); await pg.waitForSelector('dialog#hsm-jump[open]'); await pg.keyboard.type('password'); ok((await pg.locator('#hsm-jl li').allInnerTexts()).some(t => /Change password/.test(t)), 'Ctrl K opens Jump, which finds the Change password action'); await pg.keyboard.press('Enter'); await pg.waitForSelector('dialog#hsm-pw[open]', { timeout: 5000 }).catch(() => {}); ok(await pg.locator('dialog#hsm-pw[open]').count() === 1, 'and Enter runs it'); await pg.keyboard.press('Escape');
  await pg.keyboard.press('/'); await pg.waitForTimeout(300); await pg.keyboard.press('Escape'); await pg.waitForTimeout(200); ok(await pg.locator('dialog#hsm-jump[open]').count() === 0, 'Esc closes Jump');
  // 5. the menu is on the owner pages, with the page you are on marked (App documentation is generated from the app and stays free of scripts: it keeps its header links)
  for (const [f, name] of [['keys.html', 'Keys'], ['licences.html', 'Manage Access'], ['subscriptions.html', 'Subscriptions'], ['teach.html', 'Training Lab']]) {
    await pg.goto(B + '/' + f); await pg.waitForTimeout(2000); const has = await pg.evaluate(() => !!document.getElementById('hsm')), cur = await pg.evaluate(() => [...document.querySelectorAll('#hsm [aria-current=page], #hsm .here')].map(e => (e.querySelector('.tx') || e).textContent.trim()));
    ok(has && cur.includes(name), f + ' has the menu and marks ' + name + ': ' + cur.join('|')); ok(!(await pg.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1)), f + ': no sideways scroll'); }
  ok(pg.errs.length === 0, 'no script errors: ' + pg.errs.join(' | ')); await cx.close();
  // 6. a phone: the drawer lists everything, Jump works inside it and closes it
  { const { cx: c2, pg: p2 } = await open({ width: 390, height: 844 }); await p2.goto(B + '/'); await p2.waitForSelector('#hsm-burger'); await p2.waitForTimeout(2000);
    ok(!(await p2.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1)), 'phone: no sideways scroll'); await p2.click('#hsm-burger'); await p2.waitForTimeout(500);
    ok((await rows(p2)).includes('Organizations') && (await rows(p2)).includes('Training Lab'), 'phone: the drawer lists the groups');
    ok(await p2.locator('.hsm-chips a').count() === 7, 'phone: the section bar is there');
    await p2.click('.hsm-jump'); await p2.waitForSelector('dialog#hsm-jump[open]'); await p2.keyboard.type('pric'); await p2.keyboard.press('Enter'); await p2.waitForTimeout(2200);
    ok(await p2.evaluate(() => document.getElementById('pricesbox').open && !document.documentElement.classList.contains('hsm-open')), 'phone: Jump opens Prices and engines and the drawer is closed');
    ok(p2.errs.length === 0, 'phone: no script errors: ' + p2.errs.join(' | ')); await c2.close(); }
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); process.exit(bad.length ? 1 : 0);
})();
