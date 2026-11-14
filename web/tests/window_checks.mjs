// Checks for the Focus step's "none" and fold, the model that reads the tracks, the words "Not detected", and the Empathy window (check.mjs runs these). They need no browser: the pure parts of the page are called as they are.
//   Focus     every card unticked is "none" (an empty pick used to fall back to "all"), all twelve ticked by hand are "all", a typed question still picks categories, and "none" with no track cannot go on
//   Tracks    the pass is timed and priced at the stronger model, the line under the title names the model, a row in which nothing was found says "Not detected"
//   Empathy   the window opens only for a row that carries the numbers it needs; it quotes no fixed figure of agreement (the figures come with the result: row.reading.agreement); it does not block the page (no scroll lock,
//             no history entry, show() from 1100 px and showModal() below it); the page reaches it through window.PTB_EMPATHY; the words of its two contents; the pure parts of the six signs
// The page itself is tried in a real Chrome with tests/tracks_ui.mjs (the fake backend).
import { S, defaults } from '../js/state.js';

export async function windowChecks({ need, read, root }) {
  const C = await import('../js/categories.js'), L = await import('../js/live.js'), W = await import('../js/wording.js'), E = await import('../js/empathy.js'), ER = await import('../js/empathy_read.js');
  const ids = Array.from({ length: 12 }, (_, i) => `cat${i + 1}`);
  const reset = (over = {}) => { Object.assign(S, defaults()); S.options = { categories: ids.map((id, i) => ({ id, name: `Question ${i + 1}`, question: `Is it ${i + 1}?`, sub_questions: [{ id: `${id}_a`, text: 'More?' }] })), tracks: [{ key: 'conflict', name: 'Conflict' }, { key: 'empathy', name: 'Empathy' }] }; Object.assign(S.focus, over); };

  // ---- Focus
  reset();
  need(C.activeCategoryIds() === null && C.focusMode() === 'all' && C.focusProblem() === null && C.focusPayload() === undefined && C.focusSummary().v === 'All categories', 'focus: the default is all, and nothing is sent');
  reset({ none: true });
  need(Array.isArray(C.activeCategoryIds()) && C.activeCategoryIds().length === 0 && C.focusMode() === 'none' && C.isNarrowed(), 'focus: every card unticked is none');
  need(JSON.stringify(C.focusPayload()) === '{"categories":[],"questions":[],"none":true}', 'focus: none is sent as an explicit field, not as an empty list');
  need(C.focusSummary().v === 'No categories' && C.focusProblem() === C.NOTHING_PICKED && C.NOTHING_PICKED === 'Pick a question or a track to go on.', 'focus: none and no track is a problem the page names (Next stays on and says so; Run on the Review step is off)');
  reset({ none: true, tracks: ['empathy'] });
  need(C.focusProblem() === null && C.focusSummary().v === 'No categories' && C.focusSummary().sub === 'tracking Empathy', 'focus: none with a track goes on');
  reset({ cats: ['cat2', 'cat5'] });
  need(C.focusMode() === 'some' && C.activeCategoryIds().join() === 'cat2,cat5' && C.focusPayload().categories.join() === 'cat2,cat5' && !('none' in C.focusPayload()), 'focus: a pick is a pick');
  reset({ cats: ids.slice() });
  need(C.focusMode() === 'all' && C.activeCategoryIds() === null && C.focusPayload() === undefined, 'focus: all twelve ticked by hand are all');
  reset({ none: true, text: 'do the replies get shorter after I ask?' });
  need(C.focusMode() !== 'none' && !(C.focusPayload() || {}).none, 'focus: a typed question still asks, whatever the cards say');
  reset({ none: true, cats: ['cat1'] });
  need(C.focusMode() === 'some' && !C.focusPayload().none, 'focus: a pick wins over none');
  reset({ allForced: true });
  need(C.focusMode() === 'all', 'focus: all, pressed on purpose, is all');

  // ---- the words
  const src = (f) => read(f);
  need(W.NO_CATEGORY_NOTE === 'No category was picked, so none was looked for. Only the tracks you ticked were read.', 'words: the sentence for a run with no category');
  const noStrong = ['js/results.js', 'js/lens.js', 'js/mock.js', 'js/steps.js', 'js/live.js', 'js/empathy.js'].filter((f) => /strong enough to show|Nothing shows for this question/.test(src(f).replace(/\/\/.*$/gm, '')));
  need(noStrong.length === 0, 'words: no text of the page says "strong enough to show" any more', noStrong);
  need(/label: 'Not detected'/.test(src('js/asked.js')) && /Not detected in what was read\./.test(src('js/results.js')) && /Not detected at this level\./.test(src('js/lens.js')), 'words: "Not detected" in the answer badge, the empty flags and the meter');

  // ---- the model that reads the tracks
  const em = { tracks: { messages_per_call: 30, seconds_per_call: { claude_cli: { haiku: 4.2, sonnet: 4.5 }, openai: { 'gpt-5-mini': 5.5, 'gpt-5': 7.0 }, ollama: { default: 31.0 } }, chars: { base: 2700, per_track: 500, per_message: 90 }, output_share: 0.03, share_read: 0.97,
    model: { claude_cli: { haiku: 'sonnet' }, openai: { 'gpt-5-mini': 'gpt-5' } } }, estimate: { overhead: 1, engines: { claude_cli: { calls_at_once: 1, reads_up_to: 2000 }, openai: { calls_at_once: 1, reads_up_to: 2000 }, ollama: { calls_at_once: 1, reads_up_to: 2000 } } } };
  need(L.tracksModelOf(em, 'claude_cli', 'haiku') === 'sonnet' && L.tracksModelOf(em, 'claude_cli', 'sonnet') === 'sonnet' && L.tracksModelOf(em, 'openai', 'gpt-5-mini') === 'gpt-5' && L.tracksModelOf(em, 'ollama', 'qwen2.5:7b') === 'qwen2.5:7b', 'model: the stronger one of the model of the run, the same one when it is already the stronger');
  need(L.tracksModelOf({ tracks: { model: { claude_cli: { haiku: 'sonnet' } } } }, 'anthropic', 'claude-opus-5-5') === 'claude-opus-5-5' && L.tracksModelOf({}, 'claude_cli', 'haiku') === 'haiku' && L.tracksModelOf(null, 'claude_cli', 'haiku') === 'haiku', 'model: a model that is not in the table, and an older server with no table, keep the model of the run');
  const pt = (model) => L.trackPass(em, 'claude_cli', model, 300, 1, undefined);
  need(pt('haiku').seconds === pt('sonnet').seconds && Math.abs(pt('haiku').seconds - Math.ceil(0.97 * 300 / 30) * 4.5) < 1e-9, 'model: the seconds of the pass are those of the stronger model whatever the run uses');
  const mode = { cost_points: { haiku: [[0, 0], [100, 0.01], [1000, 0.10]], sonnet: [[0, 0], [100, 0.2], [1000, 2.0]] }, key: 'screening' };
  const priced = (model) => L.trackPass(em, 'claude_cli', model, 300, 1, mode).usd;
  need(priced('haiku') > 0 && Math.abs(priced('haiku') - priced('sonnet')) < 1e-9, 'model: the price of the pass is the price of the stronger model whatever the run uses', [priced('haiku'), priced('sonnet')]);
  need(L.trackSource({ by: 'ai', read: 40, of: 40, model_label: 'Sonnet' }, { engineKey: 'claude_cli' }) === 'Read by the AI (Sonnet). It can be wrong.', 'model: the line under the title of the Tracks block names the model');
  need(L.trackSource({ by: 'ai', read: 30, of: 40, model_label: 'Sonnet' }, { engineKey: 'claude_cli' }) === 'Read by the AI (Sonnet): 30 of 40 messages. It can be wrong.' && L.trackSource({ by: 'ai', read: 40, of: 40 }, { engineKey: 'claude_cli' }) === 'Read by the AI. It can be wrong.', 'model: with the count, and without a model (an older server)');
  need(L.trackSource({ by: 'ai', read: 40, of: 40, model_label: '  ' }, { engineKey: 'ollama' }) === 'Read by the AI. It can be wrong.' && !/qwen/.test(L.trackSource({ by: 'ai', read: 1, of: 1, model_label: 'x'.repeat(80) }, { engineKey: 'ollama' })), 'model: an empty label says nothing, a long one is cut');

  // ---- "Not detected" on a track row
  need(L.TRACK_DIRECTION.none === 'Not detected' && L.trackDirKey({ hits: 0, read: 40, direction: 'too_few' }) === 'none' && L.trackDirKey({ hits: 0, read: 0, direction: 'too_few' }) === 'too_few' && L.trackDirKey({ hits: 2, read: 40, direction: 'too_few' }) === 'too_few' && L.trackDirKey({ hits: 9, read: 40, direction: 'fell' }) === 'fell', 'tracks: only a row that read messages and found none says "Not detected"');

  // ---- the Empathy window
  const row = { key: 'empathy', hits: 6, read: 40, marked: [1, 2], needs: { read: 12 }, series: [], examples: [] };
  need(E.hasWindow(row) && !E.hasWindow({ ...row, key: 'conflict' }) && !E.hasWindow({ ...row, marked: undefined }) && !E.hasWindow({ ...row, needs: undefined }) && !E.hasWindow(null), 'empathy: the window is for the Empathy row, and only when the server sent the numbers it needs (an older one sends none)');
  need(E.WINDOW_KEY === 'empathy' && E.OPEN_LABEL === 'Open the Empathy window' && E.WIDE_PX === 1100, 'empathy: the key, the label of the button and the width from which the window floats');
  need(E.TRUST === undefined && E.TRUST_LOCAL === undefined, 'empathy: the fixed figures of the old Tracks measurement are gone (the window shows reading.agreement)');
  need(E.refreshEmpathy({ tracks: [] }) === undefined && E.isEmpathyOpen() === false, 'empathy: refreshing with no window open does nothing');

  // ---- Focus: what a typed question does to the pick, and what Ask Felixa's "use these settings" does to none
  reset({ text: 'pressure and upset', subs: ['cat1_a'] });
  need(C.focusMode() === 'some' && C.activeCategoryIds().includes('cat1') && C.focusPayload().questions.join() === 'cat1_a', 'focus: an extra question that is ticked is still asked when the typed words narrow the categories (its category stays in the pick)');
  need(C.trackHint('claude_cli', true, true).endsWith('tracks you tick. See if they grow or fade.') && C.trackHint('claude_cli', true, false).endsWith('Optional.') && C.trackHint('rules', true, true).includes('Word rules find little') && !C.trackHint('rules', true, true).includes('Optional'), 'focus: with no category the track hint does not call a track optional');
  need((reset({ tracks: ['empathy'] }), C.trackReview('claude_cli', true)) === C.TRACK_REVIEW_AI && (reset({ none: true, tracks: ['empathy'] }), C.trackReview('claude_cli', true)) === C.TRACK_REVIEW_AI_ONLY && !/also/.test(C.TRACK_REVIEW_AI_ONLY), 'focus: with no category the Review line says that the AI reads the tracks (not that it also reads them)');
  need(W.NO_CATEGORY_REVIEW === 'No category was picked, so none will be looked for. Only the tracks you ticked will be read.', 'wording: the Review step says it in the future tense');
  const A = await import('../js/apply.js');
  reset({ none: true, tracks: ['empathy'] }); S.upload = { filename: 'x.txt', messages: 40, participants: [], has_times: true };
  A.applySettings({ focus: { categories: ['cat2'] } });
  need(C.focusMode() === 'some' && C.activeCategoryIds().join() === 'cat2', 'apply: a suggestion that names a category replaces none with that pick');
  reset({ none: true, tracks: ['empathy'] }); S.upload = { filename: 'x.txt', messages: 40, participants: [], has_times: true };
  A.applySettings({ focus: { categories: [] } });
  need(C.focusMode() === 'all' && C.focusPayload() === undefined, 'apply: a suggestion that names no category after none was set is "all", not none');

  // ---- the row labels: word rules say who looked
  need(L.trackDirLabel({ hits: 0, read: 40, source: 'rules', direction: 'too_few' }) === 'Not detected by word rules' && L.trackDirLabel({ hits: 0, read: 40, source: 'ai', direction: 'too_few' }) === 'Not detected' && L.trackDirLabel({ hits: 0, read: 40, direction: 'too_few' }) === 'Not detected' && L.trackDirLabel({ hits: 5, read: 40, source: 'rules', direction: 'rose' }) === 'Went up', 'tracks: a row the word rules read says "Not detected by word rules"; an older server (no source) and the AI say "Not detected"');

  // ---- the page's own files
  const parts = ['js/empathy.js', 'js/empathy_parts.js', 'js/empathy_read.js'], js = parts.map(src).join('\n'), css = src('css/empathy.css'), code = js.replace(/\/\/.*$/gm, '');
  need(!/innerHTML|insertAdjacentHTML|\beval\(/.test(js) && !/https?:\/\//.test(code) && !/https?:\/\//.test(css), 'empathy: text nodes only, no external address');
  need(/\.showModal\(\)/.test(js) && /\.show\(\)/.test(js) && /min-width: \$\{WIDE_PX\}px/.test(js) && /WIDE_PX = 1100/.test(js), 'empathy: show() from 1100 px wide, showModal() below it (the sheet, like Ask Felixa)');
  need(/'close'/.test(js) && /ptb:reset/.test(js) && /key === 'Escape'/.test(js) && /window\.PTB_EMPATHY = \{ refresh:.*close:/.test(js), 'empathy: closes on its own Escape and on Start over, and the page reaches it through window.PTB_EMPATHY { refresh, close }');
  need(!/pushState|history\.back|history\./.test(code) && !/lockPage|inert|classList\.add\('rv-open'/.test(code) && !/style\.overflow|overflow = /.test(code), 'empathy: the script makes no history entry itself (the floating panel holds none; the sheet gets one from review_kit.holdBack), no lockPage, no scroll lock (the page behind a floating window stays usable)');
  need(!/click', \(e\) => \{ if \(e\.target === dlg|pointerdown/.test(code), 'empathy: no click on the backdrop closes it');
  need(/html:has\(dialog\.emp-sheet\[open\]\)/.test(css) && !/html:has\(dialog\.emp-win\[open\]\)/.test(css) && /dialog\.emp-win\.emp-float \{ position: fixed/.test(css), 'empathy: only the sheet stops the page from scrolling; the floating panel is a fixed box');
  need(/<link rel="stylesheet" href="css\/empathy\.css">/.test(read('index.html')) && !/empathy_read|empathy_parts|mock_empathy/.test(read('index.html')), 'empathy: one style sheet linked, the scripts are modules loaded by empathy.js');
  need(/<link rel="stylesheet" href="css\/empathy\.css">/.test(read('index.html')), 'empathy: the style sheet is linked');
  const lines = [...js.matchAll(/\b(?:Messages read|With caring wording|Which way|How sure the AI was)\b/g)];
  need(lines.length >= 4, 'empathy: the tiles are there');
  const texts = code + '\n' + src('mock/empathy.json');
  for (const bad of ['safe', 'toxic', 'proof', 'diagnos', 'victim', 'abuser', 'accura', 'verdict', 'kappa', 'threshold', 'precision', 'recall', 'held-out', 'blind', 'F1\\b']) need(!new RegExp(`\\b${bad}`, 'i').test(texts.replace(/Nothing here is proven\./g, '').replace(/not proof/gi, '').replace(/emp-verdict/g, '')), `empathy: the word "${bad}" is not in the window or in its mock`);
  need(!/innerHTML|\binert\b/.test(code) && !/\blockPage\b/.test(code), 'empathy: the window does not lock the page');

  // ---- the six signs: the parts that need no page
  need(ER.in100(77) === 77 && ER.in100(0.91) === 91 && ER.in100('83') === 83 && ER.in100(null) === null && ER.in100(undefined) === null && ER.in100('') === null && ER.in100('x') === null && ER.in100(140) === 100 && ER.in100(-3) === 0 && ER.in100(0) === 0, 'six signs: a figure of "in every 100" is a whole number from 0 to 100; a share between 0 and 1 is taken as a share; anything else is "not measured yet"');
  const R = { summary: { participants: ['Maya', 'Priya', 'Jonas'] } };
  need(ER.nameOf(R, 'P1') === 'Maya' && ER.nameOf(R, 'P3') === 'Jonas' && ER.nameOf(R, 'P4') === 'P4' && ER.nameOf(R, 'Sam') === 'Sam' && ER.nameOf({}, 'P2') === 'P2' && ER.nameOf(null, 'P1') === 'P1' && ER.nameOf(R, undefined) === '', 'six signs: P1, P2 ... are the people of summary.participants in order; a label with no name stays; nothing breaks without participants');
  need(Object.keys(ER.TAG_WORDS).join() === 'recognition,perspective,validation,concern,support,distress,failure:dismiss,failure:mock,failure:minimize,failure:exploit', 'six signs: the ten tags of the contract have a plain name each');
  const words = (t) => t.split(/(?<=[.!?])\s+/).map((x) => x.trim().split(/\s+/).length);
  need(Math.max(...[ER.DEFINITION, ...ER.INNER, ...ER.NOT_SAID, E.NOTE_RULES, E.NOTE_WAIT, E.NOTE_FAILED, E.NOTE_STOPPED].flatMap(words)) <= 26, 'six signs: no sentence of the fixed words has more than 26 words');
  need(/follows? this definition|recognize, understand and respond/.test(ER.DEFINITION) && ER.INNER.join(' ') === 'Cognitive and affective empathy are inner states. Nobody can see them in a chat. Felixa only counts wording that shows them.', 'six signs: the definition and the sentence that cognitive and affective empathy are inner states');
  need(ER.NOT_SAID.some((x) => /describe messages/i.test(x)) && ER.NOT_SAID.some((x) => /irony/.test(x) && /Polish/.test(x)) && ER.NOT_SAID.some((x) => /psychological test/.test(x)), 'six signs: "What this does not say" has messages-not-people, irony, languages and cultures, and not a test');
  need(ER.unreadLines({ reading: { read: 32, of: 40, windows: 2, windows_failed: 1, left_out: 3 }, t: { unread: [[29, 36]] } }).join(' ') === 'Felixa read 32 of 40 messages that could be read. The others were left out or could not be read. 1 part of 2 could not be read. 3 messages were left out of the reading. Messages 29 to 36 were not read.', 'six signs: the unread parts are named in words');
  need(ER.unreadLines({ reading: { read: 40, of: 40 }, t: {} }).length === 0 && ER.unreadLines({ reading: {}, t: { unread: [[5, 5]] } }).join() === 'Message 5 was not read.', 'six signs: nothing unread says nothing, and one message is "Message 5 was not read."');
  const row0 = { source: 'rules' };
  need(E.noReadingNote({ summary: { engine_used: { key: 'rules' } }, tracks_read: { by: 'rules', stage: 'final' } }, row0, false) === E.NOTE_RULES && E.noReadingNote({ summary: { engine_used: { key: 'claude_cli' } }, tracks_read: { by: 'rules', stage: 'partial' } }, row0, true) === E.NOTE_WAIT && E.noReadingNote({ summary: { engine_used: { key: 'claude_cli' } }, tracks_read: { by: 'rules', stage: 'final' } }, row0, false) === E.NOTE_FAILED && E.noReadingNote({ summary: { engine_used: { key: 'claude_cli' } } }, { source: 'ai' }, false) === null, 'six signs: with the word rules the note says the six signs need an AI, while the AI reads it says so, after a failed pass it says that, and a run that was stopped says the AI did not finish, and an older server that counted with the AI gets no note');
  need(E.noReadingNote({ summary: { engine_used: { key: 'claude_cli' } }, tracks_read: { by: 'rules', stage: 'partial' } }, row0, false) === E.NOTE_STOPPED, 'six signs: a run that was stopped while the AI read says that the AI did not finish');
}
