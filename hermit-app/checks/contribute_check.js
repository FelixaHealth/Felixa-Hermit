// Checks the "share chats to improve Hermit" feature of hermit-app/index.html against a tiny fake master (made-up data, in memory) that follows docs/CONTRIBUTE_API.md.
// It drives the real page in a headless browser: first-run window, the share card, Settings, and the case with no master address (everything hidden).
// Run: node hermit-app/checks/contribute_check.js        (prints one line per step and a JSON summary; exit code 1 if a step failed)
// Screenshots go to $CONTRIB_SHOTS (default: a folder in the temp directory). Needs: node and playwright (with its chromium).
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), crypto = require('crypto');
const { chromium } = require('playwright');

const HTML = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
const SHOTS = process.env.CONTRIB_SHOTS || path.join(os.tmpdir(), 'hermit-contribute-shots');
fs.mkdirSync(SHOTS, { recursive: true });

/* ---------- the fake master ---------- */
const sha = s => crypto.createHash('sha256').update(s).digest('hex');
const M = { log: [], installs: {}, chats: [], n: 0 };
function resetMaster() {
  M.log.length = 0; M.installs = {}; M.chats = []; M.n = 0; M.forced = []; M.termsDown = false; M.reconsent = false; M.dailyLimit = 20; M.delay = 0;
  M.terms = { version: '2026-12-01', text: '# Sharing agreement (made up for this check)\n\nYou may choose to share **chats you took part in** so Hermit can learn from them.\n\n- Names are replaced and contact details are masked.\n- This is pseudonymisation, not anonymisation.\n- You can stop at any time.\n\nA made-up line with markup that must stay text: <img src=x onerror="window.__pwned=1"> <script>window.__pwned=1</script>\n\n' + 'More made-up terms text to make this scroll. '.repeat(60) };
}
const hashOf = t => sha(t.version + '\n' + t.text);
const master = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x'), origin = req.headers.origin || '';
  const cors = { 'Access-Control-Allow-Origin': /^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(origin) ? origin : 'null', 'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Vary': 'Origin' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); return res.end(); }
  let raw = ''; req.on('data', c => raw += c); req.on('end', () => {
    let body = null; try { body = raw ? JSON.parse(raw) : null; } catch (e) { /* kept null */ }
    const auth = (req.headers.authorization || '').replace(/^Bearer /, '');
    M.log.push({ method: req.method, path: u.pathname, auth, body, origin });
    const send = (code, obj, delay) => setTimeout(() => { res.writeHead(code, { ...cors, 'Content-Type': 'application/json' }); res.end(JSON.stringify(obj)); }, delay || 0);
    const inst = Object.values(M.installs).find(i => i.token === auth);
    const route = u.pathname.replace('/api/contribute/', '');
    if (route === 'terms' && req.method === 'GET') return M.termsDown ? send(503, { error: 'down' }) : send(200, { version: M.terms.version, text: M.terms.text, hash: hashOf(M.terms) });
    if (route === 'register' && req.method === 'POST') {
      if (!body || body.consent !== true) return send(400, { error: 'consent' });
      if (body.terms_version !== M.terms.version || body.terms_hash !== hashOf(M.terms)) return send(409, { error: 'terms' });
      const id = 'INS-' + (++M.n).toString(16).toUpperCase().padStart(6, 'A'), token = crypto.randomBytes(32).toString('base64url');
      M.installs[id] = { id, token, revoked: false }; return send(200, { install_id: id, token });
    }
    if (!inst || inst.revoked) return send(401, { error: 'token' });
    if (route === 'status') return send(200, { install_id: inst.id, consented: true, revoked: false, shared_chats: M.chats.filter(c => c.id === inst.id).length, shared_windows: 3, terms_version: M.terms.version, needs_reconsent: !!M.reconsent });
    if (route === 'chat' && req.method === 'POST') {
      const f = M.forced.shift(); if (f) return send(f.status, f.body || {}, f.delay);
      if (!body || body.rights !== true || !Array.isArray(body.messages) || body.messages.length < 4) return send(400, { error: 'bad' });
      const key = sha(JSON.stringify(body.messages));
      if (M.chats.some(c => c.id === inst.id && c.key === key)) return send(200, { accepted: true, duplicate: true });
      if (M.chats.filter(c => c.id === inst.id).length >= M.dailyLimit) return send(429, { error: 'limit' });
      M.chats.push({ id: inst.id, key, messages: body.messages }); return send(202, { accepted: true, chat_id: 'c' + M.chats.length, position: M.chats.length }, M.delay);
    }
    if (route === 'revoke' && req.method === 'POST') { const mine = M.chats.filter(c => c.id === inst.id).length; M.chats = M.chats.filter(c => c.id !== inst.id); inst.revoked = true; return send(200, { revoked: true, inbox_deleted: mine, items_deleted: mine * 2 }); }
    send(404, { error: 'nope' });
  });
});

/* ---------- the page server (like the engine: the page's own CSP, with the master origin added when it is set) ---------- */
const app = { master: null, csp: null, config: true };      // master: what the engine's config route says; csp: the origin its page headers allow (the engine adds PTB_MASTER_URL there; a hosted copy has no such limit)
const appServer = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  if (u.pathname === '/api/contribute/config') {
    if (!app.config || !app.master) { res.writeHead(404, { 'Content-Type': 'application/json' }); return res.end('{"error":{"code":"not_found"}}'); }
    res.writeHead(200, { 'Content-Type': 'application/json' }); return res.end(JSON.stringify({ master_url: app.master }));
  }
  if (u.pathname === '/' || u.pathname === '/index.html' || u.pathname === '/meta.html') {
    const csp = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'" + (app.csp ? ' ' + app.csp : '') + "; frame-src 'self' data: blob:; frame-ancestors 'none'";
    let html = HTML; if (u.pathname === '/meta.html') html = html.replace('<meta name="hermit-master" content="">', '<meta name="hermit-master" content="' + (app.master || '') + '">');
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': csp }); return res.end(html);
  }
  res.writeHead(404); res.end();
});
const listen = s => new Promise(r => s.listen(0, '127.0.0.1', () => r(s.address().port)));

/* ---------- little helpers ---------- */
const results = []; let current = '';
async function step(name, fn) {
  current = name; if (process.env.ONLY && !name.includes(process.env.ONLY)) return;
  try { await Promise.race([fn(), new Promise((_, rej) => setTimeout(() => rej(new Error('step took longer than 90 s')), 90000))]); results.push({ name, ok: true }); console.log('PASS  ' + name); }
  catch (e) { results.push({ name, ok: false, error: String(e && e.message || e).split('\n').slice(0, 4).join(' | ') }); console.log('FAIL  ' + name + '\n      ' + String(e && e.stack || e).split('\n').slice(0, 5).join('\n      ')); }
}
function ok(c, m) { if (!c) throw new Error(m || 'assertion failed'); }
function eq(a, b, m) { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error((m || 'not equal') + ': got ' + JSON.stringify(a) + ' expected ' + JSON.stringify(b)); }
const CHAT = [
  { n: 1, who: 'Ana Example', text: 'Hi all, is the practice still on for Friday?', at: '2026-03-02T18:00:00', t: 1 },
  { n: 2, who: 'Ben Sample', text: 'I think so, ask Carla.', at: '2026-03-02T18:01:00', t: 2 },
  { n: 3, who: 'Carla Test', text: 'Yes. Meet at 7. My number is 555 0100, text me if late.', at: '2026-03-02T18:03:00', t: 3 },
  { n: 4, who: 'Ana Example', text: 'Great, thanks both.', at: null, t: 4 },
  { n: 5, who: 'Ben Sample', text: 'Bring water.', at: '2026-03-02T18:05:00', t: 5 }
];
const CHAT_PAYLOAD = CHAT.map(m => ({ who: m.who, text: m.text, at: m.at || null }));
let browser, APP, MASTER;
async function open(opts = {}) {
  const ctx = await browser.newContext({ viewport: opts.viewport || { width: 1100, height: 800 } }), page = await ctx.newPage();
  page.errors = []; page.extern = []; page.on('pageerror', e => page.errors.push(String(e)));
  page.on('request', r => { const o = new URL(r.url()); if (/^https?:$/.test(o.protocol) && o.origin !== APP && o.origin !== MASTER) page.extern.push(r.url()); });
  await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
  page.ctx = ctx; return page;
}
async function go(page, url) { await page.goto(APP + url); await page.waitForTimeout(500); }
async function pass(page) { await page.waitForTimeout(5200); }      // the window waits about 4 seconds after the page opens, so that nobody is stopped before they can use the app
const stored = page => page.evaluate(() => { try { return JSON.parse(localStorage.getItem('hermit.contrib')); } catch (e) { return 'bad'; } });
const mreq = (route, method) => M.log.filter(r => r.path === '/api/contribute/' + route && (!method || r.method === method));
async function seed(page, msgs) { await page.evaluate(m => { setPatternResult(JSON.parse(document.getElementById('demo-result').textContent), { source: 'live' }, m); show('pmap'); }, msgs || CHAT); await page.waitForTimeout(150); }
const visible = (page, sel) => page.locator(sel).isVisible();
const shot = (page, name, sel) => (sel ? page.locator(sel).first() : page).screenshot({ path: path.join(SHOTS, name + '.png'), fullPage: false });
async function openSettings(page) {      // on a phone the side menu is closed until the Menu button is tapped
  if (!(await page.locator('#sx2-set').isVisible())) { await page.click('#menubtn:visible, #rail button.more:visible'); await page.waitForTimeout(400); }
  await page.click('#sx2-set'); await page.getByRole('menuitem', { name: 'Training' }).click();
}
/* the app never pops the question up: it is asked on the terms screen, and in the app it is opened from Settings, Training, "Change my answer" */
async function consent(page) { await openSettings(page); await closeMenu(page); await page.getByRole('button', { name: 'Change my answer' }).click(); await page.waitForSelector('dialog#cb-consent[open]'); }
async function closeMenu(page) { await page.evaluate(() => { if (innerWidth <= 900) document.getElementById('sbar').classList.remove('open', 'hm-force'); }); }      // what a tap outside the phone menu does
async function agree(page) { await go(page, '/?master=' + encodeURIComponent(MASTER)); await consent(page); await page.click('text=Yes, I agree'); await page.waitForFunction(() => !document.querySelector('dialog#cb-consent')); }

(async () => {
  resetMaster();
  MASTER = 'http://127.0.0.1:' + await listen(master); APP = 'http://127.0.0.1:' + await listen(appServer); app.csp = MASTER;
  browser = await chromium.launch();

  await step('no master address: nothing shown, nothing asked of any master, share card hidden, no Settings item', async () => {
    resetMaster(); app.master = null; app.csp = null; const p = await open();
    await go(p, '/'); await pass(p); await seed(p);
    ok(!(await p.locator('dialog').evaluateAll(d => d.some(x => x.open))), 'a dialog is open');
    ok(!(await p.locator('#cb-consent, #cb-set').count()), 'feature windows exist');
    ok(!(await visible(p, '#pm-share')), 'share card visible');
    eq(M.log.length, 0, 'master was called'); eq(await p.evaluate(() => localStorage.getItem('hermit.contrib')), null, 'something stored');
    await p.click('#sx2-set'); ok(!(await p.getByRole('menuitem', { name: 'Training' }).count()), 'menu item shown');
    eq(p.errors, [], 'page errors'); await p.ctx.close(); app.csp = MASTER;
  });

  await step('an address that is not https (and not this computer) is refused: feature stays hidden', async () => {
    resetMaster(); app.master = null; const p = await open();
    await go(p, '/?master=' + encodeURIComponent('http://master.example.com')); await pass(p);
    eq(await p.evaluate(() => localStorage.getItem('hermit.master.url')), null); ok(!(await p.locator('#cb-consent').count()), 'window shown');
    await p.ctx.close();
  });

  await step('address from ?master= is stored and removed from the address bar; nothing pops up; the window opened from Settings shows the master\'s text', async () => {
    resetMaster(); app.master = null; const p = await open();
    await go(p, '/?master=' + encodeURIComponent(MASTER) + '&x=1'); await pass(p);
    ok(!/master=/.test(p.url()) && /x=1/.test(p.url()), 'address bar: ' + p.url());
    eq(await p.evaluate(() => localStorage.getItem('hermit.master.url')), MASTER);
    ok(!(await p.locator('#cb-consent').count()), 'a window popped up by itself'); await consent(p);
    const d = p.locator('dialog#cb-consent'); await d.waitFor({ state: 'visible', timeout: 5000 }).catch(async e => { console.log('DBG', JSON.stringify(M.log), await p.evaluate(() => [location.href, !!document.querySelector('#cb-consent'), document.documentElement.className, document.querySelector('#cb-consent') && getComputedStyle(document.querySelector('#cb-consent')).display, document.querySelector('#cb-consent') && document.querySelector('#cb-consent').open])); throw e; });
    eq(await d.getAttribute('role'), 'dialog'); eq(await d.getAttribute('aria-modal'), 'true');
    ok(await d.locator('#cb-consent-t').textContent() === 'Help improve Hermit?');
    const terms = await d.locator('.cb-terms').textContent(); ok(terms.includes('Sharing agreement (made up for this check)') && terms.includes('pseudonymisation'), 'terms text missing');
    ok((await d.textContent()).includes('Agreement version 2026-12-01'), 'version missing');
    ok(await d.locator('.cb-terms').evaluate(e => e.scrollHeight > e.clientHeight), 'terms region does not scroll');
    eq(await d.locator('.cb-terms').getAttribute('tabindex'), '0');
    eq(await d.locator('.cb-terms img, .cb-terms script').count(), 0, 'server markup became elements'); eq(await p.evaluate(() => window.__pwned), undefined, 'server markup ran');
    ok(await p.evaluate(() => document.querySelector('dialog#cb-consent').contains(document.activeElement)), 'focus not inside the window');
    eq(await d.locator('button').allTextContents(), ['No thanks', 'Yes, I agree']);
    await shot(p, 'consent-desktop'); eq(p.errors, [], 'page errors'); eq(p.extern, [], 'requests to other addresses'); await p.ctx.close();
  });

  await step('address from the page\'s meta tag and from the engine\'s config route both work', async () => {
    resetMaster(); app.master = MASTER; let p = await open();
    await go(p, '/meta.html'); await consent(p); await p.ctx.close();
    app.config = true; p = await open(); await go(p, '/'); await consent(p);
    eq(await p.evaluate(() => localStorage.getItem('hermit.master.url')), null, 'engine address must not be stored'); await p.ctx.close();
  });

  await step('No thanks is remembered, nothing is registered, and nothing pops up later', async () => {
    resetMaster(); app.master = null; const p = await open();
    await go(p, '/?master=' + encodeURIComponent(MASTER)); await consent(p);
    await p.click('text=No thanks'); await p.waitForFunction(() => !document.querySelector('dialog#cb-consent'));
    const s = await stored(p); eq(s.answer, 'no'); ok(!s.token, 'token stored'); eq(s.terms_version, '2026-12-01');
    eq(mreq('register').length, 0, 'register was called');
    await seed(p); ok(!(await visible(p, '#pm-share')), 'card visible after No');
    await p.reload(); await p.waitForTimeout(400); await pass(p); ok(!(await p.locator('#cb-consent').count()), 'asked again'); eq(mreq('register').length, 0);
    await p.ctx.close();
  });

  await step('Escape counts as No thanks; Tab stays inside the window; focus returns', async () => {
    resetMaster(); const p = await open();
    await go(p, '/?master=' + encodeURIComponent(MASTER)); await consent(p);
    for (let i = 0; i < 6; i++) { await p.keyboard.press('Tab'); ok(await p.evaluate(() => document.querySelector('dialog#cb-consent').contains(document.activeElement)), 'focus left the window on Tab ' + i); }
    for (let i = 0; i < 3; i++) { await p.keyboard.press('Shift+Tab'); ok(await p.evaluate(() => document.querySelector('dialog#cb-consent').contains(document.activeElement)), 'focus left the window on Shift+Tab'); }
    await p.keyboard.press('Escape'); await p.waitForFunction(() => !document.querySelector('dialog#cb-consent')); eq((await stored(p)).answer, 'no'); eq(mreq('register').length, 0);
    await p.ctx.close();
  });

  await step('terms cannot be fetched: Settings says so, nothing is stored; a later try opens the window', async () => {
    resetMaster(); M.termsDown = true; const p = await open();
    await go(p, '/?master=' + encodeURIComponent(MASTER)); await openSettings(p); await p.getByRole('button', { name: 'Change my answer' }).click();
    await p.waitForFunction(() => /could not be loaded/.test((document.getElementById('cb-set-msg') || {}).textContent || ''));
    ok(!(await p.locator('#cb-consent').count()), 'window shown'); eq(await p.evaluate(() => localStorage.getItem('hermit.contrib')), null);
    M.termsDown = false; await p.getByRole('button', { name: 'Change my answer' }).click(); await p.waitForSelector('dialog#cb-consent[open]'); await p.ctx.close();
  });

  await step('Yes, I agree: register is called once with the right body; the answer, install id and token are stored', async () => {
    resetMaster(); const p = await open();
    await go(p, '/?master=' + encodeURIComponent(MASTER)); await consent(p);
    await p.click('text=Yes, I agree'); await p.waitForFunction(() => !document.querySelector('dialog#cb-consent'));
    const r = mreq('register'); eq(r.length, 1); eq(r[0].body, { consent: true, terms_version: M.terms.version, terms_hash: hashOf(M.terms) });
    const s = await stored(p); eq(s.answer, 'yes'); ok(/^INS-[0-9A-F]{6}$/.test(s.install_id), 'install id ' + s.install_id); eq(s.token.length, 43); eq(s.terms_version, M.terms.version);
    eq(r[0].origin, APP); await p.ctx.close();
  });

  await step('register answers 409 (terms changed): the new text is loaded and shown again, nothing is stored', async () => {
    resetMaster(); const p = await open();
    await go(p, '/?master=' + encodeURIComponent(MASTER)); await consent(p);
    M.terms = { version: '2026-12-02', text: '# Newer agreement\n\nMade up.' };
    await p.click('text=Yes, I agree'); await p.waitForFunction(() => (document.querySelector('.cb-terms') || {}).textContent.includes('Newer agreement'));
    ok((await p.locator('dialog#cb-consent').textContent()).includes('Agreement version 2026-12-02'));
    eq(await stored(p), null, 'something stored after 409');
    await p.close(); await p.ctx.close();
  });

  await step('share card: hidden before agreeing, shown after an analysis for a person who agreed; sends the right body; sending, queued', async () => {
    resetMaster(); const p = await open({ viewport: { width: 375, height: 760 } }); M.delay = 700;
    await go(p, '/?master=' + encodeURIComponent(MASTER)); await seed(p); ok(!(await visible(p, '#pm-share')), 'visible before agreeing');
    await consent(p); await p.click('text=Yes, I agree'); await p.waitForFunction(() => !document.querySelector('dialog#cb-consent'));
    ok(await visible(p, '#pm-share'), 'card hidden after agreeing'); eq(await p.locator('#pm-share').getAttribute('role'), 'region');
    ok(await p.locator('#cs-go').isDisabled(), 'button enabled without the rights box'); eq(await p.locator('#cs-msg').getAttribute('aria-live'), 'polite');
    ok((await p.locator('label[for], label').filter({ hasText: 'I have the right to share this chat' }).count()) === 1, 'rights label');
    await p.check('#cs-ok'); ok(await p.locator('#cs-go').isEnabled());
    await p.locator('#pm-share').scrollIntoViewIfNeeded(); await shot(p, 'share-card-mobile-idle', '#pm-share');
    await p.click('#cs-go'); await p.waitForFunction(() => /Sending/.test(document.getElementById('cs-msg').textContent));
    ok(await p.locator('#cs-go').isDisabled(), 'button not disabled while sending'); eq(await p.locator('#pm-share').getAttribute('aria-busy'), 'true');
    await p.waitForFunction(() => /queued/.test(document.getElementById('cs-msg').textContent));
    const t = await p.locator('#cs-msg').textContent(); ok(/takes a while/.test(t), 'queued text: ' + t);
    const c = mreq('chat'); eq(c.length, 1); eq(c[0].body, { messages: CHAT_PAYLOAD, rights: true }); eq(c[0].auth, (await stored(p)).token);
    await p.locator('#pm-share').scrollIntoViewIfNeeded(); await shot(p, 'share-card-mobile-queued', '#pm-share');
    const dump = await p.evaluate(() => JSON.stringify([localStorage, sessionStorage])); ok(!dump.includes('Bring water'), 'chat text kept in the browser');
    eq(p.errors, [], 'page errors'); eq(p.extern, [], 'extra requests'); await p.ctx.close();
  });

  await step('share card: the same chat again says already shared; a new analysis resets the card', async () => {
    resetMaster(); const p = await open(); await agree(p); await seed(p);
    await p.check('#cs-ok'); await p.click('#cs-go'); await p.waitForFunction(() => /queued/.test(document.getElementById('cs-msg').textContent));
    await seed(p, CHAT.map(m => ({ ...m }))); eq(await p.locator('#cs-ok').isChecked(), false, 'box still ticked'); ok(!/queued/.test(await p.locator('#cs-msg').textContent()), 'old state kept');
    await p.check('#cs-ok'); await p.click('#cs-go'); await p.waitForFunction(() => /already shared/.test(document.getElementById('cs-msg').textContent));
    eq(mreq('chat').length, 2); eq(M.chats.length, 1, 'stored twice'); ok(await p.locator('#cs-go').isHidden(), 'button visible after already shared');
    await p.ctx.close();
  });

  await step('share card: server error shows a message and Try again; nothing is kept in the browser; Try again works', async () => {
    resetMaster(); const p = await open(); await agree(p); await seed(p); M.forced.push({ status: 500, body: { error: 'x' } });
    await p.check('#cs-ok'); await p.click('#cs-go'); await p.waitForFunction(() => /could not take this chat/.test(document.getElementById('cs-msg').textContent));
    ok(await p.locator('#cs-msg').evaluate(e => e.classList.contains('bad')), 'error not marked'); ok(await p.locator('#cs-retry').isVisible(), 'no Try again');
    const dump = await p.evaluate(() => JSON.stringify([localStorage, sessionStorage])); ok(!dump.includes('Bring water') && !dump.includes('Ana Example'), 'chat kept in the browser');
    await p.locator('#pm-share').scrollIntoViewIfNeeded(); await shot(p, 'share-card-error', '#pm-share');
    await p.click('#cs-retry'); await p.waitForFunction(() => /queued/.test(document.getElementById('cs-msg').textContent)); eq(mreq('chat').length, 2); eq(M.chats.length, 1);
    await p.ctx.close();
  });

  await step('share card: master not reachable, daily limit (429), too big (413), 400 are all said in plain words', async () => {
    resetMaster(); const p = await open(); await agree(p); await seed(p); await p.check('#cs-ok');
    const text = () => p.locator('#cs-msg').textContent();
    M.forced.push({ status: 429, body: {} }); await p.click('#cs-go'); await p.waitForFunction(() => /daily limit/.test(document.getElementById('cs-msg').textContent)); ok(/tomorrow/.test(await text()));
    ok(await p.locator('#cs-retry').isVisible(), 'limit: no retry');
    await p.click('#cs-retry'); // the forced list is empty now: the master accepts
    await p.waitForFunction(() => /queued/.test(document.getElementById('cs-msg').textContent));
    await seed(p, CHAT.map(m => ({ ...m, text: m.text + '!' }))); await p.check('#cs-ok'); M.forced.push({ status: 413, body: {} }); await p.click('#cs-go');
    await p.waitForFunction(() => /too big/.test(document.getElementById('cs-msg').textContent)); ok(await p.locator('#cs-retry').isHidden(), '413: retry offered');
    await seed(p, CHAT.map(m => ({ ...m, text: m.text + '?' }))); await p.check('#cs-ok'); M.forced.push({ status: 400, body: {} }); await p.click('#cs-go');
    await p.waitForFunction(() => /could not take this chat/.test(document.getElementById('cs-msg').textContent));
    await p.ctx.close();
    // master down: the connection is refused
    resetMaster(); const q = await open(); await agree(q); await seed(q); await q.check('#cs-ok');
    await q.route(MASTER + '/**', r => r.abort('connectionrefused')); await q.click('#cs-go');
    await q.waitForFunction(() => /Could not reach/.test(document.getElementById('cs-msg').textContent)); ok(await q.locator('#cs-retry').isVisible());
    await q.unroute(MASTER + '/**'); await q.click('#cs-retry'); await q.waitForFunction(() => /queued/.test(document.getElementById('cs-msg').textContent)); await q.ctx.close();
  });

  await step('401 on share (token revoked): the stored answer is reset and the person is told', async () => {
    resetMaster(); const p = await open(); await agree(p); await seed(p); await p.check('#cs-ok');
    Object.values(M.installs).forEach(i => { i.revoked = true; }); await p.click('#cs-go');
    await p.waitForFunction(() => /switched off/.test(document.getElementById('cs-msg').textContent));
    const s = await stored(p); ok(!s || (!s.token && !s.answer), 'answer kept: ' + JSON.stringify(s)); ok(await p.locator('#cs-go').isHidden() && await p.locator('#cs-retry').isHidden());
    await p.ctx.close();
  });

  await step('the agreement changed (needs_reconsent): Settings says so, and Change my answer asks again', async () => {
    resetMaster(); const p = await open(); await agree(p); M.reconsent = true; await p.reload(); await p.waitForTimeout(400); await pass(p);
    ok(!(await p.locator('#cb-consent').count()), 'a window popped up by itself'); await openSettings(p);
    await p.waitForFunction(() => /agreement has changed/.test((document.getElementById('cb-set-msg') || {}).textContent || ''));
    await p.getByRole('button', { name: 'Change my answer' }).click(); await p.waitForSelector('dialog#cb-consent[open]');
    await p.click('text=Yes, I agree'); await p.waitForFunction(() => !document.querySelector('dialog#cb-consent'));
    const s = await stored(p); eq(s.answer, 'yes'); eq(s.older && s.older.length, 1, 'older token not kept to revoke later'); eq(mreq('register').length, 2); await p.ctx.close();
  });

  await step('the terms screen: the optional box is never ticked for anybody; ticking it stores the yes where the app looks for it', async () => {
    resetMaster(); const WEB = path.join(__dirname, '..', '..', 'owner-dashboard', 'web'), file = f => fs.readFileSync(path.join(WEB, f), 'utf8');
    const p = await open(); let sent = null;
    await p.route(APP + '/terms-accept.html', r => r.fulfill({ contentType: 'text/html', body: file('terms-accept.html') }));
    await p.route(/\/terms-accept\.js/, r => r.fulfill({ contentType: 'text/javascript', body: file('terms-accept.js') }));
    await p.route(APP + '/api/terms', r => { if (r.request().method() === 'POST') { sent = r.request().postDataJSON(); return r.fulfill({ json: { ok: true, training: { install_id: 'INS-AAAAAA', token: 'made-up-token', version: '2026-12-01' } } }); }
      return r.fulfill({ json: { needed: true, email: 'a@example.test', intro: 'Made-up intro', notes: [], logout: 'api/logout', boxes: [{ key: 'terms', text: 'One', url: 'legal/terms' }, { key: 'privacy', text: 'Two', url: 'legal/privacy-policy' }, { key: 'acceptable_use', text: 'Three', url: 'legal/acceptable-use' }], training: { text: 'Optional: share', url: 'legal/training', version: '2026-12-01', hash: 'h1' } } }); });
    await p.goto(APP + '/terms-accept.html'); await p.waitForSelector('input[data-optional]'); ok(!(await p.locator('input[data-optional]').isChecked()), 'ticked for the person');
    for (const c of await p.locator('#boxes input').all()) await c.check();
    await p.click('#go'); await p.waitForURL(u => !/terms-accept/.test(u.href)); await p.waitForTimeout(400);
    eq(sent.training, 'h1'); const s = await stored(p); eq(s.answer, 'yes'); eq(s.token, 'made-up-token'); await p.ctx.close();
  });

  await step('Settings: Training shows the state and install id; Change my answer; Stop sharing asks first, then revokes and clears the token', async () => {
    resetMaster(); const p = await open({ viewport: { width: 375, height: 760 } }); await agree(p); await seed(p); await p.check('#cs-ok'); await p.click('#cs-go'); await p.waitForFunction(() => /queued/.test(document.getElementById('cs-msg').textContent));
    const id = (await stored(p)).install_id;
    await openSettings(p); await closeMenu(p);
    const d = p.locator('dialog#cb-set'); await d.waitFor({ state: 'visible' }); eq(await d.getAttribute('role'), 'dialog');
    await p.waitForFunction(() => /^1$/.test(document.querySelector('#cb-set dd:nth-of-type(3)') ? document.querySelector('#cb-set dd:nth-of-type(3)').textContent : ''));
    const t = await d.textContent(); ok(t.includes('Yes. You can share chats you choose.') && t.includes(id), 'settings text: ' + t);
    await shot(p, 'settings-mobile', 'dialog#cb-set');
    ok(await d.getByRole('button', { name: 'Change my answer' }).isVisible());
    await d.getByRole('button', { name: 'Stop sharing and delete what I shared' }).click();
    ok((await d.textContent()).includes('cannot be taken back'), 'confirm text'); eq(mreq('revoke').length, 0, 'revoked before confirming');
    await shot(p, 'settings-confirm-mobile', 'dialog#cb-set');
    await d.getByRole('button', { name: 'No, keep sharing' }).click(); eq(mreq('revoke').length, 0); eq((await stored(p)).answer, 'yes');
    await d.getByRole('button', { name: 'Stop sharing and delete what I shared' }).click(); const tok = (await stored(p)).token; await d.getByRole('button', { name: 'Yes, stop and delete' }).click();
    await p.waitForFunction(() => /Done\. Sharing is off/.test(document.getElementById('cb-set-msg').textContent));
    const r = mreq('revoke'); eq(r.length, 1); eq(r[0].auth, tok); const s = await stored(p); eq(s.answer, 'no'); ok(!s.token && !s.install_id, 'token kept: ' + JSON.stringify(s));
    ok(/Deleted 1 chat/.test(await d.textContent()), 'counts not told'); ok(!(await visible(p, '#pm-share')), 'card visible after stopping');
    await d.getByRole('button', { name: 'Close' }).click(); await d.waitFor({ state: 'hidden' });
    eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('Settings: Change my answer opens the agreement again; saying No keeps sharing off', async () => {
    resetMaster(); const p = await open(); await agree(p); await openSettings(p);
    await p.getByRole('button', { name: 'Change my answer' }).click(); await p.waitForSelector('dialog#cb-consent[open]'); await p.click('text=No thanks');
    await p.waitForFunction(() => !document.querySelector('dialog#cb-consent')); const s = await stored(p); eq(s.answer, 'no'); ok(s.token, 'token dropped without revoke'); await seed(p); ok(!(await visible(p, '#pm-share')));
    await openSettings(p); ok((await p.locator('dialog#cb-set').textContent()).includes('No. Nothing is shared.'));
    ok(await p.getByRole('button', { name: 'Stop sharing and delete what I shared' }).isVisible(), 'cannot take back after No'); await p.ctx.close();
  });

  await step('a master that fails to revoke: the token is kept and the person can try again', async () => {
    resetMaster(); const p = await open(); await agree(p); await openSettings(p);
    await p.getByRole('button', { name: 'Stop sharing and delete what I shared' }).click(); await p.route(MASTER + '/**', r => r.abort('connectionrefused'));
    await p.getByRole('button', { name: 'Yes, stop and delete' }).click(); await p.waitForFunction(() => /Could not reach/.test(document.getElementById('cb-set-msg').textContent));
    ok((await stored(p)).token, 'token cleared although revoke failed'); await p.unroute(MASTER + '/**'); await p.getByRole('button', { name: 'Yes, stop and delete' }).click();
    await p.waitForFunction(() => /Done\. Sharing is off/.test(document.getElementById('cb-set-msg').textContent)); ok(!(await stored(p)).token); await p.ctx.close();
  });

  await step('phone width (375px): the window, the card and Settings fit, and the feature adds no sideways scroll', async () => {
    resetMaster(); app.master = null; const base = await open({ viewport: { width: 375, height: 700 } }); await go(base, '/'); await seed(base);
    const w0 = await base.evaluate(() => document.documentElement.scrollWidth); await base.ctx.close();
    const p = await open({ viewport: { width: 375, height: 700 } }); await go(p, '/?master=' + encodeURIComponent(MASTER)); await consent(p);
    const fits = sel => p.locator(sel).evaluate(e => { const r = e.getBoundingClientRect(); return r.left >= 0 && r.right <= 375.5 && r.width > 200; });
    ok(await fits('dialog#cb-consent'), 'consent window wider than the screen'); ok(await p.evaluate(() => document.documentElement.scrollWidth) <= Math.max(w0, 375), 'page got wider with the window open');
    for (const b of await p.locator('dialog#cb-consent button').all()) { const h = (await b.boundingBox()).height; ok(h >= 44, 'button too small: ' + h); }
    await shot(p, 'consent-mobile'); await p.click('text=Yes, I agree'); await p.waitForFunction(() => !document.querySelector('dialog#cb-consent')); await seed(p);
    ok(await fits('#pm-share'), 'card wider than the screen'); ok(await p.evaluate(() => document.documentElement.scrollWidth) <= Math.max(w0, 375), 'page got wider with the card: ' + await p.evaluate(() => document.documentElement.scrollWidth) + ' vs ' + w0);
    await openSettings(p); await p.locator('dialog#cb-set').waitFor({ state: 'visible' }); ok(await fits('dialog#cb-set'), 'Settings window wider than the screen');
    for (const b of await p.locator('dialog#cb-set button').all()) { const h = (await b.boundingBox()).height; ok(h >= 44, 'Settings button too small: ' + h); }
    ok(await p.evaluate(() => document.documentElement.scrollWidth) <= Math.max(w0, 375), 'page got wider with Settings open');
    await p.ctx.close();
  });

  await browser.close(); master.close(); appServer.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: SHOTS, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
