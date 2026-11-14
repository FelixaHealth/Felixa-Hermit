// Checks for what the person can set about the tracks and the privacy of a run (check.mjs runs these). No browser: the pure parts of the page are called as they are.
//   minimums   the two numbers for a direction: only a changed number is sent, a number that is not good is refused in plain words, a reset, the words that say it
//   AI model   which AI reads the tracks: no field for the word rules, only a model that is not the suggestion is sent, a reset when the engine changes, the time and the price follow, a weaker model is not lifted
//   Incognito  the row of the Upload step, the words, the line on the Review step and on the Results page, the sentence of the cloud tick
// The page itself is tried in a real Chrome with tests/settings_ui.mjs (the fake backend).
import { S, defaults } from '../js/state.js';

export async function settingsChecks({ need, read, root }) {
  const K = await import('../js/settings_core.js'), L = await import('../js/live.js'), W = await import('../js/wording.js'), C = await import('../js/categories.js'), A = await import('../js/apply.js');
  const words = (t) => String(t).split(/\s+/).filter(Boolean).length, sentences = (t) => String(t).split(/(?<=[.!?])\s+/);
  const OPT = (id, label, suggested, extra = {}) => ({ id, label, suggested, measured: null, why: suggested ? 'Suggested. A reason.' : 'Another reason.', seconds_per_call: 4.5, usd_per_1000_messages: 0.1, ...extra });
  const options = () => ({ tracks: [{ key: 'conflict', name: 'Conflict' }], categories: [], engine_modes: { tracks: { messages_per_call: 30 } }, engines: [{ key: 'rules', available: true }, { key: 'claude_cli', available: true, models: [{ id: 'haiku' }, { id: 'sonnet' }], tracks_options: [OPT('sonnet', 'Sonnet', true), OPT('haiku', 'Haiku (fast, default)', false)] },
    { key: 'openai', available: true, models: [{ id: 'gpt-5-mini' }, { id: 'gpt-5' }], tracks_options: [OPT('gpt-5', 'GPT-5', true), OPT('gpt-5-mini', 'GPT-5 mini (fast, cheap)', false)] }] });
  const reset = (over = {}, eng = {}) => { Object.assign(S, defaults()); S.options = options(); S.engine = { key: 'claude_cli', model: 'haiku', consent: true, mode: 'screening', tracksModel: null, ...eng }; Object.assign(S.focus, { tracks: ['conflict'], ...over }); K.resetMin(); };

  // ---- the minimums
  reset();
  need(K.MIN_DEFAULT.hits === 4 && K.MIN_DEFAULT.read === 12 && K.MIN_RANGE.hits.join() === '1,200' && K.MIN_RANGE.read.join() === '3,5000', 'minimums: the usual numbers and the ranges are the server\'s (4 and 12; 1 to 200 and 3 to 5,000)');
  need(S.focus.minHits === null && S.focus.minRead === null && JSON.stringify(K.minPayload()) === '{}' && K.minBit() === '' && !K.minChosen() && K.minProblem() === null, 'minimums: nothing is changed at first, nothing is sent, nothing is said');
  need(K.setMin('hits', '3') === null && S.focus.minHits === 3 && JSON.stringify(K.minPayload()) === '{"tracks_min":{"hits":3}}', 'minimums: a changed number is sent, and only that one');
  need(K.setMin('read', '20') === null && JSON.stringify(K.minPayload()) === '{"tracks_min":{"hits":3,"read":20}}', 'minimums: both numbers are sent when both are changed');
  need(K.setMin('hits', '4') === null && S.focus.minHits === null && JSON.stringify(K.minPayload()) === '{"tracks_min":{"read":20}}', 'minimums: the usual number typed in is no change');
  need(K.setMin('read', '') === null && S.focus.minRead === null && JSON.stringify(K.minPayload()) === '{}', 'minimums: an empty box is the usual number');
  need(K.setMin('read', '12') === null && S.focus.minRead === null, 'minimums: 12 is the usual number for the messages read');
  for (const [kind, bad] of [['hits', '0'], ['hits', '201'], ['hits', '-3'], ['hits', '2.5'], ['hits', 'abc'], ['hits', '1e3'], ['hits', '3 4'], ['read', '2'], ['read', '5001'], ['read', '0'], ['read', 'x']]) {
    const msg = K.checkMin(kind, bad); K.resetMin();
    need(typeof msg === 'string' && /whole number from/.test(msg) && !!K.setMin(kind, bad) && K.minValue(kind) === null && JSON.stringify(K.minPayload()) === '{}' && K.minProblem() === msg, `minimums: "${bad}" in the ${kind} box gets a plain message and is never sent`, msg);
  }
  K.resetMin();
  need(K.checkMin('hits', '1') === null && K.checkMin('hits', '200') === null && K.checkMin('read', '3') === null && K.checkMin('read', '5000') === null && K.checkMin('read', ' 40 ') === null && /from 1 to 200/.test(K.checkMin('hits', '0')) && /from 3 to 5,000/.test(K.checkMin('read', '1')), 'minimums: the ends of the ranges are good and the message names the range');
  K.setMin('hits', 'x'); need(K.minProblem() !== null, 'minimums: a bad number stops the step'); K.setMin('hits', '5'); need(K.minProblem() === null, 'minimums: a good number lets it go on'); K.setMin('hits', 'x'); K.clearMinProblems(); need(K.minProblem() === null, 'minimums: a number left behind on a page that is drawn again is forgotten');
  reset(); K.setMin('hits', '3'); K.setMin('read', '30');
  need(K.minBit() === 'needs 3 messages with the wording, needs 30 messages read', 'minimums: the Focus line and the Review row say "needs N messages with the wording" for a number that was changed', K.minBit());
  reset(); K.setMin('hits', '1'); need(K.minBit() === 'needs 1 message with the wording', 'minimums: one message, singular');
  reset(); K.setMin('hits', '2'); need(C.focusSummary().sub === 'tracking Conflict, needs 2 messages with the wording', 'minimums: the summary of the Focus step holds it', C.focusSummary());
  reset(); need(C.focusSummary().sub === 'tracking Conflict' && C.focusSummary().v === 'All categories', 'minimums: the default text is the one that was pinned before', C.focusSummary());
  reset({ tracks: [] }); K.setMin('hits', '2'); need(JSON.stringify(K.minPayload()) === '{}' && K.minBit() === '' && C.focusSummary().sub === '', 'minimums: with no track ticked nothing is sent and nothing is said');
  reset(); K.setMin('hits', '2'); S.options.engine_modes = {}; need(JSON.stringify(K.minPayload()) === '{}' && K.minBit() === '', 'minimums: a server with no AI Tracks pass (it refuses a field it does not know) is sent nothing');
  reset({}, { key: 'rules', model: null }); K.setMin('hits', '2'); need(JSON.stringify(K.minPayload()) === '{"tracks_min":{"hits":2}}', 'minimums: the word rules read the tracks too, so the numbers are sent with them');
  reset(); K.setMin('hits', '2'); K.resetMin(); need(S.focus.minHits === null && S.focus.minRead === null && JSON.stringify(K.minPayload()) === '{}', 'minimums: the reset puts both numbers back');
  need(!!(Object.assign(S, defaults()), S.focus.minHits === null && S.focus.minRead === null && S.run === null), 'minimums: the state starts clean (Start over puts them back)');

  // ---- the words of the minimums
  need(K.MIN_LEGEND === 'Minimum messages' && K.MIN_HITS_LABEL === 'Messages with the wording needed before a track says up or down' && K.MIN_READ_LABEL === 'Messages read needed' && K.MIN_RESET === 'Use the usual numbers', 'words: the labels of the two boxes');
  need(/less reliable/.test(K.MIN_WARN) && words(K.MIN_WARN) <= 26 && /does nothing in a long chat/.test(K.MIN_FLOOR) && /a few marked messages/.test(K.MIN_FLOOR) && words(K.MIN_FLOOR) <= 26, 'words: the warning and the sentence about the floor');
  for (const t of [K.MIN_HINT, K.MIN_WARN, K.MIN_FLOOR, K.MIN_CHANCE, K.MODEL_HINT, W.INCOGNITO_LEAD, W.INCOGNITO_NOTE]) for (const s of sentences(t)) need(words(s) <= 26 && !/threshold|held-out|\bblind\b|kappa|\bF1\b|precision|recall|accuracy|verdict|diagnos|toxic/i.test(s), 'words: a plain sentence of 26 words or fewer', s);
  need(/^With few messages, chance alone can look like a direction\. /.test(K.MIN_CHANCE) && /4 messages with the wording, placed at random among 60, are called up or down about 1 time in 3\./.test(K.MIN_CHANCE) && /Among 120 it is about 1 time in 45\.$/.test(K.MIN_CHANCE), 'words: the chance sentence is the one that tests/test_tracks_min.py ties to the server\'s exact numbers');

  // ---- which AI reads the tracks
  reset();
  need(K.tracksOptions().map((o) => o.id).join() === 'sonnet,haiku' && K.suggestedTrack().id === 'sonnet' && K.chosenTracksModel() === null && K.tracksModelPayload() === null && K.tracksChoiceLine() === null, 'model: the suggestion comes first, nothing is chosen, nothing is sent, the Review line stays as it was');
  K.pickTracksModel('haiku');
  need(S.engine.tracksModel === 'haiku' && K.chosenTracksModel() === 'haiku' && K.tracksModelPayload() === 'haiku', 'model: a model that is not the suggestion is sent when chosen');
  need(K.tracksChoiceLine() === 'The tracks are read with Haiku, your choice. Sonnet is suggested.', 'model: the Review line says it was chosen, and what is suggested', K.tracksChoiceLine());
  K.pickTracksModel('sonnet'); need(S.engine.tracksModel === null && K.tracksModelPayload() === null && K.tracksChoiceLine() === null, 'model: choosing the suggestion is the same as choosing nothing (decision: the field is sent only for another model)');
  K.pickTracksModel('nope'); need(S.engine.tracksModel === null, 'model: a model the list does not have is not kept');
  reset({}, { key: 'rules', model: null }); S.engine.tracksModel = 'haiku';
  need(K.tracksOptions().length === 0 && K.tracksModelPayload() === null && K.tracksChoiceLine() === null && K.chosenTracksModel() === null, 'model: no list, no field and no line for the word rules');
  reset({ tracks: [] }); K.pickTracksModel('haiku'); need(K.tracksModelPayload() === null && K.tracksChoiceLine() === null, 'model: with no track ticked nothing is sent');
  reset(); S.options.engine_modes = {}; need(K.tracksOptions().length === 0 && K.tracksModelPayload() === null, 'model: a server with no AI Tracks pass has no list');
  reset(); delete S.options.engines[1].tracks_options; need(K.tracksOptions().length === 0, 'model: a server that sends no list has none');
  reset(); K.pickTracksModel('haiku'); K.clearTracksModel(); need(S.engine.tracksModel === null, 'model: the choice goes back to the suggestion');
  reset(); S.engine.tracksModel = 'haiku'; S.engine.key = 'openai'; S.engine.model = 'gpt-5-mini'; K.keepTracksModelValid(); need(S.engine.tracksModel === null, 'model: a model that the engine does not list is dropped when the options are read again (a Claude model is never sent to OpenAI)');
  reset(); S.engine.tracksModel = 'haiku'; K.keepTracksModelValid(); need(S.engine.tracksModel === 'haiku', 'model: a model the engine lists is kept');
  // the engine changes through Ask Felixa's settings
  reset(); S.upload = { filename: 'x.txt', messages: 40, participants: [], has_times: true }; K.pickTracksModel('haiku');
  A.applySettings({ engine: { key: 'openai', model: 'gpt-5' } }); need(S.engine.key === 'openai' && S.engine.tracksModel === null, 'model: a suggestion from Ask Felixa that changes the engine clears the choice');
  reset(); S.upload = { filename: 'x.txt', messages: 40, participants: [], has_times: true }; K.pickTracksModel('haiku');
  A.applySettings({ engine: { key: 'claude_cli', model: 'sonnet' } }); need(S.engine.tracksModel === 'haiku', 'model: the same engine keeps it');
  // time and price follow the choice, and a weaker model is not lifted
  const em = { tracks: { messages_per_call: 30, seconds_per_call: { claude_cli: { haiku: 4.2, sonnet: 4.5 } }, chars: { base: 2700, per_track: 500, per_message: 90 }, output_share: 0.03, share_read: 0.97, model: { claude_cli: { haiku: 'sonnet' } } },
    estimate: { overhead: 1, engines: { claude_cli: { calls_at_once: 1, reads_up_to: 2000 } } } };
  need(L.tracksModelOf(em, 'claude_cli', 'haiku') === 'sonnet' && L.tracksModelOf(em, 'claude_cli', 'sonnet', 'haiku') === 'haiku' && L.tracksModelOf(em, 'claude_cli', 'haiku', 'haiku') === 'haiku' && L.tracksModelOf(em, 'claude_cli', 'haiku', null) === 'sonnet', 'model: the model of the pass is the chosen one as it is (a weaker one is not lifted), else the stronger one as before');
  const pass = (chosen) => L.trackPass(em, 'claude_cli', 'haiku', 300, 1, undefined, chosen);
  need(Math.abs(pass().seconds - 10 * 4.5) < 1e-9 && Math.abs(pass('haiku').seconds - 10 * 4.2) < 1e-9 && pass('haiku').seconds < pass().seconds && Math.abs(pass(undefined).seconds - pass(null).seconds) < 1e-9, 'model: the seconds of the pass follow the chosen model');
  const mode = { cost_points: { haiku: [[0, 0], [100, 0.01], [1000, 0.10]], sonnet: [[0, 0], [100, 0.2], [1000, 2.0]] }, key: 'screening' };
  need(L.trackPass(em, 'claude_cli', 'haiku', 300, 1, mode, 'haiku').usd > 0 && L.trackPass(em, 'claude_cli', 'haiku', 300, 1, mode, 'haiku').usd < L.trackPass(em, 'claude_cli', 'haiku', 300, 1, mode).usd, 'model: the price of the pass follows the chosen model');
  // the run says what it was asked
  need(JSON.stringify(L.trackPass(em, 'rules', 'x', 300, 1, undefined, 'haiku')) === JSON.stringify({ calls: 0, reads: 0, seconds: 0, usd: 0 }), 'model: nothing is added for the word rules');
  // the model could not read the tracks
  const failed = { tracks_read: { by: 'rules', stage: 'final', read: 40, of: 40, windows: 2, windows_failed: 2, left_out: 0 } };
  reset();
  let c = K.couldNotRead(failed, null, 'claude_cli');
  need(c && c.text === 'Sonnet could not read the tracks. Haiku is the next best choice. Run again with it?' && c.next.id === 'haiku', 'model: when the suggested model could not read the tracks, the next best one is offered', c);
  c = K.couldNotRead(failed, 'haiku', 'claude_cli'); need(c && c.next.id === 'sonnet' && /^Haiku could not read the tracks\. Sonnet is the next best choice\./.test(c.text), 'model: when the model that was chosen could not read them, the suggestion is the next best one', c);
  need(K.couldNotRead({ tracks_read: { ...failed.tracks_read, windows_failed: 1 } }, null, 'claude_cli') === null && K.couldNotRead({ tracks_read: { ...failed.tracks_read, windows: 0, windows_failed: 0 } }, null, 'claude_cli') === null && K.couldNotRead({ tracks_read: { ...failed.tracks_read, stage: 'partial' } }, null, 'claude_cli') === null
    && K.couldNotRead({ tracks_read: { by: 'ai', windows: 2, windows_failed: 2 } }, null, 'claude_cli') === null && K.couldNotRead(failed, null, 'rules') === null && K.couldNotRead({}, null, 'claude_cli') === null && K.couldNotRead(null, null, 'claude_cli') === null, 'model: no offer when only some parts failed, when none was asked, in the first look, when the AI read them, for the word rules, or when the server said nothing');
  need(words(c.text) <= 26 && sentences(c.text).every((s) => words(s) <= 26), 'model: the offer is plain and short');

  // ---- Incognito
  reset(); K.noteRun({ engine: { key: 'claude_cli', incognito: true, tracks_model: 'haiku' } });
  need(S.run.engine === 'claude_cli' && S.run.incognito === true && S.run.tracksModel === 'haiku' && K.incognitoRunLine() === 'Read in Incognito', 'incognito: the run remembers what it was asked, and the Results page says "Read in Incognito"');
  K.noteRun({ engine: { key: 'claude_cli' } }); need(S.run.incognito === false && K.incognitoRunLine() === 'Names were not hidden', 'incognito: a run with the tick off says "Names were not hidden"');
  K.noteRun({ engine: { key: 'rules' } }); need(S.run.incognito === false && K.incognitoRunLine() === '', 'incognito: the word rules send nothing, so the line says nothing');
  S.run = null; need(K.incognitoRunLine() === '', 'incognito: a result with no known run says nothing');
  reset(); need(K.incognitoOnReview() === 'Incognito on', 'incognito: the Upload row of the Review step says "Incognito on" at first (the tick is on by default)');
  S.incognito = false; need(K.incognitoOnReview() === 'Incognito off', 'incognito: and "Incognito off" when it is off'); S.engine.key = 'rules'; need(K.incognitoOnReview() === '', 'incognito: and nothing for the word rules');
  need(defaults().incognito === true, 'incognito: the tick starts on (nothing leaves unless the person says; Community Health starts off)');
  need(W.INCOGNITO_LEAD === 'replace names and personal details before anything goes to the AI' && !('INCOGNITO_TICK' in W), 'incognito: the lead, and no old one-sentence tick');
  for (const part of [/Names, places and companies written inside the messages are replaced before anything goes to the AI\./, /People are always shown as letters, or as P1, P2 and so on\./, /word list and rules/, /it can miss a name/, /hide a harmless word/, /This screen still shows your own words\./, /Word rules send nothing anywhere\./, /every kind of file, pasted text and recordings/]) need(part.test(W.INCOGNITO_NOTE), 'incognito: the note says it plainly', String(part));
  // the cloud tick is true with Incognito on
  for (const t of [W.TICK_CLAUDE, W.TICK_ANTHROPIC, W.TICK_OPENAI]) need(/People are shown as P1 and P2, but a name written inside a message goes as written, unless Incognito is on\./.test(t) && /Common emails, phone numbers, links and addresses are hidden, not every kind\./.test(t), 'incognito: the cloud tick says a name goes as written unless Incognito is on');
  const opts = JSON.parse(read('mock/options.json'));
  for (const e of opts.engines) if (e.consent_text) need(e.consent_text === { claude_cli: W.TICK_CLAUDE, anthropic: W.TICK_ANTHROPIC, openai: W.TICK_OPENAI }[e.key], `incognito: the tick of ${e.key} in mock/options.json is the one of wording.js`);

  // ---- the page's own files
  const steps = read('js/steps.js'), set = read('js/settings.js'), core = read('js/settings_core.js'), css = read('css/settings.css'), idx = read('index.html'), print = read('css/print.css');
  need(/function incognitoBox\(\)/.test(steps) && /class: 'incognito-box'/.test(steps) && /h\('b', null, 'Incognito'\)/.test(steps) && /'aria-describedby': nid/.test(steps) && /INCOGNITO_LEAD/.test(steps) && /INCOGNITO_NOTE/.test(steps) && !/INCOGNITO_TICK/.test(steps), 'incognito: the row has the bold word, the lead and a note that the box is described by');
  need((steps.match(/incognitoBox\(\)/g) || []).length === 3, 'incognito: the row is in the card "Here is what we found" and before the file (the function and its two places)');
  need(/\.\.\.\(S\.incognito \? \{ incognito: true \} : \{\}\)/.test(steps) && /\.\.\.minPayload\(\)/.test(steps) && /\.\.\.\(tracksModelPayload\(\) \? \{ tracks_model: tracksModelPayload\(\) \} : \{\}\)/.test(steps), 'payload: incognito, tracks_model and tracks_min are put in the request only when they are set');
  need(/noteRun\(body\)/.test(steps) && /incognitoOnReview\(\)/.test(steps) && /tracksChoiceLine\(engine\)/.test(steps) && /minProblem\(\)/.test(steps), 'page: startRun notes what the run was asked, the Upload row, the Review line and the step are wired');
  need(/clearTracksModel\(\)/.test(steps) && /clearTracksModel\(\)/.test(read('js/apply.js')) && /keepTracksModelValid\(\)/.test(read('js/app.js')) && /S\.run = null/.test(read('js/forget.js')), 'page: the choice is cleared when the engine changes (the Engine step, Ask Felixa) and when the list no longer has it, and the run is forgotten with the results');
  need(/addRunLine\(strip\)/.test(read('js/results.js')) && /retryBox\(R, ctx\)/.test(read('js/results.js')), 'page: the Results page has the Incognito line and the offer to run again');
  need(!/innerHTML|insertAdjacentHTML|\beval\(/.test(set + core) && !/https?:\/\//.test((set + core + css).replace(/\/\/.*$/gm, '')) && !/\.style\.[a-z]+ *=|setAttribute\('style'/.test(set), 'settings: text nodes only, no external address, no inline style');
  need(!/localStorage|sessionStorage|indexedDB|document\.cookie/.test(set + core), 'settings: nothing is remembered across a reload');
  need(/<link rel="stylesheet" href="css\/settings\.css">/.test(idx) && /\.track-extras, \.incognito-box/.test(print), 'settings: the style sheet is linked and the boxes are not printed');
  need(/min-height: 44px/.test(css) && /\.set-reset \{[^}]*min-height: 44px/.test(css) && /\.tm-opt \{[^}]*min-height: 44px/.test(css) && /\.min-field \.input \{[^}]*min-height: 44px/.test(css) && !/\d+px; *font-size|font-size: *\d+px/.test(css), 'settings: every control is 44 px high and the text is in rem');
  need(/MIN_CHANCE = 'With few messages, chance alone can look like a direction\. A calculation, not a test: 4 messages with the wording, placed at random among 60, are called up or down about 1 time in 3\. Among 120 it is about 1 time in 45\.';/.test(core), 'settings: the chance sentence is written once, on its own line, as the server test expects');
}
