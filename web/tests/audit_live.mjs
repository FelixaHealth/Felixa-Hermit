// Tries "let go of the chat" in a real Chrome window against a REAL PTB server (not the fake backend): after Delete my upload, Start over, Use a different chat, Run again and a real reload,
// the server must no longer hold the upload or the results, and a run that is going on must stop. It also checks that Back and Next delete nothing.
// Needs a running PTB server that you started for this test (it adds and deletes sample chats, and it runs the AI only when PTB_LIVE_AI=1):
//   PTB_DATA_DIR=/tmp/ptb-test PTB_PORT=8821 bash run.sh      then      PTB_LIVE_URL=http://127.0.0.1:8821/ node web/tests/audit_live.mjs
// PTB_LIVE_AI=1   also runs Claude and reloads the page in the middle of the run. Start the server with PTB_CLAUDE_BIN set to a slow stand-in for the claude command
//                 (a script that answers after a few seconds and, if PTB_LIVE_CALLS is set, appends a line to that file for every call). Never use the real command for this.
// PTB_LIVE_CALLS  the file the stand-in writes a line to for each call (so the test can see that the calls stop after a reload)
// It never touches port 8795: without PTB_LIVE_URL it says so and ends quietly, so check.mjs does not need it.
import { existsSync, readFileSync } from 'node:fs';
import { findChrome, launch, sleep } from './browser.mjs';
import { WORDS } from './wave2_checks.mjs';

const BASE = (process.env.PTB_LIVE_URL || '').replace(/\/?$/, '/');
const PAGE = BASE + '?home=0';                                         // the page starts on Home; these checks start on the Upload step (?home=0), and the same address again is a real reload
if (!process.env.PTB_LIVE_URL) { console.log('skipped: set PTB_LIVE_URL to a PTB server started for this test (not your own app)'); process.exit(0); }
if (/:8795\/?$/.test(BASE)) { console.log('skipped: that is the port of the real app. Start a separate server for this test.'); process.exit(0); }
if (!findChrome()) { console.log('skipped: Chrome was not found (set PTB_CHROME to its path)'); process.exit(0); }
try { const r = await fetch(`${BASE}api/options`, { signal: AbortSignal.timeout(3000) }); if (!r.ok) throw new Error(String(r.status)); }
catch { console.log(`skipped: there is no PTB server at ${BASE}`); process.exit(0); }

let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };
const get = async (path) => { const r = await fetch(BASE.slice(0, -1) + path); let body = null; try { body = await r.json(); } catch { /* none */ } return { status: r.status, body }; };
const post = async (path, json) => { const r = await fetch(BASE.slice(0, -1) + path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(json) }); let body = null; try { body = await r.json(); } catch { /* none */ } return { status: r.status, body }; };
const jobStatus = async (id) => (await get(`/api/jobs/${id}`)).status;
// is the upload still on the server? (the estimate route needs a real upload)
const uploadHeld = async (id) => (await post('/api/estimate', { upload_id: id, timeframe: { mode: 'all' }, volume: { mode: 'all' }, engine: { key: 'rules' } })).status === 200;
const calls = () => { try { return process.env.PTB_LIVE_CALLS && existsSync(process.env.PTB_LIVE_CALLS) ? readFileSync(process.env.PTB_LIVE_CALLS, 'utf8').split('\n').filter(Boolean).length : null; } catch { return null; } };

// the steps from the first screen to the results (or to the first look, with the AI), with the sample chat
const GO = (engine, stop = 'results') => `
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) { b.click(); return true; } return false; };
  for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
  click('Try the sample chat'); await sleep(900);
  location.hash = '#engine'; await sleep(400);
  const pick = [...document.querySelectorAll('input[type="radio"]')].find((r) => /${engine}/i.test(r.value) || /${engine}/i.test(r.closest('label')?.textContent || ''));
  if (pick) { pick.click(); await sleep(300); }
  const cb = document.querySelector('.consent input[type=checkbox]'); if (cb && !cb.checked) { cb.click(); await sleep(200); }
  click('Next'); await sleep(250);
  const S = (await import('/js/state.js')).S;
  if (${JSON.stringify(stop)} === 'review') return { flags: 0, jobId: null, uploadId: S.upload && S.upload.upload_id };
  const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run'));
  if (run) run.click();
  for (let i = 0; i < 100; i++) { await sleep(300); document.querySelector('[data-open-quick]')?.click(); if (document.querySelector('article.flag')) break; }          // the run stays on its progress page; the quick results are opened from it while the AI still reads
  await sleep(500);
  return { flags: document.querySelectorAll('article.flag').length, jobId: S.jobId, uploadId: S.upload && S.upload.upload_id };`;
const IDS = `const S = (await import('/js/state.js')).S; return { jobId: S.jobId, uploadId: S.upload && S.upload.upload_id, hasUpload: !!S.upload, hasResult: !!S.result };`;
const clickText = (sel, txt) => txt === 'Run again' ? `location.hash = '#review'; return true;` : txt === 'Use a different chat' ? `const b = document.querySelector('.edit-file'); if (!b) return false; b.click(); return true;` : `const b = [...document.querySelectorAll(${JSON.stringify(sel)})].find((x) => x.textContent.trim().startsWith(${JSON.stringify(txt)}) && !x.disabled); if (!b) return false; b.click(); return true;`;
// what the page sends to /api/chat: the body is recorded without its text
const SPY_CHAT = `if (!window.__chatBodies) { window.__chatBodies = []; const f = window.fetch.bind(window); window.fetch = (u, i) => { if (String(u).includes('/api/chat') && i && i.body) { try { const b = JSON.parse(i.body); window.__chatBodies.push({ job_id: b.job_id || null, upload_id: b.upload_id || null }); } catch { /* none */ } } return f(u, i); }; } return true;`;

// Ask Felixa with simple answers (no AI is called): the server answers from the results it holds for the run. Returns the text of the conversation.
const ASK = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  if (document.querySelector('.chat-panel')?.hidden) { document.querySelector('.chat-launcher')?.click(); await sleep(400); }
  const simple = [...document.querySelectorAll('.chat-status button')].find((b) => /simple answers/i.test(b.textContent)); if (simple) { simple.click(); await sleep(300); }
  const t = document.querySelector('.chat-input'); t.value = 'Explain my results'; t.dispatchEvent(new Event('input')); document.querySelector('.chat-form').requestSubmit();
  for (let i = 0; i < 60 && (document.querySelectorAll('.chat-log .msg.bot').length < 2 || document.querySelector('.chat-log .msg.typing')); i++) await sleep(200);
  return document.querySelector('.chat-log').innerText;`;
const CHAT_STATE = `const S = (await import('/js/state.js')).S; return { answers: S.chat.messages.filter((m) => !m.local).length, shown: document.querySelector('.chat-log')?.innerText || '' };`;

const chrome = await launch();
const made = [];                                               // uploads and jobs this test made, deleted again at the end
try {
  const fresh = async (engine = 'rules') => {
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(PAGE);
    const r = await p.eval(GO(engine));
    if (r.jobId) made.push(['job', r.jobId]); if (r.uploadId) made.push(['upload', r.uploadId]);
    return { p, r };
  };

  // ---------- 1. Delete my upload, Start over and Use a different chat let go of the finished results as well
  for (const how of ['delete', 'start-over', 'different']) {
    const { p, r } = await fresh();
    ok(r.flags > 0 && r.jobId && r.uploadId, `${how}: the results are on the page`, r);
    ok(await jobStatus(r.jobId) === 200 && await uploadHeld(r.uploadId), `${how}: before, the server holds the results and the upload`);
    await p.eval(SPY_CHAT);
    const said = await p.eval(ASK);
    ok(/flag|pattern|message/i.test(said) && (await p.eval(CHAT_STATE)).answers >= 1, `${how}: before, Ask Felixa answers from the results`, said.slice(0, 120));
    await p.eval(`document.querySelector('.chat-panel .btn-icon[aria-label="Close chat"]')?.click();`);
    await p.eval(`window.__chatBodies = [];`);
    if (how === 'delete') { await p.eval(clickText('header button', 'Delete my upload')); await sleep(400); ok(await p.eval(clickText('dialog.dlg button', 'Delete')), `${how}: the dialog has a Delete button`); }
    if (how === 'start-over') { await p.eval(clickText('header button', 'Start over')); await sleep(400); ok(await p.eval(clickText('dialog.dlg button', 'Start over')), `${how}: the dialog has a Start over button`); }
    if (how === 'different') {
      await p.eval(`document.querySelector('.step-btn') && [...document.querySelectorAll('.step-btn')].find((b) => b.textContent.includes('Upload')).click();`); await sleep(500);
      ok(await p.eval(clickText('button', 'Use a different chat')), `${how}: the Upload step has the link`);
      await sleep(400);
      ok(await p.eval(clickText('dialog.dlg button', 'Replace them')), `${how}: with results to lose, it asks "This replaces your results" first (free navigation, 2026-11-03)`);
    }
    await sleep(1200);
    ok(await jobStatus(r.jobId) === 404, `${how}: the finished results are gone from the server`, await jobStatus(r.jobId));
    ok(!await uploadHeld(r.uploadId), `${how}: the upload is gone from the server`);
    const after = await p.eval(IDS);
    ok(!after.jobId && !after.hasUpload && !after.hasResult, `${how}: the page holds no job, upload or results any more`, after);
    // Ask Felixa: it cannot answer from the deleted run. The page sends no job id, and the server has no answer for the old id.
    const old = await post('/api/chat', { message: 'why was this flagged?', job_id: r.jobId, ai: false });
    ok(old.status === 404, `${how}: the server cannot answer from the deleted run`, old.status);
    const cs = await p.eval(CHAT_STATE);
    ok(cs.answers === 0 && !/flag|pattern/i.test(cs.shown.replace(/Ask Felixa|Add a chat first.*/gs, '')), `${how}: the Ask Felixa conversation about the deleted results is gone`, cs);
    await p.eval(`document.querySelector('.chat-panel')?.hidden && document.querySelector('.chat-launcher')?.click(); await new Promise((x) => setTimeout(x, 400));
      const simple = [...document.querySelectorAll('.chat-status button')].find((b) => /simple answers/i.test(b.textContent)); simple?.click(); await new Promise((x) => setTimeout(x, 300));
      const t = document.querySelector('.chat-input'); t.value = 'Help me choose my settings'; t.dispatchEvent(new Event('input')); document.querySelector('.chat-form').requestSubmit(); await new Promise((x) => setTimeout(x, 1500)); return true;`);
    const bodies = await p.eval(`return window.__chatBodies || []`);
    ok(bodies.length >= 1 && bodies.every((b) => !b.job_id && !b.upload_id), `${how}: Ask Felixa sends no job and no upload`, bodies);
    await p.close();
  }

  // ---------- 2. Run again keeps the earlier results (an earlier result of the chat, free navigation 2026-11-03); the chat going away lets go of them
  {
    const { p, r } = await fresh();
    await p.eval(clickText('button', 'Run again')); await sleep(600);
    await p.eval(`const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')); run?.click(); for (let i = 0; i < 60 && !document.querySelector('article.flag'); i++) await new Promise((x) => setTimeout(x, 300)); return true;`);
    await sleep(600);
    const now = await p.eval(IDS); if (now.jobId) made.push(['job', now.jobId]);
    ok(now.jobId && now.jobId !== r.jobId && await jobStatus(now.jobId) === 200, 'run again: the new results are on the server', now);
    ok(await jobStatus(r.jobId) === 200, 'run again: the earlier results are kept on the server (they are an earlier result of the chat, a tab on Results)', await jobStatus(r.jobId));
    ok(await uploadHeld(r.uploadId), 'run again: the upload stays (the person did not delete it)');
    await p.eval(clickText('header button', 'Start over')); await sleep(400); await p.eval(clickText('dialog.dlg button', 'Start over')); await sleep(1200);
    ok(await jobStatus(r.jobId) === 404 && await jobStatus(now.jobId) === 404, 'start over: the earlier results and the new ones are let go of together', [await jobStatus(r.jobId), await jobStatus(now.jobId)]);
    await p.close();
  }

  // ---------- 3. Back and Next, and a page that only goes into the back/forward cache, delete nothing
  {
    const { p, r } = await fresh();
    for (let i = 0; i < 3; i++) { await p.eval(`history.back();`); await sleep(350); }
    for (let i = 0; i < 3; i++) { await p.eval(`history.forward();`); await sleep(350); }
    await p.eval(`location.hash = '#volume'; return 1;`); await sleep(400); await p.eval(clickText('button', 'Next')); await sleep(300);
    await p.eval(`window.dispatchEvent(new PageTransitionEvent('pagehide', { persisted: true }));`); await sleep(800);
    ok(await jobStatus(r.jobId) === 200 && await uploadHeld(r.uploadId), 'back, next and a pagehide that keeps the page (persisted) delete nothing');
    await p.close();
  }

  // ---------- 2b. When the delete does not work the page says so (it never says "deleted" when it could not delete), keeps the ids and asks again about 3 seconds later
  for (const [label, bad] of [['the network is down', `Promise.reject(new TypeError('Failed to fetch'))`], ['the server says 500', `Promise.resolve(new Response('{"code":"server_error","message":"boom"}', { status: 500, headers: { 'content-type': 'application/json' } }))`], ['the server says 403', `Promise.resolve(new Response('{"code":"forbidden","message":"no"}', { status: 403, headers: { 'content-type': 'application/json' } }))`]]) {
    const { p, r } = await fresh();
    await p.eval(`window.__fetch = window.fetch.bind(window); window.fetch = (u, i) => (i && i.method === 'DELETE' ? ${bad} : window.__fetch(u, i)); return true;`);
    await p.eval(clickText('header button', 'Delete my upload')); await sleep(400);
    await p.eval(clickText('dialog.dlg button', 'Delete')); await sleep(900);
    const toast = (await p.eval(`return document.getElementById('toast-host').innerText`)).trim();
    ok(toast === WORDS.DELETE_FAILED_TOAST && !/was deleted|did not answer/.test(toast), `${label}: the toast says PTB could not delete it and that it forgets the chat within an hour, never that it was deleted`, toast);
    ok(await jobStatus(r.jobId) === 200 && await uploadHeld(r.uploadId), `${label}: (the server still holds the run and the upload, because the call did not work, and the page said so)`);
    const rec = await p.eval(`return sessionStorage.getItem('ptb-held')`);
    ok(rec && JSON.parse(rec).job === r.jobId && JSON.parse(rec).upload === r.uploadId && Object.keys(JSON.parse(rec)).sort().join() === 'job,page,upload', `${label}: the note in sessionStorage keeps the two ids (and the name of the page, nothing else) for a retry`, rec);
    ok(await p.eval(`const S = (await import('/js/state.js')).S; return !S.upload && !S.jobId && !S.result`), `${label}: the page itself is clean`);
    await p.eval(`window.fetch = window.__fetch; return true;`);                                  // the server is back
    await sleep(4500);
    ok(await jobStatus(r.jobId) === 404 && !await uploadHeld(r.uploadId), `${label}: about 3 seconds later the page asked again by itself, and the server let go of the run and the upload`);
    ok(await p.eval(`return sessionStorage.getItem('ptb-held') === null`), `${label}: and the note was taken away`);
    await p.close();
  }
  // a call that gets no answer for a long time: the page does not wait for it forever
  {
    const { p, r } = await fresh();
    await p.eval(`window.__fetch = window.fetch.bind(window); window.fetch = (u, i) => (i && i.method === 'DELETE' ? new Promise(() => {}) : window.__fetch(u, i)); return true;`);
    await p.eval(clickText('header button', 'Delete my upload')); await sleep(400);
    await p.eval(clickText('dialog.dlg button', 'Delete'));
    await sleep(11500);
    const toast = (await p.eval(`return document.getElementById('toast-host').innerText`)).trim();
    ok(toast === WORDS.DELETE_FAILED_TOAST, 'no answer for 10 seconds: the toast says PTB could not delete it', toast);
    await p.eval(`window.fetch = window.__fetch; return true;`);
    await sleep(4500);
    ok(await jobStatus(r.jobId) === 404 && !await uploadHeld(r.uploadId), 'no answer: and the page asks again, with a new call, until the server lets go');
    await p.close();
  }

  // ---------- 2b2. The words the server and the page agree on (the page shows the server's consent_text when it has one)
  {
    const o = await (await fetch(`${BASE}api/options`)).json();
    ok(o.engines.find((e) => e.key === 'claude_cli').consent_text === WORDS.TICK_CLAUDE && o.engines.find((e) => e.key === 'anthropic').consent_text === WORDS.TICK_ANTHROPIC, 'ticks: the server sends the agreed words for the Engine step, letter for letter');
    const demo = await post('/api/demo', {});
    if (demo.body && demo.body.upload_id) {
      made.push(['upload', demo.body.upload_id]);
      const ask = await post('/api/chat', { message: 'help me choose my settings', upload_id: demo.body.upload_id, engine: { key: 'claude_cli' } });
      ok(ask.body && ask.body.consent_needed && ask.body.consent_needed.text === WORDS.CHAT_TICK_SERVER(true), 'ticks: the tick inside Ask Felixa, in the server\'s words, is the agreed sentence', ask.body && ask.body.consent_needed);
    }
  }

  // ---------- 2c. Two files at once: one is read, the other is not taken, the server holds one upload (the second drop used to leave the first upload on the server for good)
  {
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(PAGE);
    const r = await p.eval(`const sleep = (ms) => new Promise((r) => setTimeout(r, ms)); const S = (await import('/js/state.js')).S;
      window.__ups = []; const f = window.fetch.bind(window); window.fetch = async (u, i) => { const res = await f(u, i); if (String(u).endsWith('/api/upload')) { res.clone().json().then((j) => window.__ups.push(j.upload_id)).catch(() => {}); } return res; };
      const lines = []; for (let n = 1; n <= 12000; n++) lines.push('[2024-03-11 09:' + String(n % 60).padStart(2, '0') + '] ' + (n % 2 ? 'Alpha' : 'Zed') + ': message number ' + n + ' about the plan for tomorrow, can we talk?');
      const file = (name, text) => new File([text], name, { type: 'text/plain' });
      const input = () => document.querySelector('.dropzone input[type=file]');
      const drop = (f) => { const dt = new DataTransfer(); dt.items.add(f); input().files = dt.files; input().dispatchEvent(new Event('change')); };
      for (let i = 0; i < 40 && !input(); i++) await sleep(150);
      drop(file('big.txt', lines.join('\\n'))); await sleep(10);
      drop(file('small.txt', '[2024-03-11 09:02] Alpha: Hello there, can we talk about the plan tomorrow?\\n[2024-03-11 09:05] Zed: Sure.\\n[2024-03-11 09:06] Alpha: Good, thanks.'));
      for (let i = 0; i < 100 && !S.upload; i++) await sleep(100);
      await sleep(1500);
      return { name: S.upload && S.upload.filename, id: S.upload && S.upload.upload_id, ups: window.__ups, toast: document.getElementById('toast-host').innerText.trim() };`);
    if (r.id) made.push(['upload', r.id]); for (const id of r.ups) made.push(['upload', id]);
    ok(r.name === 'big.txt' && r.ups.length === 1 && r.ups[0] === r.id && await uploadHeld(r.id), 'two files: the first file is read and kept, the second is not sent, the server holds one upload', r);
    ok(r.toast === 'Still reading the first file. Add the next one when it is done.', 'two files: and the page said why the second file was not taken', r.toast);
    // the safety net, with the real server: three uploads given to the page, one is kept, the other two are deleted
    const ids = await p.eval(`const F = await import('/js/forget.js'), S = (await import('/js/state.js')).S;
      const mk = async () => (await (await fetch('/api/demo', { method: 'POST' })).json()).upload_id;
      const a = await mk(), b = await mk(), c = await mk();
      F.adoptUpload(a); F.adoptUpload(b); F.adoptUpload(c); S.upload = { ...S.upload, upload_id: b };
      const all = await F.keepOnly(F.idsOf().upload);
      return { a, b, c, all };`);
    for (const id of [ids.a, ids.b, ids.c]) made.push(['upload', id]);
    ok(ids.all === true && !await uploadHeld(ids.a) && await uploadHeld(ids.b) && !await uploadHeld(ids.c), 'upload set: of three uploads given to the page, the server keeps the one the page keeps and has let go of the other two', ids);
    await p.close();
  }

  // ---------- 3b. A real reload on the results: the finished results and the upload are let go of, and the Upload step says nothing is kept after a reload
  {
    const { p, r } = await fresh();
    await p.goto(PAGE);                                                           // a real reload (the address keeps #results)
    await sleep(1200);
    ok(await jobStatus(r.jobId) === 404 && !await uploadHeld(r.uploadId), 'reload on the results: the finished results and the upload are gone from the server');
    const now = await p.eval(`return { h1: document.querySelector('main h1').textContent, hash: location.hash, note: /Your chat and results are not kept after a reload\\. Please add the chat again\\./.test(document.querySelector('main').innerText) };`);
    ok(now.h1 === 'Add your chat' && !now.note, 'reload on the results: the Upload step asks for the chat again (no note about a reload)', now);
    await p.close();
  }

  // ---------- 3c. The upload is gone behind the page: Run offers "Add the chat again" (and nothing that cannot work)
  {
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(PAGE);
    await p.eval(GO('rules', 'review'));
    const ids = await p.eval(IDS); made.push(['upload', ids.uploadId]);
    await fetch(`${BASE.slice(0, -1)}/api/uploads/${ids.uploadId}`, { method: 'DELETE' });                   // gone behind the page
    await p.eval(`[...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run'))?.click(); await new Promise((r) => setTimeout(r, 1500)); return true;`);
    const btns = await p.eval(`return [...document.querySelectorAll('main .export-row button')].map((b) => b.textContent.trim());`);
    ok(btns.join() === 'Add the chat again', 'lost upload: Run says the upload is gone and offers only "Add the chat again"', btns);
    await p.eval(`document.querySelector('main .export-row button').click(); await new Promise((r) => setTimeout(r, 600)); return true;`);
    const now = await p.eval(`const S = (await import('/js/state.js')).S; return { upload: !!S.upload, h1: document.querySelector('main h1').textContent, found: /Here is what we found/.test(document.querySelector('main').innerText) };`);
    ok(!now.upload && now.h1 === 'Add your chat' && !now.found, 'lost upload: the dead upload is cleared from the page', now);
    await p.close();
  }

  // ---------- 3d. A page that died without saying goodbye: the next page of the tab lets go of what it held. A copy of the tab that is still alive is left alone.
  // (This needs the Web Locks API, which a browser gives only to a secure page: http://127.0.0.1 and http://localhost are, another address is not. Without it the page deletes nothing it is not sure about.)
  const locksHere = await (async () => { const q = await chrome.page(); await q.goto(PAGE); const v = await q.eval('return !!(navigator.locks && navigator.locks.query)'); await q.close(); return v; })();
  if (!locksHere) console.log('skipped: the died-page checks need the Web Locks API (open the server as http://127.0.0.1:PORT/)');
  else {
    const { p, r } = await fresh();
    await p.eval(`const f = window.fetch.bind(window); window.fetch = (u, i) => (i && i.method === 'DELETE' ? Promise.reject(new Error('this page died before it could say goodbye')) : f(u, i)); return true;`);
    const rec = await p.eval(`return sessionStorage.getItem('ptb-held')`);
    ok(rec && JSON.parse(rec).job === r.jobId && JSON.parse(rec).upload === r.uploadId && Object.keys(JSON.parse(rec)).sort().join() === 'job,page,upload', 'died page: sessionStorage holds the two ids and the name of the page, nothing else', rec);
    // a copy of the tab, while the page is alive: it has the same record in its sessionStorage, and must not let go of the alive page's run
    const twin = await chrome.page({ width: 1280, height: 900 });
    await twin.goto(PAGE);
    await twin.eval(`sessionStorage.setItem('ptb-held', ${JSON.stringify(rec)}); return true;`);
    await twin.goto(PAGE); await sleep(1500);
    ok(await jobStatus(r.jobId) === 200 && await uploadHeld(r.uploadId), 'copy of the tab: a page that is still alive keeps its run and its upload');
    ok(await twin.eval(`return !/not kept after a reload/.test(document.querySelector('main').innerText)`), 'copy of the tab: and says nothing about a reload');
    await twin.close();
    await p.goto(PAGE);                                                           // the page goes away; its calls fail, so the server still holds everything
    await sleep(2000);
    ok(await jobStatus(r.jobId) === 404 && !await uploadHeld(r.uploadId), 'died page: the next page of the tab lets go of the run and the upload the earlier page held');
    ok(await p.eval(`return !sessionStorage.getItem('ptb-held')`), 'died page: the note in sessionStorage is gone');
    await p.close();
  }

  // ---------- 4. A real reload while the AI reads: the run stops and the server lets go of everything
  if (process.env.PTB_LIVE_AI === '1') {
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(PAGE);
    await p.eval(GO('claude'));
    const ids = await p.eval(IDS);
    if (ids.jobId) made.push(['job', ids.jobId]); if (ids.uploadId) made.push(['upload', ids.uploadId]);
    ok(ids.jobId && ids.uploadId, 'reload during a run: the run has started', ids);
    ok(await jobStatus(ids.jobId) === 200, 'reload during a run: the server holds the run');
    await sleep(2500);
    const c0 = calls();
    await p.goto(PAGE);                                         // a real reload: the page unloads (pagehide, not kept)
    await sleep(1500);
    ok(await jobStatus(ids.jobId) === 404, 'reload during a run: the run is gone from the server', await jobStatus(ids.jobId));
    ok(!await uploadHeld(ids.uploadId), 'reload during a run: the upload is gone from the server');
    if (c0 !== null) { const c1 = calls(); await sleep(6000); const c2 = calls(); ok(c2 - c1 <= 3, 'reload during a run: the AI calls stop (at most the ones already on their way)', [c0, c1, c2]); }
    await p.close();
  }

  // ---------- 5. Going to another site while the AI reads: the run stops at once (the page may come back from the back/forward cache, so the results and the upload wait), and Back says so
  if (process.env.PTB_LIVE_AI === '1') {
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(PAGE);
    await p.eval(GO('claude'));
    const ids = await p.eval(IDS);
    if (ids.jobId) made.push(['job', ids.jobId]); if (ids.uploadId) made.push(['upload', ids.uploadId]);
    ok(ids.jobId && ids.uploadId && await jobStatus(ids.jobId) === 200, 'leave: the run goes on (quick results are on the page)', ids);
    await sleep(1500);
    await p.eval(`window.dispatchEvent(new PageTransitionEvent('pagehide', { persisted: true })); return true;`);       // the page goes into the back/forward cache
    await sleep(1500);
    ok(await jobStatus(ids.jobId) === 404, 'leave: the run is stopped on the server', await jobStatus(ids.jobId));
    ok(await uploadHeld(ids.uploadId), 'leave: the upload waits for a Back');
    const c1 = calls();
    if (c1 !== null) { await sleep(6000); const c2 = calls(); ok(c2 - c1 <= 3, 'leave: the AI calls stop (at most the ones already on their way)', [c1, c2]); }
    await p.eval(`window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })); return true;`); await sleep(600);
    const t = await p.eval(`return document.querySelector('main').innerText;`);
    ok(t.includes(WORDS.LEAVE_NOTE) && /Run again with the AI/.test(t) && !/could not finish|That run is gone/.test(t) && await p.eval(`return document.querySelectorAll('article.flag').length`) > 0, 'leave: coming Back shows the quick results with the note, and no error', t.slice(0, 300));
    await sleep(4500);
    ok((await p.eval(`return document.querySelector('main').innerText;`)).includes(WORDS.LEAVE_NOTE) && !/could not finish|That run is gone/.test(await p.eval(`return document.querySelector('main').innerText;`)), 'leave: and 4 seconds later the same (the page does not ask about the dead run)');
    await p.eval(clickText('button', 'Run again with the AI')); await sleep(500);
    await p.eval(`[...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run'))?.click(); return true;`); await sleep(1500);
    const again = await p.eval(IDS); if (again.jobId) made.push(['job', again.jobId]);
    ok(again.jobId && again.jobId !== ids.jobId && await jobStatus(again.jobId) === 200, 'leave: the person can run it again', again);
    await p.close();
    // a real move to another page (the browser may keep the page or not): either way the run is stopped
    const q = await chrome.page({ width: 1280, height: 900 });
    await q.goto(PAGE);
    await q.eval(GO('claude'));
    const ids2 = await q.eval(IDS);
    if (ids2.jobId) made.push(['job', ids2.jobId]); if (ids2.uploadId) made.push(['upload', ids2.uploadId]);
    await sleep(1500);
    await q.goto('about:blank'); await sleep(2000);
    ok(ids2.jobId && await jobStatus(ids2.jobId) === 404, 'leave (a real move to another page): the run is stopped on the server', ids2);
    await q.close();
  }
} finally {
  for (const [kind, id] of made) { try { await fetch(`${BASE.slice(0, -1)}/api/${kind === 'job' ? 'jobs' : 'uploads'}/${id}`, { method: 'DELETE' }); } catch { /* gone */ } }
  await chrome.close();
}
console.log(bad ? `${bad} of ${count} checks failed` : `ok: ${count} live checks passed`);
process.exit(bad ? 1 : 0);
