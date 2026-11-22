// Tries the second wave of fixes in a real Chrome window (headless), with the fake backend (?mock=1):
//   FRONT-01  two files at once: one is read, the other is not taken, and the fake server holds exactly one upload
//   FRONT-04  a delete that did not work says so (never "deleted"), and the page tries again
//   D5        going to another site while the AI reads stops the run; coming Back shows the note and does not ask about the dead run
//   FRONT-02  "moved to a higher level" in the note that the AI finished
//   the words (ticks, hints, flags and patterns), the printed report (the sentences for the screen), the first Tab
// It needs only a static server for the web folder, for example:  cd web && python3 -m http.server 8798     (or the PTB server: it serves the folder too)
// Run: node web/tests/wave2_ui.mjs      (PTB_UI_URL sets the page, default http://127.0.0.1:8798/index.html; PTB_CHROME sets Chrome; PTB_UI_VERBOSE=1 lists every check)
// When Chrome or the page is not there this says so and ends quietly: check.mjs does not need it.
import { findChrome, launch } from './browser.mjs';
import { WORDS } from './wave2_checks.mjs';

const PAGE = process.env.PTB_UI_URL || 'http://127.0.0.1:8798/index.html';
if (!findChrome()) { console.log('skipped: Chrome was not found (set PTB_CHROME to its path)'); process.exit(0); }
try { const r = await fetch(PAGE, { signal: AbortSignal.timeout(3000) }); if (!r.ok) throw new Error(String(r.status)); }
catch { console.log(`skipped: there is no page at ${PAGE} (start a static server for the web folder, or set PTB_UI_URL)`); process.exit(0); }

let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };

// from the first screen to the results (or to the Review step: stop = 'review'), with the sample chat; engine: rules, or claude (the fake cloud engine, with its tick)
const GO = (engine = 'rules', stop = 'results') => `
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) { b.click(); return true; } return false; };
  for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
  click('Try the sample chat'); await sleep(900);
  location.hash = '#engine'; await sleep(400);
  const pick = [...document.querySelectorAll('input[type="radio"]')].find((r) => /${engine}/i.test(r.value) || /${engine}/i.test(r.closest('label')?.textContent || ''));
  if (pick) { pick.click(); await sleep(300); }
  const cb = document.querySelector('.consent input[type=checkbox]'); if (cb && !cb.checked) { cb.click(); await sleep(200); }
  click('Next'); await sleep(250);
  if (${JSON.stringify(stop)} === 'review') return { step: location.hash };
  const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run'));
  if (run) run.click();
  for (let i = 0; i < 80; i++) { await sleep(300); document.querySelector('[data-open-quick]')?.click(); if (document.querySelector('article.flag')) break; }
  await sleep(500);
  return { flags: document.querySelectorAll('article.flag').length };`;
async function open(chrome, extra = '', opts = {}, go = GO()) {
  for (let i = 0; i < 3; i++) {                                           // a start that fails is tried again
    const p = await chrome.page(opts);
    await p.goto(`${PAGE}?mock=1${extra}`);
    const r = await p.eval(go);
    if (r && (r.flags !== undefined || r.step !== undefined)) return p;
    await p.close();
  }
  throw new Error('the page did not get there');
}
const IDS = `const S = (await import('/js/state.js')).S; return { jobId: S.jobId, uploadId: S.upload && S.upload.upload_id, hasUpload: !!S.upload, hasResult: !!S.result, running: S.running, left: S.leftNote, note: S.partialNote && S.partialNote.kind };`;
const JOB_GONE = (id) => `try { await (await import('/js/api.js')).api.job(${JSON.stringify(id)}); return false; } catch (e) { return e.status === 404; }`;
const UPLOAD_GONE = (id) => `try { await (await import('/js/api.js')).api.estimate({ upload_id: ${JSON.stringify(id)}, timeframe: { mode: 'all' }, volume: { mode: 'all' }, engine: { key: 'rules' } }); return false; } catch (e) { return e.status === 404; }`;
const clickText = (sel, txt) => txt === 'Use a different chat' ? `const b = document.querySelector('.edit-file'); if (!b) return false; b.click(); return true;` : `const b = [...document.querySelectorAll(${JSON.stringify(sel)})].find((x) => x.textContent.trim().startsWith(${JSON.stringify(txt)}) && !x.disabled); if (!b) return false; b.click(); return true;`;
const mainText = `return document.querySelector('main').innerText;`;
const mainRaw = `return document.querySelector('main').textContent;`;             // the words as written (innerText follows the capital letters of the style sheet)
const stepBtn = (name) => `const b = [...document.querySelectorAll('.step-btn')].find((x) => x.textContent.includes(${JSON.stringify(name)}) && !x.disabled); if (!b) return false; b.click(); return true;`;
const toastText = `return document.getElementById('toast-host').innerText.trim();`;
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
const LEAVE = `window.dispatchEvent(new PageTransitionEvent('pagehide', { persisted: true })); return true;`;
const BACK = `window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })); return true;`;

const chrome = await launch();
try {
  // ---------- FRONT-01. Two files at once: the first is read, the others are not taken, and the (fake) server holds one upload
  {
    const p = await chrome.page();
    await p.goto(`${PAGE}?mock=1`); await p.sleep(400);
    const r = await p.eval(`${SLEEP}
      const S = (await import('/js/state.js')).S, M = await import('/js/mock.js');
      const text = (who) => ['[2024-03-11 09:02] ' + who + ': Hello there, can we talk about the plan tomorrow?', '[2024-03-11 09:05] Zed: Sure, I can do ten.', '[2024-03-11 09:06] ' + who + ': Good, thanks.'].join('\\n');
      const input = () => document.querySelector('.dropzone input[type=file]');
      const drop = (name) => { const dt = new DataTransfer(); dt.items.add(new File([text('Alpha')], name, { type: 'text/plain' })); input().files = dt.files; input().dispatchEvent(new Event('change')); };
      drop('first.txt');
      await sleep(50);
      const busy = { zone: document.querySelector('.dropzone')?.getAttribute('aria-disabled'), sample: [...document.querySelectorAll('button')].find((b) => b.textContent.includes('Try the sample chat'))?.disabled };
      drop('second.txt'); await sleep(30); drop('third.txt');
      const dt = new DataTransfer(); dt.items.add(new File(['x'], 'fourth.txt', { type: 'text/plain' }));
      document.querySelector('.dropzone').dispatchEvent(new DragEvent('drop', { dataTransfer: dt, cancelable: true, bubbles: true }));
      await sleep(120);
      const toast = document.getElementById('toast-host').innerText.trim(), said = document.getElementById('live').textContent;
      for (let i = 0; i < 40 && !S.upload; i++) await sleep(100);
      await sleep(900);
      return { name: S.upload && S.upload.filename, id: S.upload && S.upload.upload_id, held: M.heldUploads(), busy, toast, said, zone: document.querySelector('.dropzone') };`);
    ok(r.name === 'first.txt' && r.held.length === 1 && r.held[0] === r.id, 'two files: the first file is read, and the (fake) server holds exactly that one upload', r);
    ok(r.busy.zone === 'true' && r.busy.sample === true, 'two files: while a file is read, the drop box says it is not taking one (aria-disabled) and the sample button is off', r.busy);
    ok(r.toast === 'Still reading the first file. Add the next one when it is done.' && r.said === r.toast, 'two files: a file that comes while one is read gets one short plain note, on the screen and for a screen reader', r);
    ok(p.logs.length === 0, `two files: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  // the paste button and the sample button while a file is read; a file after the first answer is taken again
  {
    const p = await chrome.page();
    await p.goto(`${PAGE}?mock=1`); await p.sleep(400);
    const r = await p.eval(`${SLEEP}
      const S = (await import('/js/state.js')).S, M = await import('/js/mock.js');
      const input = () => document.querySelector('.dropzone input[type=file]');
      const drop = (name) => { const dt = new DataTransfer(); dt.items.add(new File(['[2024-03-11 09:02] A: Hi\\n[2024-03-11 09:03] B: Hello'], name, { type: 'text/plain' })); input().files = dt.files; input().dispatchEvent(new Event('change')); };
      document.querySelector('#tab-paste').click(); await sleep(50);
      document.querySelector('#tab-file').click(); await sleep(50);
      drop('one.txt'); await sleep(40);
      document.querySelector('#tab-paste').click(); await sleep(30);
      const ta = document.querySelector('textarea'); ta.value = 'Maya: Can you send it?\\nJonas: I will see.';
      [...document.querySelectorAll('button')].find((b) => b.textContent.trim() === 'Read this text').click();
      for (let i = 0; i < 40 && !S.upload; i++) await sleep(100);
      await sleep(900);
      return { name: S.upload && S.upload.filename, held: M.heldUploads(), id: S.upload && S.upload.upload_id };`);
    ok(r.name === 'one.txt' && r.held.length === 1 && r.held[0] === r.id, 'pasted text while a file is read: the file is kept, the paste is not taken, one upload on the (fake) server', r);
    await p.close();
  }
  // a file that could not be read does not block the next one, and two files in one drop do no harm
  {
    const p = await chrome.page();
    await p.goto(`${PAGE}?mock=1`); await p.sleep(400);
    const r = await p.eval(`${SLEEP}
      const S = (await import('/js/state.js')).S, M = await import('/js/mock.js');
      const input = () => document.querySelector('.dropzone input[type=file]');
      const mk = (n) => new File(['[2024-03-11 09:02] A: Hi there\\n[2024-03-11 09:03] B: Hello again'], n, { type: 'text/plain' });
      const drop = (...fs) => { const dt = new DataTransfer(); fs.forEach((f) => dt.items.add(f)); input().files = dt.files; input().dispatchEvent(new Event('change')); };
      drop(mk('bad.txt')); await sleep(700);
      const first = { err: /could not read that file/i.test(document.querySelector('main').innerText), upload: !!S.upload, held: M.heldUploads().length };
      drop(mk('good.txt')); for (let i = 0; i < 30 && !S.upload; i++) await sleep(100); await sleep(500);
      return { first, name: S.upload && S.upload.filename, held: M.heldUploads(), id: S.upload && S.upload.upload_id };`);
    ok(r.first.err && !r.first.upload && r.first.held === 0 && r.name === 'good.txt' && r.held.length === 1 && r.held[0] === r.id, 'after a file that could not be read, the next file is taken (the count of files being read came down), and one upload is held', r);
    const q = await chrome.page();
    await q.goto(`${PAGE}?mock=1`); await q.sleep(400);
    const m = await q.eval(`${SLEEP}
      const S = (await import('/js/state.js')).S, M = await import('/js/mock.js');
      const input = () => document.querySelector('.dropzone input[type=file]');
      const mk = (n) => new File(['[2024-03-11 09:02] A: Hi there\\n[2024-03-11 09:03] B: Hello again'], n, { type: 'text/plain' });
      const dt = new DataTransfer(); dt.items.add(mk('a.txt')); dt.items.add(mk('b.txt')); input().files = dt.files; input().dispatchEvent(new Event('change'));
      for (let i = 0; i < 30 && !S.upload; i++) await sleep(100); await sleep(700);
      return { name: S.upload && S.upload.filename, held: M.heldUploads().length, text: document.querySelector('main').innerText.slice(0, 300) };`);
    ok(m.held <= 1, 'two files in one drop: the fake server holds at most one upload', m);
    await p.close(); await q.close();
  }
  // pictures: the checked text comes back as an upload that already exists. It is taken (also while a file is read), and the fake server holds one upload
  {
    const p = await chrome.page();
    await p.goto(`${PAGE}?mock=1&ocrdemo=check`); await p.sleep(1500);
    const r = await p.eval(`${SLEEP}
      const S = (await import('/js/state.js')).S, M = await import('/js/mock.js');
      for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => /Looks right, continue/.test(b.textContent)); i++) await sleep(150);
      const go = [...document.querySelectorAll('button')].find((b) => /Looks right, continue/.test(b.textContent));
      if (!go) return { none: true, text: document.querySelector('main').innerText.slice(0, 200) };
      const right = document.querySelector('main input[type=text][placeholder="Name"]:not([value=""])') && [...document.querySelectorAll('main input[type=text][placeholder="Name"]')].find((i) => !i.value);
      if (right) { right.value = 'Jonas'; right.dispatchEvent(new Event('input', { bubbles: true })); right.dispatchEvent(new Event('change', { bubbles: true })); }
      const groups = new Map(); document.querySelectorAll('main input[type=radio]').forEach((i) => { if (!groups.has(i.name)) groups.set(i.name, []); groups.get(i.name).push(i); });
      groups.forEach((g) => { if (!g.some((i) => i.checked)) g.find((i) => i.value === 'left').click(); });          // a message with no side yet gets one
      await sleep(300);
      go.click();
      for (let i = 0; i < 60 && !S.upload; i++) await sleep(100); await sleep(600);
      return { from: S.upload && S.upload.from_pictures, id: S.upload && S.upload.upload_id, held: M.heldUploads() };`);
    ok(!r.none && r.from === true && r.held.length === 1 && r.held[0] === r.id, 'pictures: the checked text is taken as the chat, and the fake server holds one upload', r);
    ok(p.logs.length === 0, `pictures: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  // the safety net: an upload the page does not keep is let go of (a picture that was confirmed while a file was read arrives like this)
  {
    const p = await chrome.page();
    await p.goto(`${PAGE}?mock=1`); await p.sleep(400);
    const r = await p.eval(`const { api } = await import('/js/api.js'), F = await import('/js/forget.js'), M = await import('/js/mock.js'), S = (await import('/js/state.js')).S;
      const a = await api.demo(), b = await api.demo(), c = await api.demo();
      F.adoptUpload(a.upload_id); F.adoptUpload(b.upload_id); F.adoptUpload(c.upload_id);
      S.upload = b; const all = await F.keepOnly(F.idsOf().upload);
      return { all, held: M.heldUploads(), kept: b.upload_id };`);
    ok(r.all === true && r.held.length === 1 && r.held[0] === r.kept, 'upload set: three uploads were given to the page, one is kept, the other two are deleted on the (fake) server', r);
    await p.close();
  }
  // "Use a different chat" leaves nothing of this page on the (fake) server
  {
    const p = await chrome.page();
    await p.goto(`${PAGE}?mock=1`); await p.sleep(400);
    await p.eval(clickText('button', 'Try the sample chat')); await p.sleep(900);
    const first = (await p.eval(IDS)).uploadId;
    const r = await p.eval(`${SLEEP}
      const M = await import('/js/mock.js'), S = (await import('/js/state.js')).S;
      const before = M.heldUploads();
      document.querySelector('.edit-file').click(); await sleep(900);
      return { before, after: M.heldUploads(), hasUpload: !!S.upload };`);
    ok(r.before.length === 1 && r.before[0] === first && r.after.length === 0 && !r.hasUpload, '"Use a different chat" leaves the (fake) server with no upload of this page', r);
    await p.close();
  }

  // ---------- FRONT-04. A delete that did not work is never "deleted"; the page tries again
  for (const [label, extra] of [['the server says no (500)', '&faildelete=500&failcount=2'], ['the network is down', '&faildelete=net&failcount=2']]) {
    for (const how of ['Delete my upload', 'Start over']) {
      const p = await open(chrome, extra);
      const E = (b) => p.eval(b);
      const ids = await E(IDS);
      await E(clickText('header button', how)); await p.sleep(400);
      await E(clickText('dialog.dlg button', how === 'Start over' ? 'Start over' : 'Delete')); await p.sleep(1600);
      const toast = await E(toastText);
      ok(toast === WORDS.DELETE_FAILED_TOAST && !/was deleted|Started over|did not answer/.test(toast), `${how}, ${label}: the toast says PTB could not delete it (and that it forgets the chat within an hour), never that it was deleted`, toast);
      ok(!(await E(IDS)).hasUpload && !(await E(IDS)).hasResult && /Add your chat/.test(await E(`return document.querySelector('main h1').textContent`)), `${how}, ${label}: the page itself is clean and shows the Upload step`);
      ok(!await E(UPLOAD_GONE(ids.uploadId)) && !await E(JOB_GONE(ids.jobId)), `${how}, ${label}: (the fake server still holds them, and the page said so)`);
      await p.sleep(3800);
      ok(await E(UPLOAD_GONE(ids.uploadId)) && await E(JOB_GONE(ids.jobId)), `${how}, ${label}: about 3 seconds later the page asked again, and the fake server let go of the upload and the results`);
      ok(p.logs.length === 0, `${how}, ${label}: no errors in the page (${p.logs.join(' | ')})`);
      await p.close();
    }
  }
  {
    const p = await open(chrome);
    await p.eval(clickText('header button', 'Delete my upload')); await p.sleep(400);
    await p.eval(clickText('dialog.dlg button', 'Delete')); await p.sleep(1600);
    ok(await p.eval(toastText) === 'Your upload was deleted.', 'delete: when the server let go, the toast says it was deleted');
    await p.close();
  }
  {
    const p = await open(chrome, '&faildelete=500&failcount=2');                        // "Use a different chat" is told the same way
    const ids = await p.eval(IDS);
    await p.eval(clickText('.step-btn', 'Upload')); await p.sleep(500);
    await p.eval(clickText('button', 'Use a different chat')); await p.sleep(400);
    await p.eval(clickText('dialog.dlg button', 'Replace them')); await p.sleep(1600);                          // with results to lose it asks "This replaces your results" first
    ok(await p.eval(toastText) === WORDS.DELETE_FAILED_TOAST, '"Use a different chat" when the server says no: the same toast');
    await p.sleep(3800);
    ok(await p.eval(UPLOAD_GONE(ids.uploadId)) && await p.eval(JOB_GONE(ids.jobId)), '"Use a different chat": and the page asks again until the server lets go');
    await p.close();
  }

  // ---------- D5. Going to another site while the AI reads stops the run; coming Back says so and asks nothing about the dead run
  {
    const p = await open(chrome, '&dur=30', {}, GO('claude'));                          // quick results on screen, the AI still reads
    const E = (b) => p.eval(b);
    const ids = await E(IDS);
    ok(ids.running && ids.hasResult && ids.jobId, 'leave: quick results are on screen and the AI is still reading', ids);
    await E(LEAVE); await p.sleep(700);
    ok(await E(JOB_GONE(ids.jobId)), 'leave: going to another site stops the run on the (fake) server');
    ok(!await E(UPLOAD_GONE(ids.uploadId)), 'leave: the upload stays for a Back');
    await E(BACK); await p.sleep(500);
    await E(`document.querySelector('.area-bar [data-area=results]').click(); return 1;`); await p.sleep(500);          // the run stays on its progress page; the results are opened from the menu
    const t = await E(mainText);
    ok(t.includes(WORDS.LEAVE_NOTE) && /Run again with the AI/.test(t) && !/We could not finish|That run is gone|The AI could not finish|You stopped the AI/.test(t), 'leave: coming Back shows the note (the run was stopped when you left the page), and a button to run it again, and no error', t.slice(0, 400));
    ok(await E(`return document.querySelectorAll('article.flag').length`) > 0, 'leave: the quick results are still there');
    await p.sleep(4500);                                                                // the page must not ask about the dead run: it would fail three times and say so
    const later = await E(mainText), ids2 = await E(IDS);
    ok(later.includes(WORDS.LEAVE_NOTE) && !/could not finish|That run is gone/.test(later) && !ids2.running && !ids2.jobId && ids2.note === 'left', 'leave: and 4 seconds later it still says the same (nothing asks the server about the dead run)', ids2);
    ok(await E(`return !document.querySelector('.live-banner')`), 'leave: and the banner "The AI is still reading" is gone');
    await E(clickText('button', 'Run again with the AI')); await p.sleep(500);
    ok(/Check and run/.test(await E(`return document.querySelector('main h1').textContent`)), 'leave: "Run again with the AI" goes to the Review step');
    ok(p.logs.length === 0, `leave: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  {
    const p = await open(chrome, '&dur=30&partial=0', {}, GO('claude', 'review'));      // no quick results: the progress page
    const E = (b) => p.eval(b);
    await E(`[...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click(); return true;`); await p.sleep(900);
    const ids = await E(IDS);
    ok(ids.running && !ids.hasResult && /Reading the chat|Reading your chat/.test(await E(mainText)), 'leave (progress page): the AI reads and there are no results yet', ids);
    await E(LEAVE); await p.sleep(700);
    ok(await E(JOB_GONE(ids.jobId)), 'leave (progress page): the run is stopped on the (fake) server');
    await E(BACK); await p.sleep(500);
    const t = await E(mainText), h1 = await E(`return document.querySelector('main h1').textContent`);
    ok(/Check and run/.test(h1) && t.includes(WORDS.LEAVE_NOTE) && !/We could not finish|That run is gone/.test(t), 'leave (progress page): coming Back shows the Review step with the note, and no error screen', { h1, t: t.slice(0, 300) });
    await p.sleep(4500);
    const t2 = await E(mainText);
    ok(t2.includes(WORDS.LEAVE_NOTE) && !/We could not finish|That run is gone/.test(t2) && !(await E(IDS)).running, 'leave (progress page): 4 seconds later the same (the page does not ask about the dead run)');
    await E(`[...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click(); return true;`); await p.sleep(900);
    const again = await E(IDS);
    ok(again.running && again.jobId && again.jobId !== ids.jobId && !again.left && !(await E(mainText)).includes(WORDS.LEAVE_NOTE), 'leave (progress page): the person can run it again, and the note is gone', again);
    ok(p.logs.length === 0, `leave (progress page): no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  {
    const p = await open(chrome);                                                       // finished results are kept for a Back
    const E = (b) => p.eval(b);
    const ids = await E(IDS);
    await E(LEAVE); await p.sleep(700);
    ok(!await E(JOB_GONE(ids.jobId)) && !await E(UPLOAD_GONE(ids.uploadId)), 'leave (finished): the results and the upload are kept for a Back');
    await E(BACK); await p.sleep(400);
    ok(!(await E(mainText)).includes(WORDS.LEAVE_NOTE) && await E(`return document.querySelectorAll('article.flag').length`) > 0, 'leave (finished): coming Back shows the results as they were, with no note');
    await p.close();
  }

  // ---------- FRONT-02. The AI finished: a finding that a check moved to a later level "moved", it was not "removed"
  {
    const p = await open(chrome, '&dur=8', {}, GO('claude'));
    const E = (b) => p.eval(b);
    await E(`${SLEEP} for (let i = 0; i < 100; i++) { const S = (await import('/js/state.js')).S; if (!S.running) break; await sleep(300); } await sleep(500); return true;`);
    const note = await E(`const S = (await import('/js/state.js')).S; return S.change ? S.change.text : ''`);          // the note on the page is not shown any more; the sentence is in S.change
    ok(/1 pattern moved to a higher level\. Move the meter to see it\./.test(note) && !/removed/.test(note), 'AI finished: the note says a pattern moved to a higher level (the check made it weaker), and never "removed"', note);
    await p.close();
  }

  // ---------- the first Tab reaches "Skip to content"
  {
    const p = await chrome.page();
    await p.goto(`${PAGE}?mock=1`); await p.sleep(500);
    ok(await p.eval(`return document.activeElement === document.body || document.activeElement === document.documentElement`), 'first Tab: nothing has the focus when the page starts (the title does not take it)', await p.eval(`return document.activeElement.tagName`));
    await p.key('Tab');
    ok(await p.eval(`return document.activeElement.textContent.trim()`) === 'Skip to content', 'first Tab: goes to "Skip to content"');
    await p.key('Enter'); await p.sleep(200);
    ok(await p.eval(`return document.activeElement.id`) === 'main', 'first Tab: and the skip link takes the focus to the main part');
    await p.close();
    const q = await open(chrome, '', {}, GO('rules', 'review'));
    ok(await q.eval(`return document.activeElement.id`) === 'step-title', 'later steps: the title still takes the focus when the person moves on');
    const was = await q.eval(`return { h1: document.querySelector('main h1').textContent, hash: location.hash }`);
    await q.eval(`document.querySelector('.skip').focus(); return true;`); await q.key('Enter'); await q.sleep(300);
    const now = await q.eval(`return { h1: document.querySelector('main h1').textContent, hash: location.hash, active: document.activeElement.id }`);
    ok(now.h1 === was.h1 && now.hash === was.hash && now.active === 'main', '"Skip to content" on a later step keeps the step and the address, and takes the focus to the main part (it used to put #main in the bar and show the Upload step)', { was, now });
    await q.close();
  }

  // ---------- the words on the screen
  {
    const p = await chrome.page();
    await p.goto(`${PAGE}?mock=1`); await p.sleep(500);
    const E = (b) => p.eval(b);
    ok((await E(mainText)).includes('Nothing leaves this computer unless you pick a cloud engine and tick the box.') && !/The file stays on this computer/.test(await E(mainText)), 'upload: the line under the drop box is hedged (unless you pick a cloud engine and tick the box)');
    await E(clickText('button', 'Try the sample chat')); await p.sleep(900);
    await E(`location.hash = '#engine'; return 1;`); await p.sleep(400);
    let t = await E(mainText);
    ok(!/Anthropic API key/i.test(t) && !(await E(`return [...document.querySelectorAll('button')].some((b) => /Anthropic API key/.test(b.textContent))`)), 'engine: no link and no line about an Anthropic API key when there is none');
    ok(await E(`return [...document.querySelectorAll('input[name=eng]')].map((i) => i.value).sort().join()`) === 'anthropic,claude_cli,ollama,openai,rules', 'engine: the cards are Word rules, Claude, the Felixa PTB engine, Anthropic and OpenAI (the two key cards are always listed)');
    {
      const k = await chrome.page();                                                            // with a key, the card is there, with the agreed tick
      await k.goto(`${PAGE}?mock=1&apikey=1`); await k.sleep(500);
      await k.eval(clickText('button', 'Try the sample chat')); await k.sleep(900);
      await k.eval(`location.hash = '#engine'; return 1;`); await k.sleep(400);
      ok(await k.eval(`return [...document.querySelectorAll('input[name=eng]')].map((i) => i.value).sort().join()`) === 'anthropic,claude_cli,ollama,openai,rules', 'engine: with a key the Anthropic API card is ready');
      await k.close();
    }
    await E(`document.querySelector('input[name=eng][value=claude_cli]').click();`); await p.sleep(300);
    t = await E(mainText);
    ok(await E(`return document.querySelector('.consent span').textContent`) === WORDS.TICK_CLAUDE, 'engine: the tick for Claude is the agreed sentence, letter for letter');
    ok(!/claude command/.test(t) && !/Claude app/.test(t), 'engine: one name for the command ("the Claude command"), no "claude command" and no "Claude app"');
    ok(await E(`return document.querySelector('.consent span').textContent`) !== WORDS.TICK_ANTHROPIC && WORDS.TICK_CLAUDE.startsWith('My chat text and any question I type go to Anthropic through my Claude login.'), 'engine: the Claude tick says "through my Claude login"');
    await E(`document.querySelector('.consent input[type=checkbox]').click();`); await p.sleep(200);
    await E(`location.hash = '#focus'; return 1;`); await p.sleep(400);
    t = await E(mainText);                                                                  // the Focus step
    ok(t.includes(WORDS.FOCUS_HINT_AI) && !/closest categories on this computer/.test(t) && !/also go to the AI engine/.test(t), 'focus (Claude): the hint says that the words typed here MAY go to the AI engine, and that a question with I, me or my often stays on this computer');
    ok(/Felixa checks \d+ flags? here/.test(t) && !/Felixa checks \d+ patterns? here/.test(t), 'focus: "Felixa checks N flags here" (it counts flags)');
    await E(stepBtn('Engine')); await p.sleep(300);
    await E(`document.querySelector('input[name=eng][value=rules]').click();`); await p.sleep(300);
    await E(stepBtn('Focus')); await p.sleep(300);
    ok((await E(mainText)).includes('Felixa matches your words to the closest categories on this computer.') && !/go to the AI engine/.test(await E(mainText)), 'focus (Word rules): the hint keeps "on this computer"');
    await E(stepBtn('Engine')); await p.sleep(300);
    await E(`document.querySelector('input[name=eng][value=claude_cli]').click();`); await p.sleep(300);
    await E(`document.querySelector('.consent input[type=checkbox]').click();`); await p.sleep(200);
    await E(stepBtn('Review')); await p.sleep(400);
    t = await E(mainText);
    ok(!t.includes('Before you run') && !/set aside and not read|not read\b/.test(t.replace(/not read by Felixa/g, '')), 'review: no "Before you run" note (the danger sentence is in About; owner request 2026-11-09)', t.slice(-300));
    await E(`document.getElementById('btn-help').click();`); await p.sleep(300);
    const help = await E(`return document.getElementById('help-drawer').innerText`);
    ok(help.includes(WORDS.DANGER_NOTE) && /How strong is this flag\?/.test(help) && !/How strong is this pattern\?/.test(help) && /may still be here, but a run that was going on is stopped/.test(help), 'help: the danger note, the strength of a flag, and what going to another site does', help.slice(0, 200));
    await E(`document.querySelector('#help-drawer .btn-icon')?.click();`);
    await p.close();
  }
  {
    const p = await open(chrome);                                                             // results with Word rules
    const E = (b) => p.eval(b);
    const t = await E(mainRaw);
    ok(/How strong is each flag\? 1 is Low and 5 is Very high\./.test(t) && /What this flag looks like/.test(t) && /How strong is this flag\?/.test(t), 'results: flags are flags (the strength of a flag, what a flag looks like)');
    ok(!/How strong is each pattern|What this pattern looks like|How strong is this pattern/.test(t), 'results: no "pattern" where the page means a flag');
    await E(`document.querySelector('.chat-launcher').click();`); await p.sleep(400);
    const tick = await E(`return document.querySelector('.chat-consent span')?.textContent || ''`);
    ok(tick === WORDS.CHAT_TICK_SERVER(true), 'Ask Felixa: the tick is the server\'s sentence, letter for letter (wave 3, CO-03)', tick);
    await p.close();
  }

  // ---------- the printed report: a sentence that tells the reader to use a control is hidden on paper
  {
    const p = await open(chrome);
    const E = (b) => p.eval(b);
    const SCAN = `const hits = [], seen = []; const walker = document.createTreeWalker(document.querySelector('main'), NodeFilter.SHOW_TEXT); let n;
      while ((n = walker.nextNode())) { const t = n.textContent; if (/Move the meter|Pick one|Turn on|Try clearing|meter up/.test(t)) { const hid = !!n.parentElement.closest('.no-print'); seen.push([t.trim().slice(0, 40), hid]); if (!hid) hits.push(t.trim().slice(0, 60)); } }
      return { hits, seen };`;
    for (let lv = 1; lv <= 4; lv++) {
      await E(`const s = document.querySelector('[role=slider]'); s.focus(); return true;`);
      await p.key('Home'); for (let i = 1; i < lv; i++) await p.key('ArrowRight'); await p.sleep(300);
      const r = await E(SCAN);
      ok(r.hits.length === 0 && r.seen.some(([t]) => /Pick one to filter/.test(t)), `print, Level ${lv}: every sentence that tells the reader to use a control is inside a part that print.css hides (${r.seen.length} found)`, r);
    }
    await E(`const s = document.querySelector('[role=slider]'); s.focus(); return true;`); await p.key('Home'); await p.sleep(300);
    // the text of the server may tell the reader to move the meter (the big picture does at Level 1): on paper that sentence is not there
    await E(`const S = (await import('/js/state.js')).S; const b = S.result.big_pictures['2']; b.paragraph = b.paragraph + ' Move the meter up to see weaker signs.'; return true;`);
    await E(`document.querySelector('[role=slider]').focus(); return true;`); await p.key('ArrowRight'); await p.sleep(300);
    const para = await E(`const el = document.querySelector('.bp-text'); const hid = [...el.querySelectorAll('.no-print')].map((x) => x.textContent.trim()); return { hid, shown: el.textContent.replace(hid.join(' '), '').trim() };`);
    ok(para.hid.join() === 'Move the meter up to see weaker signs.' && !/Move the meter/.test(para.shown), 'print: the sentence of the server that says "Move the meter up" is hidden on paper, the rest of the paragraph is not', para);
    await E(`const s = document.querySelector('[role=slider]'); s.focus(); return true;`); await p.key('Home'); await p.sleep(300);
    const facts = await E(`return [...document.querySelectorAll('.ans p.small.muted')].map((e) => e.innerText.replace(/\\s+/g, ' ').trim())`);
    ok(facts.some((t) => /^\d+ flags? shows? at a higher level\./.test(t) || /^\d+ more shows? at a higher level\./.test(t)) || facts.length === 0, 'print, Level 1: the note under an answer states a fact ("N flags show at a higher level.")', facts);
    await p.close();
  }
} finally {
  await chrome.close();
}
console.log(bad ? `${bad} of ${count} checks failed` : `ok: ${count} page checks passed`);
process.exit(bad ? 1 : 0);
