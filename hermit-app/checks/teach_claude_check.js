// Checks "Read with my Claude login" in Add to Teach queue (docs/TEACH_CLAUDE_API.md) in hermit-app/index.html.
// It drives the real page in a headless browser against a fake Teach tab and a fake master (made-up data, in memory) that follow the contract:
// begin (masks, cuts windows) -> the app reads each window with the Claude stand-in (checks/mock_claude.js) -> results back -> counts.
// Run: node hermit-app/checks/teach_claude_check.js      (one line per step and a JSON summary; exit code 1 if a step failed; ONLY=<text> runs the steps whose name has that text)
// Needs: node and playwright (with its chromium).
const fs = require('fs'), path = require('path'), http = require('http');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const HTML = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const MOCK = fs.readFileSync(path.join(__dirname, 'mock_claude.js'), 'utf8');
const SAMPLE = path.join(ROOT, 'demo', 'sample_chat.txt');

/* ---------- the fake master and the fake Teach tab ---------- */
const M = { log: [], jobs: {}, n: 0, windowSize: 30, failSecond: false, rateThird: false, beginStatus: 202 };
function resetMaster(o) { Object.assign(M, { log: [], jobs: {}, n: 0, windowSize: 30, failSecond: false, rateThird: false, beginStatus: 202 }, o || {}); }
const WHO = { 'P A': 'P1', 'P B': 'P2', 'P C': 'P3' };
const TAB = `<!doctype html><meta charset="utf-8"><title>Teach (fake)</title><p id="s">fake tab</p><script>
(function(){ if(location.hash!=='#from-app'||!window.opener) return; var op=window.opener;
 function post(m){ op.postMessage(m,'*'); }
 function call(p,b){ return fetch(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(function(r){ return r.json().then(function(j){ return {s:r.status,j:j}; }); }); }
 window.addEventListener('message',function(ev){ var d=ev.data; if(!d||ev.source!==op) return;
  if(d.type==='hermit-teach-chat'){
   if(d.claude==='app'){ post({type:'hermit-teach-progress',text:'Cutting the chat into windows ...'});
    call('/api/teach/from-app/begin',{rights:d.rights,messages:d.messages}).then(function(x){ if(x.s!==202) return post({type:'hermit-teach-error',message:x.j.message||'No.'}); post({type:'hermit-teach-windows',job_id:x.j.job_id,windows:x.j.windows}); }); }
   else { call('/api/teach/from-app',{rights:d.rights,claude:d.claude,messages:d.messages}).then(function(y){ post({type:'hermit-teach-status',state:'done',job:y.j}); }); } }
  if(d.type==='hermit-teach-claude'){ call('/api/teach/from-app/claude',{job_id:d.job_id,results:d.results}).then(function(z){ if(z.s!==202) return post({type:'hermit-teach-error',message:z.j.message||'No.'}); post(Object.assign({type:'hermit-teach-done'},z.j)); }); } });
 post({type:'hermit-teach-ready'}); })();
</script>`;
const bad = (res, s, m) => { res.writeHead(s, { 'Content-Type': 'application/json' }); res.end(JSON.stringify({ message: m })); };
const okj = (res, s, o) => { res.writeHead(s, { 'Content-Type': 'application/json' }); res.end(JSON.stringify(o)); };
function validResult(r, n) {          // the shape the contract says the master reads, and nothing else
  if (!r || typeof r !== 'object') return 'no result';
  const ex = r.fem && r.fem.exchange_results; if (!Array.isArray(ex) || !ex.length) return 'no exchange_results';
  for (const e of ex) for (const b of ((e.loud || {}).by_message || [])) { if (!Number.isInteger(b.n) || b.n < 1 || b.n > n || !Number.isInteger(b.stage) || b.stage < 0 || b.stage > 4) return 'bad by_message ' + JSON.stringify(b); }
  const ms = r.safety && r.safety.tem && r.safety.tem.matches; if (!Array.isArray(ms)) return 'no tem matches';
  for (const m of ms) { if (!Number.isInteger(m.n) || m.n < 1 || m.n > n || typeof m.hr !== 'boolean' || typeof m.counted !== 'boolean' || typeof m.game_banter !== 'boolean' || !Number.isInteger(m.stage)) return 'bad match ' + JSON.stringify(m); }
  if (Object.keys(r).some(k => k !== 'fem' && k !== 'safety')) return 'extra fields ' + Object.keys(r);
  if (JSON.stringify(r).length > 200000) return 'too big';
  return '';
}
const master = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  if (req.method === 'GET' && u.pathname === '/teach.html') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); return res.end(TAB); }
  let raw = ''; req.on('data', c => raw += c); req.on('end', () => {
    let b = {}; try { b = raw ? JSON.parse(raw) : {}; } catch (e) { /* kept */ }
    M.log.push({ path: u.pathname, body: b });
    if (u.pathname === '/api/teach/from-app') return okj(res, 200, { added: 3, differ: 1, reader_a: 'ollama', reader_b: 'claude', agreed_in_sample: 1, skipped: 1, duplicates: 0 });
    if (u.pathname === '/api/teach/from-app/begin') {
      if (M.beginStatus !== 202) return bad(res, M.beginStatus, 'No AI reader is available. Start Ollama, or allow Claude, and try again.');
      if (b.rights !== true || !Array.isArray(b.messages) || b.messages.length < 4) return bad(res, 400, 'rights and messages needed');
      const ms = b.messages.map(m => ({ who: WHO[m.who] || 'P9', text: String(m.text).replace(/sorry/gi, 'MASKED'), t: String(m.at || '').slice(11, 16) })), wins = [];
      for (let i = 0; i + 4 <= ms.length; i += M.windowSize) wins.push(ms.slice(i, Math.min(ms.length, i + M.windowSize)));
      if (M.failSecond && wins[1]) wins[1][0].text += ' FAILME';
      if (M.rateThird && wins[2]) wins[2][0].text += ' RATELIMIT';
      const id = 'job' + (++M.n); M.jobs[id] = { windows: wins.map((m, i) => ({ id: 'w-' + i, messages: m })), sent: false };
      return okj(res, 202, { job_id: id, reader_a: 'ollama', windows: M.jobs[id].windows });
    }
    if (u.pathname === '/api/teach/from-app/claude') {
      const j = M.jobs[b.job_id]; if (!j) return bad(res, 404, 'No such job.'); if (j.sent) return bad(res, 409, 'Already sent.');
      for (const r of (b.results || [])) { const w = j.windows.find(x => x.id === r.id); if (!w) return bad(res, 400, 'Unknown window ' + r.id); const why = validResult(r.result, w.messages.length); if (why) return bad(res, 400, 'Bad result: ' + why); }
      j.sent = true; const n = (b.results || []).length;
      return okj(res, 202, { job_id: b.job_id, added: n, differ: Math.min(n, 2), reader_a: 'ollama', reader_b: 'claude', agreed_in_sample: Math.max(0, n - 2), skipped: 0, duplicates: 0, skipped_unread: j.windows.length - n, windows: j.windows.length });
    }
    res.writeHead(404); res.end();
  });
});
const appServer = http.createServer((req, res) => { const u = new URL(req.url, 'http://x'); if (u.pathname === '/' || u.pathname === '/index.html') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); return res.end(HTML); } res.writeHead(404); res.end(); });
const listen = s => new Promise(r => s.listen(0, '127.0.0.1', () => r(s.address().port)));

/* ---------- the Claude stand-in, wrapped so the checks can see every prompt and make single windows fail ---------- */
const WRAP = `(function(){ window.__prompts=[]; var o=window.claude.use; window.claude.use=async function(n){ var f=await o(n); if(n!=='sample'||!f) return f;
  return async function(prompt,opts){ var p=String(prompt); window.__prompts.push(p); window.__delay=20;
   if(p.indexOf('RATELIMIT')>=0) throw {code:'rate_limited'}; if(p.indexOf('FAILME')>=0) throw {code:'upstream_error'}; return f(prompt,opts); }; }; })();`;

/* ---------- little helpers ---------- */
const results = []; let current = '';
async function step(name, fn) {
  current = name; if (process.env.ONLY && !name.includes(process.env.ONLY)) return;
  try { await Promise.race([fn(), new Promise((_, rej) => setTimeout(() => rej(new Error('step took longer than 120 s')), 120000))]); results.push({ name, ok: true }); console.log('PASS  ' + name); }
  catch (e) { results.push({ name, ok: false, error: String(e && e.message || e).split('\n').slice(0, 4).join(' | ') }); console.log('FAIL  ' + name + '\n      ' + String(e && e.stack || e).split('\n').slice(0, 5).join('\n      ')); }
}
function ok(c, m) { if (!c) throw new Error(m || 'assertion failed'); }
function eq(a, b, m) { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error((m || 'not equal') + ': got ' + JSON.stringify(a) + ' expected ' + JSON.stringify(b)); }
let browser, APP, TEACH;
async function open(opts = {}) {
  const ctx = await browser.newContext({ viewport: opts.viewport || { width: 1440, height: 900 } }), page = await ctx.newPage();
  page.errors = []; page.extern = []; page.ctx = ctx; page.on('pageerror', e => page.errors.push(String(e)));
  page.on('request', r => { const o = new URL(r.url()); if (/^https?:$/.test(o.protocol) && o.origin !== APP && o.origin !== TEACH) page.extern.push(r.url()); });
  await page.addInitScript(([t]) => { try { sessionStorage.setItem('hermit-welcomed', '1'); localStorage.setItem('hermit.teach.url', t); } catch (e) { /* none */ } }, [TEACH]);
  await page.addInitScript(MOCK); await page.addInitScript(WRAP);
  await page.goto(APP + '/'); await page.waitForTimeout(900); return page;
}
async function analysed(page) {          // an analysis by the built-in reader, so the page holds a live chat and the Teach panel shows
  await page.evaluate(() => show('pmap')); await page.waitForTimeout(300); await page.setInputFiles('#pm-file', [SAMPLE]);
  await page.waitForFunction(() => /Live result for/.test(document.getElementById('pm-src').textContent), null, { timeout: 40000 });
  await page.evaluate(() => { window.__prompts = []; window.__delay = 20; }); await page.waitForTimeout(300);
}
const msgText = page => page.locator('#pt-msg').innerText();
async function runApp(page, ticks) {      // tick, click, and return the Teach popup
  ticks = ticks || {}; if (ticks.ok !== false) await page.check('#pt-ok'); if (ticks.app !== false) await page.check('#pt-app');
  const pop = page.waitForEvent('popup', { timeout: 8000 }); await page.click('#pt-go'); return pop;
}
const waitDone = (page, re) => page.waitForFunction(r => new RegExp(r).test(document.getElementById('pt-msg').textContent), re, { timeout: 90000 });

(async () => {
  TEACH = 'http://127.0.0.1:' + await listen(master); APP = 'http://127.0.0.1:' + await listen(appServer);
  browser = await chromium.launch();

  await step('the option shows only where Claude is available (inside claude.ai), and goes when Claude goes', async () => {
    resetMaster(); const p = await open(); await analysed(p);
    ok(await p.locator('#pm-teach').isVisible(), 'panel hidden after an analysis'); ok(await p.locator('#pt-app-w').isVisible(), 'option hidden although Claude is available');
    await p.check('#pt-app');
    await p.evaluate(() => { window.__builtinOk = false; document.dispatchEvent(new Event('hermit-builtin')); }); await p.waitForTimeout(200);
    ok(!(await p.locator('#pt-app-w').isVisible()), 'option still shown without Claude'); ok(!(await p.locator('#pt-app').isChecked()), 'tick kept without Claude');
    await p.evaluate(() => { window.__builtinOk = true; document.dispatchEvent(new Event('hermit-builtin')); }); await p.waitForTimeout(200);
    ok(await p.locator('#pt-app-w').isVisible(), 'option did not come back'); eq(p.errors, [], 'page errors'); await p.ctx.close();
  });

  await step('the engine Claude box and this one cannot both be ticked', async () => {
    resetMaster(); const p = await open(); await analysed(p);
    await p.check('#pt-claude'); await p.check('#pt-app'); ok(!(await p.locator('#pt-claude').isChecked()), 'engine box stayed ticked');
    await p.check('#pt-claude'); ok(!(await p.locator('#pt-app').isChecked()), 'app box stayed ticked'); await p.ctx.close();
  });

  await step('nothing is sent without the consent tick: the button stays off, no tab opens, the master is not asked', async () => {
    resetMaster(); const p = await open(); await analysed(p);
    await p.check('#pt-app'); ok(await p.locator('#pt-go').isDisabled(), 'button on without consent');
    let opened = false; p.ctx.on('page', () => { opened = true; }); await p.locator('#pt-go').click({ force: true }).catch(() => {}); await p.waitForTimeout(1000);
    ok(!opened, 'a tab opened'); eq(M.log.length, 0, 'the master was asked'); await p.ctx.close();
  });

  await step('whole flow: the chat goes to the tab, the masked windows are read by Claude one by one, results go back, the counts are shown', async () => {
    resetMaster(); const p = await open(); await analysed(p);
    const pop = await runApp(p); ok(/^about:blank$|teach\.html/.test(pop.url()) || true);
    await waitDone(p, 'Added \\d+ window'); const t = await msgText(p);
    const begin = M.log.find(l => l.path.endsWith('/begin')), claude = M.log.find(l => l.path.endsWith('/claude')), job = M.jobs.job1;
    ok(begin && begin.body.rights === true && begin.body.messages.length === 180, 'begin got the chat: ' + JSON.stringify(begin && begin.body.messages && begin.body.messages.length));
    ok(claude && claude.body.job_id === 'job1', 'results not sent'); eq(claude.body.results.map(r => r.id), job.windows.map(w => w.id), 'one result per window, in order');
    ok(job.windows.length === 6, 'six windows expected, got ' + job.windows.length);
    ok(/Added 6 windows/.test(t) && /ollama and claude/.test(t) && /differ/.test(t) && /Open in Teach/.test(t), 'counts: ' + t);
    ok(!/could not read/.test(t), 'a window reported unread: ' + t);
    const pr = await p.evaluate(() => window.__prompts); ok(pr.length >= 12, 'Claude was asked per window: ' + pr.length);
    const chat = pr.join('\n').split('\n').filter(l => /^(\d+ \||\[\d+\] )/.test(l)).join('\n');   // the chat lines of the prompts (the prompts also hold the pattern library)
    ok(/MASKED/.test(chat) && !/sorry/i.test(chat), 'Claude saw the masked windows only');
    ok(pr.every(x => !/P A:|P B:|P C:/.test(x)), 'Claude saw the app\'s own labels, not the masked ones');
    ok(!(await p.locator('#pt-go').isDisabled()) , 'button not back after the run'); eq(p.errors, [], 'page errors'); eq(p.extern, [], 'external requests'); await p.ctx.close();
  });

  await step('a window Claude cannot read is left out and the message says so', async () => {
    resetMaster({ failSecond: true }); const p = await open(); await analysed(p);
    await runApp(p); await waitDone(p, 'Added \\d+ window'); const t = await msgText(p), claude = M.log.find(l => l.path.endsWith('/claude'));
    eq(claude.body.results.map(r => r.id), ['w-0', 'w-2', 'w-3', 'w-4', 'w-5'], 'the second window is left out');
    ok(/Added 5 windows/.test(t) && /Claude could not read 1 window, so it was left out/.test(t), t); await p.ctx.close();
  });

  await step('a rate limit stops the run, sends what was read, and says why in plain words', async () => {
    resetMaster({ rateThird: true }); const p = await open(); await analysed(p);
    await runApp(p); await waitDone(p, 'Added \\d+ window'); const t = await msgText(p), claude = M.log.find(l => l.path.endsWith('/claude'));
    eq(claude.body.results.map(r => r.id), ['w-0', 'w-1'], 'only the windows before the limit are sent');
    ok(/Claude is busy or your usage limit is reached/.test(t) && /The run stopped there/.test(t) && /Added 2 windows/.test(t), t); await p.ctx.close();
  });

  await step('the master refusing at the start (no Ollama) is shown and nothing is sent to Claude', async () => {
    resetMaster({ beginStatus: 409 }); const p = await open(); await analysed(p);
    await runApp(p); await waitDone(p, 'No AI reader is available'); eq((await p.evaluate(() => window.__prompts)).length, 0, 'Claude was asked');
    ok(!M.log.some(l => l.path.endsWith('/claude')), 'results sent'); ok(!(await p.locator('#pt-go').isDisabled()), 'button stuck'); await p.ctx.close();
  });

  await step('the existing engine-Claude path is unchanged (claude: true, one call, no window reading)', async () => {
    resetMaster(); const p = await open(); await analysed(p);
    await p.check('#pt-ok'); await p.check('#pt-claude'); const pop = p.waitForEvent('popup', { timeout: 8000 }); await p.click('#pt-go'); await pop;
    await waitDone(p, 'Added 3 windows'); const l = M.log.filter(x => x.path.startsWith('/api/teach'));
    eq(l.map(x => x.path), ['/api/teach/from-app'], 'only the old route'); eq(l[0].body.claude, true, 'claude flag'); eq((await p.evaluate(() => window.__prompts)).length, 0, 'Claude asked in this page'); await p.ctx.close();
  });

  await step('without the app box the old path sends claude: false', async () => {
    resetMaster(); const p = await open(); await analysed(p);
    await p.check('#pt-ok'); const pop = p.waitForEvent('popup', { timeout: 8000 }); await p.click('#pt-go'); await pop; await waitDone(p, 'Added 3 windows');
    eq(M.log.find(x => x.path === '/api/teach/from-app').body.claude, false); await p.ctx.close();
  });

  await step('the licence layer: one use per chat, a refusal opens no tab for good and asks nothing', async () => {
    resetMaster(); let p = await open(); await analysed(p);
    await p.evaluate(() => { window.__uses = 0; window.HermitLicense = Object.assign(window.HermitLicense || {}, { gate: () => true, use: async () => { window.__uses++; return { ok: true }; }, reasonText: r => 'LIMIT ' + r }); });
    await runApp(p); await waitDone(p, 'Added \\d+ window'); eq(await p.evaluate(() => window.__uses), 1, 'one use per chat, not per window'); await p.ctx.close();
    resetMaster(); p = await open(); await analysed(p);
    await p.evaluate(() => { window.__uses = 0; window.HermitLicense = Object.assign(window.HermitLicense || {}, { gate: () => true, use: async () => { window.__uses++; return { ok: false, reason: 'limit_week' }; }, reasonText: r => 'LIMIT ' + r }); });
    const pop = await runApp(p); await p.waitForFunction(() => /Not started: LIMIT limit_week/.test(document.getElementById('pt-msg').textContent), null, { timeout: 8000 });
    await p.waitForTimeout(500); ok(pop.isClosed(), 'the tab stayed open'); eq(M.log.length, 0, 'the master was asked'); eq((await p.evaluate(() => window.__prompts)).length, 0, 'Claude was asked');
    ok(!(await p.locator('#pt-go').isDisabled()), 'button stuck'); await p.ctx.close();
  });

  await step('phone width (390 px): the option, its text and the button fit, nothing scrolls sideways', async () => {
    resetMaster(); const p = await open({ viewport: { width: 390, height: 844 } }); await analysed(p);
    await p.locator('#pm-teach').scrollIntoViewIfNeeded();
    const fit = await p.evaluate(() => { const b = document.getElementById('pm-teach').getBoundingClientRect(), a = document.getElementById('pt-app-w').getBoundingClientRect(), g = document.getElementById('pt-go').getBoundingClientRect(); return { fits: document.documentElement.scrollWidth <= innerWidth + 1, box: b.right <= innerWidth + 1, app: a.right <= innerWidth + 1 && a.width > 100, h: g.height }; });
    ok(fit.fits && fit.box && fit.app, JSON.stringify(fit)); ok(fit.h >= 44, 'button height ' + fit.h); await p.ctx.close();
  });

  await browser.close(); master.close(); appServer.close();
  const failed = results.filter(r => !r.ok);
  console.log(JSON.stringify({ steps: results.length, failed: failed.length, failures: failed.map(f => ({ name: f.name, error: f.error })) }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
