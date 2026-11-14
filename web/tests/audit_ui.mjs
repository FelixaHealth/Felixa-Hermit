// Tries the fixes after the audit in a real Chrome window (headless), with the fake backend (?mock=1): letting go of the run and the upload, a lost upload, a reload on #results,
// the words (the line under a message, the names, the Context step, the Upload step), the name on the reviews, the heading levels, the banner while the AI reads, and the phone layout of the review queue.
// It needs only a static server for the web folder, for example:  cd web && python3 -m http.server 8798     (or the PTB server: it serves the folder too)
// Run: node web/tests/audit_ui.mjs      (PTB_UI_URL sets the page, default http://127.0.0.1:8798/index.html; PTB_CHROME sets Chrome; PTB_UI_VERBOSE=1 lists every check)
// The same fixes are tried against a real server by tests/audit_live.mjs. When Chrome or the page is not there this says so and ends quietly: check.mjs does not need it.
import { findChrome, launch } from './browser.mjs';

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
  for (let i = 0; i < 80; i++) { await sleep(300); document.querySelector('[data-open-quick]')?.click(); if (document.querySelector('article.flag')) break; }          // the run stays on its progress page; the quick results are opened from it
  await sleep(500);
  document.querySelectorAll('.rtab-panel').forEach((q) => { q.hidden = false; });          // all the parts of the results at once (they are sub tabs on the page)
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
const IDS = `const S = (await import('/js/state.js')).S; return { jobId: S.jobId, uploadId: S.upload && S.upload.upload_id, hasUpload: !!S.upload, hasResult: !!S.result, running: S.running, chat: S.chat.messages.filter((m) => !m.local).length };`;
// is the run, or the upload, still on the (fake) server? The page asks the way it always does.
const JOB_GONE = (id) => `try { await (await import('/js/api.js')).api.job(${JSON.stringify(id)}); return false; } catch (e) { return e.status === 404; }`;
const UPLOAD_GONE = (id) => `try { await (await import('/js/api.js')).api.estimate({ upload_id: ${JSON.stringify(id)}, timeframe: { mode: 'all' }, volume: { mode: 'all' }, engine: { key: 'rules' } }); return false; } catch (e) { return e.status === 404; }`;
const clickText = (sel, txt) => txt === 'Run again' ? `location.hash = '#review'; return true;` : txt === 'Use a different chat' ? `const b = document.querySelector('.edit-file'); if (!b) return false; b.click(); return true;` : `const b = [...document.querySelectorAll(${JSON.stringify(sel)})].find((x) => x.textContent.trim().startsWith(${JSON.stringify(txt)}) && !x.disabled); if (!b) return false; b.click(); return true;`;
const dialogText = `const d = document.querySelector('dialog.dlg'); return d ? d.textContent : '';`;
// Ask Felixa (the fake one) about the results, so there is a conversation to be forgotten. Returns the number of answers.
const ASK = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms)); const S = (await import('/js/state.js')).S;
  if (document.querySelector('.chat-panel')?.hidden) { document.querySelector('.chat-launcher')?.click(); await sleep(300); }
  const simple = [...document.querySelectorAll('.chat-status button')].find((b) => /simple answers/i.test(b.textContent)); if (simple) { simple.click(); await sleep(200); }
  const t = document.querySelector('.chat-input'); t.value = 'Explain my results'; t.dispatchEvent(new Event('input')); document.querySelector('.chat-form').requestSubmit();
  for (let i = 0; i < 40 && (S.chat.messages.filter((m) => !m.local).length < 2 || document.querySelector('.chat-log .msg.typing')); i++) await sleep(150);
  return S.chat.messages.filter((m) => !m.local).length;`;
const SPY_CHAT = `if (!window.__chatBodies) { window.__chatBodies = []; const f = window.fetch.bind(window); window.fetch = (u, i) => f(u, i); } return true;`;

const chrome = await launch();
try {
  // ---------- 1. Delete my upload, Start over and Use a different chat let go of the finished results too
  for (const how of ['delete', 'start-over', 'different']) {
    const p = await open(chrome);
    const E = (b) => p.eval(b);
    const ids = await E(IDS);
    ok(ids.jobId && ids.uploadId && ids.hasResult, `${how}: the results are on the page`, ids);
    ok(!await E(JOB_GONE(ids.jobId)) && !await E(UPLOAD_GONE(ids.uploadId)), `${how}: before, the (fake) server holds the run and the upload`);
    ok(await E(ASK) >= 2, `${how}: Ask Felixa has answered about the results`);
    await E(`document.querySelector('.chat-panel .btn-icon[aria-label="Close chat"]')?.click();`);
    if (how === 'delete') {
      await E(clickText('header button', 'Delete my upload')); await p.sleep(400);
      ok(/The chat and any results are deleted right away\./.test(await E(dialogText)), `${how}: the dialog promises that the chat and any results are deleted right away`);
      await E(clickText('dialog.dlg button', 'Delete'));
    }
    if (how === 'start-over') {
      await E(clickText('header button', 'Start over')); await p.sleep(400);
      ok(/the upload and any results are forgotten\./.test(await E(dialogText)), `${how}: the dialog promises that the upload and any results are forgotten`);
      await E(clickText('dialog.dlg button', 'Start over'));
    }
    if (how === 'different') {
      await E(clickText('.step-btn', 'Upload')); await p.sleep(500);
      ok(await E(clickText('button', 'Use a different chat')), `${how}: the Upload step has the link`);
      await p.sleep(400);
      ok(await E(clickText('dialog.dlg button', 'Replace them')), `${how}: with results to lose it asks "This replaces your results" first (free navigation, 2026-11-03)`);
    }
    await p.sleep(900);
    ok(await E(JOB_GONE(ids.jobId)), `${how}: the finished run is gone from the (fake) server (404)`);
    ok(await E(UPLOAD_GONE(ids.uploadId)), `${how}: the upload is gone from the (fake) server (404)`);
    const after = await E(IDS);
    ok(!after.jobId && !after.hasUpload && !after.hasResult && !after.running && after.chat === 0, `${how}: the page holds no run, upload, results or talk about them any more`, after);
    ok(await E(`return !/flag|pattern/i.test(document.querySelector('.chat-log')?.innerText.replace(/Add a chat first[^]*/, '') || '')`), `${how}: the Ask Felixa panel shows nothing from the deleted results`);
    ok(p.logs.length === 0, `${how}: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  // a dialog never promises more than it does: reviews the person chose to keep stay, and the dialog says so
  {
    const p = await open(chrome);
    await p.eval(`const c = document.querySelector('article.flag'); c.querySelector('.rv-open-btn').click(); await new Promise((r) => setTimeout(r, 300)); c.querySelector('.rv-v[data-v="right"] input').click(); c.querySelector('.rv-chip').click();
      c.querySelector('.rv-consent input[type=checkbox]').click(); [...c.querySelectorAll('.rv-actions .btn')].find((b) => b.textContent.includes('Save')).click(); await new Promise((r) => setTimeout(r, 1200)); localStorage.removeItem('ptb-reviewer'); return true;`);
    await p.eval(clickText('header button', 'Delete my upload')); await p.sleep(400);
    const t = await p.eval(dialogText);
    ok(/Reviews you chose to keep stay on this computer\./.test(t), 'dialog: with reviews kept on this computer, the promise says they stay', t);
    await p.eval(clickText('dialog.dlg button', 'Cancel')); await p.sleep(300);
    await p.eval(clickText('header button', 'Start over')); await p.sleep(400);
    ok(/Reviews you chose to keep stay on this computer\./.test(await p.eval(dialogText)), 'dialog: Start over says it too');
    await p.close();
  }
  {
    const p = await open(chrome);
    await p.eval(clickText('header button', 'Delete my upload')); await p.sleep(400);
    ok(!/Reviews you chose to keep/.test(await p.eval(dialogText)), 'dialog: with no kept reviews it does not mention them');
    await p.close();
  }

  // a file dropped beside the drop box is ignored: it would open in the tab and take the chat and the results away with it
  {
    const p = await open(chrome);
    const r = await p.eval(`const f = (type, target) => { const dt = new DataTransfer(); dt.items.add(new File(['x'], 'chat.txt', { type: 'text/plain' })); const ev = new DragEvent(type, { dataTransfer: dt, cancelable: true, bubbles: true }); target.dispatchEvent(ev); return ev.defaultPrevented; };
      const text = new DragEvent('drop', { dataTransfer: new DataTransfer(), cancelable: true, bubbles: true }); document.body.dispatchEvent(text);
      return { dragover: f('dragover', document.querySelector('.panel')), drop: f('drop', document.body), textDropLeftAlone: !text.defaultPrevented };`);
    ok(r.dragover && r.drop && r.textDropLeftAlone, 'drop: a file dropped beside the drop box is ignored (it would take the page away), and other drops are left alone', r);
    await p.close();
  }

  // ---------- 2. Run again keeps the run before as an earlier result; Cancel and go back lets go of a run that goes on
  {
    const p = await open(chrome);
    const E = (b) => p.eval(b);
    const first = await E(IDS);
    await E(clickText('button', 'Run again')); await p.sleep(500);
    await E(`[...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click(); for (let i = 0; i < 60 && !document.querySelector('article.flag'); i++) await new Promise((x) => setTimeout(x, 300)); return true;`);
    await p.sleep(600);
    const second = await E(IDS);
    ok(second.jobId && second.jobId !== first.jobId && !await E(JOB_GONE(second.jobId)), 'run again: the new run is on the server');
    ok(!await E(JOB_GONE(first.jobId)) && (await E(`const S = (await import('/js/state.js')).S; return S.kept.map((k) => k.jobId);`)).join() === first.jobId, 'run again: the run before is not let go of: it is an earlier result of the chat (free navigation, 2026-11-03), still on the server');
    ok(!await E(UPLOAD_GONE(first.uploadId)), 'run again: the upload stays (the person did not delete it)');
    await p.close();
  }
  {
    const p = await open(chrome, '&dur=30', {}, GO('claude', 'review'));                  // an AI run that takes 30 seconds in the fake server
    const E = (b) => p.eval(b);
    await E(`[...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click(); return true;`);
    await p.sleep(700);
    const ids = await E(IDS);
    ok(ids.jobId && ids.running, 'stop: the run has started', ids);
    await E(clickText('button', 'Cancel and go back')); await p.sleep(700);
    ok(await E(JOB_GONE(ids.jobId)) && !(await E(IDS)).running && /Check and run/.test(await E(`return document.querySelector('main h1').textContent`)), 'stop: "Cancel and go back" stops the run on the server and shows the Review step');
    await p.close();
  }

  // ---------- 3. A lost upload: "Add the chat again", and nothing that cannot work
  {
    const p = await open(chrome, '', {}, GO('rules', 'review'));
    const E = (b) => p.eval(b);
    const ids = await E(IDS);
    await E(`await (await import('/js/api.js')).api.deleteUpload(${JSON.stringify(ids.uploadId)}); return true;`);       // deleted behind the page (it timed out, or PTB started again)
    await E(`[...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click(); return true;`);
    await p.sleep(1200);
    const btns = await E(`return [...document.querySelectorAll('main .export-row button')].map((b) => b.textContent.trim());`);
    ok(/Your upload is gone/.test(await E(`return document.querySelector('main').innerText`)) && btns.join() === 'Add the chat again', 'lost upload: the page says it is gone and offers only "Add the chat again" (no "Try again" and no "Back to review")', btns);
    await E(clickText('main .export-row button', 'Add the chat again')); await p.sleep(700);
    const now = await E(`const S = (await import('/js/state.js')).S; return { upload: !!S.upload, running: S.running, h1: document.querySelector('main h1').textContent, found: /Here is what we found/.test(document.querySelector('main').innerText), hash: location.hash };`);
    ok(!now.upload && !now.running && now.h1 === 'Add your chat' && !now.found && now.hash === '#upload', 'lost upload: the dead upload is cleared from the page and the Upload step asks for the chat again', now);
    ok(await E(`return !!document.querySelector('.dropzone')`), 'lost upload: the drop box is there again');
    await p.close();
  }
  {
    const p = await open(chrome, '', {}, GO('rules', 'review'));              // a run that goes wrong in the middle: Back to review really goes back
    const E = (b) => p.eval(b);
    await E(`[...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click(); await new Promise((x) => setTimeout(x, 400)); const S = (await import('/js/state.js')).S; await (await import('/js/api.js')).api.cancelJob(S.jobId); return true;`);
    for (let i = 0; i < 40 && !/We could not finish/.test(await E(`return document.querySelector('main h1').textContent`)); i++) await p.sleep(400);
    const btns = await E(`return [...document.querySelectorAll('main .export-row button')].map((b) => b.textContent.trim());`);
    ok(btns.join() === 'Try again,Back to review', 'run error: a run that is gone offers Try again and Back to review', btns);
    await E(clickText('main .export-row button', 'Back to review')); await p.sleep(600);
    const now = await E(`const S = (await import('/js/state.js')).S; return { h1: document.querySelector('main h1').textContent, running: S.running, hash: location.hash };`);
    ok(now.h1 === 'Check and run' && !now.running && now.hash === '#review', 'run error: "Back to review" shows the Review step (it used to show the same error again)', now);
    await p.close();
  }

  // ---------- 4. A reload keeps neither the chat nor the results: the address is taken out of the bar and the Upload step says so once
  for (const hash of ['results', 'review', 'engine']) {
    const p = await chrome.page();
    await p.goto(`${PAGE}?mock=1#${hash}`);
    await p.sleep(500);
    const now = await p.eval(`return { h1: document.querySelector('main h1').textContent, hash: location.hash, note: /Your chat and results are not kept after a reload\\. Please add the chat again\\./.test(document.querySelector('main').innerText), title: document.title };`);
    ok(now.h1 !== 'Add your chat' && now.hash === `#${hash}` && !now.note, `reload on #${hash}: every step opens at any time, so the same step is shown and the address stays`, now);
    await p.eval(`document.querySelector('#stepper .step[data-id="upload"] button').click(); return 1;`); await p.sleep(400);
    ok(await p.eval(`return !/not kept after a reload/.test(document.querySelector('main').innerText);`), `reload on #${hash}: the Upload step has no note about a reload (the strip under the header says it)`);
    await p.close();
  }
  for (const hash of ['', '#upload']) {
    const p = await chrome.page();
    await p.goto(`${PAGE}?mock=1${hash}`); await p.sleep(500);
    ok(await p.eval(`return document.querySelector('main h1').textContent === 'Add your chat' && !/not kept after a reload/.test(document.querySelector('main').innerText)`), `first visit${hash ? ` on ${hash}` : ''}: no word about a reload`);
    await p.close();
  }
  {
    const p = await open(chrome);                                              // popstate to an address that cannot be shown (the results were deleted): the bar says #upload
    await p.eval(clickText('header button', 'Start over')); await p.sleep(400); await p.eval(clickText('dialog.dlg button', 'Start over')); await p.sleep(900);
    await p.eval(`history.back();`); await p.sleep(500);
    const now = await p.eval(`return { h1: document.querySelector('main h1').textContent, hash: location.hash };`);
    ok(now.h1 === 'Results' && now.hash === '#results', 'back after Start over: Results opens (every step opens at any time) and says there are no results yet', now);
    await p.close();
  }

  // ---------- 5. The words
  {
    const p = await open(chrome);
    const E = (b) => p.eval(b);
    await E(`document.querySelectorAll('article.flag details.evidence').forEach((d) => { d.open = true; });`);
    const ev = await E(`return [...document.querySelectorAll('article.flag .ev .cue')].map((c) => c.textContent);`);
    ok(ev.length > 0 && ev.every((t) => /^(What this kind of wording looks like: .+|This message is part of the pattern\.)$/.test(t)) && !/Words that stood out/.test(await E(`return document.body.innerText`)), 'results: the line under a message says "What this kind of wording looks like", never "Words that stood out"', ev.slice(0, 3));
    const eng = await E(`return [...document.querySelectorAll('.summary-strip .stat')].find((s) => /Engine/.test(s.textContent)).textContent`);
    ok(/Word rules \(no AI\)/.test(eng) && !/Rules only/.test(await E(`return document.body.innerText`)), 'results: the Engine tile has the name of the card, "Word rules (no AI)"', eng);
    ok(!/chat type/i.test(await E(`return document.body.innerText`)) && /Only what fits the context I picked/.test(await E(`return document.body.innerText`)), 'results: the filter says "context", the name of the step');
    ok(await E(`return !/\\blevel \\d \\(/i.test(document.body.innerText)`), 'results: the 1 to 5 strength is never called a level in the answers to "What you asked"');
    ok(p.logs.length === 0, `results: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  {
    const p = await open(chrome, '&empty=1');                                  // no flag at all: the page does not leave the reason out
    const t = await p.eval(`return document.querySelector('main').innerText;`);
    ok(/Not detected in what was read\./.test(t) && /Word rules \(no AI\) read English wording\. A chat in another language can show nothing\./.test(t) && /That does not mean nothing is wrong\./.test(t), 'results: with no flag, the empty state says the word rules read English wording (and that this never means all is fine)');
    await p.close();
  }
  {
    const p = await chrome.page();
    await p.goto(`${PAGE}?mock=1`); await p.sleep(500);
    const t = await p.eval(`return document.querySelector('main').innerText;`);
    ok(!/read English wording/.test(t) && !/Felixa PTB detects Behavioural Patterns/.test(t), 'upload: no welcome banner (owner request 2026-11-09) and no language note');
    ok(/A made-up work chat\./.test(t) && !/\b40 messages\b/.test(t), 'upload: the sample button does not name a number of messages (the sample has 39)');
    await p.close();
  }
  {
    const p = await open(chrome, '', {}, GO('rules', 'review'));
    const E = (b) => p.eval(b);
    await E(`[...document.querySelectorAll('.step-btn')].find((b) => b.textContent.includes('Context')).click(); await new Promise((r) => setTimeout(r, 300)); [...document.querySelectorAll('input[name="ctx"]')].find((r) => r.value === 'workplace').click(); await new Promise((r) => setTimeout(r, 300)); return true;`);
    const t = await E(`return document.querySelector('main').innerText`);
    ok(/The context changes what is listed first\. It also sets how much banter Felixa lets pass when it reads escalation\./.test(t) && /Areas are notes in your results\. They do not change what Felixa finds\./.test(t) && !/This helps Felixa/.test(t), 'context: the step says what a context and its areas really do', t.slice(0, 300));
    ok(await E(`const h = document.getElementById('areas-h'); return !!h && document.querySelector('.chips[aria-describedby="areas-h"]') !== null`), 'context: the note is tied to the areas for a screen reader');
    const eng = await E(`[...document.querySelectorAll('.step-btn')].find((b) => b.textContent.includes('Engine')).click(); await new Promise((r) => setTimeout(r, 300)); return document.querySelector('main').innerText;`);
    ok(!/Rules only/.test(eng) && !/The engine is what reads your chat/.test(eng), 'engine: no lead line (owner request) and no "Rules only" name', eng.slice(0, 200));
    await p.close();
  }

  // ---------- 6. The name on the reviews is not written to the browser before the tick
  {
    const p = await open(chrome);
    const E = (b) => p.eval(b);
    await E(`localStorage.removeItem('ptb-reviewer'); const c = document.querySelector('article.flag'); c.querySelector('.rv-open-btn').click(); await new Promise((r) => setTimeout(r, 300));
      c.querySelector('.rv-v[data-v="right"] input').click(); c.querySelector('.rv-chip').click(); const n = c.querySelector('.rv-name'); n.value = 'Private Person'; n.dispatchEvent(new Event('input')); n.dispatchEvent(new Event('change')); return true;`);
    ok(await E(`return localStorage.getItem('ptb-reviewer') === null`), 'name: typed, but the keep box is not ticked: nothing is written to this browser');
    await E(`document.querySelector('article.flag .rv-consent input[type=checkbox]').click(); return true;`);
    ok(await E(`return localStorage.getItem('ptb-reviewer') === 'Private Person'`), 'name: once the person ticks the keep box, the name is remembered');
    await E(`document.querySelector('article.flag .rv-consent input[type=checkbox]').click(); return true;`);
    ok(await E(`return localStorage.getItem('ptb-reviewer') === null`), 'name: and when the tick is taken away, the name is forgotten again');
    await E(`[...document.querySelectorAll('article.flag .rv-actions .btn')].find((b) => b.textContent.includes('Save')).click(); await new Promise((r) => setTimeout(r, 800)); return true;`);
    ok(await E(`return localStorage.getItem('ptb-reviewer') === null`), 'name: saved without the tick: still nothing is written to this browser');
    await E(`localStorage.removeItem('ptb-reviewer'); return true;`);
    ok(p.logs.length === 0, `name: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  // ---------- 7. The review words say strength, and the headings never skip a level
  {
    const p = await open(chrome);
    const E = (b) => p.eval(b);
    await E(`const c = document.querySelector('article.flag'); c.querySelector('.rv-open-btn').click(); await new Promise((r) => setTimeout(r, 300)); c.querySelector('.rv-v[data-v="right"] input').click(); c.querySelector('.rv-chip').click(); [...c.querySelectorAll('.rv-actions .btn')].find((b) => b.textContent.includes('Save')).click(); await new Promise((r) => setTimeout(r, 900)); return true;`);
    const said = await E(`return document.querySelector('article.flag .rv-done').textContent`);
    ok(/The engine said: strength \d of 5, confidence \d+%/.test(said) && !/Level \d/.test(said), 'review: the engine said "strength 3 of 5", never "Level 3" (Level is only the meter)', said);
    await p.close();
  }
  for (const [name, go] of [['review', GO('rules', 'review')], ['results', GO()]]) {
    const p = await open(chrome, '', {}, go);
    const levels = await p.eval(`return [...document.querySelectorAll('main h1, main h2, main h3, main h4, main h5, main h6')].map((h) => Number(h.tagName[1]));`);
    ok(levels.length >= 1 && levels[0] === 1 && levels.every((l, i) => i === 0 || l <= levels[i - 1] + 1), `headings: the ${name} page never skips a level`, levels.slice(0, 12));
    await p.close();
  }

  // ---------- 8. "The AI is nearly done." only when it is
  {
    const p = await open(chrome, '&dur=12', {}, GO('claude'));                 // an AI run that takes 12 seconds: the first look comes after about a second, and 11 seconds are still to go
    const t = await p.eval(`return document.querySelector('.live-banner')?.innerText || ''`);
    ok(/The AI is still reading\. Results will get better in less than a minute\./.test(t) && !/nearly done/.test(t), 'banner: at the first look the AI is not "nearly done" (it has read almost nothing)', t);
    await p.close();
  }

  // ---------- 9. A phone: the Undo message stays off the engine's answer, and "Save my view" is one line
  for (const dark of [false, true]) {
    const p = await open(chrome, '', { width: 375, height: 812, touch: true, dark });
    const E = (b) => p.eval(b);
    await E(`const c = document.querySelector('article.flag'); c.querySelector('.rv-open-btn').click(); await new Promise((r) => setTimeout(r, 300)); c.querySelector('.rv-v[data-v="right"] input').click(); c.querySelector('.rv-chip').click(); return true;`);
    const btn = await E(`const b = [...document.querySelectorAll('article.flag .rv-actions .btn')].find((x) => /Save/.test(x.textContent)); const t = [...b.childNodes].reverse().find((n) => n.nodeType === 3); const r = document.createRange(); r.selectNodeContents(t); return { lines: r.getClientRects().length, text: t.textContent, w: Math.round(b.getBoundingClientRect().width) };`);
    ok(btn.lines === 1 && /Save my view/.test(btn.text), `phone ${dark ? 'dark' : 'light'}: "Save my view" is on one line`, btn);
    await E(`document.querySelector('.rv-start').click();`); await p.sleep(700);
    await p.key('1'); await p.key('a'); await p.key('s'); await p.sleep(1400);
    const r = await E(`const t = document.querySelector('.rv-toast'), e = document.querySelector('.rvq-engine .rvq-reveal-box'); if (!t || !e) return null; const a = t.getBoundingClientRect(), b = e.getBoundingClientRect(); return { toast: [Math.round(a.top), Math.round(a.bottom)], engine: [Math.round(b.top), Math.round(b.bottom)], overlap: Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top)) };`);
    ok(r && r.overlap === 0 && /The engine said: strength/.test(await E(`return document.querySelector('.rvq-engine').textContent`)), `phone ${dark ? 'dark' : 'light'}: the Undo message does not cover the engine's answer`, r);
    ok(p.logs.length === 0, `phone: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
} finally {
  await chrome.close();
}
console.log(bad ? `${bad} of ${count} checks failed` : `ok: ${count} page checks passed`);
process.exit(bad ? 1 : 0);
