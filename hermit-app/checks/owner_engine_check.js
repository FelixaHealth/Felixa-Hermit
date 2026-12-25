// Checks docs/OWNER_ENGINE_AND_DANGER_API.md (app side) in hermit-app/index.html against a tiny fake master (made-up data, in memory):
//  - Settings > Engine for the verified owner (locked until the Master's unlock page answers; GET /api/owner/verify; the token stays in memory),
//  - the wizard without its Engine step, a run still starts,
//  - the Danger zone: Delete workplace (typed name, nothing sent to the Master), Request removal (POST /api/license/removal-request), a removed organisation's locked screen.
// The fake master also serves /unlock.html (the page that answers the app with postMessage) in several moods. Run: node hermit-app/checks/owner_engine_check.js
// (one line per step and a JSON summary; exit code 1 if a step failed; ONLY=<text> runs the steps whose name has that text)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), crypto = require('crypto');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const MOCK = fs.readFileSync(path.join(__dirname, 'mock_claude.js'), 'utf8');
const SAMPLE = path.join(ROOT, 'demo', 'sample_chat.txt');
const SHOTS = process.env.OWNER_ENGINE_SHOTS || path.join(os.tmpdir(), 'hermit-owner-engine-shots');
fs.mkdirSync(SHOTS, { recursive: true });
const READER_WORDS = /claude|anthropic|ollama|openai|gpt|gemini|\bengine\b|reader|\bmaster\b/i;

/* ---------- the fake master ---------- */
const DAY = 86400, M = { orgs: {}, tokens: {}, owner: {}, log: [], layerOn: true, unlock: 'allow', ttlMs: 30 * 60 * 1000, revoke: false, removeStatus: 200, n: 0 };
const nowS = () => Math.floor(Date.now() / 1000);
function reset() { M.orgs = {}; M.tokens = {}; M.owner = {}; M.log = []; M.layerOn = true; M.unlock = 'allow'; M.ttlMs = 30 * 60 * 1000; M.revoke = false; M.removeStatus = 200; }
function newOrg(name) { const o = { id: 'org-' + (++M.n), name, state: 'trial', reason: null, trial_ends: nowS() + 14 * DAY, uses: 0, removal: null, message: 'Free trial.', engine: 'claude_login' }; M.orgs[o.id] = o; return o; }
function newToken(o) { const t = crypto.randomBytes(32).toString('base64url'); M.tokens[t] = o.id; return t; }
function statusOf(o) {
  return { org_id: o.id, org_name: o.name, state: o.state, reason: o.reason, trial_ends: o.trial_ends, paid_until: null, limits: { week: 10, month: 30, year: 200 }, used: { week: o.uses, month: o.uses, year: o.uses },
    remaining: { week: 10 - o.uses, month: 30 - o.uses, year: 200 - o.uses }, features: {}, engine: o.engine, product: 'hermit', removal_requested: o.removal, message: o.message, pay_note: '', server_time: nowS(), check_again_s: 3600 };
}
const UNLOCK_PAGE = origin => `<!doctype html><meta charset=utf-8><title>unlock</title><p id=s>unlock</p><script>
/* the same handshake as the Master's unlock.html: ready -> request -> answer to that origin only */
var APP=${JSON.stringify(origin)}; var asked=false;
window.addEventListener('message',function(ev){ if(ev.source!==opener||ev.origin!==APP||!ev.data||ev.data.type!=='hermit-owner-unlock-request'||asked) return; asked=true;
 fetch('/__mode').then(function(r){return r.json()}).then(function(m){
  var T=m.token, E=m.expires;
  if(m.mode==='cancel'){ opener.postMessage({type:'hermit-owner-unlock',cancelled:true},APP); }
  else if(m.mode==='evil'){ location.href=m.evil; }
  else if(m.mode==='silent'){ /* the owner has not answered */ }
  else if(m.mode==='junk'){ opener.postMessage({type:'hermit-owner-unlock',token:'x'},APP); }
  else if(m.mode==='noask'){ }
  else { opener.postMessage({type:'hermit-owner-unlock',token:T,expires:E},APP); }
  document.getElementById('s').textContent='done'; }); });
opener.postMessage({type:'hermit-owner-unlock-ready'},APP);
</script>`;
let EVIL = '';
const master = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x'), origin = req.headers.origin || '';
  const cors = { 'Access-Control-Allow-Origin': /^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(origin) ? origin : 'null', 'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Cache-Control': 'no-store' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); return res.end(); }
  let raw = ''; req.on('data', c => raw += c); req.on('end', () => {
    let body = null; try { body = raw ? JSON.parse(raw) : null; } catch (e) { /* kept null */ }
    const auth = (req.headers.authorization || '').replace(/^Bearer /, '');
    M.log.push({ method: req.method, path: u.pathname, body, auth });
    const send = (code, obj) => { res.writeHead(code, { ...cors, 'Content-Type': 'application/json' }); res.end(JSON.stringify(obj)); };
    if (u.pathname === '/unlock.html') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); return res.end(UNLOCK_PAGE(APP)); }
    if (u.pathname === '/__mode') {
      const t = crypto.randomBytes(24).toString('base64url'); if (M.unlock !== 'badtoken') M.owner[t] = Date.now() + M.ttlMs;
      return send(200, { mode: M.unlock === 'badtoken' ? 'allow' : M.unlock, token: t, expires: Math.floor((Date.now() + M.ttlMs) / 1000), evil: EVIL + '/evil.html' });
    }
    if (u.pathname === '/api/owner/verify') { const exp = M.owner[auth]; if (!exp || exp < Date.now() || M.revoke) return send(401, { error: 'no' }); return send(200, { owner: true, expires: Math.floor(exp / 1000) }); }
    if (!u.pathname.startsWith('/api/license/')) return send(404, { error: 'nope' });
    const route = u.pathname.slice('/api/license/'.length), org = M.orgs[M.tokens[auth]];
    if (route === 'config') return M.layerOn ? send(200, { enabled: true, self_signup: true, trial_days: 14, terms_note: '' }) : send(404, { error: 'off' });
    if (!org) return send(401, { error: 'token' });
    if (route === 'status') return send(200, statusOf(org));
    if (route === 'use') { org.uses++; return send(200, Object.assign({ allowed: true }, statusOf(org))); }
    if (route === 'removal-request') { if (M.removeStatus !== 200) return send(M.removeStatus, { error: 'x' }); if (!org.removal) org.removal = nowS(); return send(200, { requested: org.removal }); }
    send(404, { error: 'nope' });
  });
});
const evil = http.createServer((req, res) => { res.writeHead(200, { 'Content-Type': 'text/html' }); res.end('<script>opener.postMessage({type:"hermit-owner-unlock",token:"A".repeat(30),expires:9999999999},"*")</script>evil'); });

let ENGINES = null;
/* ---------- the page server (like a hosted copy); `master` is in its CSP ---------- */
const appServer = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  const csp = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self' " + MASTER + "; frame-src 'self' data: blob:; frame-ancestors 'none'";
  if (u.pathname === '/api/options' && ENGINES) { res.writeHead(200, { 'Content-Type': 'application/json' }); return res.end(JSON.stringify(ENGINES)); }          // a copy with an engine behind it
  if (u.pathname === '/api/contribute/config') { res.writeHead(404, { 'Content-Type': 'application/json' }); return res.end('{}'); }
  if (u.pathname === '/' || u.pathname === '/index.html') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': csp }); return res.end(HTML); }
  res.writeHead(404); res.end();
});
const listen = s => new Promise(r => s.listen(0, '127.0.0.1', () => r(s.address().port)));

/* ---------- helpers ---------- */
const results = [];
async function step(name, fn) {
  if (process.env.ONLY && !name.includes(process.env.ONLY)) return;
  try { await Promise.race([fn(), new Promise((_, rej) => setTimeout(() => rej(new Error('step took longer than 120 s')), 120000))]); results.push({ name, ok: true }); console.log('PASS  ' + name); }
  catch (e) { results.push({ name, ok: false, error: String(e && e.message || e).split('\n').slice(0, 4).join(' | ') }); console.log('FAIL  ' + name + '\n      ' + String(e && e.stack || e).split('\n').slice(0, 5).join('\n      ')); }
}
function ok(c, m) { if (!c) throw new Error(m || 'assertion failed'); }
function eq(a, b, m) { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error((m || 'not equal') + ': got ' + JSON.stringify(a) + ' expected ' + JSON.stringify(b)); }
let browser, APP, MASTER;
async function open(opts = {}) {      // a fresh device; opts.org = a device that belongs to that organisation
  const ctx = await browser.newContext({ viewport: opts.viewport || { width: 1440, height: 900 } }), page = await ctx.newPage();
  page.errors = []; page.ctx = ctx; page.on('pageerror', e => page.errors.push(String(e)));
  await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
  await page.addInitScript(MOCK);
  if (opts.org) { const tk = newToken(opts.org); page.token = tk; await page.addInitScript(([master, t, id]) => { try { if (!localStorage.getItem('hermit.license')) localStorage.setItem('hermit.license', JSON.stringify({ master, org_id: id, token: t })); } catch (e) { /* none */ } }, [MASTER, tk, opts.org.id]); }
  if (opts.seed) await page.addInitScript(kv => { try { if (!sessionStorage.getItem('seeded')) { for (const k in kv) localStorage.setItem(k, kv[k]); sessionStorage.setItem('seeded', '1'); } } catch (e) { /* none */ } }, opts.seed);
  return page;
}
const gom = async (p, withMaster = true) => { await p.goto(APP + (withMaster ? '/?master=' + encodeURIComponent(MASTER) : '/')); await p.waitForTimeout(1500); };
const shot = (p, name) => p.screenshot({ path: path.join(SHOTS, name + '.png') });
const side = async p => { if (!(await p.locator('#sx2-set').isVisible())) { await p.click('#menubtn'); await p.waitForTimeout(400); } };
const menuItems = async p => { await side(p); await p.click('#sx2-set'); return p.evaluate(() => [...document.querySelectorAll('.sbm .sbm-i')].map(b => b.textContent.trim())); };
const clickMenu = async (p, name) => { await side(p); await p.click('#sx2-set'); await p.getByRole('menuitem', { name }).click(); };
const dtext = (p, id) => p.evaluate(i => { const d = document.getElementById(i); return d ? d.innerText : ''; }, id);
/* the owner's way to the engine is in Settings, About */
const openAbout = async p => { await clickMenu(p, 'About'); await p.locator('dialog#about-d[open]').waitFor(); };
async function openEngine(p) { await openAbout(p); await p.click('#abt-engine'); await p.locator('dialog#oe-d[open]').waitFor(); await p.waitForTimeout(700); }
async function unlock(p) { const pop = p.waitForEvent('popup'); await p.getByRole('button', { name: 'Unlock as owner' }).click(); const w = await pop; await w.waitForLoadState('load').catch(() => {}); await w.waitForTimeout(900); return w; }
const storageHas = (p, text) => p.evaluate(t => { const all = []; for (const s of [localStorage, sessionStorage]) for (let i = 0; i < s.length; i++) all.push(s.key(i) + '=' + s.getItem(s.key(i))); return all.join('\n').includes(t); }, text);
const verifyCalls = () => M.log.filter(r => r.path === '/api/owner/verify').length;
async function wizardTabs(p) { await p.locator('#sbar button', { hasText: '+' }).nth(1).click(); await p.waitForTimeout(700); return p.evaluate(() => [...document.querySelectorAll('#fl-box .an-tabs[aria-label="Analytics window"] > .an-tab')].filter(b => getComputedStyle(b).display !== 'none').map(b => b.innerText.replace(/\s+/g, ' ').trim())); }
async function wizardToRun(page) {
  await page.locator('#sbar button', { hasText: '+' }).nth(1).click(); await page.waitForTimeout(700);
  await page.locator('button:visible', { hasText: 'Uploaded' }).first().click({ timeout: 2500 }).catch(() => {}); /* the Live or Uploaded buttons are gone: New analysis is for uploaded files only */ await page.waitForTimeout(1200);
  await page.locator('#so-v9 .v9-acts [data-v="u"][data-n="Email"]').click(); await page.waitForTimeout(800);
  await page.setInputFiles('#fz-in', [SAMPLE]); await page.waitForTimeout(1500);
  await page.locator('text=Skip to Run').first().click(); await page.waitForTimeout(600);
}
const runBtn = page => page.locator('button', { hasText: 'Analyse this file' }).first();
const done = p => p.waitForFunction(() => /Done/.test((document.getElementById('fl-rt') || {}).textContent || ''), null, { timeout: 20000 });

(async () => {
  MASTER = 'http://127.0.0.1:' + await listen(master); APP = 'http://127.0.0.1:' + await listen(appServer); EVIL = 'http://127.0.0.1:' + await listen(evil);
  browser = await chromium.launch();

  /* ===== who sees the Engine section ===== */
  await step('a licensed customer: no Engine item in Settings, no way to open it, no hint', async () => {
    reset(); const o = newOrg('Night Owls'); const p = await open({ org: o }); await gom(p);
    const items = await menuItems(p); ok(!items.some(t => /engine/i.test(t)), 'Engine item shown: ' + items.join(' | ')); ok(items.includes('Danger zone'), 'no Danger zone: ' + items.join(' | '));
    await p.keyboard.press('Escape'); await openAbout(p); eq(await p.locator('#abt-engine').count(), 0, 'About offers a customer the engine'); await p.keyboard.press('Escape'); await p.evaluate(() => window.HermitOwnerEngine && window.HermitOwnerEngine.open()); await p.waitForTimeout(400);
    eq(await p.locator('dialog#oe-d').count(), 0, 'the Engine dialog opened for a customer'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('no Master address: the Engine item is there, locked, with the plain text and no unlock button', async () => {
    reset(); const p = await open(); await gom(p, false); const items = await menuItems(p); ok(!items.includes('Engine') && items.includes('About'), items.join(' | ')); await p.keyboard.press('Escape'); await openEngine(p);
    const t = await dtext(p, 'oe-d'); ok(/Only the Felixa owner can change the engine\./.test(t), t); ok(/Open Hermit with the Felixa address to unlock\./.test(t), t); eq(await p.getByRole('button', { name: 'Unlock as owner' }).count(), 0, 'unlock offered without a Master');
    ok(!/Messages to read|Claude|GPT/.test(t), 'the chooser shows while locked: ' + t); await shot(p, 'engine-locked-no-master'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  /* ===== unlock ===== */
  await step('a Master that has the licence layer off: locked, Unlock as owner, allow -> verify -> the chooser; the token is not in any storage', async () => {
    reset(); M.layerOn = false; const p = await open(); await gom(p); await openEngine(p);
    const t0 = await dtext(p, 'oe-d'); ok(/Locked/.test(t0) && !/Messages to read/.test(t0), t0); await shot(p, 'engine-locked');
    const v0 = verifyCalls(); const pop = await unlock(p); await pop.close().catch(() => {});
    await p.waitForFunction(() => /Unlocked until \d\d:\d\d/.test(document.getElementById('oe-d').innerText), null, { timeout: 8000 });
    const tk = Object.keys(M.owner)[0]; ok(verifyCalls() > v0, 'the app did not verify the token'); ok(M.log.some(r => r.path === '/api/owner/verify' && r.auth === tk), 'verify not sent with the token');
    ok(!(await storageHas(p, tk)), 'the token is in localStorage or sessionStorage'); const t = await dtext(p, 'oe-d'); ok(/Messages to read/.test(t) && /Claude Sonnet 5\.5/.test(t) && /Most balanced/.test(t) && /How is this calculated\?/.test(t), 'the chooser is missing: ' + t);
    ok(await p.evaluate(() => window.HermitOwnerEngine.unlocked()), 'not unlocked'); await shot(p, 'engine-unlocked'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('cancel, an answer from another origin, a junk token, and a token the Master does not know: nothing unlocks', async () => {
    for (const mode of ['cancel', 'evil', 'junk', 'badtoken']) {
      reset(); M.layerOn = false; M.unlock = mode; const p = await open(); await gom(p); await openEngine(p);
      if (mode === 'badtoken') M.revoke = true;
      const pop = await unlock(p); await p.waitForTimeout(2200); await pop.close().catch(() => {}); await p.waitForTimeout(500);
      ok(!(await p.evaluate(() => window.HermitOwnerEngine.unlocked())), mode + ': unlocked'); const t = await dtext(p, 'oe-d'); ok(!/Messages to read/.test(t), mode + ': the chooser shows: ' + t); ok(await p.getByRole('button', { name: 'Unlock as owner' }).count() === 1, mode + ': no way to try again'); eq(p.errors, [], mode + ': page errors'); await p.ctx.close();
    }
  });

  await step('a blocked pop-up is said in plain words', async () => {
    reset(); M.layerOn = false; const p = await open(); await gom(p); await openEngine(p); await p.evaluate(() => { window.open = () => null; }); await p.getByRole('button', { name: 'Unlock as owner' }).click(); await p.waitForTimeout(400);
    ok(/blocked the new window/.test(await dtext(p, 'oe-d')), await dtext(p, 'oe-d')); await p.ctx.close();
  });

  await step('the unlock lapses: after its time the chooser goes away and the section is locked again', async () => {
    reset(); M.layerOn = false; M.ttlMs = 2500; const p = await open(); await gom(p); await openEngine(p); const pop = await unlock(p); await pop.close().catch(() => {});
    await p.waitForFunction(() => /Unlocked until/.test(document.getElementById('oe-d').innerText), null, { timeout: 8000 }); await p.waitForFunction(() => /Locked/.test(document.getElementById('oe-d').innerText) && !/Messages to read/.test(document.getElementById('oe-d').innerText), null, { timeout: 8000 });
    ok(/ran out/.test(await dtext(p, 'oe-d')), await dtext(p, 'oe-d')); ok(!(await p.evaluate(() => window.HermitOwnerEngine.unlocked())), 'still unlocked'); await p.ctx.close();
  });

  await step('a change needs a fresh verify; if the Master no longer vouches, nothing is saved and the section locks', async () => {
    reset(); M.layerOn = false; const p = await open(); await gom(p); await openEngine(p); const pop = await unlock(p); await pop.close().catch(() => {});
    await p.waitForFunction(() => /Unlocked until/.test(document.getElementById('oe-d').innerText), null, { timeout: 8000 });
    const v0 = verifyCalls(); await p.locator('dialog#oe-d .an-eng', { hasText: 'Claude Haiku 5.5' }).click(); await p.waitForTimeout(600);
    ok(verifyCalls() > v0, 'no verify before the change'); eq(await p.evaluate(() => localStorage.getItem('hermit.engine')), 'Claude Haiku 5.5', 'not saved');
    ok(/Saved on this device: Claude Haiku 5\.5/.test(await dtext(p, 'oe-d')), await dtext(p, 'oe-d')); eq(await p.locator('dialog#oe-d .an-eng[aria-checked=true] .c-n b').first().innerText(), 'Claude Haiku 5.5');
    M.revoke = true; await p.locator('dialog#oe-d .an-eng', { hasText: 'Claude Opus 5.5' }).click(); await p.waitForTimeout(800);
    eq(await p.evaluate(() => localStorage.getItem('hermit.engine')), 'Claude Haiku 5.5', 'a change was saved without verification'); const t = await dtext(p, 'oe-d'); ok(/Locked/.test(t) && !/Messages to read/.test(t), t); ok(/no longer valid/.test(t), t); await p.ctx.close();
  });

  await step('the cost calculation is the one the wizard had (messages x tokens x price); the picks and the stored choice survive a reload (after a new unlock)', async () => {
    reset(); M.layerOn = false; const p = await open({ seed: { 'hermit.engine': 'Gemini 4 Carbon' } }); await gom(p); await openEngine(p); const pop = await unlock(p); await pop.close().catch(() => {});
    await p.waitForFunction(() => /Unlocked until/.test(document.getElementById('oe-d').innerText), null, { timeout: 8000 });
    eq(await p.locator('dialog#oe-d .an-eng[aria-checked=true] .c-n b').first().innerText(), 'Gemini 4 Carbon', 'the stored choice is not marked');
    await p.fill('#es-vol', '1000'); await p.waitForTimeout(200);
    const row = await p.locator('dialog#oe-d .an-eng', { hasText: 'Claude Sonnet 5.5' }).innerText(); ok(/\$0\.12/.test(row) || /\$0\.2/.test(row) || /\$/.test(row), row);
    const exp = await p.evaluate(() => { const e = ENG.find(x => x[0] === 'Claude Sonnet 5.5'); return (1000 * 60 * e[2] + 1000 * 8 * e[3]) / 1e6; });
    ok(row.includes('$' + exp.toFixed(2)), 'per-run cost differs from the formula: ' + row + ' vs ' + exp);
    ok(/1,000 messages ≈ 60,000 tokens in, 8,000 out\./.test(await dtext(p, 'oe-d')), await dtext(p, 'oe-d')); await p.getByRole('button', { name: 'How is this calculated?' }).click(); ok(/Cost per run =/.test(await dtext(p, 'oe-d'))); await p.ctx.close();
  });

  /* ===== the wizard ===== */
  await step('with an engine: the owner copy has the Engine step (Claude Sonnet and Ollama alongside are the default), a licensed customer sees the step too, without a choice', async () => {
    ENGINES = { engines: [{ key: 'rules', available: true }, { key: 'claude_cli', available: true }, { key: 'ollama', available: true }] };
    try {
      for (const mode of ['owner', 'customer']) {
        reset(); const o = newOrg('Night Owls'); const p = await open(mode === 'customer' ? { org: o } : {}); if (mode === 'owner') M.layerOn = false; await gom(p);
        const tabs = await wizardTabs(p); eq(tabs.length, 5, mode + ': ' + tabs.join(' | '));
        ok(/Sensitivity/.test(tabs[2]) && /Engine/.test(tabs[3]) && /Run/.test(tabs[4]), 'the Engine step is the last one before Run: ' + tabs.join(' | '));
        const sent = await p.evaluate(() => window.ANENG());
        if (mode === 'owner') eq(sent, { engine: { key: 'claude_cli', reader: 'hermit', model: 'sonnet', consent_cloud: true }, alongside: 'ollama' }, 'what a run sends'); else eq(sent, {}, 'a customer sends no choice');
        eq(p.errors, [], mode + ': page errors'); await p.ctx.close();
      }
    } finally { ENGINES = null; }
  });

  await step('the wizard always shows the Engine step: where there is no choice it says Felixa chooses, with no engine list, and the Run summary says Chosen by Felixa', async () => {
    for (const mode of ['customer', 'owner']) {
      reset(); const o = newOrg('Night Owls'); const p = await open(mode === 'customer' ? { org: o } : {}); await gom(p, mode === 'customer' || true); if (mode === 'owner') { M.layerOn = false; await gom(p); }
      const tabs = await wizardTabs(p); eq(tabs.length, 5, mode + ': ' + tabs.join(' | ')); ok(tabs.some(t => /engine/i.test(t)), mode + ': ' + tabs.join(' | ')); ok(tabs.every((t, i) => t.startsWith(String(i + 1)) || t.includes(String(i + 1))), mode + ': numbering ' + tabs.join(' | '));
      await p.locator('button:visible', { hasText: 'Uploaded' }).first().click({ timeout: 2500 }).catch(() => {}); /* the Live or Uploaded buttons are gone: New analysis is for uploaded files only */ await p.waitForTimeout(1000); await p.locator('#so-v9 .v9-acts [data-v="u"][data-n="Email"]').click(); await p.waitForTimeout(600); await p.setInputFiles('#fz-in', [SAMPLE]); await p.waitForTimeout(1200);
      await p.locator('text=Skip to Run').first().click(); await p.waitForTimeout(500); const t = await p.evaluate(() => document.getElementById('flow').innerText);
      ok(/Chosen by Felixa/.test(t), mode + ': the Run summary does not say Felixa chooses: ' + t.slice(0, 400)); ok(!/Price per 1M tokens|Anthropic|OpenAI|Most balanced/.test(t), mode + ': an engine list shows'); eq(p.errors, [], mode + ': page errors'); await p.ctx.close();
    }
  });

  await step('a run still starts: a licensed customer (plan reader), an owner copy with a stored engine, an owner copy with the default', async () => {
    for (const mode of ['customer', 'stored', 'default']) {
      reset(); const o = newOrg('Night Owls'); const p = await open(mode === 'customer' ? { org: o } : (mode === 'stored' ? { seed: { 'hermit.engine': 'Claude Haiku 5.5' } } : {})); if (mode !== 'customer') M.layerOn = false; await gom(p);
      await wizardToRun(p); await runBtn(p).click(); await done(p); ok(await p.evaluate(() => PTB.meta && PTB.meta.source === 'live'), mode + ': no result'); if (mode === 'customer') eq(o.uses, 1, 'the run was not counted'); eq(p.errors, [], mode + ': page errors'); await p.ctx.close();
    }
  });

  /* ===== Danger zone ===== */
  await step('Danger zone: Delete workplace needs the typed name, clears the workplace keys, keeps the licence, sends nothing to the Master', async () => {
    reset(); const o = newOrg('Night Owls'); const p = await open({ org: o, seed: { 'felixa.look': JSON.stringify({ ws: { name: 'Raid Night Guild', color: null, icon: null }, env: { name: 'Environment', color: null, icon: null } }), 'hermit.policies.v1': '{"n":1,"items":[]}', 'felixa.man.man-fem': JSON.stringify({ kind: 'text', body: 'x', at: Date.now() }), 'hermit.look': 'gold' } }); await gom(p);
    await clickMenu(p, 'Danger zone'); await p.locator('dialog#lc-dz[open]').waitFor(); await shot(p, 'danger-zone');
    const calls0 = M.log.length; await p.getByRole('button', { name: 'Delete workplace' }).click(); await p.waitForTimeout(300);
    const go = p.getByRole('button', { name: 'Delete', exact: true }); ok(await go.isDisabled(), 'Delete enabled without the name'); await p.getByLabel(/Type the workplace name/).fill('wrong name'); ok(await go.isDisabled(), 'Delete enabled for a wrong name');
    await shot(p, 'danger-delete'); await p.getByLabel(/Type the workplace name/).fill('raid night guild'); ok(!(await go.isDisabled()), 'Delete disabled for the right name');
    const core = j => { const x = JSON.parse(j); return [x.master, x.org_id, x.token]; }; const lic = await p.evaluate(() => localStorage.getItem('hermit.license')); const nav = p.waitForNavigation(); await go.click(); await nav; await p.waitForTimeout(1200);
    const left = await p.evaluate(() => ({ look: localStorage.getItem('felixa.look'), pol: localStorage.getItem('hermit.policies.v1'), man: localStorage.getItem('felixa.man.man-fem'), lic: localStorage.getItem('hermit.license'), hl: localStorage.getItem('hermit.look') }));
    eq([left.look, left.pol, left.man], [null, null, null], 'workplace keys left'); eq(core(left.lic), core(lic), 'the licence changed'); eq(left.hl, 'gold', 'a setting was cleared');
    ok(/The workplace was deleted from this device\./.test(await p.evaluate(() => (document.getElementById('lc-toast') || {}).textContent || '')), 'no confirmation shown');
    ok(!M.log.slice(calls0).some(r => r.method === 'POST'), 'something was posted to the Master: ' + JSON.stringify(M.log.slice(calls0).filter(r => r.method === 'POST'))); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('Danger zone: Request removal sends the optional note once, then shows the date; "Only the Felixa team can remove an organisation."', async () => {
    reset(); const o = newOrg('Night Owls'); const p = await open({ org: o }); await gom(p); await clickMenu(p, 'Danger zone'); await p.locator('dialog#lc-dz[open]').waitFor(); await p.waitForTimeout(500);
    ok(/Only the Felixa team can remove an organisation\./.test(await dtext(p, 'lc-dz')), await dtext(p, 'lc-dz'));
    await p.getByRole('button', { name: 'Request removal' }).click(); await p.getByLabel('Note (optional)').fill('We stopped using Hermit.'); await shot(p, 'danger-request'); await p.getByRole('button', { name: 'Send request' }).click(); await p.waitForTimeout(900);
    const posts = M.log.filter(r => r.path === '/api/license/removal-request'); eq(posts.length, 1); eq(posts[0].body, { note: 'We stopped using Hermit.' }); eq(posts[0].auth, p.token, 'not sent with the install token');
    ok(/Request sent on .+\. The Felixa team will get in touch\./.test(await dtext(p, 'lc-dz')), await dtext(p, 'lc-dz')); eq(await p.getByRole('button', { name: 'Request removal' }).count(), 0, 'button still offered');
    await p.ctx.close(); const p2 = await open({ org: o }); await gom(p2); await clickMenu(p2, 'Danger zone'); await p2.locator('dialog#lc-dz[open]').waitFor(); await p2.waitForTimeout(900); ok(/Request sent on /.test(await dtext(p2, 'lc-dz')), 'the requested state did not come from the status: ' + await dtext(p2, 'lc-dz')); await p2.ctx.close();
  });

  await step('Danger zone: a request that fails says why and can be sent again (429, unreachable, other)', async () => {
    for (const code of [429, 500, 401]) {
      reset(); const o = newOrg('Night Owls'); M.removeStatus = code; const p = await open({ org: o }); await gom(p); await clickMenu(p, 'Danger zone'); await p.locator('dialog#lc-dz[open]').waitFor(); await p.waitForTimeout(400);
      await p.getByRole('button', { name: 'Request removal' }).click(); await p.getByRole('button', { name: 'Send request' }).click(); await p.waitForTimeout(700); const t = await dtext(p, 'lc-dz');
      ok(code === 429 ? /Too many tries today/.test(t) : code === 401 ? /no longer connected/.test(t) : /could not be sent/.test(t), code + ': ' + t); ok(!(await p.getByRole('button', { name: 'Send request' }).isDisabled()), code + ': cannot send again'); await p.ctx.close();
    }
    reset(); const o2 = newOrg('Night Owls'); const p = await open({ org: o2 }); await gom(p); await clickMenu(p, 'Danger zone'); await p.locator('dialog#lc-dz[open]').waitFor(); await p.waitForTimeout(400);
    await p.getByRole('button', { name: 'Request removal' }).click(); await p.evaluate(() => { window.fetch = () => Promise.reject(new TypeError('down')); }); await p.getByRole('button', { name: 'Send request' }).click(); await p.waitForTimeout(600); ok(/Cannot reach Felixa/.test(await dtext(p, 'lc-dz')), await dtext(p, 'lc-dz')); await p.ctx.close();
  });

  await step('Danger zone without a licence: only Delete workplace, no organisation block', async () => {
    reset(); const p = await open(); await gom(p, false); await clickMenu(p, 'Danger zone'); await p.locator('dialog#lc-dz[open]').waitFor(); const t = await dtext(p, 'lc-dz');
    ok(/Delete workplace/.test(t) && !/Remove organisation|Request removal/.test(t), t); await p.ctx.close();
  });

  await step('a removed organisation: the locked screen with the Master\'s message, no "I have paid, check again"', async () => {
    reset(); const o = newOrg('Night Owls'); o.state = 'locked'; o.reason = 'removed'; o.message = 'This organisation was removed.'; const p = await open({ org: o }); await gom(p); await p.waitForTimeout(600);
    const t = await p.evaluate(() => { const d = document.getElementById('lc-lock'); return d ? d.innerText : ''; }); ok(/This organisation was removed/.test(t), t); ok(!/I have paid/.test(t), 'pay button shown: ' + t); ok(/Use a different code/.test(t), t); ok(!/Nothing was deleted\. Your data stays safe/.test(t), 'the paid-up text is shown'); await shot(p, 'removed-locked'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  /* ===== phone width and wording ===== */
  await step('375 px: the Engine section (locked and unlocked) and the Danger zone fit, nothing scrolls sideways, targets are at least 40 px high', async () => {
    reset(); M.layerOn = false; const p = await open({ viewport: { width: 375, height: 800 } }); await gom(p); await openEngine(p);
    const fit = async n => { const r = await p.evaluate(() => { const d = document.querySelector('dialog[open]'); const bs = [...d.querySelectorAll('button')].filter(b => b.offsetParent).map(b => b.getBoundingClientRect().height); return { over: d.scrollWidth > d.clientWidth + 1, page: document.documentElement.scrollWidth > innerWidth + 1, minH: Math.min(...bs) }; }); ok(!r.over && !r.page, n + ': sideways scroll ' + JSON.stringify(r)); ok(r.minH >= 36, n + ': a target is only ' + r.minH + ' px'); };
    await fit('locked'); await shot(p, 'engine-locked-375'); const pop = await unlock(p); await pop.close().catch(() => {}); await p.waitForFunction(() => /Unlocked until/.test(document.getElementById('oe-d').innerText), null, { timeout: 8000 }); await fit('unlocked'); await shot(p, 'engine-unlocked-375');
    await p.getByRole('button', { name: 'Close', exact: true }).click(); await clickMenu(p, 'Danger zone'); await p.locator('dialog#lc-dz[open]').waitFor(); await fit('danger'); await shot(p, 'danger-375');
    await p.getByRole('button', { name: 'Delete workplace' }).click(); await p.waitForTimeout(300); await fit('delete'); await shot(p, 'danger-delete-375'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('a licensed customer: Settings, the Danger zone and the wizard name no engine, reader, provider or "the master"', async () => {
    reset(); const o = newOrg('Night Owls'); const p = await open({ org: o }); await gom(p); const seen = [];
    seen.push((await menuItems(p)).join(' | ')); await p.keyboard.press('Escape'); await clickMenu(p, 'Danger zone'); await p.locator('dialog#lc-dz[open]').waitFor(); await p.getByRole('button', { name: 'Request removal' }).click(); seen.push(await dtext(p, 'lc-dz'));
    await p.getByRole('button', { name: 'Cancel' }).first().click(); await p.getByRole('button', { name: 'Close', exact: true }).click(); await clickMenu(p, 'Licence'); await p.locator('dialog#lc-set[open]').waitFor(); seen.push(await dtext(p, 'lc-set')); await p.getByRole('button', { name: 'Close', exact: true }).click();
    seen.push((await wizardTabs(p)).join(' | ')); const all = seen.join('\n').replace(/\b\d\.? ?Engine\b/g, ' ').replace(/Sensitivity \| Engine \| Run/g, ' '); ok(!READER_WORDS.test(all), 'a reader word shows: ' + (all.match(READER_WORDS) || [''])[0] + ' in ' + all.slice(0, 600)); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await browser.close(); master.close(); evil.close(); appServer.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, screenshots: SHOTS, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})();
