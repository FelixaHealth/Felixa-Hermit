// Tries the teaching files from the Tracks and Empathy in a real Chrome window (headless) with the fake backend (?mock=1): the tick on the Review step (off at first, only with an AI engine and a ticked track), the
// "Check what the AI read" section of the results (after the tracks note, a <details>, no window, nothing locked), the rows and their answers, the agreement from ten checked marks, the export tick, the sample,
// the files, the how-to and "forget", at 320 px and in the dark colours.
// Run: node web/tests/teach_ui.mjs      (PTB_CHROME sets Chrome)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) { console.log('skipped: Chrome was not found (set PTB_CHROME to its path)'); process.exit(0); }
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) { b.click(); return true; } return false; };`;
const OPEN = `${SLEEP}
  for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
  click('Try the sample chat'); await sleep(900);
  location.hash = '#engine'; await sleep(400);
  return document.documentElement.dataset.step;`;
const PICK = (engine) => `${SLEEP}
  document.querySelector('input[name=eng][value=${engine}]').click(); await sleep(300);
  const cb = document.querySelector('.consent input[type=checkbox]'); if (cb && !cb.checked) { cb.click(); await sleep(200); }
  return true;`;
const NEXT = (n = 1) => `${SLEEP} for (let i = 0; i < ${n}; i++) { click('Next'); await sleep(250); } return document.documentElement.dataset.step;`;
const TOFOCUS = `location.hash = '#focus'; await new Promise((r) => setTimeout(r, 400)); return document.documentElement.dataset.step;`;
const TOREVIEW = `location.hash = '#review'; await new Promise((r) => setTimeout(r, 400)); return document.documentElement.dataset.step;`;
const STEP = (name) => ['Time frame', 'Volume'].includes(name) ? `${SLEEP} location.hash = '#${name === 'Volume' ? 'volume' : 'timeframe'}'; await sleep(450); return document.documentElement.dataset.step;` : `${SLEEP} const b = [...document.querySelectorAll('.step-btn')].find((x) => x.textContent.includes(${JSON.stringify(name)}) && !x.disabled); if (!b) return false; b.click(); await sleep(350); return document.documentElement.dataset.step;`;
const TICK = (...keys) => `for (const k of ${JSON.stringify(keys)}) document.querySelector('.track-card[data-key="' + k + '"] input').click(); await new Promise((r) => setTimeout(r, 200)); return true;`;
const RUN = `${SLEEP}
  const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')); if (run) run.click();
  for (let i = 0; i < 160; i++) { await sleep(200); document.querySelector('[data-open-quick]')?.click(); if (document.querySelector('.tracks-block') && !document.querySelector('.live-banner')) break; }
  document.getElementById('rt-tracks')?.click();
  await sleep(400); return true;`;
const WORDS = (t) => String(t).split(/\s+/).filter(Boolean).length;
const BANNED = /\b(accuracy|verdict|diagnos\w*|toxic|threshold|held-out|blind|kappa|precision|recall)\b/i;

const web = await serveWeb();
const chrome = await launch();
try {
  // ---------- the tick on the Review step
  const p = await chrome.page();
  await p.goto(web.url);
  await p.eval(OPEN); await p.eval(PICK('claude_cli')); await p.eval(TOFOCUS);
  await p.eval(TICK('conflict', 'passive')); await p.eval(STEP('Review'));
  const tick = await p.eval(`const t = document.querySelector('.teach-keep'); if (!t) return null; const i = t.querySelector('input'); return { text: t.textContent.trim(), checked: i.checked, h: t.getBoundingClientRect().height, labelled: t.getAttribute('for') === i.id };`);
  ok(tick && tick.checked === false && tick.labelled, 'the tick is on the Review step and off at first', tick);
  ok(tick && tick.text.startsWith('Keep what the AI read, so I can check it and make teaching files.') && tick.text.split(/(?<=[.!?])\s+/).every((s) => WORDS(s) <= 26) && !BANNED.test(tick.text), 'the tick says what it keeps in plain words, in sentences of 26 words or fewer', tick && tick.text);
  ok(await p.eval(`return !!document.querySelector('.teach-keep') && ![...document.querySelectorAll('.callout')].some((c) => /Before you run/.test(c.textContent))`), 'the tick is on the Review step and there is no "Before you run" note (owner request 2026-11-09)');
  ok(await p.eval(`return document.querySelector('.teach-keep').getBoundingClientRect().height >= 43.5 && document.querySelector('.teach-keep input').getBoundingClientRect().height >= 20`), 'the tick has a target of 44 px');
  await p.eval(STEP('Engine')); await p.eval(`document.querySelector('input[name=eng][value=rules]').click(); await new Promise((r) => setTimeout(r, 300)); return true;`); await p.eval(STEP('Review'));
  ok(await p.eval(`return !document.querySelector('.teach-keep')`), 'with the word rules there is no tick');
  await p.eval(STEP('Engine')); await p.eval(PICK('claude_cli')); await p.eval(STEP('Review'));
  ok(await p.eval(`return !!document.querySelector('.teach-keep')`), 'with an AI engine and tracks the tick is back, and it was not remembered as ticked');
  await p.close();

  // ---------- a run without the tick: no section
  const n = await chrome.page();
  await n.goto(web.url);
  await n.eval(OPEN); await n.eval(PICK('claude_cli')); await n.eval(TOFOCUS); await n.eval(TICK('conflict', 'passive')); await n.eval(STEP('Review')); await n.eval(RUN);
  ok(await n.eval(`return !!document.querySelector('.tracks-block') && !document.querySelector('.teach-check')`), 'without the tick the results have the tracks block and no teaching section');
  await n.close();

  // ---------- a run with the tick
  const a = await chrome.page({ width: 1100, height: 1000 });
  await a.goto(web.url);
  await a.eval(OPEN); await a.eval(PICK('claude_cli')); await a.eval(TOFOCUS); await a.eval(TICK('conflict', 'passive')); await a.eval(STEP('Review'));
  await a.eval(`document.querySelector('.teach-keep input').click(); return true;`); await a.eval(RUN);
  const sec = await a.eval(`const b = document.querySelector('.tracks-block'), d = b && b.querySelector('details.teach-check'); if (!d) return null;
    const note = b.querySelector(':scope > p.small.muted'); return { details: d.tagName, open: d.open, inBlock: d.parentElement === b, last: b.lastElementChild === d, afterNote: !!note && !!(note.compareDocumentPosition(d) & Node.DOCUMENT_POSITION_FOLLOWING), rows: b.querySelectorAll('.trk').length,
      summary: d.querySelector('summary').textContent.trim(), noPrint: d.classList.contains('no-print'), dialogs: document.querySelectorAll('dialog[open]').length, inert: document.querySelectorAll('[inert]').length };`);
  ok(sec && sec.details === 'DETAILS' && sec.inBlock && sec.last && sec.afterNote && sec.rows === 2 && sec.open === false && sec.noPrint, 'the section is a closed <details> at the end of the tracks block, after the note, and the two track rows are as before', sec);
  ok(sec && /^Check what the AI read/.test(sec.summary) && sec.dialogs === 0 && sec.inert === 0, 'it is no window and nothing is locked', sec);
  await a.eval(`document.querySelector('details.teach-check summary').click(); return true;`); await a.sleep(700);
  const v = await a.eval(`const d = document.querySelector('details.teach-check'); return { tabs: [...d.querySelectorAll('.teach-tab')].map((t) => t.textContent.trim()), pressed: [...d.querySelectorAll('.teach-tab')].map((t) => t.getAttribute('aria-pressed')), rows: d.querySelectorAll('.teach-row').length,
    first: (() => { const r = d.querySelector('.teach-row'); return { ask: r.querySelector('.teach-ask').textContent, answers: [...r.querySelectorAll('.teach-ans')].map((x) => x.textContent.trim()), marked: r.dataset.marked, lines: r.querySelectorAll('.teach-line').length }; })(),
    teacher: d.querySelector('.teach-body p').textContent, more: !!d.querySelector('.teach-more'), go: d.querySelector('.teach-go').disabled };`);
  ok(v.tabs.length === 2 && /^Conflict/.test(v.tabs[0]) && /^Passive aggressive/.test(v.tabs[1]) && v.pressed.join() === 'true,false', 'two tabs, one for each ticked track, the first is chosen', v);
  ok(v.rows === 10 && v.more && v.first.ask === 'The AI marked this message as Conflict.' && v.first.answers.join() === 'Right,Wrong,Not sure' && v.first.marked === 'true' && v.first.lines === 3, 'ten rows at first, each with the masked lines and the three answers of a mark, and Show more', v);
  ok(/^Read by Sonnet\./.test(v.teacher) && v.go === true, 'the section says who read the tracks, and the export button waits for the tick', v);
  // an answer
  await a.eval(`const b = document.querySelector('.teach-row [data-answer="right"]'); b.focus(); b.click(); return true;`); await a.sleep(500);
  const r1 = await a.eval(`const r = document.querySelector('.teach-row'); return { pressed: r.querySelector('[data-answer="right"]').getAttribute('aria-pressed'), others: [...r.querySelectorAll('[data-answer]')].filter((x) => x.getAttribute('aria-pressed') === 'true').length, strength: (r.querySelector('.teach-strength') || {}).textContent || '', tab: document.querySelector('.teach-tab').textContent, focus: document.activeElement && document.activeElement.dataset.answer };`);
  ok(r1.pressed === 'true' && r1.others === 1 && /^The AI called this mark (likely|clear)\.$/.test(r1.strength) && /1 checked/.test(r1.tab) && r1.focus === 'right', 'Right is pressed, the strength shows after the answer, the tab counts it, and the focus stays on the button', r1);
  await a.eval(`document.querySelector('.teach-row [data-answer="right"]').click(); return true;`); await a.sleep(500);
  ok(await a.eval(`return document.querySelector('.teach-row [data-answer="right"]').getAttribute('aria-pressed') === 'false' && /0 checked/.test(document.querySelector('.teach-tab').textContent)`), 'a second press takes the answer back');
  // ten checked marks give the agreement
  await a.eval(`${SLEEP} for (let i = 0; i < 10; i++) { const r = document.querySelectorAll('.teach-row[data-marked="true"]')[i]; r.querySelector(i < 8 ? '[data-answer="right"]' : '[data-answer="wrong"]').click(); await sleep(400); } return true;`);
  const ag = await a.eval(`const g = document.querySelector('.teach-agree'); return g ? g.textContent.trim() : null;`);
  ok(ag === 'You agreed with 8 of 10 marks you checked.' && !BANNED.test(ag), 'from ten checked marks the section says "You agreed with 8 of 10 marks you checked."', ag);
  // a message with no mark
  await a.eval(`${SLEEP} click('Show more'); await sleep(400); return true;`);
  const open = await a.eval(`const r = document.querySelector('.teach-row[data-marked="false"]'); return r ? { ask: r.querySelector('.teach-ask').textContent, answers: [...r.querySelectorAll('.teach-ans')].map((x) => x.textContent.trim()) } : null;`);
  ok(open && open.ask === 'The AI did not mark this message. Does it show Conflict?' && open.answers.join() === 'Add,Not sure', 'a message with no mark offers Add and Not sure', open);
  // the other track
  await a.eval(`document.querySelectorAll('.teach-tab')[1].click(); return true;`); await a.sleep(500);
  ok(await a.eval(`const t = document.querySelectorAll('.teach-tab'); return t[1].getAttribute('aria-pressed') === 'true' && /^The AI marked this message as Passive aggressive\\./.test(document.querySelector('.teach-ask').textContent) && !document.querySelector('.teach-agree')`), 'the other tab shows its own rows, and no agreement yet');
  // the export
  const ex0 = await a.eval(`const d = document.querySelector('.teach-export'); const c = d.querySelector('.teach-consent'); return { text: c.textContent.trim(), go: d.querySelector('.teach-go').disabled, legal: /Anthropic's terms may limit using Claude's answers to train another model\\. Read them before you train\\./.test(c.textContent), others: /Other people in the chat may not have agreed to this\\./.test(c.textContent) };`);
  ok(ex0.go === true && ex0.legal && ex0.others && /Nothing is sent anywhere/.test(ex0.text) && /Names are hidden where Felixa can see them\. It misses some, most often a name at the start of a message or a name in lower case\./.test(ex0.text), 'the export tick says what is written, that names can be missed, that nothing is sent, the legal line and the other people; the button waits', ex0);
  await a.eval(`document.querySelector('.teach-sample summary').click(); return true;`); await a.sleep(500);
  ok(await a.eval(`const s = document.querySelector('.teach-sample'); return s.open && s.querySelectorAll('pre').length >= 2 && /\\[1\\] P1:/.test(s.textContent)`), 'the sample shows a window as it would be written, and its answer');
  await a.eval(`document.querySelector('.teach-consent input').click(); return true;`); await a.sleep(150);
  ok(await a.eval(`return document.querySelector('.teach-go').disabled === false`), 'with the tick the button works');
  await a.eval(`document.querySelector('.teach-go').click(); return true;`); await a.sleep(600);
  const done = await a.eval(`const r = document.querySelector('.teach-result'); return r ? { text: r.querySelector('p').textContent, few: (r.querySelector('.teach-note') || {}).textContent || '', mono: [...r.querySelectorAll('.mono')].map((x) => x.textContent), role: r.getAttribute('role') } : null;`);
  ok(done && /^Made 5 training windows/.test(done.text) && /many hundreds/.test(done.few) && done.mono[0].includes('/exports/') && done.mono[1].includes('train.jsonl') && done.role === 'status', 'the files are made: the words say where, the few-windows line is there, and it is a status', done);
  await a.eval(`document.querySelector('.teach-guide summary').click(); return true;`); await a.sleep(500);
  ok(await a.eval(`const g = document.querySelector('.teach-howto'); return !!g && /Nothing in this how-to was run/.test(g.textContent) && g.querySelectorAll('li').length >= 2 && !!g.querySelector('pre')`), 'the how-to opens inside, with its steps and a command, and says it was not run');
  // sizes and the page
  ok(await a.eval(`const d = document.querySelector('details.teach-check'); const small = [...d.querySelectorAll('button, summary, .teach-consent')].filter((e) => e.offsetParent !== null && e.getBoundingClientRect().height < 43.5); return small.length === 0`), 'every button, summary and the tick of the section is at least 44 px high');
  ok(await a.eval(`const d = document.querySelector('details.teach-check'); return d.scrollWidth <= d.getBoundingClientRect().width + 1 && document.documentElement.scrollWidth <= window.innerWidth + 1`), 'the section does not stick out sideways');
  ok(await a.eval(`const s = getComputedStyle(document.querySelector('.teach-ans')); return s.outlineStyle !== undefined && !document.querySelector('.teach-check [style]')`), 'the section has no inline style');
  // forget
  await a.eval(`[...document.querySelectorAll('.teach-actions .btn')].find((b) => /Forget what was kept now/.test(b.textContent)).click(); return true;`); await a.sleep(500);
  ok(await a.eval(`return /Forgotten\\. Your results above are the same\\./.test(document.querySelector('.teach-body').textContent) && !document.querySelector('.teach-row') && document.querySelectorAll('.trk').length === 2`), 'forgetting says so, the rows go, and the results above stay');
  ok(a.logs.length === 0, 'no error on the page', a.logs);
  await a.close();

  // ---------- the Empathy tab (Conflict and Empathy ticked; the Empathy reading is a pass of its own)
  const e = await chrome.page({ width: 1100, height: 1000 });
  await e.goto(web.url);
  await e.eval(OPEN); await e.eval(PICK('claude_cli')); await e.eval(TOFOCUS); await e.eval(TICK('conflict', 'empathy')); await e.eval(STEP('Review'));
  await e.eval(`document.querySelector('.teach-keep input').click(); return true;`); await e.eval(RUN);
  await e.eval(`document.querySelector('details.teach-check summary').click(); return true;`); await e.sleep(700);
  const tabs = await e.eval(`const d = document.querySelector('details.teach-check'); return { tabs: [...d.querySelectorAll('.teach-tab')].map((t) => t.textContent.trim()), pressed: [...d.querySelectorAll('.teach-tab')].map((t) => t.getAttribute('aria-pressed')), rows: d.querySelectorAll('.teach-row').length, dialogs: document.querySelectorAll('dialog[open]').length };`);
  ok(tabs.tabs.length === 2 && /^Conflict/.test(tabs.tabs[0]) && /^Empathy/.test(tabs.tabs[1]) && /20 tagged messages, 0 checked/.test(tabs.tabs[1]) && tabs.pressed.join() === 'true,false' && tabs.dialogs === 0, 'Empathy is a tab beside the track, it is no window', tabs);
  await e.eval(`document.querySelector('.teach-tab[data-tab="empathy"]').click(); return true;`); await e.sleep(500);
  const v1 = await e.eval(`const d = document.querySelector('details.teach-check'), r = d.querySelector('.teach-row'); return { pressed: d.querySelector('.teach-tab[data-tab="empathy"]').getAttribute('aria-pressed'), rows: d.querySelectorAll('.teach-row').length, lead: d.querySelector('.teach-body').textContent.includes('Each row is one message with the tags the AI gave it.'),
    ask: r.querySelector('.teach-ask').textContent, chips: [...r.querySelectorAll(':scope > ul.teach-chips > .teach-chip')].map((c) => c.textContent), lines: r.querySelectorAll('.teach-lines .teach-line').length, before: r.querySelectorAll('.teach-lines .teach-line.before').length, answers: [...r.querySelectorAll('.teach-ans')].map((x) => x.textContent.trim()),
    reply: !!r.querySelector('.teach-reply'), replyChips: [...r.querySelectorAll('.teach-reply .teach-chip')].map((c) => c.textContent), list: !!r.querySelector('ul.teach-chips[aria-label]'), more: !!d.querySelector('.teach-more') };`);
  ok(v1.pressed === 'true' && v1.rows === 10 && v1.lead && v1.ask === 'The AI gave this message these tags.' && v1.chips.join() === 'Shows distress' && v1.before === 2 && v1.lines === 3 && v1.answers.join() === 'Right,Wrong,Add,Not sure' && v1.more, 'the Empathy rows: one message, two lines before it, the tags as chips with the owner\'s names, Right, Wrong, Add and Not sure', v1);
  ok(v1.reply && v1.replyChips.join() === 'Emotional recognition,Support' && v1.list, 'a moment of distress shows the reply that decided it, with its tags', v1);
  // an answer, with the focus and the keyboard
  await e.eval(`const b = document.querySelector('.teach-row [data-answer="right"]'); b.focus(); return true;`); await e.key('Enter'); await e.sleep(500);
  const a1 = await e.eval(`const r = document.querySelector('.teach-row'); return { pressed: r.querySelector('[data-answer="right"]').getAttribute('aria-pressed'), tab: document.querySelector('.teach-tab[data-tab="empathy"]').textContent, focus: document.activeElement && document.activeElement.dataset.answer, strength: !!r.querySelector('.teach-strength') };`);
  ok(a1.pressed === 'true' && /1 checked/.test(a1.tab) && a1.focus === 'right' && !a1.strength, 'Right works from the keyboard, the tab counts it, the focus stays, and no strength is shown (the Empathy pass gives none)', a1);
  await e.key('Enter'); await e.sleep(500);
  ok(await e.eval(`return document.querySelector('.teach-row [data-answer="right"]').getAttribute('aria-pressed') === 'false' && /0 checked/.test(document.querySelector('.teach-tab[data-tab="empathy"]').textContent)`), 'a second press takes the answer back');
  // Add on a message that has tags: the ten tags without the ones the AI gave
  await e.eval(`document.querySelector('.teach-row [data-answer="add"]').click(); return true;`); await e.sleep(400);
  const pk0 = await e.eval(`const r = document.querySelector('.teach-row'), p = r.querySelector('.teach-picker'); return p ? { names: [...p.querySelectorAll('.teach-pick')].map((b) => b.textContent.trim()), exp: r.querySelector('[data-answer="add"]').getAttribute('aria-expanded') } : null;`);
  ok(pk0 && pk0.names.length === 9 && !pk0.names.includes('Shows distress') && pk0.exp === 'true', 'Add on a message that has tags offers the other nine, not the tag the AI gave', pk0);
  await e.eval(`document.querySelector('.teach-row [data-answer="add"]').click(); return true;`); await e.sleep(300);
  ok(await e.eval(`return !document.querySelector('.teach-row .teach-picker') && document.querySelector('.teach-row [data-answer="add"]').getAttribute('aria-expanded') === 'false'`), 'a second press on Add closes the ten tags without an answer');
  // all the tagged messages: the agreement of the care group shows from ten checked readings
  await e.eval(`${SLEEP} click('Show more'); await sleep(400); click('Show more'); await sleep(400); return true;`);
  ok(await e.eval(`return document.querySelectorAll('.teach-row').length === 30 && !document.querySelector('.teach-more')`), 'Show more gives the thirty rows, then no more');
  ok(await e.eval(`return !document.querySelector('.teach-agrees .teach-agree')`), 'with no answer yet there is no agreement line');
  await e.eval(`${SLEEP} const rows = [...document.querySelectorAll('.teach-row[data-marked="true"]')]; for (let i = 0; i < rows.length; i++) { rows[i].querySelector(i < 14 ? '[data-answer="right"]' : '[data-answer="wrong"]').click(); await sleep(250); } return rows.length;`);
  const ag2 = await e.eval(`return [...document.querySelectorAll('.teach-agrees .teach-agree')].map((p) => ({ text: p.textContent.trim(), group: p.dataset.group }));`);
  ok(ag2.length >= 1 && ag2[0].group === 'care' && /^Care: You agreed with \d+ of 13 readings you checked\.$/.test(ag2[0].text) && !ag2.some((x) => BANNED.test(x.text)) && ag2.every((x) => /\d+ of (\d+) readings you checked\.$/.test(x.text) && Number(x.text.match(/of (\d+)/)[1]) >= 10), 'the care group says "You agreed with X of 13 readings you checked." from ten checked readings, and no group below ten shows', ag2);
  // Add on a message with no tag: the ten tags
  const bare = await e.eval(`const r = document.querySelector('.teach-row[data-marked="false"]'); return r ? { n: r.dataset.n, ask: r.querySelector('.teach-ask').textContent, answers: [...r.querySelectorAll('.teach-ans')].map((x) => x.textContent.trim()), chips: r.querySelectorAll('.teach-chip').length, picker: !!r.querySelector('.teach-picker') } : null;`);
  ok(bare && bare.ask === 'The AI gave this message no tag. Did it miss one?' && bare.answers.join() === 'Add,Not sure' && bare.chips === 0 && !bare.picker, 'a message with no tag offers Add and Not sure, and shows no tag', bare);
  await e.eval(`const b = document.querySelector('.teach-row[data-marked="false"] [data-answer="add"]'); b.focus(); return true;`); await e.key('Enter'); await e.sleep(400);
  const pk = await e.eval(`const r = document.querySelector('.teach-row[data-marked="false"]'), p = r.querySelector('.teach-picker'); return p ? { names: [...p.querySelectorAll('.teach-pick')].map((b) => b.textContent.trim()), small: [...p.querySelectorAll('.teach-pick')].filter((b) => b.getBoundingClientRect().height < 43.5).length, label: p.getAttribute('aria-label'), exp: r.querySelector('[data-answer="add"]').getAttribute('aria-expanded'), focus: document.activeElement && document.activeElement.dataset.answer } : null;`);
  ok(pk && pk.names.join() === 'Emotional recognition,Perspective-taking,Emotional validation,Concern,Support,Shows distress,Dismissing,Mocking,Minimizing,Exploiting' && pk.small === 0 && pk.label === 'Which tag did the AI miss?' && pk.exp === 'true' && pk.focus === 'add', 'Add opens the ten tags with the owner\'s names, each 44 px high, and the focus stays on Add', pk);
  await e.eval(`const b = [...document.querySelectorAll('.teach-row[data-marked="false"] .teach-pick')].find((x) => x.textContent.trim() === 'Concern'); b.focus(); return true;`); await e.key('Enter'); await e.sleep(500);
  const ad = await e.eval(`const r = document.querySelector('.teach-row[data-marked="false"]'); return { add: r.querySelector('[data-answer="add"]').getAttribute('aria-pressed'), concern: r.querySelector('[data-pick="concern"]').getAttribute('aria-pressed'), others: [...r.querySelectorAll('.teach-pick')].filter((b) => b.getAttribute('aria-pressed') === 'true').length, tab: document.querySelector('.teach-tab[data-tab="empathy"]').textContent, focus: document.activeElement && document.activeElement.dataset.pick };`);
  ok(ad.add === 'true' && ad.concern === 'true' && ad.others === 1 && ad.focus === 'concern' && /21 checked/.test(ad.tab), 'picking Concern adds it: Add and Concern are pressed, one tag only, the tab counts it, the focus stays on the tag', ad);
  await e.key('Enter'); await e.sleep(500);
  ok(await e.eval(`const r = document.querySelector('.teach-row[data-marked="false"]'); return r.querySelector('[data-answer="add"]').getAttribute('aria-pressed') === 'false' && /20 checked/.test(document.querySelector('.teach-tab[data-tab="empathy"]').textContent)`), 'pressing the chosen tag again takes the Add back');
  await e.eval(`const r = document.querySelectorAll('.teach-row[data-marked="false"]')[1]; r.querySelector('[data-answer="not_sure"]').click(); return true;`); await e.sleep(400);
  ok(await e.eval(`const r = document.querySelectorAll('.teach-row[data-marked="false"]')[1]; return r.querySelector('[data-answer="not_sure"]').getAttribute('aria-pressed') === 'true' && !r.querySelector('.teach-picker')`), 'Not sure works on a message with no tag');
  // the other tab and back: the rows are kept
  await e.eval(`document.querySelectorAll('.teach-tab')[0].click(); return true;`); await e.sleep(400);
  ok(await e.eval(`return /^The AI marked this message as Conflict\./.test(document.querySelector('.teach-ask').textContent) && !document.querySelector('.teach-chips') && !document.querySelector('.teach-agrees .teach-agree') && /21 checked|20 checked|0 checked/.test(document.querySelector('.teach-tab[data-tab="empathy"]').textContent)`), 'the track tab shows its own rows without chips');
  await e.eval(`document.querySelector('.teach-tab[data-tab="empathy"]').click(); return true;`); await e.sleep(400);
  ok(await e.eval(`return document.querySelectorAll('.teach-row').length === 30 && document.querySelector('.teach-row [data-answer="right"][aria-pressed="true"]')`), 'back on the Empathy tab the answers are still there');
  // the sample and the export hold both tasks
  await e.eval(`document.querySelector('.teach-sample summary').click(); return true;`); await e.sleep(500);
  ok(await e.eval(`const s = document.querySelector('.teach-sample'); return s.open && s.querySelectorAll('pre').length >= 4 && !!s.querySelector('[data-sample="empathy"]') && /"t":\\["distress"\\]/.test(s.textContent)`), 'the sample shows windows of both tasks, the Empathy ones under their own line');
  await e.eval(`document.querySelector('.teach-consent input').click(); return true;`); await e.sleep(150);
  await e.eval(`document.querySelector('.teach-go').click(); return true;`); await e.sleep(600);
  const dn = await e.eval(`const r = document.querySelector('.teach-result'); return r ? { text: r.querySelector('p').textContent, few: [...r.querySelectorAll('.teach-note')].map((x) => x.textContent) } : null;`);
  ok(dn && /^Made 9 training windows/.test(dn.text) && /Tracks: 5\. Empathy: 4\./.test(dn.text) && dn.few.length === 2 && /^Tracks: 5 windows\./.test(dn.few[0]) && /^Empathy: 4 windows\./.test(dn.few[1]), 'the files are made with both tasks counted, and a few-windows line for each task', dn);
  await e.eval(`document.querySelector('.teach-guide summary').click(); return true;`); await e.sleep(500);
  ok(await e.eval(`const g = document.querySelector('.teach-howto'); return !!g && /Tracks and Empathy/.test(g.textContent) && /Nothing in this how-to was run/.test(g.textContent)`), 'the how-to is for both tasks and says it was not run');
  // sizes, print, inline style
  ok(await e.eval(`const d = document.querySelector('details.teach-check'); const small = [...d.querySelectorAll('button, summary, .teach-consent')].filter((x) => x.offsetParent !== null && x.getBoundingClientRect().height < 43.5); return small.length === 0`), 'every button, tag and summary of the Empathy tab is at least 44 px high');
  ok(await e.eval(`const d = document.querySelector('details.teach-check'); return d.scrollWidth <= d.getBoundingClientRect().width + 1 && document.documentElement.scrollWidth <= window.innerWidth + 1 && !d.querySelector('[style]')`), 'the Empathy tab does not stick out sideways and has no inline style');
  ok(await e.eval(`let hidden = false; for (const sh of document.styleSheets) { let rules; try { rules = sh.cssRules; } catch { continue; } for (const r of rules) { if (r.type === CSSRule.MEDIA_RULE && /print/.test(r.conditionText || r.media.mediaText)) for (const x of r.cssRules) if (x.selectorText && x.selectorText.includes('.teach-check') && /display:\\s*none/.test(x.cssText)) hidden = true; } } return hidden && document.querySelector('details.teach-check').classList.contains('no-print')`), 'on paper the whole section is hidden (the style sheet says so, and the section has no-print)');
  ok(e.logs.length === 0, 'no error on the page', e.logs);
  await e.close();

  // ---------- Empathy alone: the only tab, 320 px
  const f = await chrome.page({ width: 320, height: 800, touch: true });
  await f.goto(web.url);
  await f.eval(OPEN); await f.eval(PICK('claude_cli')); await f.eval(TOFOCUS); await f.eval(TICK('empathy')); await f.eval(STEP('Review'));
  await f.eval(`document.querySelector('.teach-keep input').click(); return true;`); await f.eval(RUN);
  await f.eval(`document.querySelector('details.teach-check summary').click(); return true;`); await f.sleep(700);
  const alone = await f.eval(`const d = document.querySelector('details.teach-check'); return { tabs: [...d.querySelectorAll('.teach-tab')].map((t) => t.textContent.trim()), pressed: d.querySelector('.teach-tab').getAttribute('aria-pressed'), rows: d.querySelectorAll('.teach-row').length, aria: d.querySelector('.teach-rows').getAttribute('aria-label') };`);
  ok(alone.tabs.length === 1 && /^Empathy/.test(alone.tabs[0]) && alone.pressed === 'true' && alone.rows === 10 && alone.aria === 'Messages to check for Empathy', 'with Empathy alone there is one tab, chosen, and its rows load', alone);
  await f.eval(`const b = document.querySelectorAll('.teach-row[data-marked="false"]')[0]; return !!b;`);
  await f.eval(`${SLEEP} click('Show more'); await sleep(400); click('Show more'); await sleep(400); document.querySelector('.teach-row[data-marked="false"] [data-answer="add"]').click(); await sleep(300); return true;`);
  ok(await f.eval(`return document.documentElement.scrollWidth <= window.innerWidth + 1`), '320 px: no sideways scroll, with the ten tags open');
  ok(await f.eval(`const d = document.querySelector('details.teach-check'); return [...d.querySelectorAll('.teach-ans, .teach-tab, .teach-more, .teach-pick, summary')].filter((x) => x.offsetParent !== null).every((x) => x.getBoundingClientRect().height >= 43.5 && x.getBoundingClientRect().right <= window.innerWidth + 1)`), '320 px: every target is 44 px high and inside the screen');
  ok(f.logs.length === 0, '320 px: no error on the page', f.logs);
  await f.close();

  // ---------- 320 px and dark
  for (const [label, opts] of [['320 px', { width: 320, height: 800, touch: true }], ['dark', { width: 900, height: 900, dark: true }]]) {
    const b = await chrome.page(opts);
    await b.goto(web.url);
    await b.eval(OPEN); await b.eval(PICK('claude_cli')); await b.eval(TOFOCUS); await b.eval(TICK('conflict')); await b.eval(STEP('Review'));
    await b.eval(`document.querySelector('.teach-keep input').click(); return true;`); await b.eval(RUN);
    await b.eval(`document.querySelector('details.teach-check summary').click(); return true;`); await b.sleep(700);
    ok(await b.eval(`return document.documentElement.scrollWidth <= window.innerWidth + 1`), `${label}: no sideways scroll`);
    ok(await b.eval(`const d = document.querySelector('details.teach-check'); return [...d.querySelectorAll('.teach-ans, .teach-tab, .teach-more, summary')].every((e) => e.getBoundingClientRect().height >= 43.5)`), `${label}: the targets are 44 px`);
    const col = await b.eval(`const px = (s) => { const m = s.match(/[\\d.]+/g).map(Number); return m.slice(0, 3); }; const lum = (c) => { const f = c.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]; };
      const el = document.querySelector('.teach-ask'), fg = px(getComputedStyle(el).color); let bg = null; for (let e = el; e && !bg; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (c && !/rgba\\(0, 0, 0, 0\\)|transparent/.test(c)) bg = px(c); }
      const a = lum(fg), b = lum(bg || [255, 255, 255]); return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);`);
    ok(col >= 4.5, `${label}: the text of a row has the contrast of 4.5 or more`, col);
    ok(b.logs.length === 0, `${label}: no error on the page`, b.logs);
    await b.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `${bad} of ${count} checks failed` : `ok: ${count} checks passed`);
process.exit(bad ? 1 : 0);
