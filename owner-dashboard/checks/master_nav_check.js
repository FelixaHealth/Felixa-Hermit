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
  // 1. a short menu: seven rows and the Jump row; the logo and name at the top are the way home
  const WANT = ['Organizations', 'Hermit', 'Felixa Phantom', 'Keys and access', 'Training Lab', 'About', 'Account and settings'];
  const top = await rows(pg); ok(WANT.every(w => top.includes(w)) && !top.includes('Master') && !top.includes('App documentation'), 'the menu is short, with no Master row: ' + top.join(' | '));
  ok(await pg.locator('#hsm .hsm-jump').isVisible(), 'the menu has the Jump row');
  ok(await pg.locator('#hsm a.hsm-home').getAttribute('href') === './', 'the logo and name at the top go home');
  ok(await pg.locator('header .brandm').count() === 0, 'the page header has no second logo and title');
  for (const g of ['orgs', 'access', 'lab', 'about', 'settings']) { const bt = pg.locator('#hsm button.hsm-i[data-g="' + g + '"]'); if ((await bt.getAttribute('aria-expanded')) !== 'true') await bt.locator('.chev').click(); }
  const r = await rows(pg);
  for (const w of ['New organization', 'Keys', 'Manage Access', 'Subscriptions', 'Play', 'Rate chats', 'Chats and raters', 'Results', 'App documentation', 'Face ID login', 'Change password', 'Sign out']) ok(r.includes(w), 'opening its group lists ' + w);
  const orgs = await pg.evaluate(async () => (await (await fetch('api/license/admin/overview')).json()).orgs.filter(o => !o.removed).map(o => o.org_name));
  for (const n of orgs) ok(r.includes(n), 'the Organizations group lists ' + n);
  // 2. the Master page has four tabs; each shows its own blocks
  const tabs = async () => (await pg.locator('#ptabs a').allInnerTexts()).join('|'); ok(await tabs() === 'Overview|Organizations|Personal|Engine|Billing', 'the tabs: ' + await tabs());
  const showing = () => pg.evaluate(() => ({ tab: document.getElementById('v-master').dataset.tab, kpis: !!document.getElementById('kpis').offsetParent, table: !!document.getElementById('orgtable').offsetParent, prices: !!document.getElementById('pricesbox').offsetParent, aibar: !!document.querySelector('.aibar').offsetParent, cur: [...document.querySelectorAll('#ptabs a[aria-current=page]')].map(a => a.textContent).join(), cols: [...document.querySelectorAll('#orgtable thead th')].filter(t => !t.hidden).map(t => t.textContent.trim()).join('|') }));
  const go = async t => { await pg.locator('#ptabs a', { hasText: new RegExp('^' + t + '$') }).click(); await pg.waitForTimeout(900); return showing(); };
  let st = await showing(); ok(st.cur === 'Overview' && st.kpis && st.aibar && st.table && !st.prices && st.cols === 'Name|Status|Last active', 'Overview: the numbers, the AI connections and a short list of organizations: ' + JSON.stringify(st));
  for (const [p, label] of [['act', 'Activity'], ['ver', 'Versions and readers'], ['aud', 'Sign-ins and changes']]) { await pg.locator('#itabs button', { hasText: new RegExp('^' + label + '$') }).click(); ok(await pg.evaluate(p => { const g = document.getElementById('ptab-card'), kids = [...g.children].filter(c => c.offsetParent); return g.dataset.p === p && kids.length === 1; }, p), 'Overview card: ' + label + ' shows alone'); }
  st = await go('Organizations'); ok(st.cur === 'Organizations' && st.table && !st.kpis && !st.prices && st.cols === 'Name|Plan|Status|Setup|People|Monthly fee|Last active', 'Organizations: the table with its main columns: ' + st.cols);
  await pg.locator('#allcols').click(); await pg.waitForTimeout(400); ok((await showing()).cols.split('|').length >= 12, 'All columns shows every column: ' + (await showing()).cols); await pg.locator('#allcols').click();
  st = await go('Billing'); ok(st.cur === 'Billing' && st.prices && !st.table && !st.kpis, 'Billing: the prices page');
  ok(await pg.evaluate(() => ['p-save', 'd-add', 'p-rm', 'envs', 'purch'].every(i => document.getElementById(i) && document.getElementById(i).offsetParent !== null || i === 'envs')), 'Billing has the price fields, the Deciphier purchase form and the purchases');
  st = await go('Engine'); ok(st.cur === 'Engine' && await pg.evaluate(() => !document.getElementById('v-engine').hidden && !document.getElementById('psub').hidden), 'Engine: its page and the Engines | Trained models switch');
  await pg.locator('#psub a', { hasText: 'Trained models' }).click(); await pg.waitForTimeout(800); ok(await pg.evaluate(() => !document.getElementById('v-models').hidden && [...document.querySelectorAll('#ptabs a[aria-current=page]')].map(a => a.textContent).join() === 'Engine'), 'Trained models opens inside the Engine tab');
  for (const [hash, tab] of [['price', 'Billing'], ['s-prices', 'Billing'], ['s-orgs', 'Organizations'], ['s-audit', 'Overview']]) { await pg.goto(B + '/#' + hash); await pg.waitForTimeout(1500); ok((await showing()).cur === tab, 'the older address #' + hash + ' opens ' + tab); }
  await pg.goto(B + '/#s-audit'); await pg.waitForTimeout(1500); ok(await pg.evaluate(() => document.getElementById('ptab-card').dataset.p === 'aud'), '#s-audit shows Sign-ins and changes');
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
    ok((await rows(p2)).includes('Organizations') && (await rows(p2)).includes('Training Lab') && (await rows(p2)).includes('About'), 'phone: the drawer lists the groups');
    ok(await p2.locator('#ptabs a').count() === 4, 'phone: the four tabs are there');
    await p2.click('.hsm-jump'); await p2.waitForSelector('dialog#hsm-jump[open]'); await p2.keyboard.type('billing'); await p2.keyboard.press('Enter'); await p2.waitForTimeout(2200);
    ok(await p2.evaluate(() => document.getElementById('v-master').dataset.tab === 'money' && !document.documentElement.classList.contains('hsm-open')), 'phone: Jump opens Billing and the drawer is closed');
    ok(p2.errs.length === 0, 'phone: no script errors: ' + p2.errs.join(' | ')); await c2.close(); }
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); process.exit(bad.length ? 1 : 0);
})();
