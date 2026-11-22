// Tries, in a real Chrome (headless) with the fake backend (?mock=1): the Focus step with no category and the fold of the list of questions, the line that names the model that reads the tracks, "Not detected", the results of a run with no category,
// and the Empathy window (what is in it, how it opens and closes, the keyboard, a small phone, the dark colours, an older server that sends nothing for it).
// Run: node web/tests/window_ui.mjs      (PTB_CHROME sets Chrome)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) { b.click(); return true; } return false; };`;
// to the Focus step with the sample chat and Claude (the tick for the cloud is given)
const TO_FOCUS = `${SLEEP}
  for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
  click('Try the sample chat'); await sleep(900);
  location.hash = '#engine'; await sleep(400);
  const tick = [...document.querySelectorAll('input[type=checkbox]')].find((i) => /Anthropic/.test((i.closest('label') || {}).textContent || '')); if (tick) { tick.click(); await sleep(200); }
  location.hash = '#focus'; await sleep(400);
  return { step: document.documentElement.dataset.step };`;
const TICK = (...keys) => `for (const k of ${JSON.stringify(keys)}) document.querySelector('.track-card[data-key="' + k + '"] input').click(); await new Promise((r) => setTimeout(r, 200)); return true;`;
const RUN = `${SLEEP}
  location.hash = '#review'; await sleep(400);
  const review = [...document.querySelectorAll('.callout')].map((c) => c.textContent.replace(/\\s+/g, ' ').trim());
  const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')); if (run) run.click();
  for (let i = 0; i < 120; i++) { await sleep(200); if (document.querySelector('.tracks-block') && !document.querySelector('.live-banner')) break; }
  document.getElementById('rt-tracks')?.click();                  // the Tracks tab: the window of Empathy is opened from there
  await sleep(400);
  return { review };`;
const FOCUS_STATE = `const g = document.querySelector('.cat-grid'), row = document.querySelector('.cat-foldrow'), m = document.querySelector('.all-card input'), next = [...document.querySelectorAll('button')].find((b) => /^Next/.test(b.textContent.trim()));
  return { grid: g.hidden, row: !row.hidden, ticked: [...document.querySelectorAll('.cat-in')].filter((i) => i.checked).length, master: m.checked, mixed: m.indeterminate, sum: document.querySelector('.focus-sum').textContent.replace(/\\s+/g, ' ').trim(),
    nextOff: next ? next.disabled : null, note: (document.querySelector('.foot-note') || {}).textContent || '', pick: document.querySelector('.focus-pick').textContent.trim(), btn: row.querySelector('button').textContent.trim(), expanded: row.querySelector('button').getAttribute('aria-expanded'),
    controls: row.querySelector('button').getAttribute('aria-controls') === g.id, hiddenInputs: [...document.querySelectorAll('.cat-in')].every((i) => i.offsetParent === null) };`;

const web = await serveWeb();
const chrome = await launch();
try {
  // ======== the Focus step: all, none, some, and the fold ========
  {
    const p = await chrome.page({ width: 1000, height: 1100, folds: true });
    await p.goto(`${web.url}&dur=2`);
    ok((await p.eval(TO_FOCUS)).step === 'focus', 'the Focus step is reached');
    let s = await p.eval(FOCUS_STATE);
    ok(s.grid && s.row && s.master && !s.mixed && s.ticked === 12 && s.sum === 'You are asking about: All categories' && s.btn === 'Show the questions' && s.expanded === 'false' && s.controls && s.hiddenInputs, 'at first all questions are on and the list is folded, with a button that names what it opens', s);
    await p.eval(`document.querySelector('.cat-foldrow button').click();`); await p.sleep(150);
    s = await p.eval(FOCUS_STATE);
    ok(!s.grid && s.btn === 'Hide the questions' && s.expanded === 'true' && s.ticked === 12 && s.master, 'the person can open the list while all are on: every card shows ticked', s);
    // unticking one card leaves the other eleven; the list stays open; the box is mixed
    await p.eval(`document.querySelectorAll('.cat-in')[4].click();`); await p.sleep(150);
    s = await p.eval(FOCUS_STATE);
    ok(!s.grid && !s.row && s.ticked === 11 && !s.master && s.mixed && /^You are asking about: 11 categories/.test(s.sum), 'unticking one card from "all" leaves the other eleven, and the box shows mixed', s);
    // ticking it again with the keyboard: all twelve are on, the list folds, the focus goes to the button and the page says so
    await p.eval(`document.querySelectorAll('.cat-in')[4].focus();`); await p.key(' '); await p.sleep(200);
    s = await p.eval(FOCUS_STATE);
    const fo = await p.eval(`return { onButton: document.activeElement === document.querySelector('.cat-foldrow button'), live: document.getElementById('live').textContent };`);
    ok(s.grid && s.row && s.master && !s.mixed && s.ticked === 12 && s.hiddenInputs, 'ticking the twelfth card (all twelve on) folds the list again', s);
    ok(fo.onButton && /All questions are on\. The list is folded\./.test(fo.live), 'the fold that happens by itself moves the focus to its button and is said aloud', fo);
    // none: untick the box
    await p.eval(`document.querySelector('.all-card input').click();`); await p.sleep(150);
    s = await p.eval(FOCUS_STATE);
    ok(!s.grid && !s.row && s.ticked === 0 && !s.master && !s.mixed && s.sum === 'You are asking about: No categories' && s.nextOff === false && s.note === 'Pick a question or a track to go on.' && s.pick === '', 'unticking "All categories" leaves none, and with no track Next stays on (free navigation, 2026-11-03: only Upload and Run switch it off) and says what is missing, once', s);
    await p.eval(TICK('empathy'));
    s = await p.eval(FOCUS_STATE);
    ok(s.nextOff === false && /tracking Empathy/.test(s.sum) && /No question is asked\. Only the tracks you ticked are read\./.test(s.pick), 'none with a track ticked goes on, and the page says that only the track is read', s);
    // the last card of a pick unticked also leaves none (it no longer falls back to all)
    await p.eval(`document.querySelectorAll('.cat-in')[2].click();`); await p.sleep(120);
    ok((await p.eval(FOCUS_STATE)).ticked === 1 && (await p.eval(FOCUS_STATE)).mixed, 'one card ticked is a pick');
    await p.eval(`document.querySelectorAll('.cat-in')[2].click();`); await p.sleep(120);
    s = await p.eval(FOCUS_STATE);
    ok(s.ticked === 0 && /No categories/.test(s.sum), 'unticking the last card of a pick leaves none, not all', s);
    // the box ticks everything again
    await p.eval(`document.querySelector('.all-card input').click();`); await p.sleep(150);
    s = await p.eval(FOCUS_STATE);
    ok(s.master && s.grid && s.row && s.ticked === 12, 'ticking "All categories" again turns every question on and folds the list', s);
    ok(p.logs.length === 0, 'no error on the console in the Focus step', p.logs);
    await p.close();
  }

  // ======== a typed question while all questions are on, extra questions, and "no category" with a typed question ========
  {
    const p = await chrome.page({ width: 1000, height: 1100, folds: true });
    await p.goto(`${web.url}&dur=2`);
    await p.eval(TO_FOCUS);
    const boxTop = () => p.eval(`return Math.round(document.querySelector('.focus textarea').getBoundingClientRect().top + window.scrollY);`);
    const type = async (text) => { await p.eval(`document.querySelector('.focus textarea').focus(); return true;`); for (const ch of text) await p.key(ch); await p.sleep(150); };
    const setText = (t) => p.eval(`const ta = document.querySelector('.focus textarea'); ta.value = ${JSON.stringify(t)}; ta.dispatchEvent(new Event('input', { bubbles: true })); return true;`).then(() => p.sleep(150));
    const before = await boxTop();
    await type('Do they exclude me?');
    let s = await p.eval(FOCUS_STATE);
    const after = await boxTop();
    const note = await p.eval(`return document.querySelector('.cat-fold-note').textContent;`);
    ok(s.grid && s.row && s.ticked === 12 && s.mixed && !s.master && /\(your own question\)|your own question/.test(s.sum) && Math.abs(after - before) <= 2 && note === 'Your own question picks some of them.', 'a typed question that names a category keeps the list folded and the box where it was (it used to open the list and push the box away)', { s, before, after, note });
    await setText('');
    s = await p.eval(FOCUS_STATE);
    ok(s.master && !s.mixed && s.grid && s.sum === 'You are asking about: All categories', 'clearing the question brings back "all"', s);
    // an extra question that is ticked is still asked when the typed words narrow the categories
    await p.eval(`document.querySelectorAll('.cat-toggle')[0].click(); return true;`); await p.sleep(100);
    await p.eval(`document.querySelectorAll('.cat-subs')[0].querySelector('input').click(); return true;`); await p.sleep(150);
    await type('pressure and upset');
    const pay = await p.eval(`const c = await import('/js/categories.js'); const f = c.focusPayload(); return { categories: f.categories, questions: f.questions, text: f.free_text };`);
    const first = await p.eval(`return (await import('/js/categories.js')).cats()[0].id;`);
    ok(pay.questions.length === 1 && pay.categories.includes(first) && pay.categories.length < 12, 'an extra question ticked before the typed words is still sent, with its own category', pay);
    await setText('');
    // "All categories" cannot be unticked while a question is typed (it would not be none)
    await setText('zzz qqq');
    await p.eval(`document.querySelector('.all-card input').click(); return true;`); await p.sleep(150);
    s = await p.eval(FOCUS_STATE);
    ok(s.master && s.pick === 'Clear your own question to untick All categories.', 'unticking "All categories" with a question typed is refused, and the page says why', s);
    await setText('');
    // none, then a typed question that names no category: the choice waits behind the words and the page says so
    await p.eval(`document.querySelector('.all-card input').click(); return true;`); await p.sleep(150);
    await p.eval(TICK('empathy'));
    const hint = await p.eval(`return document.querySelector('.track-group .hint').textContent;`);
    ok(!/Optional/.test(hint), 'with no category a track is the only thing to read, so the hint does not say it is optional', hint);
    await setText('zzz qqq');
    s = await p.eval(FOCUS_STATE);
    ok(s.master && s.grid && s.pick === 'You unticked all categories. Your own question is read instead. Clear it to read only the tracks.', 'a typed question over "none" is read instead, and the page says so (it used to turn into "All categories" without a word)', s);
    await setText('');
    s = await p.eval(FOCUS_STATE);
    ok(!s.master && s.ticked === 0 && /No categories/.test(s.sum) && s.pick === 'No question is asked. Only the tracks you ticked are read.', 'clearing the question brings none back', s);
    ok(p.logs.length === 0, 'no error on the console with a typed question and none', p.logs);
    await p.close();
  }

  // ======== a run with no category, read by Claude: the tracks only ========
  {
    const p = await chrome.page({ width: 1100, height: 1000 });
    await p.goto(`${web.url}&dur=2`);
    await p.eval(TO_FOCUS);
    await p.eval(`document.querySelector('.all-card input').click();`); await p.sleep(120);
    await p.eval(TICK('empathy', 'conflict'));
    const run = await p.eval(RUN);
    ok(run.review.some((t) => /^No category will be read\s*No category was picked, so none will be looked for\. Only the tracks you ticked will be read\.\s*The AI reads the messages for the tracks you ticked\./.test(t)) && !run.review.some((t) => /A second look will run|also reads/.test(t)) && run.review.some((t) => /The tracks are read with Sonnet[ 0-9.]*, the stronger model\./.test(t)), 'the Review step says that no category will be read (not "a second look will run"), and which model reads the tracks', run.review);
    const r = await p.eval(`const txt = (s) => [...document.querySelectorAll(s)].map((e) => e.textContent.replace(/\\s+/g, ' ').trim());
      return { callout: txt('.callout h3'), lens: !!document.querySelector('.lens, .meter-wrap'), flags: !!document.getElementById('h-fl'), dist: !!document.getElementById('h-dist'), tl: !!document.getElementById('h-tl'), asked: !!document.querySelector('.answers .ans'), pats: !!document.querySelector('#h-pat, .pattern-card'),
        stats: txt('.summary-strip .k'), engine: txt('.summary-strip .sub'), tracks: txt('.trk h3'), source: txt('.trk-source'), lead: txt('.panel-head p, .lead, h1 + p').slice(0, 2), notes: txt('.notes .callout p'), none: !!document.querySelector('.tracks-block') };`);
    ok(r.callout.includes('No category was picked') && !r.lens && !r.flags && !r.dist && !r.tl && !r.asked && !r.pats && r.none && r.tracks.join() === 'Conflict,Empathy', 'the results of a run with no category show the tracks and a plain line, and no meter, flags, patterns, hints or answers', r);
    ok(!r.stats.includes('Sensitivity') && r.engine.some((t) => t === 'Read for the tracks only'), 'the strip has no Sensitivity box, and the Engine box says the AI read the tracks only', r.stats.concat(r.engine));
    ok(r.source.join() === 'Read by the AI (Sonnet). It can be wrong.', 'the line under the title of the Tracks block names the model that read them (the run asked for Haiku)', r.source);
    ok(r.lead.some((t) => /^A track shows how one kind of wording moves along the chat\.$/.test(t)) && !r.lead.some((t) => /Only the tracks you ticked were read/.test(t)), 'the first line of the results is about what a track is (the box below it says once that only the tracks were read)', r.lead);
    ok(!r.notes.some((t) => /No category was picked, so none was looked for\./.test(t)), 'the line is said once (at the top, not again among the notes)', r.notes);
    const eng = await p.eval(`const st = [...document.querySelectorAll('.summary-strip .stat')].find((x) => x.querySelector('.k').textContent === 'Engine'); return st.querySelector('.v').textContent;`);
    ok(/^Claude: Sonnet, tracks only$/.test(eng), 'the Engine box names the model that read the tracks and says "tracks only" (not the model of the run, and no depth)', eng);
    const principles = await p.eval(`return [...document.querySelectorAll('.principles li')].map((e) => e.textContent);`);
    ok(principles.length > 0 && !principles.some((t) => /\bflag|strength|pattern/i.test(t)), 'the lines to keep in mind do not talk about flags, strength or patterns, which are not on this page', principles);
    await p.eval(`const b = [...document.querySelectorAll('button')].find((x) => /Ask Felixa about these results/.test(x.textContent)); if (b) b.click(); return true;`); await p.sleep(400);
    const chips = await p.eval(`return [...document.querySelectorAll('.chat-chip')].map((e) => e.textContent.trim());`);
    ok(chips.join('|') === 'Explain my results|What can Felixa not do?', 'Ask Felixa offers ideas that fit a result with no category (no flag to explain, nothing to review)', chips);
    await p.eval(`const b = [...document.querySelectorAll('.chat-chip')].find((x) => /Explain my results/.test(x.textContent)); if (b && !b.disabled) b.click(); return true;`); await p.sleep(700);
    const said = await p.eval(`return [...document.querySelectorAll('.chat-msg, .bubble, [class*="msg"]')].map((e) => e.textContent).join(' ');`);
    ok(!/Something went wrong/.test(said), 'asking about a result with no category does not break', said.slice(0, 200));
    const saved = await p.eval(`window.__blob = null; const orig = URL.createObjectURL; URL.createObjectURL = (b) => { window.__blob = b; return orig.call(URL, b); }; const b = [...document.querySelectorAll('button')].find((x) => /Save results/.test(x.textContent)); b.click(); await new Promise((r) => setTimeout(r, 300)); const ask = [...document.querySelectorAll('dialog.dlg[open] button')].find((x) => x.textContent.trim() === 'Save'); if (ask) ask.click(); await new Promise((r) => setTimeout(r, 300)); return window.__blob ? await window.__blob.text() : null;`);
    ok(saved && !JSON.parse(saved).level_shown && JSON.parse(saved).focus.none === true, 'the saved file of a run with no category names no level (none was shown)', saved && Object.keys(JSON.parse(saved)).slice(0, 4));
    ok(p.logs.length === 0, 'no error on the console in the results with no category', p.logs);
    await p.close();
  }

  // ======== the first look of a run with no category, and "Stop" ========
  {
    const p = await chrome.page({ width: 1100, height: 1000 });
    await p.goto(`${web.url}&dur=9`);
    await p.eval(TO_FOCUS); await p.eval(`document.querySelector('.all-card input').click(); return true;`); await p.eval(TICK('empathy'));
    await p.eval(`${SLEEP} location.hash = '#review'; await sleep(400); const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')); run.click(); for (let i = 0; i < 60 && !document.querySelector('[data-open-quick]'); i++) await sleep(200); document.querySelector('[data-open-quick]')?.click(); for (let i = 0; i < 60 && !document.querySelector('.live-banner'); i++) await sleep(200); await sleep(300); return true;`);          // the run stays on the progress page; the quick results are opened from it
    const note = await p.eval(`return (document.querySelector('.lb-what') || {}).textContent || null;`);
    ok(note === 'You can read these quick results now. They come from word rules. When the AI is done, it reads the tracks again.', 'while the AI reads for a run with no category, the quick results say that it reads the tracks again (it adds no hints, patterns or flags)', note);
    await p.eval(`${SLEEP} click('Stop and keep these results'); await sleep(600); return true;`);
    const stopped = await p.eval(`return [...document.querySelectorAll('.callout.warn')].map((c) => c.textContent.replace(/\\s+/g, ' ').trim());`);
    ok(stopped.some((t) => /The tracks come from word rules only\./.test(t)) && !stopped.some((t) => /hints or more patterns/.test(t)), 'after Stop, the page says that the tracks come from word rules only (not that hints and patterns were not added)', stopped);
    await p.close();
  }

  // ======== a track in which nothing was found: "Not detected" ========
  {
    // the answers of "What you asked": the badge for a question with nothing says "Not detected"
    const q = await chrome.page({ width: 1100, height: 1000 });
    await q.goto(`${web.url}&dur=2`);
    await q.eval(TO_FOCUS); await q.eval(RUN); await q.eval(`location.hash = '#patterns'; await new Promise((r) => setTimeout(r, 700)); return 1;`);
    const a = await q.eval(`return { badges: [...document.querySelectorAll('.state-badge.none')].map((e) => e.textContent.trim()), text: document.body.innerText.includes('strong enough to show') };`);
    ok(a.badges.length > 0 && a.badges.every((t) => t === 'Not detected') && !a.text, 'a question with nothing says "Not detected" on its badge, and no text of the page says "strong enough to show"', a);
    await q.close();
  }

  // ======== an older server: no numbers for the window, so no button ========
  {
    const p = await chrome.page({ width: 1100, height: 1000 });
    await p.goto(`${web.url}&dur=2&oldtracks=1`);
    await p.eval(TO_FOCUS); await p.eval(TICK('empathy')); await p.eval(RUN);
    const r = await p.eval(`return { rows: document.querySelectorAll('.trk').length, btn: !!document.querySelector('[data-open-empathy]'), dlg: !!document.querySelector('dialog.emp-win') };`);
    ok(r.rows === 1 && !r.btn && !r.dlg, 'a server that sends no numbers for the window gets a row and no button', r);
    await p.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `${bad} of ${count} checks failed` : `ok: ${count} page checks passed`);
process.exit(bad ? 1 : 0);
