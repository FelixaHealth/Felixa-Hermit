// Tries the labelling step of the Review section ("Disagreement: is the reading right?") in a real Chrome (headless) with the fake backend (made-up talks):
//   - it opens from the Disagreement tab on the exchange that was on show, with three questions for each exchange; a wrong answer says which way it went (only the ways that can apply), a wrong stage says which stage it really was
//   - the name box lets a person type, two people need two names, the answers are kept while the layer is closed and opened again, the file holds message numbers and answers and no words unless the box is ticked
//   - label files can be added: the counts, false alarms and misses, the stage the tab said against the stage it was, two people who answer alike or not, the same name twice, a damaged file, a big file, too many files, too many names,
//     and the real stages in a file scoring the reading now; a phone and big text; no error in the console
// Run: node web/tests/review_labels_ui.mjs      (PTB_CHROME sets Chrome)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
const wait = (ms) => `await new Promise((r) => setTimeout(r, ${ms})); return 1;`;
const web = await serveWeb();
const chrome = await launch();
const open = async (size = {}) => { const p = await chrome.page({ width: 1280, height: 900, folds: true, ...size }); await p.goto(`${web.url}&dur=2&home=1`); await p.eval(`localStorage.clear(); return 1;`); await p.goto(`${web.url}&dur=2&home=1`); return p; };
const RUN = `${SLEEP}
  location.hash = '#upload'; await sleep(500); [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the demo chat')).click(); await sleep(900);
  location.hash = '#focus'; await sleep(500); document.querySelector('.track-card[data-key="escalation"] input').click(); await sleep(300);
  location.hash = '#engine'; await sleep(500); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300);
  location.hash = '#review'; await sleep(600); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
  for (let i = 0; i < 100 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250);
  location.hash = '#escalation'; await sleep(600); for (let i = 0; i < 40 && !document.querySelector('.esc-tabs'); i++) await sleep(150); document.getElementById('esc-tab-disagreement').click(); await sleep(500); return 1;`;
// the file that is made is caught as a Blob and read back
const CATCH = `window.__blobs = []; const orig = URL.createObjectURL.bind(URL); URL.createObjectURL = (b) => { window.__blobs.push(b); return orig(b); }; return 1;`;
const LAST = `const b = window.__blobs[window.__blobs.length - 1]; return b ? await b.text() : null;`;
const ADD = (name, text) => `const input = document.querySelector('.dlb-count input[type=file]'); const dt = new DataTransfer(); dt.items.add(new File([${JSON.stringify(text)}], ${JSON.stringify(name)}, { type: 'text/plain' })); input.files = dt.files; input.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 600)); return 1;`;
const ADD_MANY = (n) => `const input = document.querySelector('.dlb-count input[type=file]'); const dt = new DataTransfer(); for (let i = 0; i < ${n}; i++) dt.items.add(new File(['x'], 'f' + i + '.jsonl', { type: 'text/plain' })); input.files = dt.files; input.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 900)); return 1;`;
const FORGET = `[...document.querySelectorAll('.dlb-count .btn')].find((b) => /Forget/.test(b.textContent)).click(); await new Promise((r) => setTimeout(r, 200)); return 1;`;
const pickRadio = (card, q, value) => `const art = document.querySelectorAll('.dlb-ex')[${card}]; const set = art.querySelectorAll('.dlb-ask')[${q}].querySelector('fieldset.pg-q:not(.dlb-way)'); [...set.querySelectorAll('input')].find((i) => i.value === '${value}').click(); await new Promise((r) => setTimeout(r, 150)); return 1;`;
const pickWay = (card, q, value) => `const art = document.querySelectorAll('.dlb-ex')[${card}]; const way = art.querySelectorAll('.dlb-ask')[${q}].querySelector('.dlb-way'); [...way.querySelectorAll('input')].find((i) => i.value === '${value}').click(); await new Promise((r) => setTimeout(r, 150)); return 1;`;
const TYPE = (v, ev = 'input') => `const n = document.querySelector('.dlb-card .pg-teach input[type=text]'); n.value = ${JSON.stringify(v)}; n.dispatchEvent(new Event('${ev}', { bubbles: true })); await new Promise((r) => setTimeout(r, 100)); return n.value;`;
const READ = `const q = (s) => [...document.querySelectorAll(s)]; const cards = q('.dlb-ex'); const nm = document.querySelector('.dlb-card .pg-teach input[type=text]'); return { overlay: !!document.querySelector('.rv-overlay'), section: !!document.querySelector('.dlb-card'), cards: cards.length, titles: cards.map((c) => c.querySelector('h4').textContent), asks: cards.map((c) => c.querySelectorAll('.dlb-ask > fieldset.pg-q:not(.dlb-way)').length), legends: cards[0] ? [...cards[0].querySelectorAll('.dlb-ask > fieldset.pg-q:not(.dlb-way) legend')].map((l) => l.textContent) : [], ways: cards.map((c) => [...c.querySelectorAll('.dlb-way')].map((w) => !w.hidden)), wayOptions: cards.map((c) => [...c.querySelectorAll('.dlb-way')].map((w) => [...w.querySelectorAll('label span')].map((s) => s.textContent))), wayLegends: cards.map((c) => [...c.querySelectorAll('.dlb-way legend')].map((l) => l.textContent)), wayChecked: cards.map((c) => [...c.querySelectorAll('.dlb-way')].map((w) => [...w.querySelectorAll('input:checked')].map((i) => i.value).join())), done: cards.map((c) => c.querySelector('.pg-done').textContent), focus: document.activeElement && document.activeElement.getAttribute && document.activeElement.getAttribute('data-label-exchange'), save: document.querySelector('.dlb-card .pg-teach .btn-primary') && !document.querySelector('.dlb-card .pg-teach .btn-primary').disabled, name: nm ? nm.value : null, placeholder: nm ? nm.placeholder : null, words: (document.querySelector('.dlb-card .pg-teach input[type=checkbox]') || {}).checked, status: (document.querySelector('.dlb-card .pg-teach [role=status]') || {}).textContent, report: (document.querySelector('.dlb-report') || {}).innerText || '', note: (document.querySelector('.dlb-count [role=status]') || {}).textContent || '', intro: (document.querySelector('.dlb-card > p.muted') || {}).textContent || '' };`;
try {
  {
    const p = await open();
    await p.eval(RUN);
    ok((await p.eval(`return !!document.querySelector('[data-check-reading]');`)), 'the Disagreement tab has a button to check its reading in Review');
    await p.eval(CATCH);
    await p.eval(`document.querySelector('[data-check-reading]').click();` + wait(900));
    let r = await p.eval(READ);
    ok(r.overlay && r.section && r.cards === 2, 'the button opens Review with a section of its own: one card for each exchange of the tab', r);
    ok(r.focus === 'E001', 'it opens on the exchange that was on show in the tab', r.focus);
    ok(await p.eval(`const sc = document.querySelector('.rvq-scroll'), h = document.querySelector('.dlb-card h3'); const a = h.getBoundingClientRect(), b = sc.getBoundingClientRect(); return a.top >= b.top - 1 && a.top < b.top + 200;`), 'the heading and the instructions of the section are in view when Review opens on the first card');
    ok(/choose Wrong and the way that fits most/.test(r.intro) && /choose Wrong and then the stage it really was/.test(r.intro) && /own copy of the chat/.test(r.intro) && /Not sure leaves a question out/.test(r.intro), 'the instructions say what to do when the tab was right about some messages and wrong about others, and that a Wrong stage names the real stage', r.intro);
    ok(r.asks.join() === '3,3' && r.legends.length === 3 && /the tab counts \d+ of \d+ replies as disagreeing/.test(r.legends[0]) && /marks .* as attacks/.test(r.legends[1]) && /Attacks: 9, 10, 11, 12\./.test(r.legends[1]) && /Highest stage: S3/.test(r.legends[2]) && r.legends.every((t) => /Is that right\?/.test(t)), 'each exchange has three questions, worded from what the tab said', r.legends);
    ok(/^Exchange #1, 16 messages, stage S3$/.test(r.titles[0]) && /^Exchange #2, 10 messages, disagreement with nothing marked$/.test(r.titles[1]), 'each card says what the tab said about the exchange', r.titles);
    ok(r.ways.flat().every((v) => v === false) && r.done.every((t) => t === '') && r.save === false && r.name === '' && r.placeholder === 'Initials' && r.words === false, 'at first no question is answered, no "which way" shows, the file cannot be made, the name box is empty and the box for the words is not ticked', r);
    ok(r.wayOptions[0][2].join() === 'S0 Constructive / neutral,S1 Emerging tension,S2 Hostile incident,S4 Polarization / breakdown' && r.wayOptions[1][2].join() === 'S1 Emerging tension,S2 Hostile incident,S3 Escalating conflict,S4 Polarization / breakdown', 'a Wrong stage asks which stage it really was: every stage but the one the tab said, with its name', r.wayOptions);
    ok(r.wayOptions[1][1].join() === 'Sharp messages missed' && r.wayOptions[0][1].join() === 'Read as sharper than it was,Sharp messages missed' && r.wayLegends[0].join('|') === 'Which way was the count wrong?|Which way was the reading wrong?|Which was the highest stage?', 'only the ways that can apply are offered for the other two: nothing marked sharp can only have missed some', { options: r.wayOptions, legends: r.wayLegends });
    // the answers
    await p.eval(pickRadio(0, 2, 'wrong'));
    r = await p.eval(READ);
    ok(r.ways[0].join() === 'false,false,true' && r.done[0] === '1 of 3 answered. Choose the way or the stage for 1 Wrong answer.' && r.save === false, 'a Wrong answer shows which way (or, for the stage, which stage) it was and asks for it', r);
    await p.eval(pickWay(0, 2, 'S2'));
    ok((await p.eval(READ)).done[0] === '1 of 3 answered.', 'once the stage is chosen the card stops asking');
    await p.eval(pickRadio(0, 0, 'right')); await p.eval(pickRadio(0, 1, 'wrong')); await p.eval(pickWay(0, 1, 'too_sharp'));
    await p.eval(pickRadio(1, 2, 'wrong'));
    r = await p.eval(READ);
    ok(r.wayChecked[1][2] === '' && r.done[1] === '1 of 3 answered. Choose the way or the stage for 1 Wrong answer.', 'a Wrong stage is never chosen for the person: it has to name the stage, also when the tab said S0', r);
    await p.eval(pickRadio(1, 2, 'right'));
    r = await p.eval(READ);
    ok(r.done.join('|') === '3 of 3 answered.|1 of 3 answered.' && r.ways[1].every((v) => v === false) && r.wayChecked[1][2] === '', 'changing a Wrong to Right takes the "which way" away again', r);
    // the name
    ok(r.save === false && r.status === 'The file needs your name or initials.', 'with answers but no name the file cannot be made and the page says why', r);
    ok((await p.eval(TYPE('Ann Lee '))) === 'Ann Lee ', 'a space can be typed in the name box: what is typed stays as typed');
    ok((await p.eval(READ)).save === true, 'with a name the file can be made');
    ok((await p.eval(TYPE('Ann Lee', 'change'))) === 'Ann Lee', 'the name is tidied when the box is left');
    ok((await p.eval(TYPE(''))) === '' && (await p.eval(READ)).save === false, 'the box can be emptied');
    await p.eval(TYPE('AB')); await p.eval(TYPE('AB', 'change'));
    r = await p.eval(READ);
    ok(r.save === true && r.status === '2 exchanges answered.', 'a name makes the file possible', r);
    // the file
    await p.eval(`document.querySelector('.dlb-card .pg-teach .btn-primary').click();` + wait(300));
    let f = await p.eval(LAST); const L = f.trim().split('\n').map((x) => JSON.parse(x));
    ok(L.length === 2 && L[0].exchange === 'E001' && L[0].reviewer === 'AB' && L[0].answers.stance === 'right' && L[0].answers.said === 'wrong' && L[0].answers.stage === 'wrong' && L[0].way.said === 'too_sharp' && L[0].way.stage === 'too_high' && L[0].truth.stage === 'S2' && L[1].answers.stage === 'right' && !L[1].way && !L[1].truth, 'the file has one line for each exchange with answers: the answers, which way the wrong ones went, and the stage a wrong stage really was (the way "too high" is made from it)', L.map((l) => [l.exchange, l.answers, l.way, l.truth]));
    ok(!/selfish|useless|pathetic|clueless|should not have/.test(f) && L.every((l) => !('words' in l)) && L[0].reader.attacks.length > 0, 'the file holds message numbers and what the tab said, and no words', f.slice(0, 200));
    ok(L.every((l) => typeof l.item === 'string' && l.item.length > 4) && L[0].item !== L[1].item, 'each line has the key of its question');
    ok(L.every((l) => l.v === 2 && typeof l.xkey === 'string' && l.xkey.length > 4 && /^[0-9a-f]{8}$/.test(l.reader.rules) && l.reader.engine === 'rules') && L[0].xkey !== L[1].xkey && L.every((l) => l.xkey !== l.item), 'each line has the key of the exchange itself (not of the reading) and the id of the rules that made the reading', L.map((l) => [l.xkey, l.item, l.reader.rules]));
    ok(L.every((l) => l.reader.banter === 'standard'), 'each line says which banter level the reading was made at (the page was run in the General context, which reads at Standard)', L.map((l) => l.reader.banter));
    ok(/The file ptb-disagreement-labels-\d{4}-\d\d-\d\d\.jsonl was saved to your Downloads folder\. 2 exchanges are in it, with message numbers and your answers, and no words\./.test((await p.eval(READ)).status), 'the page says what the file holds', (await p.eval(READ)).status);
    await p.eval(`document.querySelector('.dlb-card .pg-teach input[type=checkbox]').click(); document.querySelector('.dlb-card .pg-teach .btn-primary').click();` + wait(300));
    f = await p.eval(LAST); const W = f.trim().split('\n').map((x) => JSON.parse(x));
    ok(W[0].words.length > 0 && W[0].words.every((w) => typeof w.text === 'string' && w.n > 0) && /selfish|useless|pathetic|clueless/.test(f), 'with the box ticked the marked words come with the message numbers', W[0].words);
    await p.eval(`document.querySelector('.dlb-card .pg-teach input[type=checkbox]').click(); return 1;`);
    // the counts from the answers on the page
    await p.eval(`document.querySelector('.dlb-count > summary').click();` + wait(200));
    r = await p.eval(READ);
    ok(/AB: 2 exchanges checked/.test(r.report) && /Disagreement\s+1\s+0\s+0/.test(r.report) && /Highest stage\s+1\s+1\s+0/.test(r.report), 'the counts of the answers on the page: right and wrong for each question', r.report);
    ok(/False alarms: 1 of the 1 exchange the tab put at S2 or higher was answered Right or Wrong for the stage\. In 1 of those the stage was too high\./.test(r.report) && /Misses: 1 of the 1 exchange the tab put at S0 or S1 was answered Right or Wrong for the stage\. In 0 of those the stage was too low\./.test(r.report), 'the sentences say what is counted: how many were answered, and in how many the stage was wrong that way', r.report);
    ok(/Only 2 exchanges checked: too few to trust\./.test(r.report) && !/%/.test(r.report), 'a small count says so, and no count is a percentage', r.report);
    ok(/AB: the stage the tab said, against the stage it really was \(2 exchanges\)/.test(r.report) && /The tab said\s+Was S0\s+Was S1\s+Was S2\s+Was S3\s+Was S4/.test(r.report) && /S0\s+1\s+0\s+0\s+0\s+0/.test(r.report) && /S3\s+0\s+0\s+1\s+0\s+0/.test(r.report) && /where they are the same, the tab was right/i.test(r.report) && /answered Wrong without naming the stage are left out/.test(r.report), 'the stage the tab said (rows) against the stage it really was (columns): a Right answer is the same stage, a Wrong one that named a stage is another; the note says what is left out', r.report);
    ok(!/Added files scored/.test(r.report), 'answers on the page are not scored again against the reading (they are about it)');
    // a wrong stage answer with no way is said, not lost
    await p.eval(pickRadio(0, 2, 'wrong'));                                                    // the answer of E001 is changed to Wrong again, with the way kept
    await p.eval(`const art = document.querySelectorAll('.dlb-ex')[0]; [...art.querySelectorAll('.dlb-ask')[2].querySelectorAll('.dlb-way input')].forEach((i) => { i.checked = false; }); return 1;`);
    r = await p.eval(READ);
    // (a way cannot be un-chosen on the page, so the case of "no way" is tried with a file from another version of the page)
    const noWay = L.map((l) => JSON.stringify({ ...l, reviewer: 'NW', when: '2026-11-16T10:00:00.000Z', answers: { stage: l.exchange === 'E001' ? 'wrong' : 'right' }, way: {}, truth: undefined })).join('\n');
    await p.eval(ADD('noway.jsonl', noWay));
    r = await p.eval(READ);
    ok(/NW: 2 exchanges checked/.test(r.report) && /1 Wrong answer did not say which way or which stage, so it is in no count above\./.test(r.report), 'a Wrong answer with no way and no stage is said in the counts, not lost', r.report);
    await p.eval(FORGET);
    // a second person: the same file with another name and some other answers
    const other = L.map((l) => JSON.stringify({ ...l, reviewer: 'CD', when: '2026-11-14T10:00:00.000Z', answers: { ...l.answers, stage: l.exchange === 'E001' ? 'right' : l.answers.stage } })).join('\n');
    await p.eval(ADD('cd.jsonl', other));
    r = await p.eval(READ);
    ok(/1 file added: 2 lines read\./.test(r.note) && /CD: 2 exchanges checked/.test(r.report) && /AB and CD checked 2 exchanges in common/.test(r.report), 'a second person\'s file is counted and the two are compared', { note: r.note, report: r.report.slice(0, 400) });
    ok(/Highest stage\s+2\s+1\s+1\s+0/.test(r.report) && /Both said Right/.test(r.report) && /do not compare which way/.test(r.report), 'for each question: how many both answered, how many alike, and how often both said Right or both said Wrong', r.report);
    ok(!/repeat a name and an exchange/.test(r.report), 'two names, no warning about names');
    ok(/AB and CD both named the real stage for 2 exchanges, also where they checked different readings of it\. They named the same stage for 1\./.test(r.report), 'two people who both named the real stage: how many named the same one (one said S2 and the other said the tab was right at S3)', r.report);
    // the same name twice
    await p.eval(ADD('ab2.jsonl', L.map((l) => JSON.stringify({ ...l, when: '2026-11-15T10:00:00.000Z' })).join('\n')));
    r = await p.eval(READ);
    ok(/2 lines repeat a name and an exchange\. The later answer to each question stands\. Two people need two different names\./.test(r.report), 'when a name comes twice for an exchange the page says so', r.report.slice(0, 300));
    // a damaged file
    await p.eval(ADD('bad.jsonl', 'not json\n{"task":"other"}\n' + other.split('\n')[0]));
    r = await p.eval(READ);
    ok(/3 files added: 5 lines read, 2 lines not read\./.test(r.note), 'a damaged file is read as far as it can be and the rest is counted', r.note);
    await p.eval(FORGET);
    r = await p.eval(READ);
    ok(r.note === 'The added files were forgotten.' && !/CD:/.test(r.report) && /AB: 2 exchanges checked/.test(r.report), 'forgetting the added files leaves the answers on the page, and says so', r);
    ok(await p.eval(`return document.activeElement && document.activeElement.type === 'file';`), 'after "Forget the added files" the focus is on the file box, not lost');
    // the real stages in an added file score the reading now
    await p.eval(ADD('gh.jsonl', L.map((l) => JSON.stringify({ ...l, reviewer: 'GH', when: '2026-11-18T10:00:00.000Z', reader: { ...l.reader, rules: 'oldrules' } })).join('\n')));
    r = await p.eval(READ);
    ok(/Added files scored against the reading now/.test(r.report) && /GH: the added files name a real stage for 2 exchanges\. 2 of those are in this result\./.test(r.report) && /Of those 2, the stage now is the same as the real stage in 1, too high in 1 and too low in 0\./.test(r.report) && /2 labels were made with other word lists than the ones now\./.test(r.report) && !/The stage changed since the label was made/.test(r.report),
      'an added file with real stages scores the reading now: how many are in this result, how many have the same stage, too high or too low, and how many labels came from other word lists', r.report);
    await p.eval(ADD('ij.jsonl', L.map((l) => JSON.stringify({ ...l, reviewer: 'IJ', when: '2026-11-18T10:00:00.000Z', reader: { ...l.reader, stage: l.exchange === 'E001' ? 'S4' : l.reader.stage } })).join('\n')));
    r = await p.eval(READ);
    ok(/The stage changed since the label was made for 1 of them\. 0 now match the real stage, and 0 no longer match it\./.test(r.report), 'a reading that changed since the label was made is counted, for the better and for the worse', r.report);
    await p.eval(ADD('kl.jsonl', L.map((l) => { const o = { ...l, v: 1, reviewer: 'KL', when: '2026-11-18T10:00:00.000Z' }; delete o.xkey; delete o.truth; return JSON.stringify(o); }).join('\n')));
    r = await p.eval(READ);
    ok(/KL: 2 lines do not say which exchange they are about, so they cannot be matched to a reading\./.test(r.report), 'lines of a file of the first form do not say which exchange they are about and are said to be unscorable', r.report);
    await p.eval(ADD('eg.jsonl', L.map((l) => JSON.stringify({ ...l, reviewer: 'EG', when: '2026-11-18T10:00:00.000Z', reader: { ...l.reader, engine: 'openai:gpt:screening' } })).join('\n')));
    r = await p.eval(READ);
    ok(/2 labels were made with another engine than this result\./.test(r.report), 'labels made with another engine are counted (the engine\'s flags are part of what the reading is made from, and the id of the rules cannot see them)', r.report);
    await p.eval(ADD('bn.jsonl', L.map((l) => JSON.stringify({ ...l, reviewer: 'BN', when: '2026-11-18T10:00:00.000Z', reader: { ...l.reader, banter: 'relaxed' } })).join('\n')));
    r = await p.eval(READ);
    ok(/BN: the added files name a real stage for 2 exchanges\. 2 of those are in this result\./.test(r.report) && /2 labels were made at another banter level than this reading\./.test(r.report), 'labels made at another banter level are counted as that, and are still scored against the reading now', r.report);
    const bn = await p.eval(`const u = [...document.querySelectorAll('.dlb-facts')].find((x) => /^BN:/.test(x.textContent)); return u ? u.textContent : null;`);
    ok(bn && /another banter level than this reading/.test(bn) && !/other word lists/.test(bn), 'a label at another level is not said to be made with other word lists as well', bn);
    await p.eval(ADD('zz.jsonl', L.filter((l) => l.exchange === 'E002').map((l) => JSON.stringify({ ...l, reviewer: 'ZZ', when: '2026-11-18T10:00:00.000Z' })).join('\n')));
    r = await p.eval(READ);
    ok(/ZZ: the added files name a real stage for 1 exchange\. 1 of those is in this result\./.test(r.report) && /Of that 1, the stage now is the same as the real stage in 1, too high in 0 and too low in 0\./.test(r.report), 'the sentences are right for one exchange', r.report);
    const sc = await p.eval(`const all = [...document.querySelectorAll('.dlb-count .dlb-scroll')]; return { n: all.length, ok: all.every((d) => d.getAttribute('tabindex') === '0' && d.getAttribute('role') === 'region' && (d.getAttribute('aria-label') || '').length > 10 && d.getAttribute('aria-label') === d.querySelector('caption').textContent) };`);
    ok(sc.n >= 3 && sc.ok, 'every table that can scroll sideways is a region with a name that the keyboard can reach', sc);
    await p.eval(ADD('xy.jsonl', L.flatMap((l) => [JSON.stringify({ ...l, reviewer: 'XY', when: '2026-11-18T10:00:00.000Z' }), JSON.stringify({ ...l, reviewer: 'XY', item: l.item + 'b', when: '2026-11-18T10:00:00.000Z' })]).join('\n')));
    r = await p.eval(READ);
    ok(/XY: 4 readings checked, of 2 exchanges/.test(r.report) && /Only 2 exchanges checked: too few to trust\./.test(r.report), 'one exchange checked under two readings counts once for "too few to trust", and the table says readings and exchanges', r.report.slice(0, 600));
    await p.eval(FORGET);
    // a file that is too big, too many files, too many names: said, and the sentence stays
    await p.eval(`const input = document.querySelector('.dlb-count input[type=file]'); const dt = new DataTransfer(); dt.items.add(new File([new Uint8Array(6 * 1024 * 1024)], 'huge.jsonl', { type: 'text/plain' })); input.files = dt.files; input.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 900)); return 1;`);
    ok(/huge\.jsonl is too big to read here\./.test((await p.eval(READ)).note), 'a file that is too big is refused with a sentence that stays', (await p.eval(READ)).note);
    await p.eval(ADD_MANY(25));
    ok(/20 files added/.test((await p.eval(READ)).note) && /Only 20 files can be added in all\./.test((await p.eval(READ)).note), 'more than 20 files: the page says that only 20 can be added', (await p.eval(READ)).note);
    await p.eval(FORGET);
    const names30 = Array.from({ length: 30 }, (_, k) => JSON.stringify({ ...L[0], reviewer: 'N' + k })).join('\n');
    await p.eval(ADD('names.jsonl', names30));
    r = await p.eval(READ);
    ok(/1 file added: 20 lines read, 10 lines not read\./.test(r.note) && (r.report.match(/: \d+ exchanges? checked/g) || []).length === 20 && /Only 20 names are counted\./.test(r.report), 'a file with 30 names is read for 20 of them, 20 names are counted and the page says so', { note: r.note });
    await p.eval(FORGET);
    // forced colours: the chosen answer still shows
    await p.cdp('Emulation.setEmulatedMedia', { features: [{ name: 'forced-colors', value: 'active' }] });
    const fc = await p.eval(`const s = document.querySelector('.dlb-ex .seg input:checked + span'); const c = getComputedStyle(s); return { style: c.outlineStyle, width: c.outlineWidth };`);
    await p.cdp('Emulation.setEmulatedMedia', { features: [{ name: 'forced-colors', value: 'none' }] });
    ok(fc.style === 'solid' && parseFloat(fc.width) >= 2, 'in high-contrast colours the chosen answer has an outline', fc);
    // closing and opening again: the answers stay while the result stays; the focus goes back to the button of the tab
    await p.eval(`document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));` + wait(500));
    ok(!(await p.eval(`return !!document.querySelector('.rv-overlay');`)), 'Escape closes Review');
    ok(await p.eval(`return document.activeElement && document.activeElement.hasAttribute('data-check-reading');`), 'the focus goes back to the button of the tab that opened Review');
    await p.eval(`document.querySelector('[data-check-reading]').click();` + wait(900));
    r = await p.eval(READ);
    ok(r.done[1] === '1 of 3 answered.' && r.name === 'AB', 'the answers and the name are still there when Review is opened again', r);
    // an id that would break a selector must not stop Review from opening
    await p.eval(`document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));` + wait(400));
    await p.eval(`const m = await import('./js/review_open.js'); m.openReview('label:E001"]'); await new Promise((r) => setTimeout(r, 900)); return 1;`);
    r = await p.eval(READ);
    ok(r.overlay && r.section && r.cards === 2, 'an odd id in the request does not stop Review from opening', r);
    ok(p.logs.length === 0, 'no error in the console', p.logs);
    await p.close();
  }
  {
    // a different exchange on show: the button of the tab asks for that one
    const p = await open();
    await p.eval(RUN);
    await p.eval(`document.querySelectorAll('.tf-ex')[1].click();` + wait(300));
    await p.eval(`document.querySelector('[data-check-reading]').click();` + wait(900));
    ok((await p.eval(READ)).focus === 'E002', 'with the second exchange on show, Review opens on the second card');
    await p.close();
  }
  {
    // a long talk, only a stretch of it listed: the questions say which messages the numbers are about
    const p = await open();
    await p.eval(RUN);
    await p.eval(`const mod = await import('./js/review_labels.js'); const mk = () => { const msgs = Array.from({ length: 36 }, (_, i) => ({ n: 45 + i, speaker: 'P' + (1 + (i % 2)), t: null, band: i % 9 === 0 ? 3 : 1, stance: i === 0 ? 'none' : 'disagree', stage_now: 'S3', what: 'x', answers: i ? 44 + i : null, answers_speaker: 'P1', quote: null })); return { exchanges: [{ episode_id: 'E001', fp: 'abc', ns: [], window: { from_n: 45, to_n: 80, total: 80, shown: 36 }, summary: { messages: 80, replies: 79, disagreeing: 40, agreeing: 0, highest_stage: 'S3', highest_now: 'S3', calm_disagreement: false }, messages: msgs }], stages: { S3: 'Escalating conflict' }, version: 'x' }; };
      const host = document.createElement('div'); host.id = 'lb-test'; document.querySelector('main').append(host); host.append(mod.labelsSection({ talk_flow: mk() })); await new Promise((r) => setTimeout(r, 300)); return 1;`);
    const long = await p.eval(`const c = document.querySelector('#lb-test .dlb-ex'); return { title: c.querySelector('h4').textContent, legends: [...c.querySelectorAll('.dlb-ask > fieldset.pg-q:not(.dlb-way) legend')].map((l) => l.textContent) };`);
    ok(/Exchange #1, 80 messages \(45 to 80 listed\), stage S3/.test(long.title) && /in all 80 messages: the tab counts 40 of 79 replies/.test(long.legends[0]) && /in messages 45 to 80: the tab marks 4 messages as attacks/.test(long.legends[1]) && long.legends.every((t) => t.split(/(?<=[.?!])\s/).every((s) => s.split(/\s+/).length <= 26)), 'for a talk longer than the listed stretch the questions say which messages the numbers are about, and each sentence is short', long);
    // a talk where the tab found no disagreement and no sharp message, at S0: the only way a wrong answer can go is chosen at once, but a wrong stage always has to name the stage
    await p.eval(`const mod = await import('./js/review_labels.js'); const msgs = [1, 2, 3].map((k) => ({ n: k, speaker: 'P' + (1 + (k % 2)), t: null, band: 1, stance: k === 1 ? 'none' : 'agree', stage_now: 'S0', what: 'x', answers: k === 1 ? null : k - 1, answers_speaker: 'P1', quote: null }));
      const T = { exchanges: [{ episode_id: 'E001', fp: 'abc123abc123', ns: [1, 2, 3], window: { from_n: 1, to_n: 3, total: 3, shown: 3 }, summary: { messages: 3, replies: 2, disagreeing: 0, agreeing: 2, highest_stage: 'S0', highest_now: 'S0', calm_disagreement: false }, messages: msgs }], summary: { left_out: 3 }, stages: { S0: 'Constructive / neutral', S1: 'Emerging tension', S2: 'Hostile incident', S3: 'Escalating conflict', S4: 'Polarization / breakdown' }, version: 'x', rules: 'r0r0r0r0' };
      document.getElementById('lb-test').replaceChildren(mod.labelsSection({ talk_flow: T })); await new Promise((r) => setTimeout(r, 200)); return 1;`);
    await p.eval(pickRadio(0, 0, 'wrong')); await p.eval(pickRadio(0, 1, 'wrong')); await p.eval(pickRadio(0, 2, 'wrong'));
    const q0 = await p.eval(READ);
    ok(q0.wayChecked[0].join('|') === 'too_few|missed|' && q0.wayOptions[0][2].join() === 'S1 Emerging tension,S2 Hostile incident,S3 Escalating conflict,S4 Polarization / breakdown' && q0.done[0] === '3 of 3 answered. Choose the way or the stage for 1 Wrong answer.',
      'where only one way is possible it is chosen at once, but a Wrong stage has to name the stage (at S0 it can be any of the other four)', q0);
    await p.eval(pickWay(0, 2, 'S2'));
    await p.eval(CATCH);
    await p.eval(TYPE('AB'));
    await p.eval(`document.querySelector('.dlb-card .pg-teach .btn-primary').click();` + wait(300));
    const sl = JSON.parse((await p.eval(LAST)).trim().split('\n')[0]);
    ok(sl.v === 2 && sl.truth.stage === 'S2' && sl.way.stage === 'too_low' && sl.way.stance === 'too_few' && sl.way.said === 'missed' && typeof sl.xkey === 'string' && sl.xkey.length > 4 && sl.reader.rules === 'r0r0r0r0',
      'a Wrong stage is written with the stage it really was and the way (too low) made from it; the line has the key of the exchange and the id of the rules', sl);
    // a label file about an exchange that is not in this result: said, with the reasons, and that the result left some out of its list
    const gone = await p.eval(`const lm = await import('./js/label_model.js'); const T2 = { version: 'x', rules: 'r0r0r0r0', exchanges: [] }; const ex2 = { episode_id: 'E009', fp: 'zzzzzzzzzzzz', ns: [90, 91, 92], window: { from_n: 90, to_n: 92, total: 3, shown: 3 }, summary: { messages: 3, replies: 2, disagreeing: 1, agreeing: 1, highest_stage: 'S3', highest_now: 'S3', calm_disagreement: false }, messages: [] }; return JSON.stringify(lm.labelLine(T2, ex2, { stage: 'right' }, { reviewer: 'QQ', when: '2026-11-18T10:00:00.000Z' }));`);
    await p.eval(`document.querySelector('.dlb-count > summary').click();` + wait(200));
    await p.eval(ADD('qq.jsonl', gone));
    const rq = (await p.eval(READ)).report;
    ok(/QQ: the added files name a real stage for 1 exchange\. 0 of those are in this result\./.test(rq) && /1 of those is not in this result\. Another chat or time frame, a different split of the exchange, or being one of the 3 left out of the list can cause this\./.test(rq), 'a label of an exchange that is not in the result says why it may be missing, and counts the exchanges the result left out of its list', rq);
    ok(p.logs.length === 0, 'no error in the console (long talk)', p.logs);
    await p.close();
  }
  {
    // a phone and big text
    const q = await open({ width: 320, height: 700, touch: true });
    await q.eval(RUN);
    const tools = await q.eval(`const a = document.querySelector('[data-check-reading]').getBoundingClientRect(), b = document.querySelector('.tf-tools .cf-info').getBoundingClientRect(); const w = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)), h = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top)); return { overlap: w * h, a: Math.round(a.width), b: Math.round(b.width) };`);
    ok(tools.overlap === 0, 'at 320 px the info button does not cover the button that checks the reading', tools);
    await q.eval(`document.querySelector('[data-check-reading]').click();` + wait(900));
    await q.eval(pickRadio(0, 2, 'wrong')); await q.eval(pickWay(0, 2, 'S2'));                                       // the radios of the stage and the stage table show
    await q.eval(`document.querySelector('.dlb-count > summary').click();` + wait(200));
    const s = await q.eval(`const small = [...document.querySelectorAll('.dlb-card button, .dlb-card summary, .dlb-card .seg label, .dlb-card input[type=text]')].filter((e) => e.offsetParent !== null && e.getBoundingClientRect().height < 43.5).map((e) => [e.tagName, (e.textContent || '').trim().slice(0, 16), Math.round(e.getBoundingClientRect().height)]); const sc = document.querySelector('.rvq-scroll'); return { small, sideways: sc ? sc.scrollWidth > sc.clientWidth + 1 : null, page: document.documentElement.scrollWidth <= innerWidth };`);
    ok(s.small.length === 0 && s.sideways === false && s.page, 'at 320 px every control is 44 px high and nothing sticks out sideways', s);
    await q.eval(`document.documentElement.style.fontSize = '32px'; await new Promise((r) => setTimeout(r, 400)); return 1;`);
    const big = await q.eval(`const out = [...document.querySelectorAll('.dlb-card *')].filter((e) => !e.closest('.dlb-scroll') && e.getBoundingClientRect().right > innerWidth + 1 && e.getBoundingClientRect().width > 0).map((e) => e.tagName + '.' + (e.className.baseVal !== undefined ? e.className.baseVal : e.className)); const sc = document.querySelector('.rvq-scroll'); return { n: out.length, out: out.slice(0, 5), sideways: sc.scrollWidth > sc.clientWidth + 1 };`);
    ok(big.n === 0 && big.sideways === false, 'with the text at 200% on a narrow screen nothing of the section is cut off at the right and the layer does not scroll sideways', big);
    await q.eval(`document.documentElement.style.fontSize = '64px'; await new Promise((r) => setTimeout(r, 400)); return 1;`);
    const huge = await q.eval(`const box = document.querySelector('.rvq-scroll').getBoundingClientRect(); const out = [...document.querySelectorAll('.dlb-card *')].filter((e) => !e.closest('.dlb-scroll') && e.getBoundingClientRect().right > box.right + 1 && e.getBoundingClientRect().width > 0).map((e) => e.tagName + '.' + (e.className.baseVal !== undefined ? e.className.baseVal : e.className)); return { n: out.length, out: out.slice(0, 5) };`);
    ok(huge.n === 0, 'with the text at 400% on a narrow screen nothing of the section sticks out of the layer', huge);
    await q.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `FAILED: ${count} labelling checks, ${bad} failed` : `ok: ${count} labelling checks passed`);
process.exit(bad ? 1 : 0);
