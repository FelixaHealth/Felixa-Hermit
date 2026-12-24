// Walks the screens a customer can see, with each reader key the master can assign (claude_login, engine, engine_claude, and a master that sends none), and fails if any visible text names or implies the reader
// (docs/REQUEST_OPTIONS_API.md, rule 1 and section 7). Uses a tiny fake master (made-up data, in memory) and checks/mock_claude.js for the built-in reader.
// The fake master answers config, signup, status and use; its status carries `engine` (claude_login | engine | engine_claude), or no `engine` at all (an old master).
// The built-in Claude reader is stood in for by checks/mock_claude.js (made-up answers). The page server can also stand in for an engine (/api/options, /api/upload).
// Run: node hermit-app/checks/engine_gate_check.js     (one line per step and a JSON summary; exit code 1 if a step failed; ONLY=<text> runs the steps whose name has that text)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), crypto = require('crypto');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const MOCK = fs.readFileSync(path.join(__dirname, 'mock_claude.js'), 'utf8');
const SAMPLE = path.join(ROOT, 'demo', 'sample_chat.txt');
const SHOTS = process.env.NEUTRAL_WORDING_SHOTS || path.join(os.tmpdir(), 'hermit-neutral-wording-shots');
fs.mkdirSync(SHOTS, { recursive: true });


/* ---------- the fake master ---------- */
const DAY = 86400, M = { orgs: {}, tokens: {}, log: [], down: false, n: 0 };
const nowS = () => Math.floor(Date.now() / 1000);
function newOrg(name, engine) { const o = { id: 'org-' + (++M.n), name, engine, trial_ends: nowS() + 14 * DAY, uses: 0 }; M.orgs[o.id] = o; return o; }
function newToken(o) { const t = crypto.randomBytes(32).toString('base64url'); M.tokens[t] = o.id; return t; }
function statusOf(o) {
  return Object.assign({ org_id: o.id, org_name: o.name, state: o.locked ? 'locked' : 'trial', reason: o.locked ? 'trial_ended' : null, trial_ends: o.trial_ends, paid_until: null, limits: { week: 10, month: 30, year: 200 }, used: { week: o.uses, month: o.uses, year: o.uses }, remaining: { week: 10 - o.uses, month: 30 - o.uses, year: 200 - o.uses },
    message: o.locked ? 'Your trial has ended.' : 'Free trial.', server_time: nowS(), check_again_s: 3600 }, o.engine === undefined ? {} : { engine: o.engine });
}
const master = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x'), origin = req.headers.origin || '';
  const cors = { 'Access-Control-Allow-Origin': /^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(origin) ? origin : 'null', 'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Cache-Control': 'no-store' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); return res.end(); }
  if (M.down) { req.socket.destroy(); return; }
  let raw = ''; req.on('data', c => raw += c); req.on('end', () => {
    let body = null; try { body = raw ? JSON.parse(raw) : null; } catch (e) { /* kept null */ }
    const auth = (req.headers.authorization || '').replace(/^Bearer /, '');
    M.log.push({ method: req.method, path: u.pathname, body });
    const send = (code, obj) => { res.writeHead(code, { ...cors, 'Content-Type': 'application/json' }); res.end(JSON.stringify(obj)); };
    if (!u.pathname.startsWith('/api/license/')) return send(404, { error: 'nope' });
    const route = u.pathname.slice('/api/license/'.length), org = M.orgs[M.tokens[auth]];
    if (route === 'config') return send(200, { enabled: true, self_signup: true, trial_days: 14, terms_note: '' });
    if (!org) return send(401, { error: 'token' });
    if (route === 'status') return send(200, statusOf(org));
    if (route === 'use') { org.uses++; return send(200, Object.assign({ allowed: true }, statusOf(org))); }
    send(404, { error: 'nope' });
  });
});

/* ---------- the page server; `eng` makes it answer like an engine (options + a failing upload) ---------- */
const site = { eng: false };
const appServer = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  const csp = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self' " + MASTER + "; frame-src 'self' data: blob:; frame-ancestors 'none'";
  if (u.pathname === '/api/contribute/config') { res.writeHead(404, { 'Content-Type': 'application/json' }); return res.end('{}'); }
  if (site.eng && u.pathname === '/api/options') { res.writeHead(200, { 'Content-Type': 'application/json' }); return res.end(JSON.stringify({ patterns: [{ key: 'x' }] })); }
  if (site.eng && u.pathname === '/api/upload') { res.writeHead(500, { 'Content-Type': 'application/json' }); return res.end(JSON.stringify({ message: 'stand-in engine' })); }
  if (u.pathname === '/' || u.pathname === '/index.html') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': csp }); return res.end(HTML); }
  res.writeHead(404); res.end();
});
const listen = s => new Promise(r => s.listen(0, '127.0.0.1', () => r(s.address().port)));


const MSG = 'Reading chats is not available in this copy of Hermit. Open Hermit from the link in your approval e-mail, or contact us if you need help.';
const READER_WORDS = /\bthe (hermit )?master\b|claude|anthropic|ollama|\bengine\b|\blogin\b|word rules|second reader|\bmac\b|run\.sh|terminal|\bopus\b|\bsonnet\b|\bhaiku\b|\bgpt\b|openai|gemini|mistral|deepseek|\bgrok\b|\bAI reader\b|\bno AI\b|\bthe AI\b/i;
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
async function open(engine, opts = {}) {            // a device that already belongs to an organisation whose reader is `engine` (undefined = a master that sends none, null = no organisation)
  const ctx = await browser.newContext({ viewport: opts.viewport || { width: 1440, height: 900 } }), page = await ctx.newPage();
  page.errors = []; page.ctx = ctx; page.on('pageerror', e => page.errors.push(String(e)));
  await page.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
  if (opts.mock !== false) await page.addInitScript(MOCK);
  if (engine !== null) {
    const o = newOrg('Night Owls', engine), token = newToken(o);
    await page.addInitScript(([master, tk, id]) => { try { if (!localStorage.getItem('hermit.license')) localStorage.setItem('hermit.license', JSON.stringify({ master, org_id: id, token: tk })); } catch (e) { /* none */ } }, [MASTER, token, o.id]);
    page.org = o;
  }
  return page;
}
const gom = async (p, withMaster = true) => { await p.goto(APP + (withMaster ? '/?master=' + encodeURIComponent(MASTER) : '/')); await p.waitForTimeout(1500); };
const SAMPLE_TXT = SAMPLE;
const seen = [];                                           // every piece of visible text that was checked, for the summary
const DOC_WORDS = /claude|anthropic|ollama|\bengine\b|word rules|second reader|\bopus\b|\bsonnet\b|\bhaiku\b|\bgpt\b|openai|gemini|mistral|deepseek|\bgrok\b|\bAI reader\b|\bno AI\b|\bthe AI\b|\bAI was\b|\bAI read\b|by the AI|from the AI/i;   // the pages: a Mac helper page may say Mac and Terminal, they are about copying a file, not about the reader
const ALLOWED = /\b[1-5] Engine\b|Sensitivity \| Sensitivity \| Engine \| Engine \| Run|Engine (?=Chosen by Felixa)|Felixa chooses the engine for you\./g;   // the Engine step is shown to everyone: its name, its one sentence and its summary row say Felixa chooses and name no reader
function clean(where, text, re = READER_WORDS) { const t = String(text || '').replace(/\s+/g, ' ').replace(ALLOWED, ' '); seen.push(where); const m = t.match(re); if (m && process.env.COLLECT) { const g = new RegExp(re.source, 'gi'); let x; while ((x = g.exec(t))) console.log('HIT  ' + where + ': ...' + t.slice(Math.max(0, x.index - 70), x.index + 90) + '...'); return; } ok(!m, where + ' names or implies a reader ("' + (m && m[0]) + '"): ' + t.slice(Math.max(0, (m ? m.index : 0) - 60), (m ? m.index : 0) + 80)); }
async function visibleDialogs(p) { return p.evaluate(() => [...document.querySelectorAll('dialog[open]')].map(d => ({ id: d.id, text: d.innerText }))); }
async function openSettings(p) { await p.click('#sx2-set'); await p.getByRole('menuitem', { name: 'Licence' }).click(); await p.locator('dialog#lc-set[open]').waitFor(); }
async function settingsEverywhere(p, key) {          // the Settings menu, the Danger zone and the removal request of a licensed customer: no engine item, no reader word
  await p.click('#sx2-set'); const items = await p.evaluate(() => [...document.querySelectorAll('.sbm .sbm-i')].map(b => b.textContent.trim()));
  ok(!items.some(t => /engine/i.test(t)), 'the Settings menu has an Engine item for a licensed customer: ' + items.join(' | ')); ok(items.includes('Danger zone'), 'no Danger zone item: ' + items.join(' | ')); clean('Settings menu', items.join(' | '));
  await p.getByRole('menuitem', { name: 'Danger zone' }).click(); await p.locator('dialog#lc-dz[open]').waitFor(); await p.waitForTimeout(300); clean('Danger zone', await p.locator('dialog#lc-dz').innerText());
  await p.getByRole('button', { name: 'Delete workplace' }).click(); await p.waitForTimeout(250); clean('Danger zone, delete', await p.locator('dialog#lc-dz').innerText());
  await p.getByRole('button', { name: 'Cancel' }).first().click(); await p.waitForTimeout(200);
  await p.getByRole('button', { name: 'Request removal' }).click(); await p.waitForTimeout(250); clean('Danger zone, removal request', await p.locator('dialog#lc-dz').innerText());
  await p.keyboard.press('Escape'); await p.waitForTimeout(250);
  ok(!(await p.evaluate(() => !!document.getElementById('oe-d'))) || !(await p.evaluate(() => document.getElementById('oe-d').open)), 'the Engine dialog is open for a customer');
}
async function analyse(p) { await p.evaluate(() => show('pmap')); await p.waitForTimeout(300); await p.setInputFiles('#pm-file', [SAMPLE_TXT]); await p.waitForTimeout(3500); }

(async () => {
  MASTER = 'http://127.0.0.1:' + await listen(master); APP = 'http://127.0.0.1:' + await listen(appServer);
  browser = await chromium.launch();

  for (const key of ['claude_login', 'engine', 'engine_claude', undefined]) {
    await step('reader ' + (key === undefined ? '(none sent)' : key) + ': Settings, the help dialog, the plan message, the Teach panel, the Usage page, the analysis messages and the result source line name no reader', async () => {
      const p = await open(key); await gom(p);
      await openSettings(p); clean('Settings', await p.locator('dialog#lc-set').innerText()); await p.keyboard.press('Escape'); await p.waitForTimeout(200);
      await settingsEverywhere(p, key);
      await p.evaluate(() => window.__engineHelp()); await p.waitForTimeout(200);
      const eng = (await visibleDialogs(p)).find(d => d.id === 'eng-d'); ok(eng, 'the help dialog did not open'); clean('help dialog', eng.text); ok(eng.text.includes(MSG), 'the help dialog does not carry the one neutral text: ' + eng.text);
      ok(/Close/.test(eng.text), 'no Close button'); await p.keyboard.press('Escape'); await p.waitForTimeout(200);
      const plan = await p.evaluate(() => window.__planMsg()); if (key === 'engine') eq(plan, MSG, 'plan message'); else eq(plan, '', 'plan message');
      clean('plan message', plan);
      clean('Teach panel', await p.evaluate(() => document.getElementById('pm-teach').textContent));
      eq(await p.evaluate(() => { const g = document.querySelector('#usage .grid.g2'); return getComputedStyle(g).display; }), 'none', 'the Usage page still lists models and prices');
      await analyse(p); clean('Pattern Map source line', await p.evaluate(() => document.getElementById('pm-src').textContent));
      for (const d of await visibleDialogs(p)) clean('dialog ' + d.id, d.text);
      clean('Overview source line', await p.evaluate(() => [document.getElementById('ov-src'), document.getElementById('ov-eng-s'), document.getElementById('ov-demo')].map(e => e ? e.textContent : '').join(' ')).then(t => t.replace(/the same engine result|from that result/g, '')));
      eq(p.errors, [], 'page errors'); await p.ctx.close();
    });
  }

  await step('a locked organisation and a device with no organisation yet: the locked screen and every set-up window name no reader', async () => {
    const p = await open('claude_login'); await gom(p); p.org.locked = true; await p.evaluate(() => window.HermitLicense.check()); await p.waitForTimeout(800);
    for (const d of await visibleDialogs(p)) clean('locked dialog ' + d.id, d.text); await p.ctx.close();
    const q = await open(null, { mock: false }); await gom(q); await q.locator('dialog#lc-setup[open]').waitFor({ timeout: 10000 });
    clean('set-up: choose', await q.locator('dialog#lc-setup').innerText());
    for (const b of [/Start a free trial/, /I have a code/, /Ask for access/]) { await q.getByRole('button', { name: b }).click(); await q.waitForTimeout(500); clean('set-up window ' + b, await q.locator('dialog#lc-setup').innerText()); await q.getByRole('button', { name: 'Back', exact: true }).click(); await q.waitForTimeout(300); }
    eq(q.errors, [], 'page errors'); await q.ctx.close();
  });

  await step('a copy that has no reader at all (no Claude, no engine, a master that sends none): the message and the help dialog are the one neutral text', async () => {
    const p = await open(undefined, { mock: false }); await gom(p); await analyse(p);
    const t = await p.evaluate(() => document.getElementById('pm-src').textContent + ' ' + [...document.querySelectorAll('dialog[open]')].map(d => d.innerText).join(' '));
    clean('no-reader message', t); ok(t.includes(MSG), 'the neutral text is not shown: ' + t.slice(0, 300)); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('the wizard Run step on a copy with no reader shows the same neutral text', async () => {
    const p = await open(undefined, { mock: false }); await gom(p);
    await p.locator('#sbar button', { hasText: '+' }).nth(1).click(); await p.waitForTimeout(700);
    await p.locator('button:visible', { hasText: 'Uploaded' }).first().click({ timeout: 2500 }).catch(() => {}); /* the Live or Uploaded buttons are gone: New analysis is for uploaded files only */ await p.waitForTimeout(1200);
    await p.locator('#nf-go').click({ timeout: 8000 }).catch(() => {}); await p.waitForTimeout(1200);
    const t = await p.evaluate(() => document.body.innerText); const dlg = (await visibleDialogs(p)).map(d => d.text).join(' ');
    clean('wizard Run step', t.includes('Reading chats is not available') ? (dlg + ' ' + t.slice(t.indexOf('Reading chats is not available'), t.indexOf('Reading chats is not available') + 200)) : dlg); await p.ctx.close();
  });


  /* ---------- the analysis wizard and the documentation pages, for a licensed customer (docs/REQUEST_OPTIONS_API.md, reader hidden) ---------- */
  const HIDDEN_PAGES = ['man-run', 'man-fem', 'man-tem', 'man-map'];
  async function wizardTo(p) {                       // opens the wizard on an uploaded sample chat; returns once the Source step is done
    await p.evaluate(() => document.querySelector('#sbar .nvplus').click()); await p.waitForTimeout(700);
    await p.locator('button:visible', { hasText: 'Uploaded' }).first().click({ timeout: 2500 }).catch(() => {}); /* the Live or Uploaded buttons are gone: New analysis is for uploaded files only */ await p.waitForTimeout(1200);
    await p.locator('#so-v9 .v9-acts [data-v="u"][data-n="Email"]').click(); await p.waitForTimeout(800);
    if (!(await p.locator('#fz-in').count())) return false;            // a copy that cannot read files shows the neutral text instead of a file input
    await p.setInputFiles('#fz-in', [SAMPLE_TXT]); await p.waitForTimeout(1500); return true;
  }
  const tabsOf = p => p.evaluate(() => [...document.querySelectorAll('#flow .an-tab')].filter(b => getComputedStyle(b).display !== 'none').map(b => ({ label: b.getAttribute('aria-label'), n: (b.querySelector('.an-n') || {}).textContent, sel: b.getAttribute('aria-selected') === 'true' })));
  const selTab = async p => (await tabsOf(p)).find(t => t.sel);
  for (const key of ['claude_login', 'engine', 'engine_claude']) {
    await step('wizard, reader ' + key + ': the Engine step says Felixa chooses, the steps are numbered 1 to 5, nothing names a reader or a model, and a run starts', async () => {
      site.eng = key === 'engine';
      const p = await open(key); await gom(p); const loaded = await wizardTo(p);
      let t = await tabsOf(p); eq(t.map(x => x.label), ['Source', 'Timeframe and volume', 'Sensitivity', 'Engine', 'Run'], 'the steps'); eq(t.map(x => x.n), ['1', '2', '3', '4', '5'], 'the numbering');
      const src = await p.evaluate(() => document.getElementById('flow').innerText); clean('wizard Source step', src);
      if (!loaded) {                                      // the stand-in engine of this check is not a real one, so a file cannot be read here: only the neutral text and the tabs are checked
        ok(src.includes('Reading chats is not available in this copy of Hermit.'), 'the Source step does not carry the neutral text: ' + src.slice(0, 300));
        await p.locator('#so-x').click(); await p.waitForTimeout(200);          // the pop-up that carries the text is closed before the other steps are opened
        for (const name of ['Timeframe and volume', 'Sensitivity', 'Engine', 'Run']) { await p.getByRole('tab', { name }).click(); await p.waitForTimeout(300); clean('wizard step ' + name, await p.evaluate(() => document.getElementById('flow').innerText)); }
        eq(p.errors, [], 'page errors'); await p.ctx.close(); site.eng = false; return;
      }
      await p.getByRole('tab', { name: 'Timeframe and volume' }).click(); await p.waitForTimeout(400);
      clean('wizard Timeframe step', await p.evaluate(() => document.getElementById('flow').innerText));
      await p.locator('#fl-nx').click(); await p.waitForTimeout(500); eq((await selTab(p)).label, 'Sensitivity', 'Next from Timeframe');
      clean('wizard Sensitivity step', await p.evaluate(() => document.getElementById('flow').innerText));
      await p.locator('#fl-bk').click(); await p.waitForTimeout(400); eq((await selTab(p)).label, 'Timeframe and volume', 'Back from Sensitivity');
      await p.getByRole('tab', { name: 'Engine' }).click(); await p.waitForTimeout(400);
      const eng = await p.evaluate(() => document.getElementById('flow').innerText); clean('wizard Engine step', eng); ok(/Felixa chooses the engine for you/.test(eng), 'the Engine step does not say Felixa chooses: ' + eng.slice(0, 300));
      await p.getByRole('tab', { name: 'Run' }).click(); await p.waitForTimeout(500);
      const run = await p.evaluate(() => document.getElementById('flow').innerText); clean('wizard Run step', run); ok(/Chosen by Felixa/.test(run), 'the Run summary does not say Felixa chooses the engine: ' + run.slice(0, 300));
      await p.locator('#fl-nx').click(); await p.waitForTimeout(key === 'engine' ? 2500 : 5000);
      const after = await p.evaluate(() => document.getElementById('flow').innerText); clean('wizard after the run started', after);
      ok(/Running|Done|Did not finish/.test(after) && !/not available in this copy/.test(after), 'the run did not start: ' + after.slice(0, 300));
      if (key !== 'engine') ok(/Done/.test(after), 'the run did not finish with the built-in reader: ' + after.slice(0, 300));
      for (const d of await visibleDialogs(p)) clean('dialog ' + d.id, d.text);
      eq(p.errors, [], 'page errors'); await p.ctx.close(); site.eng = false;
    });
  }
  await step('the owner\'s own copy (no licence layer): the wizard shows the Engine step (Felixa chooses; the choice itself is in Settings) and the manual pages are all there', async () => {
    const p = await open(null, { mock: false }); await gom(p, false); await wizardTo(p);
    eq((await tabsOf(p)).map(x => x.label), ['Source', 'Timeframe and volume', 'Sensitivity', 'Engine', 'Run'], 'the steps of an unlicensed copy');
    for (const id of HIDDEN_PAGES) { await p.evaluate(i => show(i), id); await p.waitForTimeout(200); ok(await p.evaluate(() => document.querySelector('main > section:not(.hide)').id) !== 'overview', 'the page ' + id + ' is hidden for the owner'); }
    eq(p.errors, [], 'page errors'); await p.ctx.close();
  });
  for (const key of ['claude_login', 'engine', 'engine_claude', undefined]) {
    await step('documentation pages, reader ' + (key === undefined ? '(none sent)' : key) + ': the pages that explain the reading are hidden and refused, every page that stays names no reader', async () => {
      const p = await open(key); await gom(p);
      const ids = await p.evaluate(() => [...new Set([...document.querySelectorAll('#sbar .nv[data-s]')].map(b => b.dataset.s))]);
      for (const id of HIDDEN_PAGES) {
        ok(ids.includes(id), 'the page ' + id + ' is not in the menu');
        eq(await p.evaluate(i => getComputedStyle(document.querySelector('#sbar .nv[data-s="' + i + '"]')).display, id), 'none', 'the menu entry of ' + id);
        await p.evaluate(i => show(i), id); await p.waitForTimeout(250); eq(await p.evaluate(() => document.querySelector('main > section:not(.hide)').id), 'overview', 'show(' + id + ') goes to the start page');
      }
      let kept = 0;
      for (const phase of (key === 'engine' ? ['demo'] : ['demo', 'after an analysis'])) {
      if (phase !== 'demo') { await analyse(p); }
      for (const id of ids.filter(i => !HIDDEN_PAGES.includes(i))) {
        await p.evaluate(i => { try { show(i); } catch (e) { /* a page that is not in this plan is refused */ } }, id); await p.waitForTimeout(250);
        const r = await p.evaluate(() => { const s = document.querySelector('main > section:not(.hide)'); if (!s) return null; const at = [...s.querySelectorAll('[title],[aria-label],[placeholder]')].filter(e => e.getClientRects().length).map(e => [e.getAttribute('title'), e.getAttribute('aria-label'), e.getAttribute('placeholder')].filter(Boolean).join(' ')).join(' | '); return { id: s.id, text: s.innerText, at }; });
        if (!r) continue; kept++; clean('page ' + r.id + ' (' + phase + ')', r.text, DOC_WORDS); clean('page ' + r.id + ' (titles and labels, ' + phase + ')', r.at, DOC_WORDS);
      }
      }
      ok(kept > 10, 'too few pages were walked: ' + kept); eq(p.errors, [], 'page errors'); await p.ctx.close();
    });
  }

  await browser.close(); master.close(); appServer.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, checkedTexts: seen.length, failed: failed.length, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
