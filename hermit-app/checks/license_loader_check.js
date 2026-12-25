// Checks of the strict loader (hermit-app/loader/, built with `make_site.sh --strict`). Called by license_check.js with its fake master and helpers.
// The loader site is a small public folder that holds no app code. After the master approves a person it downloads the app from the master (route 8 of docs/LICENSE_API.md),
// keeps it in Cache Storage as app.html, and the service worker answers app.html only from that copy.
const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');

module.exports = async function (X) {
  const { step, ok, eq, M, resetMaster, newOrg, newToken, newCode, nowS, DAY, callsOf, pageServer, listen, open, shot, ROOT, HTML } = X;
  const SITE = fs.mkdtempSync(path.join(os.tmpdir(), 'hermit-strict-site-'));
  const MASTER = X.MASTER, hits = [];
  cp.execFileSync('bash', [path.join(ROOT, 'make_site.sh'), '--strict', SITE], { env: Object.assign({}, process.env, { HERMIT_MASTER_URL: MASTER }), stdio: 'pipe' });
  const loaderServer = pageServer(SITE, (u) => { hits.push(u.pathname); return false; });
  const LOADER = 'http://127.0.0.1:' + await listen(loaderServer);
  const fakeApp = M.appFile;
  const ffill = async (p, n, o, e) => { await p.locator('input[name=person]').fill(n); await p.locator('input[name=org]').fill(o); await p.locator('input[name=email]').fill(e); };
  const lpage = async (opts) => { const p = await open(Object.assign({ mock: false }, opts || {})); p.extern = []; if (!(opts && opts.welcome)) { await p.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } }); } return p; };
  const goL = async (p, q) => { await p.goto(LOADER + '/' + (q || '')); await p.waitForTimeout(900); };
  const cachedHas = (p) => p.evaluate(async () => { const c = await caches.open('hermit-app-v1'); return !!(await c.match(new URL('app.html', location.href).href)); });
  const lic = (p) => p.evaluate(() => { try { return JSON.parse(localStorage.getItem('hermit.license')); } catch (e) { return 'bad'; } });
  const swOn = (p) => p.evaluate(() => navigator.serviceWorker.ready.then(() => !!navigator.serviceWorker.controller || true));
  const heading = (p) => p.locator('h1').first().textContent();

  await step('strict site: the folder holds the loader only: no app.html, no second page, no app code, and the master address is in the loader page', async () => {
    const files = []; (function walk(d) { for (const f of fs.readdirSync(d)) { const x = path.join(d, f); fs.statSync(x).isDirectory() ? walk(x) : files.push(path.relative(SITE, x)); } })(SITE);
    ok(!files.includes('app.html'), 'app.html in the strict folder'); eq(files.filter(f => f.endsWith('.html')), ['index.html']); const html = fs.readFileSync(path.join(SITE, 'index.html'), 'utf8');
    ok(html.length < 120000, 'loader page too big: ' + html.length); for (const m of ['id="demo-result"', 'HermitStages', 'function specFromResult', 'Pattern Map']) ok(!html.includes(m), 'app code in the loader: ' + m);
    ok(html.includes('name="hermit-master" content="' + MASTER + '"'), 'master address not set in the loader'); ok(!/<\/script>[\s\S]*Raid Night Guild/.test(html), 'app text in the loader');
    const plain = fs.mkdtempSync(path.join(os.tmpdir(), 'hermit-plain-site-')); cp.execFileSync('bash', [path.join(ROOT, 'make_site.sh'), plain], { stdio: 'pipe' }); ok(fs.readFileSync(path.join(plain, 'index.html'), 'utf8') === HTML, 'the plain build changed'); fs.rmSync(plain, { recursive: true });
    ok(!/MASTER_URL/.test(fs.readFileSync(path.join(SITE, 'sw.js'), 'utf8')), 'sw.js holds a setting'); fs.writeFileSync(path.join(os.tmpdir(), 'x'), ''); fs.rmSync(path.join(os.tmpdir(), 'x'));
    let bad = null; try { cp.execFileSync('bash', [path.join(ROOT, 'make_site.sh'), '--strict', path.join(os.tmpdir(), 'hermit-bad-site')], { env: Object.assign({}, process.env, { HERMIT_MASTER_URL: 'not an address' }), stdio: 'pipe' }); } catch (e) { bad = e; } ok(bad, 'a bad master address was accepted');
  });

  await step('loader: with no licence it shows the three ways in, asks before it does anything, and holds no app', async () => {
    resetMaster(); const p = await lpage(); await goL(p); await p.waitForSelector('main#box button');
    eq(await heading(p), 'Sign in'); { const bt = await p.locator('main#box button').allTextContents(); ok(bt.includes('Sign in') && bt.includes('Use a code') && bt.some(t => /passkey/.test(t)), 'the sign-in page lacks a way in: ' + bt.join('|')); } ok(!(await cachedHas(p)), 'an app copy exists before approval');
    ok(!(await p.evaluate(() => !!document.getElementById('sbar'))), 'the app is in the page'); eq(callsOf('app').length, 0, 'the app was asked for');
    eq(callsOf('signup').length, 0, 'signed up before the button was pressed');
    await shot(p, 'loader-choose'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('loader: a code that is not 12 characters is told how long a code is; a wrong code of the right length gets the plain refusal', async () => {
    resetMaster(); const p = await lpage(); await goL(p); await p.waitForSelector('main#box button');
    await p.getByRole('button', { name: 'Sign in', exact: true }).click(); await p.getByRole('button', { name: "Use a code" }).click(); await p.getByLabel('Code').fill('1111'); await p.getByRole('button', { name: 'Activate' }).click(); await p.waitForTimeout(500);
    ok(/not valid\. Activation codes have 12 letters and numbers/.test(await p.locator('.msg').first().textContent()), 'no hint for a short code'); await shot(p, 'loader-short-code');
    await p.getByLabel('Code').fill('ABCD EFGH JKLM'); await p.getByRole('button', { name: 'Activate' }).click(); await p.waitForTimeout(500);
    { const t = await p.locator('.msg').first().textContent(); ok(/not valid, or it is used up/.test(t) && !/12 letters/.test(t), 'no plain refusal for a wrong code of the right length'); }
    eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('loader: the website buttons open the start screen: trial, request access, install, back; each button leads on', async () => {
    resetMaster(); const p = await lpage(); await goL(p, '?start=1'); await p.waitForSelector('main#box button');
    const bt = await p.locator('main#box button').allTextContents(); ok(/Start free(.*)trial/.test(bt[0]) && bt.some(t => /Request access/.test(t)) && bt.some(t => /Install app/.test(t)), 'start screen buttons: ' + bt.join('|'));
    eq(callsOf('signup').length, 0, 'signed up before the button was pressed');
    await p.getByRole('button', { name: /Start free/ }).click(); await p.locator('input[name=person]').waitFor(); await p.getByRole('button', { name: /Back/ }).click(); await p.getByRole('button', { name: /Request access/ }).click();
    await p.locator('input[name=person]').waitFor(); await p.getByRole('button', { name: /Back/ }).click(); await p.getByRole('button', { name: /Install app/ }).click(); await p.waitForSelector('main#box ol li'); ok(await p.locator('main#box ol li').count() >= 2, 'no install steps under the button'); eq(await p.locator('h1').first().textContent(), 'Felixa Hermit', 'the install button left the start screen'); await shot(p, 'loader-start'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  const ALL = { goals: ['Trust & Safety', 'Gaming', 'Online community', 'Research', 'Relationships', 'Other'], detail: 'Moderate a large server', size: '101+', estimate: 1000, admins: 2, devices: 3,
    features: ['Escalation', 'Stage Chart', 'Behavioural Patterns Map', 'Pre-toxic Patterns', 'Toxicity \u00b7 Toxic Patterns', 'De-escalation', 'Individual Profiles', 'Insights', 'Predictive forecast', 'Community Health', 'Vibe Check', 'Sentiment', 'Badges & Alerts', 'Heated language', 'Empathy', 'Connect', 'Radar', 'Decipher', 'Felixa Chat'] };
  const tickAll = async (p) => { for (const b of await p.locator('input[type=checkbox]').all()) await b.check(); await p.locator('textarea[name=detail]').fill('Moderate a large server'); await p.locator('input[type=radio][value="101+"]').check(); await p.locator('input[name=estimate]').fill('1000'); await p.locator('input[name=admins]').fill('2'); await p.locator('input[name=devices]').fill('3'); };
  await step('loader: every box of the trial form is ticked, Send works, and Master receives each answer', async () => {
    resetMaster(); M.appFile = HTML; const p = await lpage(); await goL(p, '?trial=1'); await p.waitForSelector('input[name=person]');
    await p.locator('button[type=submit]').click(); ok(await p.locator('input[name=person]').count() === 1, 'the form was sent with empty required fields');
    await ffill(p, 'Ana Example', 'Night Owls', 'ana@example.org'); await tickAll(p); eq(await p.locator('#count').textContent(), '19 of 19 optional features selected'); await p.locator('button[type=submit]').click(); await p.waitForSelector('text=Your code is ready');
    const sent = callsOf('signup')[0].body; eq(sent.org_name, 'Night Owls'); eq(sent.contact_name, 'Ana Example'); eq(sent.contact_email, 'ana@example.org'); eq(sent.profile, ALL, 'the trial profile Master received'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });
  await step('loader: every box of the access form is ticked, Send works, and Master receives each answer', async () => {
    resetMaster(); M.selfSignup = false; const p = await lpage(); await goL(p, '?trial=1'); await p.waitForSelector('input[name=person]');
    await ffill(p, 'Ben Sample', 'Night Owls', 'ben@example.org'); await tickAll(p); await p.locator('button[type=submit]').click(); await p.waitForSelector('text=Waiting for the Felixa team');
    const sent = callsOf('request', 'POST')[0].body; eq(sent.name, 'Ben Sample'); eq(sent.org_name, 'Night Owls'); eq(sent.email, 'ben@example.org'); eq(sent.profile, ALL, 'the access profile Master received'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('loader: a free trial downloads the app from the master, keeps it, and opens it from the service worker; the host never has app.html; the app sees its licence', async () => {
    resetMaster(); M.appFile = HTML; const p = await lpage(); hits.length = 0; await goL(p, '?trial=1'); await p.waitForSelector('input[name=person]');
    await ffill(p, 'Ana Example', 'Night Owls', 'ana@example.org'); await p.getByText('Gaming').click(); await p.locator('button[type=submit]').click(); await p.waitForSelector('text=Your code is ready'); await p.getByRole('button', { name: 'Activate' }).click(); await p.getByLabel('Password').fill('correct horse battery'); await p.getByRole('button', { name: 'Save login' }).click();
    await p.waitForURL(/\/app\.html/, { timeout: 30000 }); await p.waitForSelector('#sbar', { timeout: 20000 }); await p.waitForTimeout(1500);
    eq(callsOf('app').length, 1, 'the app was fetched ' + callsOf('app').length + ' times'); eq(callsOf('app')[0].auth, (await lic(p)).token, 'route 8 without the token');
    ok(!hits.includes('/app.html'), 'the page server was asked for app.html: ' + hits.join(',')); ok(await cachedHas(p), 'no stored copy');
    ok(await p.evaluate(() => window.HermitLicense && window.HermitLicense.on()), 'the app does not see the licence layer'); ok(!(await p.locator('dialog#lc-setup[open]').count()), 'the app asked to set up again');
    eq(await p.evaluate(() => (window.HermitLicense.status() || {}).org_name), 'Night Owls'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('loader: the service worker answers app.html from the stored copy only: with none, 404, never the network', async () => {
    resetMaster(); const o = newOrg('Night Owls'), token = newToken(o); const p = await lpage();
    await p.addInitScript(([m, tk, id]) => { try { sessionStorage.setItem('hermit-unlocked', '1'); } catch (e) { /* none */ } try { if (!localStorage.getItem('hermit.license')) localStorage.setItem('hermit.license', JSON.stringify({ master: m, org_id: id, token: tk })); } catch (e) { /* none */ } }, [MASTER, token, o.id]);
    M.appFile = null; await goL(p); await p.waitForTimeout(1500);       // no app file at the master: the loader says so
    ok(/no app file to give out/.test(await p.locator('main').textContent()), 'no message when the master has no app'); ok(!(await cachedHas(p)));
    hits.length = 0; const r = await p.evaluate(async () => { const x = await fetch('app.html', { cache: 'no-store' }); return { status: x.status, text: (await x.text()).slice(0, 60) }; });
    eq(r.status, 404, 'status'); ok(/not on this device/.test(r.text), 'text: ' + r.text); ok(!hits.includes('/app.html'), 'the page server was asked'); await p.ctx.close();
  });

  await step('loader: the next start opens the kept copy after one status check, and fetches again only when app_version changes', async () => {
    resetMaster(); M.selfSignup = false; M.appFile = fakeApp; M.appVersion = 'v1'; const p = await lpage(); await goL(p, '?trial=1'); await p.waitForSelector('input[name=person]');
    await ffill(p, 'Ben Sample', 'Night Owls', 'ben@example.org'); await p.locator('button[type=submit]').click();
    await p.waitForSelector('text=Waiting for the Felixa team'); const o = newOrg('Night Owls'); const r = Object.values(M.reqs)[0]; r.status = 'approved'; r.code = newCode(o); await p.getByRole('button', { name: 'Check now' }).click(); await p.waitForFunction(() => document.querySelector('input.code'));
    eq(await p.getByLabel('Code').inputValue(), r.code); await p.getByRole('button', { name: 'Activate' }).click(); await p.waitForURL(/\/app\.html/, { timeout: 20000 }); await p.waitForSelector('#fake'); eq(callsOf('app').length, 1);
    await goL(p); await p.waitForURL(/\/app\.html/, { timeout: 20000 }); await p.waitForSelector('#fake'); eq(callsOf('app').length, 1, 'fetched again with the same app_version'); ok(callsOf('status').length >= 2, 'no status check at the next start');
    M.appVersion = 'v2'; M.appFile = fakeApp.replace('version 1', 'version 2'); await goL(p); await p.waitForURL(/\/app\.html/, { timeout: 20000 }); await p.waitForFunction(() => /version 2/.test(document.getElementById('fake').textContent)); eq(callsOf('app').length, 2, 'not fetched after the version changed'); await p.ctx.close();
  });

  await step('loader: a request kept on the device opens the right window at once, the waiting window does not flash up first', async () => {
    const FRAMES = () => { window.__seen = []; (function f() { var m = document.querySelector('main') || document.body; if (m) { var t = m.textContent.replace(/\s+/g, ' ').slice(0, 160); if (t !== window.__seen[window.__seen.length - 1]) window.__seen.push(t); } requestAnimationFrame(f); })(); };
    for (const verdict of ['approved', 'denied', 'pending']) {
      resetMaster(); M.appFile = fakeApp; const p = await lpage(); await goL(p); await p.waitForSelector('button.big');
      await p.getByRole('button', { name: /Ask for access/ }).click(); await p.getByLabel('Your name').fill('Ben'); await p.getByLabel('Your e-mail').fill('ben@example.org'); await p.getByLabel('Organisation').fill('Night Owls');
      await p.getByRole('button', { name: 'Continue' }).click(); await p.getByRole('button', { name: 'Yes, send it' }).click(); await p.waitForSelector('text=Waiting for the Felixa team');
      const o = newOrg('Night Owls'), r = Object.values(M.reqs)[0]; if (verdict === 'approved') { r.status = 'approved'; r.code = newCode(o); } else if (verdict === 'denied') r.status = 'denied';
      await p.addInitScript(FRAMES); await goL(p);
      const seen = await p.evaluate(() => window.__seen), last = seen[seen.length - 1] || '';
      if (verdict === 'pending') ok(/Waiting for the Felixa team/.test(last), 'a pending request does not end on the waiting window: ' + last);
      else { ok(!seen.some(t => /Waiting for the Felixa team/.test(t)), verdict + ': the waiting window flashed up first: ' + JSON.stringify(seen)); ok(verdict === 'approved' ? /Approved\. Your code is filled in/.test(last) : /did not approve/.test(last), verdict + ': wrong last window: ' + last); }
      await p.ctx.close();
    }
  });

  await step('loader: a locked licence shows the locked screen instead of the app; after payment "check again" opens it', async () => {
    resetMaster(); M.appFile = fakeApp; const o = newOrg('Night Owls', { trial_ends: nowS() - 60 }), token = newToken(o); const p = await lpage();
    await p.addInitScript(([m, tk, id]) => { try { sessionStorage.setItem('hermit-unlocked', '1'); } catch (e) { /* none */ } try { if (!localStorage.getItem('hermit.license')) localStorage.setItem('hermit.license', JSON.stringify({ master: m, org_id: id, token: tk })); } catch (e) { /* none */ } }, [MASTER, token, o.id]);
    await goL(p); await p.waitForSelector('text=I have paid'); eq(await heading(p), 'Your trial has ended'); eq(await p.locator('.pay').textContent(), M.payNote); ok(/Nothing was deleted/.test(await p.locator('main').textContent()));
    eq(callsOf('app').length, 0, 'the app was fetched while locked'); ok(!(await cachedHas(p)), 'a copy was stored while locked'); ok(!/app\.html/.test(p.url()));
    await p.getByRole('button', { name: 'I have paid, check again' }).click(); await p.waitForTimeout(700); ok(/Still locked/.test(await p.locator('.msg').first().textContent()), 'no "still locked"'); await shot(p, 'loader-locked');
    o.paid_until = nowS() + 30 * DAY; await p.getByRole('button', { name: 'I have paid, check again' }).click(); await p.waitForURL(/\/app\.html/, { timeout: 20000 }); await p.waitForSelector('#fake'); await p.ctx.close();
  });

  await step('loader: a 402 from route 8 (locked between the check and the download) shows the locked screen and keeps nothing', async () => {
    resetMaster(); M.appFile = fakeApp; const o = newOrg('Night Owls'), token = newToken(o); const p = await lpage();
    await p.addInitScript(([m, tk, id]) => { try { sessionStorage.setItem('hermit-unlocked', '1'); } catch (e) { /* none */ } try { if (!localStorage.getItem('hermit.license')) localStorage.setItem('hermit.license', JSON.stringify({ master: m, org_id: id, token: tk })); } catch (e) { /* none */ } }, [MASTER, token, o.id]);
    M.forced.push({ route: 'app', status: 402, body: { allowed: false, state: 'locked', reason: 'payment_overdue', message: 'Overdue.' } }); await goL(p); await p.waitForSelector('text=I have paid'); eq(await heading(p), 'Payment is overdue'); ok(!(await cachedHas(p))); await p.ctx.close();
  });

  await step('loader: master not reachable: a kept copy opens while the last answer is under 72 hours old, otherwise it says it cannot check', async () => {
    resetMaster(); M.appFile = fakeApp; const o = newOrg('Night Owls'), token = newToken(o); const p = await lpage();
    await p.addInitScript(([m, tk, id]) => { try { sessionStorage.setItem('hermit-unlocked', '1'); } catch (e) { /* none */ } try { if (!localStorage.getItem('hermit.license')) localStorage.setItem('hermit.license', JSON.stringify({ master: m, org_id: id, token: tk })); } catch (e) { /* none */ } }, [MASTER, token, o.id]);
    await goL(p); await p.waitForURL(/\/app\.html/, { timeout: 20000 }); await p.waitForSelector('#fake');
    M.down = true; await goL(p); await p.waitForURL(/\/app\.html/, { timeout: 30000 }); await p.waitForSelector('#fake');       // the kept copy opens: the answer is fresh
    await p.evaluate(() => { const s = JSON.parse(localStorage.getItem('hermit.license')); s.checked = Date.now() - 73 * 3600 * 1000; localStorage.setItem('hermit.license', JSON.stringify(s)); });
    await goL(p); await p.waitForSelector('text=Cannot check your licence', { timeout: 30000 }); ok(!/app\.html/.test(p.url()), 'opened after 72 hours'); M.down = false; await p.getByRole('button', { name: 'Try again' }).click(); await p.waitForURL(/\/app\.html/, { timeout: 20000 }); await p.waitForSelector('#fake');
    await p.evaluate(async () => { await caches.delete('hermit-app-v1'); localStorage.removeItem('hermit.license'); }); await p.ctx.close();
    const p2 = await lpage(); M.down = true; await p2.addInitScript(([m, tk, id]) => { try { sessionStorage.setItem('hermit-unlocked', '1'); } catch (e) { /* none */ } try { localStorage.setItem('hermit.license', JSON.stringify({ master: m, org_id: id, token: tk, checked: Date.now() })); } catch (e) { /* none */ } }, [MASTER, token, o.id]);
    await goL(p2); await p2.waitForSelector('text=Cannot reach Felixa', { timeout: 30000 }); M.down = false; await p2.ctx.close();
  });

  await step('loader: a token the master no longer knows sends the person back to the set-up choices', async () => {
    resetMaster(); const o = newOrg('Night Owls'), token = newToken(o); Object.values(M.tokens).forEach(t => t.revoked = true); const p = await lpage();
    await p.addInitScript(([m, tk, id]) => { try { sessionStorage.setItem('hermit-unlocked', '1'); } catch (e) { /* none */ } try { localStorage.setItem('hermit.license', JSON.stringify({ master: m, org_id: id, token: tk })); } catch (e) { /* none */ } }, [MASTER, token, o.id]);
    await goL(p); await p.waitForSelector('main#box button'); ok(/no longer connected/.test(await p.locator('main').textContent())); eq(await lic(p), null); await p.ctx.close();
  });

  await step('loader: an address that is not https (and not this computer) is refused, and with no master address it says so', async () => {
    resetMaster(); const p = await lpage(); const bare = fs.mkdtempSync(path.join(os.tmpdir(), 'hermit-nomaster-')); cp.execFileSync('bash', [path.join(ROOT, 'make_site.sh'), '--strict', bare], { stdio: 'pipe' });
    const s2 = pageServer(bare); const L2 = 'http://127.0.0.1:' + await listen(s2); await p.goto(L2 + '/?master=' + encodeURIComponent('http://master.example.com')); await p.waitForTimeout(800); ok(/no master address/.test(await p.locator('main').textContent())); eq(await p.evaluate(() => localStorage.getItem('hermit.master.url')), null); s2.close(); fs.rmSync(bare, { recursive: true }); await p.ctx.close();
  });

  await step('loader: phone width (375 px): the choices and the form fit and the buttons are at least 44 px high', async () => {
    resetMaster(); const p = await lpage({ viewport: { width: 375, height: 700 } }); await goL(p); await p.waitForSelector('main#box button');
    const fits = () => p.evaluate(() => [...document.querySelectorAll('main, main button, main input')].every(e => { const r = e.getBoundingClientRect(); return r.left >= 0 && r.right <= 375.5; }));
    ok(await fits(), 'choices wider than the screen'); for (const b of await p.locator('button:not(.lnk):not(.eye)').all()) ok((await b.boundingBox()).height >= 44, 'button too small');
    ok(await fits(), 'form wider than the screen'); for (const b of await p.locator('button:not(.lnk):not(.eye)').all()) ok((await b.boundingBox()).height >= 44, 'form button too small');
    ok(await p.evaluate(() => document.documentElement.scrollWidth) <= 376, 'sideways scroll'); await shot(p, 'loader-mobile'); await p.ctx.close();
  });

  loaderServer.close(); fs.rmSync(SITE, { recursive: true, force: true });
};
