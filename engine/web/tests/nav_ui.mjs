// Tries free navigation in a real Chrome (headless), with the fake backend (?mock=1). It serves the web folder itself on a free port of 127.0.0.1.
//   - a run goes on while the person leaves it by every way out (a step, a row of "Your setup", Back, a typed address, the logo): nothing asks, nothing stops, the run finishes
//   - a result that arrives while the person is on another step moves nothing (the steps, a line in "Your setup" and a notice say that it is there); Results can be opened at once (progress, results, or a note)
//   - the marks on the steps, the first lines of "Your setup", and what a step that cannot be reached says
//   - earlier results of the same chat: tabs, read only while a run goes on, swapped in when it is over, five at most, a 404 takes a tab away, Ask Felixa follows the result that is shown
//   - Next stays on except on Upload (no chat) and on Review (Run, which lists what is missing); the place on Results and the cards that were open come back
//   - the layers of Review (the queue, Review and teaching) close with Escape and Back, and carry the way to every step; "This replaces your results"; the Empathy window is told through window.PTB_EMPATHY
//   - the sheet of Ask Felixa (below 1100 px) and the Help drawer hold a history entry: Back closes them and nothing else moves, and a sheet closed in another way leaves no entry behind
//   - 320 px: nothing sticks out, and every new control is 44 px high on a touch screen
// Run: node web/tests/nav_ui.mjs      (PTB_CHROME sets Chrome; PTB_UI_VERBOSE=1 lists every check)
// PTB_WEB_ROOT points it at another copy of the web folder.
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) { b.click(); return true; } return false; };
  const wait = async (f, ms = 15000) => { for (let i = 0; i < ms / 100; i++) { if (f()) return true; await sleep(100); } return false; };`;
// the sample chat, then to the Review step; with Claude (the tick for the cloud is given) or with Word rules
const TO_REVIEW = (eng) => `${SLEEP}
  await wait(() => [...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')), 8000);
  click('Try the sample chat'); await sleep(900);
  location.hash = '#engine'; await sleep(400);
  ${eng === 'rules' ? `document.querySelector('input[name=eng][value=rules]')?.click(); await sleep(200);` : `const tick = [...document.querySelectorAll('input[type=checkbox]')].find((i) => /Anthropic/.test((i.closest('label') || {}).textContent || '')); if (tick) { tick.click(); await sleep(150); }`}
  click('Next'); await sleep(200);
  return { step: document.documentElement.dataset.step };`;
const RUN = `${SLEEP} const b = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run') && !x.disabled); if (b) b.click(); await sleep(400); return !!b;`;
// what the page holds (its own state, and what the fake server still holds)
const STATE = `const { S } = await import('/js/state.js'), m = await import('/js/mock.js');
  return { step: S.step, hash: location.hash, running: S.running, jobId: S.jobId, result: S.result ? S.result.stage : null, kept: S.kept.map((k) => k.id), view: S.view, unseen: S.unseen, held: m.heldJobs(), dialogs: document.querySelectorAll('dialog[open]').length,
    marks: [...document.querySelectorAll('#stepper .step-mark, .area-bar .step-mark')].map((x) => ((e) => e.dataset.id || e.dataset.area)(x.closest('.step') || x.closest('[data-area]')) + ':' + x.dataset.kind), setup: (document.querySelector('#setup .setup-run') || {}).textContent || '',
    h1: (document.querySelector('#main h1') || {}).textContent, tabs: [...document.querySelectorAll('#main .res-tabs .tab')].map((t) => (t.getAttribute('aria-selected') === 'true' ? '*' : '') + t.textContent) };`;
const web = await serveWeb();
const chrome = await launch();
const open = async (query = '', size = {}) => { const p = await chrome.page({ width: 1280, height: 1000, ...size }); await p.goto(`${web.url}${query}`); return p; };
try {
  /* ======== a step that cannot be reached says why, and is not "disabled" ======== */
  {
    const p = await open('');
    const r = await p.eval(`${SLEEP} await sleep(400);
      const steps = [...document.querySelectorAll('#stepper .step-btn')], rows = [...document.querySelectorAll('#setup .setup-row')];
      const second = steps[1]; second.click(); await sleep(200);
      return { n: steps.length, aria: steps.slice(1).every((b) => b.getAttribute('aria-disabled') === 'true'), noDisabled: steps.every((b) => !b.disabled), first: steps[0].getAttribute('aria-disabled'), title: second.title,
        sr: /Add a chat first/.test(second.textContent), rows: rows.filter((b) => b.getAttribute('aria-disabled') === 'true').length, rowsNoDisabled: rows.every((b) => !b.disabled), step: document.documentElement.dataset.step,
        tab: second.tabIndex };`);
    ok(r.n === 5 && !r.aria && r.noDisabled && r.first === null && r.title === '' && !r.sr && r.tab === 0, 'before a chat: every step can be opened at any time (none is disabled, none says "Add a chat first." on the stepper), and the keyboard can land on all of them', r);
    ok(r.rows === 0 && r.rowsNoDisabled && r.step === 'context', 'before a chat: the rows of "Your setup" are open too, and the second step opens', r);
    ok(await p.eval(`location.hash = '#review'; await new Promise((r) => setTimeout(r, 400)); const need = document.querySelector('[data-needs-chat]'); return !!need && [...need.querySelectorAll('button')].map((b) => b.textContent.trim()).join() === 'Upload file' && !/Add a chat first/.test(need.textContent);`), 'with no chat, Review shows only a button "Upload file" (no box, no words)');
    // Results is reachable as soon as there is a chat, with nothing run: a plain note and a way to Review
    await p.eval(`${SLEEP} location.hash = '#upload'; await sleep(300); click('Try the sample chat'); await sleep(900); document.querySelector('[data-area=results]').click(); await sleep(400); return 1;`);
    const e = await p.eval(`const b = document.querySelector('[data-area=results]'); return { aria: b.getAttribute('aria-disabled'), step: document.documentElement.dataset.step, empty: !!document.querySelector('[data-results-empty]'), text: document.querySelector('[data-results-empty]')?.textContent || '', btn: [...document.querySelectorAll('#main button')].map((x) => x.textContent.trim()), tabs: document.querySelectorAll('.res-tabs').length };`);
    ok(e.aria === null && e.step === 'results' && e.empty && /No results yet/.test(e.text) && e.btn.includes('Go to Review and run') && e.tabs === 0, 'with a chat and no run, Results opens and says there are no results yet, with a button to the Review step', e);
    ok(p.logs.length === 0, 'no error in the console (empty Results)', p.logs);
    await p.close();
  }

  /* ======== a run goes on when the person leaves it by every way out ======== */
  for (const route of ['stepper', 'setup', 'back', 'hash', 'logo']) {
    const p = await open('&dur=7');
    ok((await p.eval(TO_REVIEW('claude'))).step === 'review', `${route}: the Review step is reached with Claude`);
    await p.eval(RUN);
    let s = await p.eval(STATE);
    ok(s.running && s.held.length === 1 && /Reading your chat/.test(s.h1) && s.marks.some((m) => m === 'review:run') && /The AI is (starting|reading)/.test(s.setup), `${route}: the Review step shows the run, and the step and "Your setup" carry a mark`, s);
    const want = { stepper: 'engine', setup: 'context', back: 'engine', hash: 'upload', logo: 'upload' }[route];
    const leave = {
      stepper: `document.querySelector('#stepper .step[data-id="engine"] button').click();`,
      setup: `document.querySelector('#setup .setup-row[data-id="context"]').click();`,
      back: `history.back();`,
      hash: `location.hash = '#volume';`,
      logo: `document.querySelector('a.brand').click();`,
    }[route];
    await p.eval(`${SLEEP} ${leave} await sleep(700); return 1;`);
    s = await p.eval(STATE);
    ok(s.step === want && s.hash === `#${want}` && s.dialogs === 0, `${route}: the person is on the ${want} step and nothing asked a question`, s);
    ok(s.running && s.held.length === 1 && s.held[0] === s.jobId, `${route}: the run is still going on, on the server too`, s);
    ok(s.marks.includes('review:run'), `${route}: the Review step carries the mark of the run while another step is shown`, s);
    // it finishes by itself, and the page does not move
    const before = await p.eval(`return { h1: document.querySelector('#main h1').textContent, y: (() => { const m = document.getElementById('main'); return getComputedStyle(m).overflowY === 'auto' ? m.scrollTop : scrollY; })() };`);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('#setup .setup-run [data-kind="new"]') && !document.querySelector('#setup .setup-run [data-kind="run"]'), 14000); await sleep(300); return 1;`);
    s = await p.eval(STATE);
    const after = await p.eval(`return { h1: document.querySelector('#main h1').textContent, y: (() => { const m = document.getElementById('main'); return getComputedStyle(m).overflowY === 'auto' ? m.scrollTop : scrollY; })(), live: document.getElementById('live').textContent, toast: document.getElementById('toast-host').textContent };`);
    ok(!s.running && s.result === 'final' && s.step === want && s.hash === `#${want}`, `${route}: the run finished on its own and the page stayed on the ${want} step`, s);
    ok(before.h1 === after.h1 && before.y === after.y, `${route}: the title and the scroll place did not change when the results came`, { before, after });
    ok(s.marks.includes('results:new') && /New results are ready/.test(s.setup) && /Open Results/.test(after.live + after.toast), `${route}: the Results step carries a dot, "Your setup" says new results are ready, and a notice says so`, { s, after });
    await p.close();
  }

  /* ======== Results can be opened at once, with the progress, and the results come in place ======== */
  {
    const p = await open('&dur=6&partial=0');
    await p.eval(TO_REVIEW('claude'));
    await p.eval(RUN);
    await p.eval(`document.querySelector('[data-area=results]').click(); return 1;`); await p.sleep(500);
    let s = await p.eval(STATE);
    const pr = await p.eval(`return { bar: !!document.querySelector('#main .progress-wrap [role=progressbar]'), eyebrow: document.querySelector('#main .eyebrow').textContent, stop: [...document.querySelectorAll('#main button')].map((b) => b.textContent.trim()), aria: document.querySelector('[data-area=results]').getAttribute('aria-disabled') };`);
    ok(s.step === 'results' && s.hash === '#results' && pr.bar && pr.eyebrow === 'Results' && pr.aria === null && s.running, 'Results opens at once while the AI has given nothing yet, and shows the progress', { s, pr });
    ok(pr.stop.includes('Cancel and go back') && !pr.stop.includes('Run'), 'the progress page has no Run button (one run at a time) and keeps its Cancel button', pr);
    ok(p.logs.length === 0, 'no error in the console (Results with no result yet)', p.logs);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('#main article.flag'), 12000); return 1;`);
    s = await p.eval(STATE);
    ok(s.step === 'results' && s.result === 'final' && !s.running && s.tabs.length === 0, 'the results appear in place when the run is done, with no click', s);
    await p.close();
  }
  // on the Review step the run is shown, and Run cannot be pressed twice
  {
    const p = await open('&dur=7&partial=0');
    await p.eval(TO_REVIEW('claude')); await p.eval(RUN);
    const r = await p.eval(`const run = [...document.querySelectorAll('#main button')].filter((b) => /^Run/.test(b.textContent.trim())); return { runButtons: run.length, h1: document.querySelector('#main h1').textContent, eyebrow: document.querySelector('#main .eyebrow').textContent, foot: !!document.querySelector('.panel-foot') };`);
    ok(r.runButtons === 0 && /Reading your chat/.test(r.h1) && r.eyebrow === 'Check and run' && !r.foot, 'while a run goes on the Review step shows it, with no Run button and no Next', r);
    await p.eval(`document.querySelector('#stepper .step[data-id="engine"] button').click(); return 1;`); await p.sleep(300);
    await p.eval(`document.querySelector('#stepper .step[data-id="review"] button').click(); return 1;`); await p.sleep(300);
    const s = await p.eval(STATE);
    ok(s.held.length === 1 && /Reading your chat/.test(s.h1), 'coming back to the Review step shows the same run (still one job on the server)', s);
    await p.close();
  }

  /* ======== a result that arrives while the person is on another step moves nothing ======== */
  {
    const p = await open('&dur=7');
    await p.eval(TO_REVIEW('claude')); await p.eval(RUN);
    await p.eval(`document.querySelector('#stepper .step[data-id="engine"] button').click(); return 1;`);
    // focus a control in the page: it must keep it
    await p.eval(`document.querySelector('#main input[name=eng]:checked').focus(); return 1;`);
    const focusBefore = await p.eval(`return document.activeElement.name + ':' + document.activeElement.value;`);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('#setup .setup-run [data-kind="new"]'), 6000); return 1;`);
    let s = await p.eval(STATE);
    const q = await p.eval(`return { focus: document.activeElement.name + ':' + document.activeElement.value, h1: document.querySelector('#main h1').textContent, flags: document.querySelectorAll('#main article.flag').length };`);
    ok(s.running && s.result === 'rules' && s.step === 'engine' && s.unseen === true && /Pick an engine/.test(q.h1) && q.flags === 0 && q.focus === focusBefore, 'the quick results come while the person is on the Engine step: nothing moves, the focus stays, and a dot and a line say they are there', { s, q, focusBefore });
    ok(/The AI is reading/.test(s.setup) && /New results are ready/.test(s.setup) && s.marks.includes('results:new') && s.marks.includes('review:run'), 'the steps and "Your setup" carry both marks: the AI is reading, and results are there', s);
    // "Open" in the setup line goes to Results, which show the quick results with the banner
    await p.eval(`const b = [...document.querySelectorAll('#setup .setup-run [data-kind="new"] button')][0]; b.click(); return 1;`); await p.sleep(500);
    s = await p.eval(STATE);
    const banner = await p.eval(`return { banner: !!document.querySelector('.live-banner'), flags: document.querySelectorAll('#main article.flag').length, made: !!document.querySelector('.made-with') };`);
    ok(s.step === 'results' && banner.banner && banner.flags > 0 && s.unseen === false && !s.marks.includes('results:new'), 'Open (in "Your setup") shows the quick results with the banner, and the dot goes', { s, banner });
    // leave again and let the AI finish: the page does not move
    await p.eval(`document.querySelector('#stepper .step[data-id="engine"] button').click(); return 1;`);
    await p.eval(`${SLEEP} await wait(() => !document.querySelector('#setup .setup-run [data-kind="run"]'), 12000); await sleep(300); return 1;`);
    s = await p.eval(STATE);
    ok(s.step === 'engine' && s.result === 'final' && s.unseen === true && s.marks.includes('results:new') && !s.running, 'the final results come while the person is on the Engine step: nothing moves and the dot is back', s);
    await p.eval(`document.querySelector('[data-area=results]').click(); return 1;`); await p.sleep(500);
    const f = await p.eval(`return { note: !!document.querySelector('.change-note'), noteText: document.querySelector('.change-note')?.textContent || '', banner: !!document.querySelector('.live-banner'), new: document.querySelectorAll('.new-tag').length };`);
    ok(!f.note && !f.banner, 'later, Results shows the final results (the note of what the AI changed is not shown any more, owner request 2026-11-09)', f);
    ok(p.logs.length === 0, 'no error in the console (a result that arrives elsewhere)', p.logs);
    await p.close();
  }

  /* ======== Stop is the only way to stop ======== */
  {
    const p = await open('&dur=9');
    await p.eval(TO_REVIEW('claude')); await p.eval(RUN);
    await p.eval(`document.querySelector('#stepper .step[data-id="context"] button').click(); return 1;`);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('#setup .setup-run [data-kind="new"]'), 6000); [...document.querySelectorAll('#setup .setup-run button')].find((b) => b.textContent === 'Stop').click(); await sleep(500); return 1;`);
    const s = await p.eval(STATE);
    ok(!s.running && s.held.length === 0 && s.result === 'rules' && s.step === 'context' && s.dialogs === 0, 'Stop in "Your setup" stops the run (also on the server), keeps the quick results, and the page stays on its step', s);
    ok(!s.marks.includes('review:run') && !/reading/.test(s.setup), 'after Stop the mark and the line of the run are gone', s);
    await p.eval(`document.querySelector('[data-area=results]').click(); return 1;`); await p.sleep(400);
    const r = await p.eval(`return { note: document.querySelector('#main .callout.warn')?.textContent || '', banner: !!document.querySelector('.live-banner') };`);
    ok(/You stopped the AI/.test(r.note) && !r.banner, 'Results says the AI was stopped and keeps the quick results', r);
    await p.close();
    // Stop with nothing to keep
    const q = await open('&dur=9&partial=0');
    await q.eval(TO_REVIEW('claude')); await q.eval(RUN);
    await q.eval(`document.querySelector('#stepper .step[data-id="context"] button').click(); return 1;`); await q.sleep(300);
    await q.eval(`[...document.querySelectorAll('#setup .setup-run button')].find((b) => b.textContent === 'Stop').click(); return 1;`); await q.sleep(500);
    const t = await q.eval(STATE);
    ok(!t.running && t.held.length === 0 && t.result === null && t.step === 'context', 'Stop with no results yet ends the run and leaves the page where it is', t);
    await q.eval(`document.querySelector('#stepper .step[data-id="review"] button').click(); return 1;`); await q.sleep(300);
    const u = await q.eval(`return { run: [...document.querySelectorAll('#main button.btn-primary')].some((b) => /^Run/.test(b.textContent.trim())) };`);
    ok(u.run, 'after that the Review step has its Run button again', u);
    await q.close();
  }

  /* ======== when the run fails ======== */
  {
    const p = await open('&dur=3&fail=job&partial=0');
    await p.eval(TO_REVIEW('claude')); await p.eval(RUN);
    await p.eval(`document.querySelector('#stepper .step[data-id="engine"] button').click(); return 1;`);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('#stepper .step-mark[data-kind="fail"]'), 8000); return 1;`);
    let s = await p.eval(STATE);
    ok(s.step === 'engine' && s.marks.includes('review:fail') && /could not finish/.test(s.setup) && /Pick an engine/.test(s.h1), 'a run that fails while the person is elsewhere moves nothing: a "!" on the Review step and a line in "Your setup"', s);
    await p.eval(`document.querySelector('#stepper .step[data-id="review"] button').click(); return 1;`); await p.sleep(400);
    const r = await p.eval(`return { err: document.querySelector('#main .callout.error')?.textContent || '', btns: [...document.querySelectorAll('#main button')].map((b) => b.textContent.trim()), h1: document.querySelector('#main h1').textContent };`);
    ok(/We could not finish/.test(r.h1) && /Ollama/.test(r.err) && r.btns.includes('Try again') && r.btns.includes('Change the engine'), 'the Review step shows the error with "Try again" and the way to the step that mends it', r);
    await p.close();
    // the server kept the quick results: a run that fails still gives them
    const q = await open('&dur=3&fail=job&failpartial=1');
    await q.eval(TO_REVIEW('claude')); await q.eval(RUN);
    await q.eval(`document.querySelector('#stepper .step[data-id="engine"] button').click(); return 1;`);
    await q.eval(`${SLEEP} await wait(() => document.querySelector('#setup .setup-run [data-kind="new"]') && !document.querySelector('#setup .setup-run [data-kind="run"]'), 9000); return 1;`);
    const t = await q.eval(STATE);
    ok(!t.running && t.result === 'rules' && t.step === 'engine' && t.unseen, 'a run that fails after the quick results still leaves them (the server kept them), with a dot', t);
    await q.eval(`document.querySelector('[data-area=results]').click(); return 1;`); await q.sleep(500);
    const u = await q.eval(`return { note: document.querySelector('#main .callout.warn')?.textContent || '', flags: document.querySelectorAll('#main article.flag').length };`);
    ok(/could not finish|stopped answering|Ollama/i.test(u.note) && u.flags > 0, 'Results shows those quick results with the note that the AI could not finish', u);
    await q.close();
  }

  /* ======== Next stays on, except on Upload with no chat and on Review ======== */
  {
    const p = await open('');
    const up = await p.eval(`await new Promise((r) => setTimeout(r, 300)); const n = [...document.querySelectorAll('button')].find((b) => /^Next/.test(b.textContent.trim())); return { disabled: n.disabled };`);
    ok(up.disabled === true, 'Upload with no chat: Next is off');
    await p.eval(`${SLEEP} click('Try the sample chat'); await sleep(900); return 1;`);
    // Time frame: dates with no dates picked
    await p.eval(`${SLEEP} (() => { const s = document.querySelector('select[name=tfpick]'); s.value = 'range'; s.dispatchEvent(new Event('change', { bubbles: true })); })(); await sleep(300); for (const i of document.querySelectorAll('input[type=date]')) { i.value = ''; i.dispatchEvent(new Event('change', { bubbles: true })); } await sleep(200); return 1;`);
    let r = await p.eval(`const n = [...document.querySelectorAll('button')].find((b) => /^Next/.test(b.textContent.trim())); return { disabled: n.disabled, note: document.querySelector('.foot-note').textContent };`);
    ok(r.disabled === false && /Pick a start date and an end date/.test(r.note), 'Time frame with no dates: Next is on, and a plain note says what is missing', r);
    await p.eval(`${SLEEP} click('Next'); await sleep(300); return 1;`);
    ok((await p.eval(`return document.documentElement.dataset.step;`)) === 'context', 'Next goes on even then');
    // Focus: nothing picked
    await p.eval(`${SLEEP} for (let i = 0; i < 1; i++) { click('Next'); await sleep(200); } return 1;`);
    ok((await p.eval(`return document.documentElement.dataset.step;`)) === 'focus', 'the Focus step is reached');
    await p.eval(`document.querySelector('.all-card input').click(); return 1;`); await p.sleep(250);
    r = await p.eval(`const n = [...document.querySelectorAll('button')].find((b) => /^Next/.test(b.textContent.trim())); return { disabled: n.disabled, note: document.querySelector('.foot-note').textContent };`);
    ok(r.disabled === false && r.note === 'Pick a question or a track to go on.', 'Focus with nothing picked: Next is on, and the note says what is missing', r);
    await p.eval(`${SLEEP} click('Next'); await sleep(300); return 1;`);
    ok((await p.eval(`return document.documentElement.dataset.step;`)) === 'engine', 'Next goes on from Focus even with nothing picked');
    await p.eval(`${SLEEP} click('Next'); await sleep(300); return 1;`);
    r = await p.eval(`const run = [...document.querySelectorAll('#main button.btn-primary')].find((b) => /^Run/.test(b.textContent.trim())); const list = document.querySelector('[data-run-problems]');
      return { step: document.documentElement.dataset.step, runOff: run ? run.disabled : null, note: document.querySelector('.foot-note').textContent, items: list ? [...list.querySelectorAll('li')].map((li) => li.textContent.replace(/\\s+/g, ' ').trim()) : [], edit: list ? [...list.querySelectorAll('button')].map((b) => b.getAttribute('aria-label')) : [] };`);
    ok(r.step === 'review' && r.runOff === true && r.items.length === 3 && /Pick a question or a track/.test(r.items[0]) && /tick the box/.test(r.items[1]) && /Pick a start date and an end date/.test(r.items[2]) && r.edit.join() === 'Edit Focus,Edit Engine,Edit Time frame', 'Review: Run is off, and each problem is listed with an Edit link (nothing picked on Focus, the box of Claude not ticked, no dates)', r);
    ok(/Pick a question or a track|start date/.test(r.note), 'Review: the note beside Run says what is missing', r);
    await p.eval(`const b = [...document.querySelectorAll('[data-run-problems] button')].find((x) => x.getAttribute('aria-label') === 'Edit Time frame'); b.click(); return 1;`); await p.sleep(300);
    ok((await p.eval(`return document.documentElement.dataset.step;`)) === 'upload', 'the Edit link of a problem goes to the page that mends it (Time frame is a card of the Upload page)');
    // an inverted range typed in the Time frame step is stopped by Run too
    await p.eval(`${SLEEP} const { S } = await import('/js/state.js'); S.timeframe = { mode: 'range', from: '2026-10-20', to: '2026-10-10', days: 30 }; S.focus.none = false; S.focus.allForced = true; document.querySelector('#stepper .step[data-id="review"] button').click(); await sleep(300); return 1;`);
    r = await p.eval(`const run = [...document.querySelectorAll('#main button.btn-primary')].find((b) => /^Run/.test(b.textContent.trim())); return { runOff: run ? run.disabled : null, items: [...document.querySelectorAll('[data-run-problems] li')].map((li) => li.textContent.replace(/\\s+/g, ' ').trim()) };`);
    ok(r.runOff === true && r.items.some((t) => /start date and an end date/.test(t)), 'Run also checks the date range (an inverted range is not sent to the server)', r);
    await p.close();
  }

  /* ======== earlier results: tabs, read only while a run goes on, swapped in when it is over ======== */
  {
    const p = await open('&dur=2&dur2=8');
    await p.eval(TO_REVIEW('claude')); await p.eval(RUN);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('#main article.flag') && !document.querySelector('.live-banner'), 9000); return 1;`);
    let s = await p.eval(STATE);
    const mk = await p.eval(`return { made: document.querySelector('.made-with')?.textContent || '', until: document.querySelector('[data-answer-until]')?.textContent || '', changed: !!document.querySelector('[data-choices-changed]'), tabs: document.querySelectorAll('.res-tabs').length };`);
    ok(s.result === 'final' && s.tabs.length === 0 && mk.tabs === 0, 'with one result there is no row of tabs', { s, mk });
    ok(mk.made === '' && mk.until === '' && !mk.changed, 'Results no longer shows the "Made with" lines (owner request 2026-11-09)', mk);
    const first = s.jobId;
    // run again with other choices: the first result is parked
    await p.eval(`${SLEEP} document.querySelector('#stepper .step[data-id="context"] button').click(); await sleep(300); document.querySelector('input[name=ctx][value=workplace]').click(); await sleep(200);`);
    s = await p.eval(`return 1;`);
    const ch = await p.eval(`${SLEEP} document.querySelector('[data-area=results]').click(); await sleep(400); return { changed: !!document.querySelector('[data-choices-changed]'), text: document.querySelector('[data-choices-changed]')?.textContent || '', setup: document.querySelector('#setup .setup-run')?.textContent || '' };`);
    ok(!ch.changed && /Your choices changed since this result/.test(ch.setup), 'when a choice is changed after a run, "Your setup" says "Your choices changed since this result."', ch);
    await p.eval(`${SLEEP} location.hash = '#review'; await sleep(300); return 1;`);
    await p.eval(RUN);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('#stepper .step-mark[data-kind="run"]'), 3000); document.querySelector('[data-area=results]').click(); await sleep(500); return 1;`);
    s = await p.eval(STATE);
    ok(s.kept.length === 1 && s.kept[0] === first && s.held.length === 2 && s.running, 'Run again parks the first result (it is not let go of on the server) and starts the second', s);
    ok(s.tabs.length === 2 && s.tabs[0].startsWith('*') && /Reading/.test(s.tabs[0]) && /, \d\d:\d\d/.test(s.tabs[1]), 'Results has two tabs, named from the run (engine, depth, time); the live one is selected', s);
    const tl = await p.eval(`const tl = document.querySelector('#main .res-tabs'); return { role: tl.getAttribute('role'), label: tl.getAttribute('aria-label'), tabs: [...tl.querySelectorAll('[role=tab]')].map((t) => [t.getAttribute('aria-selected'), t.tabIndex, t.getAttribute('aria-controls')]), panel: document.getElementById('results-panel')?.getAttribute('role'), lab: document.getElementById('results-panel')?.getAttribute('aria-labelledby'), sel: document.querySelector('[role=tab][aria-selected=true]').id };`);
    ok(tl.role === 'tablist' && tl.label && tl.tabs[0][0] === 'true' && tl.tabs[0][1] === 0 && tl.tabs[1][0] === 'false' && tl.tabs[1][1] === -1 && tl.tabs.every((t) => t[2] === 'results-panel') && tl.panel === 'tabpanel' && tl.lab === tl.sel, 'the tabs are a tablist (the selected one can be reached by Tab, the others by the arrow keys) and the results are its panel', tl);
    // an arrow key moves between the tabs
    await p.eval(`document.querySelector('[role=tab][aria-selected=true]').focus(); return 1;`); await p.key('ArrowRight');
    ok(await p.eval(`return document.activeElement.getAttribute('role') === 'tab' && document.activeElement.getAttribute('aria-selected') === 'false';`), 'the arrow keys move the focus between the tabs');
    // the earlier result: read only
    await p.eval(`document.querySelectorAll('#main [role=tab]')[1].click(); return 1;`); await p.sleep(600);
    s = await p.eval(STATE);
    const ro = await p.eval(`return { flags: document.querySelectorAll('#main article.flag').length, rv: document.querySelectorAll('#main [data-rv]').length, rvOpen: !!document.querySelector('[data-rv-open]'), ask: [...document.querySelectorAll('#main button')].filter((b) => /Ask Felixa about these|Explain this pattern/.test(b.textContent)).length, banner: !!document.querySelector('.live-banner'), made: document.querySelector('.made-with')?.textContent || '', focus: document.activeElement.getAttribute('role') };`);
    ok(s.view === first && s.running && ro.flags > 0 && ro.rv === 0 && !ro.rvOpen && ro.ask === 0 && !ro.banner, 'while a run goes on an earlier result is read only: no Review button, no review controls, no Ask buttons, and not "still reading"', { s, ro });
    ok(ro.focus === 'tab', 'the focus stays on its tab', { ...ro, active: await p.eval(`const a = document.activeElement; return a ? a.tagName + '#' + a.id + '.' + a.className : null;`) });
    // the Ask Felixa conversation follows the shown result
    await p.eval(`window.__chat = []; const { api } = await import('/js/api.js'); const real = api.chat; api.chat = (b) => { window.__chat.push(b); return real(b); }; document.querySelector('.chat-launcher').click(); return 1;`); await p.sleep(400);
    const g = await p.eval(`return { open: document.getElementById('chat-panel') && !document.getElementById('chat-panel').hidden, first: document.querySelector('#chat-panel .msg.bot')?.textContent || '' };`);
    ok(g.open && /Your results are ready/.test(g.first) && !/Quick results/.test(g.first), 'Ask Felixa about an earlier result greets as for a finished result (not "quick results")', g);
    await p.eval(`const i = document.querySelector('#chat-panel textarea'); i.value = 'Explain my results'; i.dispatchEvent(new Event('input')); document.querySelector('#chat-panel .chat-send').click(); return 1;`); await p.sleep(900);
    const c1 = await p.eval(`return { sent: window.__chat.map((b) => b.job_id), msgs: document.querySelectorAll('#chat-panel .msg').length, err: document.querySelector('#chat-panel .msg.err')?.textContent || '' };`);
    ok(c1.sent.length === 1 && c1.sent[0] === first && c1.msgs >= 3 && !c1.err, 'the question is asked about the earlier result (its own job id)', c1);
    // back to the live one: the talk starts again
    await p.eval(`document.querySelectorAll('#main [role=tab]')[0].click(); return 1;`); await p.sleep(500);
    const c2 = await p.eval(`return { msgs: [...document.querySelectorAll('#chat-panel .msg')].map((m) => m.textContent.slice(0, 90)), live: document.querySelector('.live-banner') !== null };`);
    ok(c2.msgs.length === 1 && /Quick results are ready/.test(c2.msgs[0]) && c2.live, 'switching the result clears the talk, and the live result is greeted as quick results', c2);
    await p.eval(`document.querySelector('[aria-label="Close chat"]').click(); return 1;`);
    // the run ends while the earlier result is looked at: it stays on screen and becomes a result like any other
    await p.eval(`document.querySelectorAll('#main [role=tab]')[1].click(); return 1;`); await p.sleep(400);
    await p.eval(`${SLEEP} await wait(() => !document.querySelector('#stepper .step-mark[data-kind="run"]'), 12000); await sleep(600); return 1;`);
    s = await p.eval(STATE);
    const done = await p.eval(`return { flags: document.querySelectorAll('#main article.flag').length, rvOpen: !!document.querySelector('[data-rv-open]'), ask: [...document.querySelectorAll('#main button')].filter((b) => /Ask Felixa about these/.test(b.textContent)).length, tab: [...document.querySelectorAll('#main .res-tabs [role=tab]')].map((t) => t.getAttribute('aria-selected') + ':' + t.textContent) };`);
    ok(!s.running && s.view === null && s.jobId === first && s.result === 'final' && s.step === 'results', 'when the run is over, the earlier result that was looked at stays on screen and is now the newest one', s);
    ok(done.flags > 0 && done.rvOpen, 'it has its Review button again', done);
    ok(done.tab.length === 2 && /^false:Run 2: .*New$/.test(done.tab[0]) && /^true:Run 1: /.test(done.tab[1]), 'the result that finished while it was looked at carries "New" in its tab, and the tabs keep their places: the newest run first, whichever is shown', done);
    // click the other tab (the newest run, which is first): swapped, full function
    await p.eval(`document.querySelectorAll('#main [role=tab]')[0].click(); return 1;`); await p.sleep(600);
    s = await p.eval(STATE);
    ok(s.jobId !== first && s.kept.length === 1 && s.kept[0] === first && s.held.length === 2 && s.unseen === false, 'picking the other tab swaps the two results (nothing is let go of)', s);
    await p.close();
  }

  /* ======== five earlier results at most, and a 404 takes a tab away ======== */
  {
    const p = await open('&dur=2&dur2=2');
    await p.eval(TO_REVIEW('rules'));
    for (let i = 0; i < 7; i++) {
      await p.eval(RUN);
      await p.eval(`${SLEEP} await wait(() => document.documentElement.dataset.step === 'results' && document.querySelector('#main article.flag'), 9000); await sleep(150); ${i < 6 ? `location.hash = '#review'; await sleep(300);` : ''} return 1;`);
    }
    let s = await p.eval(STATE);
    ok(s.kept.length === 5 && s.tabs.length === 6 && s.held.length === 6, 'after seven runs the page keeps the newest result and five earlier ones, and the server holds six runs', s);
    ok(s.held.includes(s.jobId) && s.kept.every((k) => s.held.includes(k)), 'the runs of the page and of the server are the same ones (the two oldest were let go of)', s);
    // the server forgets an earlier result (a 404): its tab goes when it is looked at
    await p.eval(`${SLEEP} const { api } = await import('/js/api.js'), { S } = await import('/js/state.js'); window.__gone = S.kept[2].id; await api.cancelJob(S.kept[2].id); location.hash = '#review'; await sleep(200); return 1;`);
    s = await p.eval(`return 1;`);
    await p.eval(RUN);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('#stepper .step-mark[data-kind="run"]'), 3000); document.querySelector('[data-area=results]').click(); await sleep(500); return 1;`);
    s = await p.eval(STATE);
    ok(s.running && s.kept.length === 5, 'a sixth run is on (five earlier results again after the oldest went)', s);
    const idx = await p.eval(`const { S } = await import('/js/state.js'); return S.kept.findIndex((k) => k.id === window.__gone);`);
    ok(idx >= 0, 'the forgotten result is still in the list before it is looked at', idx);
    await p.eval(`document.querySelectorAll('#main [role=tab]')[${idx + 1}].click(); return 1;`); await p.sleep(900);
    s = await p.eval(STATE);
    const toast = await p.eval(`return document.getElementById('toast-host').textContent;`);
    ok(!s.kept.includes(await p.eval(`return window.__gone;`)) && s.kept.length === 4 && s.view === null && /forgotten/.test(toast), 'when the server says 404 for an earlier result, its tab goes and the page says so', { s, toast });
    await p.close();
  }

  /* ======== the fake server answers about the job that was asked ======== */
  {
    // two runs of one chat, side by side: one with Claude (it has hints at Level 3), one with Word rules (no hints). A question about each job is answered from that job's own result.
    const p = await open('&dur=2&dur2=2');
    await p.eval(TO_REVIEW('rules'));
    const r = await p.eval(`${SLEEP} const { api } = await import('/js/api.js'), { S } = await import('/js/state.js');
      const base = { upload_id: S.upload.upload_id, timeframe: { mode: 'all' }, volume: { mode: 'all' }, sensitivity: 'sensitive', context: { key: 'general', areas: [] } };
      const A = await api.analyse({ ...base, engine: { key: 'claude_cli', model: 'haiku', mode: 'screening', consent_cloud: true } }), B = await api.analyse({ ...base, engine: { key: 'rules' } });
      await sleep(2600); await api.job(A.job_id); await api.job(B.job_id);
      const ask = (job) => api.chat({ message: 'What are the hints?', upload_id: S.upload.upload_id, job_id: job, engine: { key: 'rules' } });
      const a = await ask(A.job_id), b = await ask(B.job_id);
      let gone = null; try { await ask('job-nothere1'); } catch (e) { gone = e.code; }
      return { a: a.reply, b: b.reply, gone, same: A.job_id === B.job_id };`);
    ok(!r.same && /Felixa has 2 hints/.test(r.a) && /no hints/.test(r.b) && r.gone === 'job_not_found', 'the fake server answers about the job that was asked (the run with Claude has hints, the run with Word rules has none), and says 404 for a job that is not there', r);
    await p.close();
  }

  /* ======== the place on Results and the cards that were open come back ======== */
  {
    const p = await open('&dur=2', { height: 800 });
    await p.eval(TO_REVIEW('rules')); await p.eval(RUN);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('#main article.flag'), 9000); await sleep(300); return 1;`);
    await p.eval(`const d = document.querySelector('#main details.evidence'); d.open = true; d.dataset.mark = '1'; window.__key = d.dataset.key; (getComputedStyle(document.getElementById('main')).overflowY === 'auto' ? document.getElementById('main') : window).scrollTo(0, 700); return 1;`); await p.sleep(300);
    const y0 = await p.eval(`return (() => { const m = document.getElementById('main'); return getComputedStyle(m).overflowY === 'auto' ? m.scrollTop : scrollY; })();`);
    await p.eval(`document.querySelector('#stepper .step[data-id="engine"] button').click(); return 1;`); await p.sleep(400);
    ok((await p.eval(`return (() => { const m = document.getElementById('main'); return getComputedStyle(m).overflowY === 'auto' ? m.scrollTop : scrollY; })();`)) < 50, 'another step starts at the top');
    await p.eval(`document.querySelector('[data-area=results]').click(); return 1;`); await p.sleep(700);
    const r = await p.eval(`const d = [...document.querySelectorAll('#main details.evidence')].find((x) => x.dataset.key === window.__key); return { y: (() => { const m = document.getElementById('main'); return getComputedStyle(m).overflowY === 'auto' ? m.scrollTop : scrollY; })(), open: d ? d.open : null };`);
    ok(y0 > 300 && Math.abs(r.y - y0) < 150 && r.open === true, 'coming back to Results puts the person back where they were, with the card that was open still open', { y0, r });
    await p.close();
  }

  /* ======== "This replaces your results" ======== */
  {
    const p = await open('&dur=2');
    await p.eval(TO_REVIEW('rules'));
    // with a chat and no results: no question
    await p.eval(`${SLEEP} document.querySelector('#stepper .step[data-id="upload"] button').click(); await sleep(400); return 1;`);
    // run first
    await p.eval(`${SLEEP} document.querySelector('#stepper .step[data-id="review"] button').click(); await sleep(300); return 1;`);
    await p.eval(RUN);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('#main article.flag'), 9000); document.querySelector('#stepper .step[data-id="upload"] button').click(); await sleep(400); document.querySelector('.edit-file').click(); await sleep(400); return 1;`);
    let r = await p.eval(`const d = document.querySelector('dialog[open]'); const { S } = await import('/js/state.js'), m = await import('/js/mock.js'); return { title: d?.querySelector('h2')?.textContent, btns: d ? [...d.querySelectorAll('button')].map((b) => b.textContent) : [], upload: !!S.upload, result: !!S.result, held: m.heldJobs().length };`);
    ok(r.title === 'This replaces your results' && r.btns.join() === 'Cancel,Replace them' && r.upload && r.result && r.held === 1, 'with results, "Use a different chat" asks "This replaces your results" first and has changed nothing yet', r);
    await p.eval(`${SLEEP} [...document.querySelectorAll('dialog[open] button')].find((b) => b.textContent === 'Cancel').click(); await sleep(300); return 1;`);
    r = await p.eval(`const { S } = await import('/js/state.js'), m = await import('/js/mock.js'); return { dialogs: document.querySelectorAll('dialog[open]').length, upload: !!S.upload, result: !!S.result, held: m.heldJobs().length, loaded: !!document.querySelector('[data-found]') };`);
    ok(r.dialogs === 0 && r.upload && r.result && r.held === 1 && r.loaded, 'Cancel keeps the chat and the results', r);
    await p.eval(`${SLEEP} document.querySelector('.edit-file').click(); await sleep(300); [...document.querySelectorAll('dialog[open] button')].find((b) => b.textContent === 'Replace them').click(); await sleep(600); return 1;`);
    r = await p.eval(`const { S } = await import('/js/state.js'), m = await import('/js/mock.js'); return { upload: !!S.upload, result: !!S.result, kept: S.kept.length, held: m.heldJobs().length, drop: !!document.querySelector('.dropzone') };`);
    ok(!r.upload && !r.result && r.kept === 0 && r.held === 0 && r.drop, '"Replace them" forgets the chat and the results, on the server too, and shows the drop box', r);
    // a chat with no results: no question
    await p.eval(`${SLEEP} click('Try the sample chat'); await sleep(900); document.querySelector('.edit-file').click(); await sleep(500); return 1;`);
    r = await p.eval(`const { S } = await import('/js/state.js'); return { dialogs: document.querySelectorAll('dialog[open]').length, upload: !!S.upload };`);
    ok(r.dialogs === 0 && !r.upload, 'with a chat and no results "Use a different chat" asks nothing', r);
    await p.close();
  }

  /* ======== the Empathy window is told through window.PTB_EMPATHY ======== */
  {
    const p = await open('&dur=4');
    await p.eval(`window.__emp = []; window.PTB_EMPATHY = { refresh: (r, partial) => window.__emp.push(['refresh', r && r.stage, !!partial]), close: (f) => window.__emp.push(['close', f]) }; return 1;`);
    await p.eval(TO_REVIEW('claude')); await p.eval(RUN);
    await p.eval(`document.querySelector('#stepper .step[data-id="engine"] button').click(); return 1;`);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('#setup .setup-run [data-kind="new"]') && !document.querySelector('#setup .setup-run [data-kind="run"]'), 9000); await sleep(200); return 1;`);
    let log = await p.eval(`return window.__emp;`);
    ok(log.some((x) => x[0] === 'refresh' && x[1] === 'rules' && x[2] === true) && log.some((x) => x[0] === 'refresh' && x[1] === 'final' && x[2] === false), 'the quick results and the final results are told to window.PTB_EMPATHY.refresh(result, partial), also when the person is on another step', log);
    await p.eval(`window.__emp.length = 0; document.querySelector('#stepper .step[data-id="upload"] button').click(); return 1;`); await p.sleep(300);
    await p.eval(`${SLEEP} document.querySelector('.edit-file').click(); await sleep(300); [...document.querySelectorAll('dialog[open] button')].find((b) => b.textContent === 'Replace them').click(); await sleep(500); return 1;`);
    log = await p.eval(`return window.__emp;`);
    ok(log.some((x) => x[0] === 'close' && x[1] === false), 'a new chat tells it to close (window.PTB_EMPATHY.close(false))', log);
    await p.close();
  }

  /* ======== going to another website still stops the run ======== */
  {
    const p = await open('&dur=9');
    await p.eval(TO_REVIEW('claude')); await p.eval(RUN);
    await p.eval(`document.querySelector('#stepper .step[data-id="context"] button').click(); return 1;`); await p.sleep(300);
    await p.eval(`window.dispatchEvent(new PageTransitionEvent('pagehide', { persisted: true })); return 1;`); await p.sleep(400);
    const s = await p.eval(STATE);
    ok(!s.running && s.held.length === 0 && s.step === 'context', 'a page that is put aside (another website) stops the run on the server, and the page stays where it is', s);
    await p.close();
  }

  /* ======== the layers of Review never trap ======== */
  {
    const p = await open('&dur=2');
    await p.eval(TO_REVIEW('rules')); await p.eval(RUN);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('[data-rv-open]') && !document.querySelector('[data-rv-open]').disabled, 9000); await sleep(300); return 1;`);
    const layer = `return { layer: !!document.querySelector('.rv-overlay'), step: document.documentElement.dataset.step, hash: location.hash, inert: document.querySelector('.shell').hasAttribute('inert'), lock: document.body.classList.contains('rv-open'), len: history.length };`;
    ok(await p.eval(`return !!document.querySelector('[data-rv-open]');`), 'the Review button is on Results (review is on in the fake server)');
    // Escape
    await p.eval(`document.querySelector('[data-rv-open]').click(); return 1;`); await p.sleep(400);
    let r = await p.eval(layer);
    ok(r.layer && r.inert && r.lock, 'the queue opens as a full-screen layer', r);
    await p.key('Escape'); await p.sleep(500);
    r = await p.eval(layer);
    ok(!r.layer && r.step === 'results' && r.hash === '#results' && !r.inert && !r.lock, 'Escape closes the queue and the page behind is free again', r);
    // the Back button of the browser
    await p.eval(`document.querySelector('[data-rv-open]').click(); return 1;`); await p.sleep(400);
    await p.eval(`history.back(); return 1;`); await p.sleep(600);
    r = await p.eval(layer);
    ok(!r.layer && r.step === 'results' && r.hash === '#results' && !r.inert && !r.lock, 'the Back button closes the queue and goes nowhere else (still Results)', r);
    // closing with Escape leaves no entry behind that Back would need
    await p.eval(`document.querySelector('[data-rv-open]').click(); return 1;`); await p.sleep(300);
    const len1 = (await p.eval(layer)).len;
    await p.key('Escape'); await p.sleep(600);
    const len2 = (await p.eval(layer)).len;
    await p.eval(`history.back(); return 1;`); await p.sleep(600);
    r = await p.eval(layer);
    ok(r.step !== 'results' || r.hash !== '#results' || len2 <= len1, 'a layer that was closed with Escape does not leave a step in the history that makes Back do nothing', { r, len1, len2 });
    await p.eval(`location.hash = '#results'; return 1;`); await p.sleep(500);
    // a step chosen in the header of the layer
    await p.eval(`document.querySelector('[data-rv-open]').click(); return 1;`); await p.sleep(400);
    const nav = await p.eval(`const n = document.querySelector('.rv-overlay .rv-steps'); return { back: !!n && [...n.querySelectorAll('button')].some((b) => b.textContent === 'Back to results'), steps: n ? [...n.querySelectorAll('li button')].map((b) => b.textContent) : [], label: n?.getAttribute('aria-label') };`);
    ok(nav.back && nav.steps.length === 0, 'the layer has only "Back to results" (the steps are in the menu on the left, owner request 2026-11-09)', nav);
    await p.eval(`document.querySelector('.rv-overlay [data-fkey="rv:to-results"]').click(); return 1;`); await p.sleep(600);
    r = await p.eval(layer);
    ok(!r.layer && r.step === 'results' && !r.inert && !r.lock, 'Back to results closes the layer', r);
    await p.eval(`document.querySelector('[data-area=results]').click(); return 1;`); await p.sleep(500);
    await p.eval(`document.querySelector('[data-rv-open]').click(); return 1;`); await p.sleep(400);
    await p.eval(`[...document.querySelectorAll('.rv-overlay .rv-steps button')].find((b) => b.textContent === 'Back to results').click(); return 1;`); await p.sleep(500);
    r = await p.eval(layer);
    ok(!r.layer && r.step === 'results' && !r.inert, '"Back to results" closes the layer', r);
    // Review and teaching
    ok(await p.eval(`return !document.getElementById('btn-teach').hidden;`), 'the Review and teaching button is in the Settings menu');
    await p.eval(`document.getElementById('btn-teach').click(); return 1;`); await p.sleep(900);
    r = await p.eval(layer);
    ok(r.layer && r.inert, 'Review and teaching opens as a full-screen layer', r);
    await p.key('Escape'); await p.sleep(500);
    r = await p.eval(layer);
    ok(!r.layer && r.step === 'results' && !r.inert, 'Escape closes Review and teaching', r);
    await p.eval(`document.getElementById('btn-teach').click(); return 1;`); await p.sleep(900);
    await p.eval(`history.back(); return 1;`); await p.sleep(600);
    r = await p.eval(layer);
    ok(!r.layer && r.step === 'results' && r.hash === '#results' && !r.inert, 'Back closes Review and teaching and goes nowhere else', r);
    // only a modal dialog switches off the keys
    const dlg = await p.eval(`const { dialogOpen } = await import('/js/review_kit.js'); const d = document.createElement('dialog'); document.body.append(d); d.show(); const open1 = dialogOpen(); d.close(); d.showModal(); const open2 = dialogOpen(); d.close(); d.remove(); return { open1, open2 };`);
    ok(dlg.open1 === false && dlg.open2 === true, 'a dialog that is open beside the page does not switch off the keys of the Review; a modal one does', dlg);
    ok(p.logs.length === 0, 'no error in the console (the layers)', p.logs);
    await p.close();
  }

  /* ======== the sheet of Ask Felixa and the Help drawer: the Back button closes them and nothing else moves ======== */
  {
    // below 1100 px Ask Felixa is a sheet over the page; the Help drawer covers it at any width. Each holds one history entry while it is open.
    const HERE = `return { step: document.documentElement.dataset.step, hash: location.hash, chat: !!document.getElementById('chat-panel') && !document.getElementById('chat-panel').hidden, help: !!document.getElementById('help-drawer'),
      inert: document.querySelector('.shell').hasAttribute('inert'), fid: document.activeElement ? document.activeElement.id : '', fcls: document.activeElement ? String(document.activeElement.className) : '' };`;
    const back = async (q) => { await q.eval(`history.back(); return 1;`); await q.sleep(600); return q.eval(HERE); };
    const toReview = async (q) => { await q.eval(`location.hash = '#review'; return 1;`); await q.sleep(500); };
    const openChat = async (q) => { await q.eval(`document.querySelector('.chat-launcher').click(); return 1;`); await q.sleep(400); };
    const openHelp = async (q) => { await q.eval(`document.getElementById('btn-help').click(); return 1;`); await q.sleep(400); };
    const p = await open('&dur=2', { width: 1000, height: 900 });
    await p.eval(TO_REVIEW('rules'));
    // the sheet of Ask Felixa
    await openChat(p);
    let r = await p.eval(HERE);
    ok(r.chat && r.inert && r.step === 'review', 'at 1000 px wide Ask Felixa opens as a sheet over the page', r);
    r = await back(p);
    ok(!r.chat && !r.inert && r.step === 'review' && r.hash === '#review' && /chat-launcher/.test(r.fcls), 'the Back button closes the sheet; the page stays on the same step and the focus goes back to the launcher', r);
    r = await back(p);
    ok(r.step !== 'review' && r.hash !== '#review', 'the next Back goes to the step before: the sheet left nothing in the history', r);
    await toReview(p); await openChat(p);
    await p.eval(`document.querySelector('[aria-label="Close chat"]').click(); return 1;`); await p.sleep(600);
    r = await back(p);
    ok(r.step !== 'review' && !r.chat, 'a sheet closed with its button leaves no entry behind: the first Back goes to the step before', r);
    await toReview(p); await openChat(p);
    await p.key('Escape'); await p.sleep(600);
    r = await back(p);
    ok(r.step !== 'review' && !r.chat, 'a sheet closed with Escape leaves no entry behind either', r);
    // the Help drawer
    await toReview(p); await openHelp(p);
    r = await p.eval(HERE);
    ok(r.help && r.step === 'review', 'the Help drawer opens', r);
    r = await back(p);
    ok(!r.help && r.step === 'review' && r.hash === '#review' && (r.fid === 'btn-help' || r.fid === 'btn-menu'), 'the Back button closes the Help drawer; the page stays on the same step and the focus goes back to its button', r);
    r = await back(p);
    ok(r.step !== 'review' && r.hash !== '#review', 'the next Back goes to the step before: the drawer left nothing in the history', r);
    for (const how of ['Escape', 'scrim', 'button']) {
      await toReview(p); await openHelp(p);
      if (how === 'Escape') await p.key('Escape');
      else await p.eval(how === 'scrim' ? `document.querySelector('#overlay .scrim').click(); return 1;` : `document.querySelector('#help-drawer [aria-label="Close"]').click(); return 1;`);
      await p.sleep(600);
      r = await back(p);
      ok(r.step !== 'review' && !r.help, `a drawer closed with ${how === 'button' ? 'its button' : how === 'scrim' ? 'a click beside it' : 'Escape'} leaves no entry behind: the first Back goes to the step before`, r);
    }
    // a change of width turns the sheet into the docked chat (no history entry) and back
    await toReview(p); await openChat(p);
    await p.resize(1280, 900); await p.sleep(500);
    r = await p.eval(HERE);
    ok(r.chat && !r.inert, 'when the browser grows past 1100 px the sheet becomes the docked chat, still open, and the page is free', r);
    r = await back(p);
    ok(r.chat && r.step !== 'review', 'beside the page the chat holds no entry: the Back button goes to the step before and the chat stays', r);
    await p.resize(1000, 900); await p.sleep(500);
    r = await p.eval(HERE);
    ok(r.chat && r.inert, 'when the browser shrinks again the chat is a sheet again', r);
    const stay = r.step;
    r = await back(p);
    ok(!r.chat && r.step === stay, 'and the Back button closes it again, with the page where it was', r);
    ok(p.logs.length === 0, 'no error in the console (the sheet and the drawer)', p.logs);
    await p.close();
    // docked at 1280 px: Back moves the page and the chat stays; the Help drawer still holds its entry
    const w = await open('&dur=2');
    await w.eval(TO_REVIEW('rules'));
    await openChat(w);
    r = await back(w);
    ok(r.chat && r.step !== 'review', 'at 1280 px the docked chat holds no entry: Back goes to the step before and the chat stays open', r);
    await toReview(w); await openHelp(w);
    r = await back(w);
    ok(!r.help && r.step === 'review' && r.chat, 'at 1280 px the Help drawer is closed by Back and the page stays where it was', r);
    ok(w.logs.length === 0, 'no error in the console (the docked chat and the drawer)', w.logs);
    await w.close();
  }

  /* ======== the marks, and the new controls, at 320 px with a finger ======== */
  {
    const p = await open('&dur=2&dur2=9', { width: 320, height: 700, touch: true });
    await p.eval(TO_REVIEW('claude')); await p.eval(RUN);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('#main article.flag') && !document.querySelector('.live-banner'), 9000); location.hash = '#review'; await sleep(300); return 1;`);
    await p.eval(RUN);
    await p.eval(`${SLEEP} await wait(() => document.querySelector('#stepper .step-mark[data-kind="run"]'), 4000); document.querySelector('[data-area=results]').click(); await sleep(600); return 1;`);
    const r = await p.eval(`const small = (sel) => [...document.querySelectorAll(sel)].filter((e) => e.offsetParent !== null && e.getBoundingClientRect().height < 43.5).map((e) => sel + ' ' + Math.round(e.getBoundingClientRect().height));
      const out = [...document.querySelectorAll('body *')].filter((e) => { const b = e.getBoundingClientRect(); return b.width > 0 && e.offsetParent !== null && b.right > innerWidth + 1 && !e.closest('#stepper') && !e.closest('.sr-only'); }).slice(0, 5).map((e) => e.tagName + '.' + e.className);
      document.querySelector('#setup .setup-toggle')?.click();
      return { wide: document.documentElement.scrollWidth <= innerWidth + 1, out, smallTabs: small('#main .res-tabs .tab'), mark: !!document.querySelector('#stepper .step[data-id="review"] .step-mark'), markLabel: document.querySelector('#stepper .step[data-id="review"] .step-mark')?.getAttribute('aria-label') || '', markIn: !!document.querySelector('#stepper .step[data-id="review"] button .step-mark'), tabs: document.querySelectorAll('#main .res-tabs .tab').length };`);
    ok(r.wide && r.out.length === 0, 'at 320 px nothing sticks out (the tabs wrap, the marks stay inside the steps)', r);
    ok(r.smallTabs.length === 0 && r.tabs === 2, 'at 320 px with a finger the tabs are 44 px high', r);
    ok(r.mark && /AI is (reading|starting)/.test(r.markLabel) && r.markIn, 'the mark of the run is on the Review step at 320 px, inside the button, with words for a screen reader', r);
    const s = await p.eval(`const els = [...document.querySelectorAll('#setup .setup-run .link-btn')]; return { n: els.length, small: els.filter((e) => e.offsetParent !== null && e.getBoundingClientRect().height < 43.5).length };`);
    ok(s.n >= 2 && s.small === 0, 'the buttons in the line of the run in "Your setup" are 44 px high with a finger', s);
    await p.close();
  }
} finally { await chrome.close(); web.close(); }
console.log(bad ? `${bad} of ${count} checks failed` : `ok: nav_ui ${count} checks passed`);
process.exit(bad ? 1 : 0);
