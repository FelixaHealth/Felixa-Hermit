// Checks for the second wave of fixes (check.mjs runs these). They need no browser:
//   - FRONT-02  the AI-finished note: a finding that a check moved to a later level "moved to a higher level", it is not "removed" (the comparison goes through viewAt, like the page does)
//   - FRONT-01  one upload is kept: the others this page was given are let go of (forget.js, adoptUpload and keepOnly)
//   - FRONT-04  a delete that did not work is never "deleted": the ids stay in the note and are tried again (forget.js, release and retryOwed)
//   - D5        a page that goes into the back/forward cache stops a run that is going on, and keeps the results and the upload (leavePlan, onPageHide, takeLeft)
//   - the words (the ticks, the danger note, the leave note, the flag and pattern words, the one name of the Claude command), the printed report, the first Tab
// The page itself is tried in a real Chrome with tests/wave2_ui.mjs (the fake backend) and tests/audit_live.mjs (a real server).
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// The shared words, as the brief for this wave wrote them. Every one is checked letter for letter, here and in the page.
export const WORDS = {
  TICK_CLAUDE: 'My chat text and any question I type go to Anthropic through my Claude login. People are shown as P1 and P2, and names written inside a message are replaced where they can be found, not every name. Common emails, phone numbers, links and addresses are hidden, not every kind.',
  TICK_ANTHROPIC: 'My chat text and any question I type go to Anthropic. People are shown as P1 and P2, and names written inside a message are replaced where they can be found, not every name. Common emails, phone numbers, links and addresses are hidden, not every kind.',
  // the tick inside Ask Felixa: the page and the server say the very same words (wave 3, CO-03: the page used to have its own, shorter sentence). claude: through the Claude login (claude_cli), else the Anthropic API.
  CHAT_TICK_SERVER: (claude) => `My questions in this chat, and a summary of my file and results, are sent to Anthropic${claude ? ' through my Claude login' : ''}, with the people shown as P1 and P2 (a nickname or another spelling goes as I type it). Short quotes are sent only if I ask for them.`,
  DANGER_NOTE: 'Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some.',
  // the hint under the typed question on the Focus step (wave 3, P-06): "may", and "often": measured, a question with I, me or my stayed on this computer in 37 of 50 cases, not in all
  FOCUS_HINT_AI: 'Felixa matches your words to the closest categories. Words you type here may go to the AI engine you picked. A question with words like I, me or my often stays on this computer.',
  LEAVE_NOTE: 'The run was stopped when you left the page. Run it again if you want it.',
  DELETE_FAILED_TOAST: 'PTB could not delete it. It forgets the chat within about an hour.',
};

export async function wave2Checks({ need, read }) {
  // the file without its comments (a comment that starts a line, or follows code after a space; a /* inside a string such as image/* is not a comment)
  const code = (f) => read(f).replace(/^\s*\/\/.*$/gm, '').replace(/^\s*\/\*[\s\S]*?\*\//gm, '').replace(/\s\/\/ .*$/gm, '');
  const steps = code('js/steps.js'), app = code('js/app.js'), chat = code('js/chat.js'), ui = code('js/ui.js'), results = code('js/results.js'), lensSrc = code('js/lens.js'), mock = code('js/mock.js');

  /* ---------- the words, letter for letter ---------- */
  const W = await import('../js/wording.js');
  need(W.TICK_CLAUDE === WORDS.TICK_CLAUDE && W.TICK_ANTHROPIC === WORDS.TICK_ANTHROPIC, 'words: the two ticks of the Engine step are the agreed words, letter for letter');
  need(W.chatTick('claude_cli') === WORDS.CHAT_TICK_SERVER(true) && W.chatTick('anthropic') === WORDS.CHAT_TICK_SERVER(false) && W.CHAT_TICK_CLAUDE === WORDS.CHAT_TICK_SERVER(true) && W.CHAT_TICK_ANTHROPIC === WORDS.CHAT_TICK_SERVER(false), 'words: the tick inside Ask Felixa is the server\'s sentence, letter for letter (one for the Claude login, one for the Anthropic API)');
  need(W.DANGER_NOTE === WORDS.DANGER_NOTE && W.LEAVE_NOTE === WORDS.LEAVE_NOTE && W.DELETE_FAILED_TOAST === WORDS.DELETE_FAILED_TOAST, 'words: the danger note, the leave note and the toast of a failed delete are the agreed words');
  const mockOptions = JSON.parse(read('mock/options.json'));
  need(mockOptions.engines.find((e) => e.key === 'claude_cli').consent_text === WORDS.TICK_CLAUDE && mockOptions.engines.find((e) => e.key === 'anthropic').consent_text === WORDS.TICK_ANTHROPIC, 'words: the mock options carry the same two ticks');
  need(/CLOUD_TICK = \{ claude_cli: TICK_CLAUDE, anthropic: TICK_ANTHROPIC, openai: TICK_OPENAI \}/.test(steps) && /eng\(key\)\?\.consent_text \|\| CLOUD_TICK\[key\]/.test(steps), 'words: the Engine step shows the server\'s words first, else the same ticks');
  need(/chat_consent_text \|\| chatTick\(key\)/.test(chat) && /h\('span', null, e\.tick\)/.test(chat) && !/Short quotes go only if I ask for them|I use \$\{/.test(chat), 'words: Ask Felixa asks its tick with the server\'s words first (chat_consent_text), else the one sentence from wording.js');
  const everyJs = ['app', 'steps', 'results', 'chat', 'ui', 'errors', 'live', 'lens', 'mock', 'patterns', 'review', 'review_core', 'review_admin', 'meter', 'wording'].map((n) => [n, code(`js/${n}.js`)]);
  for (const [n, c] of everyJs) {
    need(!/The people are sent as P1 and P2|other names in messages are not hidden/.test(c), `words: ${n}.js has none of the old tick (it said the names were hidden)`);
    need(!/set aside and not read|PTB does not read these|Some messages talk about threats/.test(c), `words: ${n}.js does not say that messages with danger words are "not read" as if that were certain`);
    need(!/PTB did not answer/.test(c), `words: ${n}.js has no "did not answer" for a delete that failed`);
  }
  need(/\$\{DANGER_NOTE\}/.test(ui) && /It counts the ones it sets aside/.test(ui), 'words: the help says the danger note (clear words, and it can miss some); the Review step no longer repeats it (owner request 2026-11-09)');
  need(!/u\.preview/.test(steps), 'words: the Upload page no longer shows the first messages (owner request 2026-11-09), so there is no [message withheld] row to explain');
  need(/If you go to another site and come Back, the results may still be here, but a run that was going on is stopped\./.test(ui), 'words: the help says what going to another site does (the results may be here, a run is stopped)');

  // the Focus step: where the words typed go
  need(/S\.engine\.key === 'rules' \? FOCUS_HINT_RULES : FOCUS_HINT_AI/.test(steps) && W.FOCUS_HINT_RULES === 'Felixa matches your words to the closest categories on this computer.' && W.FOCUS_HINT_AI === WORDS.FOCUS_HINT_AI, 'focus: the hint says the typed words MAY go to the AI engine when one is picked (not all of them do), and stay on this computer with word rules');
  need(/Felixa checks \$\{plural\(a\.active, 'flag'\)\} here/.test(steps) && !/plural\(a\.active, 'pattern'\)/.test(steps), 'focus: "Felixa checks 13 flags here" (it counts flags, not patterns)');
  // the Results page: flags are flags and patterns are patterns
  need(/How strong is each flag\? 1 is Low and 5 is Very high\./.test(results) && /'What this flag looks like'/.test(results) && /'How strong is this flag\?'/.test(results) && /Questions this flag helps answer/.test(results), 'results: the strength of a flag is the strength of a flag (not "pattern")');
  need(!/How strong is each pattern|What this pattern looks like|How strong is this pattern/.test(results + ui + code('js/review.js')), 'results, help and review: no "How strong is this pattern" and no "What this pattern looks like" for a flag');
  // the Engine step
  need(!/I have an Anthropic API key/.test(steps) && !/showApi/.test(steps + code('js/state.js')) && /const apiShown = \(\) => \{ const a = eng\('anthropic'\); return !!a && \(a\.available \|\| S\.keyHeld \|\| S\.engine\.key === 'anthropic'\); \}/.test(steps), 'engine: no link that offers an Anthropic key when no key exists (the card and the line are both hidden)');
  need(!/claude command/.test(steps + code('js/errors.js') + read('mock/options.json')) && /The Claude command was not found/.test(steps), 'engine: one name for the command, "the Claude command", everywhere in the Engine step, the errors and the mock');
  // the Upload step
  need(/Nothing leaves this computer unless you pick a cloud engine and tick the box\./.test(steps) && !/The file stays on this computer/.test(steps) && /A made-up work chat\./.test(steps), 'upload: the line under the drop box is hedged like the line on the progress page; the sample is a made-up work chat');

  /* ---------- FRONT-02: moved is not removed, through viewAt like the page ---------- */
  const lens = await import('../js/lens.js'), live = await import('../js/live.js');
  const F = (key, min, level = 3) => ({ key, min_level: min, risk: { level }, confidence: { band: 'likely' } });
  const P = (id, key, a, b, min) => ({ id, key, min_level: min, source: 'rules', span: { from_n: a, to_n: b }, mechanism: { steps: [{ n: a }, { n: b }] } });
  const H = (c, n, min) => ({ category_id: c, min_level: min, evidence: [{ n }] });
  const say = (q, f, lv) => live.describeChange(live.diffResults(lens.viewAt(q, lv), lens.viewAt(f, lv)));       // what finishRun does (steps.js)
  const full = (flags, patterns = [], hints = []) => ({ flags, patterns, hints });        // a result after widest(): every item, at every level
  const server = (flags, patterns, hints, level) => ({ flags: flags.filter((x) => x.min_level <= level), patterns: patterns.filter((x) => x.min_level <= level), hints: hints.filter((x) => x.min_level <= level), candidates: { flags, patterns, hints } });
  const MOVED1 = '1 flag moved to a higher level. Move the meter to see it.';
  need(say(full([F('a', 2)]), full([F('a', 3)]), 2) === MOVED1, 'moved: the checker\'s one line through viewAt (a flag that a check moved from Level 2 to 3)');
  need(say({ ...full([F('a', 2)]), candidates: { flags: [F('a', 2)], patterns: [], hints: [] } }, { ...full([F('a', 3)]), candidates: { flags: [F('a', 3)], patterns: [], hints: [] } }, 2) === MOVED1, 'moved: the same with a result that still carries candidates');
  for (let lv = 1; lv <= 4; lv++) {
    for (const to of [2, 3, 4]) {
      if (to <= lv) continue;
      for (const from of [1, 2, 3]) {
        if (from > lv || from >= to) continue;
        need(say(full([F('a', from), F('b', from)]), full([F('a', to), F('b', to)]), lv) === '2 flags moved to a higher level. Move the meter to see them.', `moved: at Level ${lv} two flags that go from Level ${from} to Level ${to} moved, they are not removed`);
      }
    }
  }
  need(say(full([F('a', 2), F('b', 2)]), full([F('a', 2), F('b', 2)]), 2) === 'The AI found nothing new, so your results stay the same.', 'moved: nothing moved, nothing is said');
  need(say(full([F('a', 2), F('b', 2)]), full([F('a', 2)]), 2) === '1 flag was removed.', 'moved: a flag that is gone from the result too is removed');
  need(say(full([F('a', 2), F('b', 2), F('c', 1)]), full([F('c', 1)]), 2) === '2 flags were removed.', 'moved: two removed');
  need(say(full([F('a', 2), F('b', 2)]), full([F('a', 4)]), 2) === '1 flag was removed. 1 flag moved to a higher level. Move the meter to see it.', 'moved: one removed and one moved are told apart');
  need(say(full([F('a', 2)]), full([F('a', 3), F('z', 1)]), 2) === '1 flag was added. 1 flag moved to a higher level. Move the meter to see it.', 'moved: one added and one moved');
  need(say(full([F('a', 2)]), full([]), 4) === '1 flag was removed.' && say(full([F('a', 2)]), full([F('a', 1)]), 2) === 'The AI found nothing new, so your results stay the same.', 'moved: Level 4 sees every flag, so nothing there can only move');
  need(say(full([], [P('p1', 'guilt_cycle', 5, 9, 2)]), full([], [P('p1', 'guilt_cycle', 5, 9, 3)]), 2) === '1 pattern moved to a higher level. Move the meter to see it.', 'moved: a pattern that a check moved to a later level');
  need(say(full([F('a', 2)], [P('p1', 'guilt_cycle', 5, 9, 2)]), full([F('a', 3)], [P('p1', 'guilt_cycle', 5, 9, 4)]), 2) === '1 flag and 1 pattern moved to a higher level. Move the meter to see them.', 'moved: a flag and a pattern together');
  need(say(full([F('a', 2)], [], []), full([F('a', 3)], [], [H('C1', 3, 3), H('C2', 5, 3)]), 2) === '1 flag moved to a higher level. Move the meter to see it.', 'moved: hints that show only at a higher level are not "new" at this level');
  // a result as the real server sends it (the lists hold the chosen level, candidates hold everything), widened like the page does
  const qs = lens.widest(server([F('a', 2), F('b', 2), F('c', 3)], [], [], 2)), fs = lens.widest(server([F('a', 3), F('b', 4), F('c', 3), F('d', 2)], [], [], 2));
  need(say(qs, fs, 2) === '1 flag was added. 2 flags moved to a higher level. Move the meter to see them.', 'moved: through widest() and viewAt, a server result with candidates');
  need(live.changeFrom(live.diffResults(lens.viewAt(qs, 2), lens.viewAt(fs, 2))).text.split(/(?<=\.)\s/)[0] === '1 flag was added.' && say(full([F('a', 2), F('b', 2)]), full([F('a', 3), F('b', 3)]), 2).split(/(?<=\.)\s/)[0] === '2 flags moved to a higher level.', 'moved: the toast shows the first sentence');
  need(lens.viewAt(null, 2).candidates.flags.length === 0 && lens.viewAt({}, 3).candidates.patterns.length === 0 && Array.isArray(lens.viewAt(full([F('a', 2)]), 1).candidates.flags) && lens.viewAt(full([F('a', 2)]), 1).flags.length === 0 && lens.viewAt(full([F('a', 2)]), 1).candidates.flags.length === 1, 'moved: viewAt keeps every item in candidates, also what the level hides, and survives no result');
  need(/diffResults\(viewAt\(quick, lv\), viewAt\(R, lv\)\)/.test(steps), 'moved: finishRun compares the two views at the level that is shown, as before');

  // the answers: a fact that can be printed, and a hint for the screen
  {
    const fk = (key, v, cats, min) => ({ key, categories: cats, risk: { value: v, level: Math.round(v), level_name: 'x' }, behaviour: { name: `B ${key}` }, in_context: true, min_level: min });
    const R = { flags: [fk('a', 4, ['C1'], 3), fk('b', 3, ['C1'], 4)], focus: { answers: [{ category_id: 'C1', question: 'q1', state: 'found', flag_keys: ['a', 'b'], summary: 'found two', strongest: { level: 4 } }, { category_id: 'C2', question: 'q2', state: 'found', flag_keys: [], summary: 'found none', strongest: null }] } };
    const at2 = lens.answersAt(R, lens.viewAt(R, 2).flags), at3 = lens.answersAt(R, lens.viewAt(R, 3).flags);
    need(at2[0].lens_note === '2 flags show at a higher level.' && at2[0].lens_hint === 'Move the meter up to see more.' && !/meter|filter|pick|click|press/i.test(at2[0].lens_note), 'print: the note under an answer is a fact ("2 flags show at a higher level."), the instruction is apart');
    need(at3[0].lens_note === '1 more shows at a higher level.' && !at3[0].lens_hint && !/meter/i.test(at3[0].lens_note), 'print: when some flags show, the note is a fact too');
    need(at2[1].lens_note === '' && at2[1].lens_hint === 'Move the meter up to see more.', 'print: with no flag key at all there is only the hint for the screen');
    need(/a\.lens_note \|\| a\.lens_hint/.test(code('js/asked.js')) && /a\.lens_hint \? screenOnly\(/.test(code('js/asked.js')), 'print: the page puts the hint in a sentence that is hidden on paper');
  }
  {
    // a sentence that tells the reader to use a control is wrapped in screenOnly(...) (a span that print.css hides); outside those calls it is nowhere on the page
    const wrapped = ["screenOnly(' Pick one to filter.')", "screenOnly(' Move the meter up.')", "screenOnly(' Pick one in the Engine step and run again to try it.')", "screenOnly(' Turn on the switch above to see them.')", "screenOnly('Try clearing a filter. ')",
      'screenOnly(` Turn on "Also show other patterns Felixa found" to see ${hiddenOthers === 1 ? \'it\' : \'them\'}.`)'];
    for (const w of wrapped) need(results.includes(w), `print: ${w.slice(0, 60)} is hidden on paper`);
    const rest = results.split('screenOnly(').map((part, i) => (i === 0 ? part : part.replace(/^(`(?:[^`\\]|\\.|\$\{[^}]*\})*`|'[^']*')\)/, ''))).join('');
    for (const phrase of ['Pick one to filter', 'Move the meter', 'Pick one in the Engine step', 'Turn on the switch', 'Turn on "Also show', 'Try clearing a filter']) need(!rest.includes(phrase), `print: "${phrase}" is nowhere on the page outside a sentence that is hidden on paper`);
    need(/h\('p', \{ class: 'no-print' \}, 'Run again with the AI to try the second look for hints\./.test(results), 'print: "Run again with the AI to try the second look" is hidden on paper');
  }
  need(/const screenOnly = \(text\) => h\('span', \{ class: 'no-print' \}, text\)/.test(code('js/asked.js')), 'print: screenOnly is a span with the class that print.css hides');

  // text from the server that tells the reader to use the meter: that sentence, and only that one, is for the screen
  {
    const S1 = 'Move the meter up to see weaker signs.';
    const cases = [
      ['Not detected: we looked at 37 messages and found no pattern. ' + S1, [['Not detected: we looked at 37 messages and found no pattern. ', false], [S1, true]]],
      [S1, [[S1, true]]],
      ['A. ' + S1 + ' B.', [['A. ', false], [S1 + ' ', true], ['B.', false]]],
      ['Move the meter to Level 4 to see weaker signs. Nothing here is proven.', [['Move the meter to Level 4 to see weaker signs. ', true], ['Nothing here is proven.', false]]],
      ['move the meter up. Fine.', [['move the meter up. ', true], ['Fine.', false]]],
      ['One. Two.  Move the meter!  Three?', [['One. Two.  ', false], ['Move the meter!  ', true], ['Three?', false]]],
      ['The meter is at Level 1. It shows clear patterns.', [['The meter is at Level 1. It shows clear patterns.', false]]],
      ['Nothing is said about it.', [['Nothing is said about it.', false]]],
      ['', [['', false]]],
      ['No full stop but ' + S1.slice(0, -1), [['No full stop but Move the meter up to see weaker signs', false]]],
      ['Move the meter up to see weaker signs', [['Move the meter up to see weaker signs', true]]],
      ['Please do not Move the meter now. Fine.', [['Please do not Move the meter now. Fine.', false]]],
      [`Line one.\n${S1}`, [['Line one.\n', false], [S1, true]]],
      ['Move the meter up. Move the meter down.', [['Move the meter up. Move the meter down.', true]]],
      ['Level 1... ' + S1, [['Level 1... ', false], [S1, true]]],
      ['Sorry! ' + S1 + ' Ok.', [['Sorry! ', false], [S1 + ' ', true], ['Ok.', false]]],
    ];
    cases.forEach(([text, want], i) => {
      const got = W.splitScreenOnly(text).map((p) => [p.text, p.screen]);
      need(got.map((p) => p[0]).join('') === text, `print: the parts of the text put together are the text (case ${i + 1})`, got);
      need(JSON.stringify(got) === JSON.stringify(want), `print: only a sentence that tells the reader to move the meter is for the screen (case ${i + 1})`, got);
    });
    need(W.splitScreenOnly(null).length === 1 && W.splitScreenOnly(undefined)[0].text === '' && W.splitScreenOnly(42)[0].text === '42', 'print: a missing text or a number does no harm');
    need(/printable\(b\.paragraph\)/.test(code('js/patterns.js')) && /printable\(n\)/.test(results) && /printable\(a\.summary\)/.test(code('js/asked.js')) && /export function printable\(text\)/.test(code('js/dom.js')), 'print: the big picture, the notes and the answers go through printable');
  }

  /* ---------- forget.js, with small stand-ins for the network and the browser storage ---------- */
  const was = { fetch: globalThis.fetch, ss: globalThis.sessionStorage, nav: Object.getOwnPropertyDescriptor(globalThis, 'navigator') };
  const calls = [], store = new Map();
  let reply = () => ({ ok: true, status: 200, body: '{"ok":true}' });
  globalThis.fetch = async (url, init = {}) => {
    calls.push(`${init.method} ${url}${init.keepalive ? ' keepalive' : ''}`);
    const r = reply(url, init);
    if (r === 'hang') return new Promise(() => {});
    if (r instanceof Error) throw r;
    return { ok: r.ok, status: r.status, text: async () => r.body };
  };
  globalThis.sessionStorage = { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => { store.set(k, String(v)); }, removeItem: (k) => { store.delete(k); } };
  const setLocks = (locks) => Object.defineProperty(globalThis, 'navigator', { value: { locks }, configurable: true, writable: true });
  setLocks(undefined);
  const OK = { ok: true, status: 200, body: '{"ok":true}' }, status = (n) => ({ ok: n < 400, status: n, body: JSON.stringify({ code: `http_${n}`, message: 'x' }) });
  try {
    const Fg = await import('../js/forget.js');
    const { S, defaults } = await import('../js/state.js');
    const fresh = () => { Object.assign(S, defaults()); calls.length = 0; store.clear(); Fg._testing.reset(); Fg._testing.timings({ answer: 80, retry: [25, 50, 75] }); reply = () => OK; setLocks(undefined); };
    const wait = (ms = 8) => sleep(ms);
    const note = () => (store.has('ptb-held') ? JSON.parse(store.get('ptb-held')) : null);

    /* ----- what one delete came to ----- */
    for (const [label, r, want] of [['200', OK, Fg.GONE], ['204 with no body', { ok: true, status: 204, body: '' }, Fg.GONE], ['404 (gone already)', status(404), Fg.GONE], ['400', status(400), Fg.REFUSED], ['401', status(401), Fg.REFUSED], ['403', status(403), Fg.REFUSED],
      ['409', status(409), Fg.REFUSED], ['422', status(422), Fg.REFUSED], ['429', status(429), Fg.REFUSED], ['500', status(500), Fg.REFUSED], ['502', status(502), Fg.REFUSED], ['503', status(503), Fg.REFUSED], ['504', status(504), Fg.REFUSED],
      ['network down', new Error('down'), Fg.UNREACHABLE], ['no answer', 'hang', Fg.SILENT]]) {
      for (const kind of ['job', 'upload']) {
        fresh(); reply = () => r;
        const got = await Fg.release(kind, `${kind}-id1234`);
        need(got === want, `delete: a ${label} for a ${kind} is "${want}"`, got);
        need((want === Fg.GONE) === (Fg._testing.owed().length === 0), `delete: ${label} for a ${kind}: the id is ${want === Fg.GONE ? 'not owed any more' : 'still owed'}`);
        Fg._testing.reset();
      }
    }
    fresh();
    need(await Fg.dropJob('job-id1234') === true && await Fg.dropUpload(null) === true && await Fg.dropJob('../x') === true, 'delete: the boolean helpers say true for gone, for nothing to delete, and for an id that is not a plain token (nothing is asked)');
    fresh(); reply = () => status(500);
    need(await Fg.dropJob('job-id1234') === false && await Fg.dropUpload('up-id1234') === false && await Fg.dropBoth({ job: 'job-id1234', upload: 'up-id1234' }) === false, 'delete: a refusal is false (the page never says "deleted")');
    fresh(); reply = (u) => (/jobs/.test(u) ? OK : status(500));
    need(await Fg.dropBoth({ job: 'job-id1234', upload: 'up-id1234' }) === false && JSON.stringify(Fg._testing.owed()) === '["upload:up-id1234"]', 'delete: when only one of the two is gone, the answer is false and the other stays owed');

    /* ----- the note keeps the ids, the page tries again ----- */
    for (const [label, bad] of [['the server says no (500)', status(500)], ['the network is down', new Error('down')], ['the server does not answer', 'hang'], ['the server says 403', status(403)]]) {
      fresh(); S.upload = { upload_id: 'up-1234' }; S.jobId = 'job-5678'; S.result = { stage: 'final' }; reply = () => bad;
      const answer = await Fg.letGoOfAll();
      need(answer === false, `retry: when ${label}, "Delete my upload" is not a success`);
      need(S.upload === null && S.jobId === null && S.result === null, `retry: when ${label}, the page is clean at once`);
      need(JSON.stringify(Object.keys(note() || {}).sort()) === '["job","page","upload"]' && note().job === 'job-5678' && note().upload === 'up-1234', `retry: when ${label}, the note in sessionStorage keeps the two ids (and the name of the page, and nothing else)`, note());
      const first = calls.length;
      reply = () => OK;                                                       // the server is back
      await wait(260);
      need(calls.length > first && calls.includes('DELETE /api/jobs/job-5678') && calls.filter((c) => /uploads\/up-1234/.test(c)).length >= 2, `retry: when ${label}, the page asks again by itself a little later`, calls);
      need(Fg._testing.owed().length === 0 && note() === null, `retry: when ${label}, once the server lets go the ids are not owed and the note is taken away`, [Fg._testing.owed(), note()]);
    }
    {
      fresh(); S.upload = { upload_id: 'up-1234' }; S.jobId = 'job-5678'; reply = () => status(500);
      await Fg.letGoOfAll(); await wait(400);
      const tries = calls.filter((c) => /jobs\/job-5678/.test(c)).length;
      need(tries === 4 && Fg._testing.owed().length === 2 && note() && note().upload === 'up-1234', 'retry: the page tries a first time and three times more, then stops; the ids stay owed and in the note for the next page of the tab', [tries, Fg._testing.owed()]);
      await wait(100);
      need(calls.filter((c) => /jobs\/job-5678/.test(c)).length === tries, 'retry: and then it does not keep asking');
      reply = () => OK; calls.length = 0;
      Fg.onPageHide({ persisted: false }); await wait(20);
      need(calls.includes('DELETE /api/jobs/job-5678 keepalive') && calls.includes('DELETE /api/uploads/up-1234 keepalive') && note() === null, 'retry: when the page goes away, it asks one more time with keepalive, and the note goes when the server lets go', [calls, note()]);
    }
    fresh(); S.upload = { upload_id: 'up-1234' }; reply = () => status(500);
    await Fg.letGoOfChat(); reply = () => OK; await wait(120);
    need(Fg._testing.owed().length === 0 && note() === null, '"Use a different chat" gets the same retry');

    /* ----- a page that died: the next page keeps the note until the server lets go ----- */
    {
      const dead = JSON.stringify({ page: 'deadpage1', job: 'job-old11', upload: 'up-old11' });
      fresh(); store.set('ptb-held', dead); setLocks({ query: async () => ({ held: [], pending: [] }) }); reply = () => status(500);
      need(await Fg.cleanStale() === true, 'stale: a page that died is cleaned up');
      await wait(10);
      need(note() && note().page !== 'deadpage1' && note().job === 'job-old11' && note().upload === 'up-old11', 'stale: if the server says no, the note stays, now under the name of this page', note());
      reply = () => OK; await wait(120);
      need(note() === null && Fg._testing.owed().length === 0, 'stale: and it is tried again until the server lets go');
    }

    /* ----- FRONT-01: one upload is kept ----- */
    {
      fresh();
      Fg.adoptUpload('up-first'); Fg.adoptUpload('up-second'); Fg.adoptUpload('up-third'); Fg.adoptUpload('not ok'); Fg.adoptUpload(undefined);
      need(Fg._testing.given().join() === 'up-first,up-second,up-third', 'upload set: every id the server gave the page is known, and a bad id is not');
      S.upload = { upload_id: 'up-second' };
      need(await Fg.keepOnly(Fg.idsOf().upload) === true, 'upload set: keepOnly says true when the server let go of the others');
      need(calls.length === 2 && calls.includes('DELETE /api/uploads/up-first') && calls.includes('DELETE /api/uploads/up-third') && !calls.some((c) => /up-second/.test(c)), 'upload set: the other uploads are deleted and the one that is kept is not', calls);
      need(Fg._testing.given().join() === 'up-second', 'upload set: and only the one that is kept is left');
      calls.length = 0; await Fg.keepOnly('up-second');
      need(calls.length === 0, 'upload set: a second keepOnly asks for nothing');
      reply = () => status(500);
      Fg.adoptUpload('up-lost'); await Fg.keepOnly('up-second');
      need(Fg._testing.owed().join() === 'upload:up-lost' && note().upload === 'up-second', 'upload set: an upload that could not be deleted stays owed (the note keeps what the page holds first)');
      reply = () => OK; await wait(120);
      need(Fg._testing.owed().length === 0, 'upload set: and is deleted when the server is back');
    }
    for (const order of [['A', 'B'], ['B', 'A'], ['A', 'B', 'C'], ['C', 'A', 'B']]) {
      fresh(); const ids = { A: 'up-aaaa', B: 'up-bbbb', C: 'up-cccc' };
      for (const k of order) { Fg.adoptUpload(ids[k]); S.upload = { upload_id: ids[k] }; await Fg.keepOnly(Fg.idsOf().upload); }
      const alive = Object.values(ids).filter((id) => Fg._testing.given().includes(id));
      const last = ids[order[order.length - 1]];
      need(alive.join() === last && calls.length === order.length - 1 && !calls.some((c) => c.endsWith(last)), `upload set: ${order.join(' then ')} answers: the last one is kept and each of the others is deleted once`, [alive, calls]);
    }
    fresh(); S.upload = { upload_id: 'up-1234' }; S.jobId = 'job-5678'; Fg.adoptUpload('up-1234'); Fg.adoptUpload('up-9999');
    await Fg.letGoOfAll();
    need(calls.length === 3 && calls.includes('DELETE /api/uploads/up-1234') && calls.includes('DELETE /api/uploads/up-9999') && calls.includes('DELETE /api/jobs/job-5678'), '"Delete my upload" lets go of the chat, its run and every other upload the page was given', calls);

    /* ----- D5: the page goes into the back/forward cache ----- */
    const ids = { job: 'job-5678', upload: 'up-1234' };
    need(JSON.stringify(Fg.leavePlan(ids, true, true)) === JSON.stringify([{ kind: 'job', id: 'job-5678' }]) && Fg.leavePlan(ids, true, false).length === 0 && Fg.leavePlan(ids, true).length === 0, 'leave: a page that only goes into the back/forward cache lets go of the run that is going on, and of nothing else');
    need(JSON.stringify(Fg.leavePlan(ids, false, true)) === JSON.stringify([{ kind: 'job', id: 'job-5678' }, { kind: 'upload', id: 'up-1234' }]) && Fg.leavePlan({ job: null, upload: 'up-1234' }, true, true).length === 0, 'leave: a page that really goes away lets go of both; a running page with no job id yet has nothing to stop');
    {
      fresh(); S.upload = { upload_id: 'up-1234' }; S.running = true; S.job = { token: {}, id: 'job-run1' }; S.jobId = 'job-run1'; S.result = { stage: 'rules', flags: [] };
      Fg.onPageHide({ persisted: true }); await wait();
      need(calls.length === 1 && calls[0] === 'DELETE /api/jobs/job-run1 keepalive', 'leave: going to another site while the AI reads stops the run (with keepalive) and asks for nothing else', calls);
      need(S.running === false && S.job === null && S.jobId === null && S.upload && S.upload.upload_id === 'up-1234' && S.result && S.result.stage === 'rules', 'leave: the page forgets the run at once (so nothing asks the server about it), and keeps the upload and the quick results');
      need(Fg.takeLeft() === true && Fg.takeLeft() === false, 'leave: the page remembers once that the run was stopped by leaving (app.js says so when the person comes Back)');
      need(note() && note().upload === 'up-1234', 'leave: the note keeps the upload for a Back');
    }
    {
      fresh(); S.upload = { upload_id: 'up-1234' }; S.jobId = 'job-5678'; S.result = { stage: 'final', flags: [] };
      Fg.onPageHide({ persisted: true }); await wait();
      need(calls.length === 0 && Fg.takeLeft() === false && S.jobId === 'job-5678' && S.result, 'leave: finished results and the upload are kept for a Back (nothing is deleted, nothing is said)');
    }
    {
      fresh(); S.upload = { upload_id: 'up-1234' }; S.running = true; S.job = { token: {}, id: 'job-run1' }; S.jobId = 'job-run1';
      Fg.onPageHide({ persisted: false }); await wait();
      need(calls.length === 2 && calls.every((c) => /keepalive$/.test(c)) && calls.includes('DELETE /api/jobs/job-run1 keepalive') && calls.includes('DELETE /api/uploads/up-1234 keepalive') && Fg.takeLeft() === false, 'leave: a page that really goes away still lets go of the run and the upload', calls);
    }
    {
      fresh(); S.upload = { upload_id: 'up-1234' }; S.running = true; S.job = { token: {}, id: 'job-run1', error: { title: 'We could not finish' } }; S.jobId = 'job-run1';
      Fg.onPageHide({ persisted: true }); await wait();
      need(calls.length === 0 && Fg.takeLeft() === false && S.job && S.job.error && S.running, 'leave: a run that failed is not "going on": its error screen stays, and nothing is said about leaving');
    }
    {
      fresh(); S.upload = { upload_id: 'up-1234' }; S.running = true; S.job = { token: {}, id: null }; S.jobId = null;
      Fg.onPageHide({ persisted: true }); await wait();
      need(calls.length === 0 && Fg.takeLeft() === false, 'leave: a run that is only being started (no id yet) has nothing to stop here (startRun lets go of it when its id comes, steps.js)');
    }
    {
      fresh(); S.upload = { upload_id: 'up-1234' }; S.running = true; S.job = { token: {}, id: 'job-run1' }; S.jobId = 'job-run1'; reply = () => status(500);
      Fg.onPageHide({ persisted: true }); await wait();
      need(Fg._testing.owed().join() === 'job:job-run1' && note() && note().job === 'job-run1', 'leave: if the stop could not be sent it is owed, and the note keeps it');
      reply = () => OK; await wait(120);
      need(Fg._testing.owed().length === 0, 'leave: and it is sent again');
    }
    {
      fresh(); Fg.adoptRead('read-abcd1234'); Fg.adoptRead('bad id!'); Fg.adoptRead('read-efgh5678'); Fg.releaseRead('read-efgh5678');
      need(Fg._testing.reads().join() === 'read-abcd1234', 'leave: the page knows the files the server is reading for it now (a bad id is not taken, and one that ended is let go of)', Fg._testing.reads());
      Fg.onPageHide({ persisted: false }); await wait();
      need(calls.length === 1 && calls[0] === 'DELETE /api/reading/read-abcd1234 keepalive', 'leave: a page that goes away while a file is read tells the server to stop reading it (with keepalive, and nothing else is deleted)', calls);
      fresh(); Fg.adoptRead('read-abcd1234'); S.upload = { upload_id: 'up-1234' };
      Fg.onPageHide({ persisted: true }); await wait();
      need(calls.length === 1 && calls[0] === 'DELETE /api/reading/read-abcd1234 keepalive' && S.upload && S.upload.upload_id === 'up-1234', 'leave: a page that is only put aside stops the reading too, and keeps its upload', calls);
      fresh(); Fg.onPageHide({ persisted: false }); await wait();
      need(calls.length === 0, 'leave: with no file being read, nothing about reading is sent', calls);
    }
    need(/adoptRead\(rd\.id\)/.test(code('js/steps.js')) && /releaseRead\(rd\.id\)/.test(code('js/steps.js')) && /api\.stopReading\(id, true\)/.test(code('js/forget.js')), 'leave: the Upload step tells forget.js when a reading begins and ends');
    need(/addEventListener\('pageshow', \(e\) => \{ if \(e\.persisted\) cameBack\(\); \}\)/.test(app) && /function cameBack\(\)/.test(app) && /if \(!takeLeft\(\)\) return;/.test(app) && /partialNote = \{ kind: 'left' \}/.test(app) && /S\.leftNote = true/.test(app), 'leave: app.js says so when the page comes Back (a note on the quick results, or on the Review step)');
    need(/left \? h\('p', null, LEAVE_NOTE\)/.test(results) && /S\.leftNote \? callout\('info', null, h\('p', null, LEAVE_NOTE\)\)/.test(steps), 'leave: the note is the agreed sentence, on the quick results and on the Review step');
    need(/MOCK && !\(persisted && run\)/.test(code('js/forget.js')), 'leave: the fake backend shows the same behaviour');
  } finally {
    globalThis.fetch = was.fetch;
    if (was.ss === undefined) delete globalThis.sessionStorage; else globalThis.sessionStorage = was.ss;
    if (was.nav) Object.defineProperty(globalThis, 'navigator', was.nav); else delete globalThis.navigator;
    const { S, defaults } = await import('../js/state.js'); Object.assign(S, defaults());
    (await import('../js/forget.js'))._testing.reset();
  }

  /* ---------- the page uses it ---------- */
  need(/if \(READING\.n && !made\)/.test(steps) && /if \(READING\.n\) \{ toast\(ONE_FILE_NOTE, true\); announce\(ONE_FILE_NOTE\); return; \}/.test(steps) && /\{ made: true \}/.test(steps), 'upload: a second file is not taken while one is read (the drop box, the paste button, the file dialog), but an upload that already exists is');
  need(/adoptUpload\(idsOf\(\)\.upload\); adoptUpload\(u\.upload_id\);/.test(steps) && /keepOnly\(idsOf\(\)\.upload\);/.test(steps) && /finally \{ READING\.n--; endRead\(mine\); \}/.test(steps), 'upload: after every answer only the new upload is kept, and the count of files being read always comes down');
  need(W.ONE_FILE_NOTE === 'Still reading the first file. Add the next one when it is done.', 'upload: the note for a second file is short and plain');
  need(/function go\(id, \{ push = true, focus = true \} = \{\}\)/.test(app) && /if \(focus\) \(main\.querySelector\('h1'\) \|\| main\)\.focus\(\{ preventScroll: true \}\)/.test(app) && /\{ push: false, focus: false \}/.test(app), 'focus: the title takes the focus when the person moves to another step, not when the page starts (the first Tab reaches "Skip to content")');
  need(/toast\(\(await answered\) \? reason : DELETE_FAILED_TOAST\)/.test(app) && /answered\.then\(\(ok\) => \{ if \(!ok\) toast\(DELETE_FAILED_TOAST\); \}\)/.test(app), 'delete: "Your upload was deleted." only when the server let go; every other answer shows the toast for a failed delete');
  need(/faildelete/.test(mock) && /export const heldUploads/.test(mock), 'mock: the fake backend can refuse a delete, and the page tests can ask which uploads it still holds');
}
