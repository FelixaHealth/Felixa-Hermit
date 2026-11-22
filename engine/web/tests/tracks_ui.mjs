// Tries the Track group of the Focus step and the "Tracks along the chat" block of the results in a real Chrome window (headless) with the fake backend (?mock=1).
// It holds: the Track group (five cards, and the hint that says who reads the tracks: the AI, or only the word rules, and only the word rules on a server that has no AI Tracks pass whatever the engine is), the sentence on the
// Review step, the block of the results (one row for each ticked track, the one line that says who read them, a stretch of the chat with no message read), the sentence that says what the AI changed when it finished (the Tracks
// count), and the time and the price on the Engine, Volume and Review steps (the Tracks pass is added when a track is ticked and an AI engine is chosen; with no track ticked they are exactly what they were before).
// The numbers are tied to the server's own sums: when Python can read server/ptb_app/estimate.py, the pinned numbers, the fake server's options and the page's own copies of four constants are compared with it, so a change
// there cannot pass unseen (set PTB_PYTHON to another Python; without one that line says so and the pins are still checked against the page).
// Run: node web/tests/tracks_ui.mjs      (PTB_CHROME sets Chrome)
import { execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';
import { trackSource, trackPass, settled, diffResults, describeChange, diffTracks, changeFrom, PRICE_COPIES } from '../js/live.js';
import { trackHint, trackReview, TRACK_HINT_AI, TRACK_HINT_RULES, TRACK_HINT_NO_AI } from '../js/categories.js';
import { S as STATE } from '../js/state.js';

if (!findChrome()) { console.log('skipped: Chrome was not found (set PTB_CHROME to its path)'); process.exit(0); }
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) { b.click(); return true; } return false; };`;
// to the Focus step with the sample chat and the word rules
const TO_FOCUS = `${SLEEP}
  for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
  click('Try the sample chat'); await sleep(900);
  location.hash = '#engine'; await sleep(400);
  const pick = [...document.querySelectorAll('input[type="radio"]')].find((r) => /rules/i.test(r.value) || /Word rules/i.test(r.closest('label')?.textContent || ''));
  if (pick) { pick.click(); await sleep(300); }
  location.hash = '#focus'; await sleep(400);
  return { step: document.documentElement.dataset.step };`;

// ---- pieces for the checks of who reads the tracks and of the estimate
const words = (t) => String(t).split(/\s+/).filter(Boolean).length;
const BANNED = /\b(safe|toxic|proof|diagnos\w*)\b/i;                       // never written for a message or a line about who read it
const HINT_RULES = 'Word rules find little here. For a fuller reading, choose an AI engine in the Engine step. Optional.';
const HINT_AI = 'The AI reads the messages for the tracks you tick. See if they grow or fade. Optional.';
const HINT_NO_AI = 'Only word rules read the tracks here. They find little. Optional.';       // a server with no AI Tracks pass (an older one): true with any engine
const REVIEW_AI = 'The AI also reads the messages for the tracks you ticked.';
const REVIEW_RULES = 'Word rules read the tracks you ticked. They find little.';
const CHOOSE = 'Choose an AI engine for a fuller reading.';                          // the only part of the line that the printed report hides
const LINE = { ai: 'Read by the AI. It can be wrong.', sonnet: 'Read by the AI (Sonnet). It can be wrong.', local: 'Read by the AI (qwen2.5:14b). It can be wrong.', first: 'First look with word rules.', rulesOnly: `Word rules only. They find little. ${CHOOSE}`, failed: 'Word rules only. The AI could not read this.', stopped: 'Word rules only.' };
const TXT = `const txt = (sel) => [...document.querySelectorAll(sel)].map((e) => e.textContent.replace(/\\s+/g, ' ').trim());`;
// from the first screen to the Engine step (the fake chat counts as longer with &msgs=N)
const OPEN = `${SLEEP}
  for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
  click('Try the sample chat'); await sleep(900);
  location.hash = '#engine'; await sleep(400);
  return document.documentElement.dataset.step;`;
// on the Engine step: pick an engine (and a model), and tick the box that sends the text to the cloud, when there is one
const PICK = (engine, model) => `${SLEEP}
  document.querySelector('input[name=eng][value=${engine}]').click(); await sleep(300);
  ${model ? `const sel = document.querySelector('select.input'); sel.value = ${JSON.stringify(model)}; sel.dispatchEvent(new Event('change', { bubbles: true })); await sleep(200);` : ''}
  const cb = document.querySelector('.consent input[type=checkbox]'); if (cb && !cb.checked) { cb.click(); await sleep(200); }
  return true;`;
const NEXT = (n = 1) => `${SLEEP} for (let i = 0; i < ${n}; i++) { click('Next'); await sleep(250); } return document.documentElement.dataset.step;`;
const TOFOCUS = `location.hash = '#focus'; await new Promise((r) => setTimeout(r, 400)); return document.documentElement.dataset.step;`;
const TOREVIEW = `location.hash = '#review'; await new Promise((r) => setTimeout(r, 400)); return document.documentElement.dataset.step;`;
const STEP = (name) => name === 'Results' ? `${SLEEP} document.querySelector('.area-bar [data-area=results]').click(); await sleep(400); document.getElementById('rt-tracks')?.click(); await sleep(150); return document.documentElement.dataset.step;` : ['Time frame', 'Volume'].includes(name) ? `${SLEEP} location.hash = '#${name === 'Volume' ? 'volume' : 'timeframe'}'; await sleep(450); return document.documentElement.dataset.step;` : `${SLEEP} const b = [...document.querySelectorAll('.step-btn')].find((x) => x.textContent.includes(${JSON.stringify(name)}) && !x.disabled); if (!b) return false; b.click(); await sleep(350); return document.documentElement.dataset.step;`;
const TICK = (...keys) => `for (const k of ${JSON.stringify(keys)}) document.querySelector('.track-card[data-key="' + k + '"] input').click(); await new Promise((r) => setTimeout(r, 200)); return true;`;
const HINT = `return document.querySelector('.track-group .hint').textContent.trim();`;
// the Engine step: the time and the price on the two depth cards and on the engine cards, and the page's own number of seconds
const FIG = `${TXT}
  let sec = null; try { sec = (await import('/js/steps.js')).engineEstimate(); } catch (e) { sec = null; }
  return { modes: txt('.mode-extra .tag'), cards: txt('.choice .cost-line'), options: txt('select.input option'), sec };`;
const REVIEW_ROW = `${TXT}
  const row = [...document.querySelectorAll('.review-row')].find((r) => r.querySelector('.k').textContent.trim() === 'Engine');
  const second = [...document.querySelectorAll('.callout')].find((c) => /A second look will run/.test(c.textContent));
  return { sub: row ? (row.querySelector('.v small') ? row.querySelector('.v small').textContent.trim() : '') : null, needs: second ? second.textContent.replace(/\\s+/g, ' ').trim() : null };`;
// from the Focus step to the results; until: 'quick' (the quick results are on the screen and the AI still reads), 'final' (the AI is done) or 'stop' (the AI is stopped at the quick results)
const RUN = (until) => `${SLEEP}
  location.hash = '#review'; await sleep(400);
  const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')); if (run) run.click();
  for (let i = 0; i < 120; i++) {
    await sleep(200);
    document.querySelector('[data-open-quick]')?.click();                   // the run stays on its progress page; the quick results are opened from it
    const live = !!document.querySelector('.live-banner'), block = !!document.querySelector('.tracks-block');
    if (block && ${JSON.stringify(until)} !== 'final' && live) break;
    if (block && ${JSON.stringify(until)} === 'final' && !live) break;
  }
  if (${JSON.stringify(until)} === 'stop') { click('Stop and keep'); await sleep(700); }
  document.getElementById('rt-tracks')?.click();
  await sleep(300);
  return true;`;
// the text of the line against its own box, in the light and in the dark colours (the theme is switched by its attribute, like the Theme button does), as a ratio of 1 to 21
const CONTRAST = `const lum = (c) => { const m = c.match(/[\\d.]+/g).map(Number); const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(m[0]) + 0.7152 * f(m[1]) + 0.0722 * f(m[2]); };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const el = document.querySelector('.trk-source'), had = document.documentElement.dataset.theme, out = {};
  for (const theme of ['light', 'dark']) { document.documentElement.dataset.theme = theme; await new Promise((r) => setTimeout(r, 150)); const cs = getComputedStyle(el); out[theme] = ratio(cs.color, cs.backgroundColor); }
  if (had) document.documentElement.dataset.theme = had; else delete document.documentElement.dataset.theme;
  return out;`;
// the block of the results: the line that says who read the tracks, the sentence under it, and what the result holds
const BLOCK = `const b = document.querySelector('.tracks-block'); if (!b) return null;
  const s = b.querySelector('.trk-source'), S = (await import('/js/state.js')).S, note = b.querySelector(':scope > p.small.muted');
  const clone = s ? s.cloneNode(true) : null; if (clone) clone.querySelectorAll('.no-print').forEach((e) => e.remove());           // what is left when the printed report hides every .no-print part
  return { line: s ? s.textContent.trim() : null, printedLine: clone ? clone.textContent.replace(/\\s+/g, ' ').trim() : null, screenOnly: s ? [...s.querySelectorAll('.no-print')].map((e) => e.textContent.trim()) : null, lines: b.querySelectorAll('.trk-source').length, by: s ? s.dataset.by : null, stage: s ? s.dataset.stage : null, note: note ? note.textContent.trim() : null,
    printed: s ? !s.closest('.no-print') : null, order: [...b.children].map((c) => c.className.split(' ')[0]), read: S.result.tracks_read || null, sources: S.result.tracks.map((t) => [t.source, t.ai_hits, t.hits]), resultStage: S.result.stage, change: S.change ? S.change.text : null,
    limits: [...b.querySelectorAll('.trk')].map((t) => { const l = t.querySelector('.trk-limit'); return [t.dataset.key, l ? l.textContent : null, l ? t.lastElementChild === l : null]; }),
    links: S.result.tracks.map((t) => [t.key, t.library_link]), linkOnPage: /F01-P01/.test(b.outerHTML) };`;
// the callouts of the Review step (each one with the text of its paragraphs), the Engine row, and whether the sentence about the tracks is among them
const CALLOUTS = `return [...document.querySelectorAll('.callout')].map((c) => ({ title: (c.querySelector('h1, h2, h3, h4') || {}).textContent || '', paras: [...c.querySelectorAll('p')].map((p) => p.textContent.replace(/\\s+/g, ' ').trim()) }));`;

// ---------- the pieces of the page that need no browser: the line that says who read the tracks, the Tracks pass of the estimate, the note of a stopped run, the hints, the sentence of the swap
// the numbers the page is given for the Tracks pass: the server's own (GET /api/options, engine_modes; compared with estimate.py below)
const EM = { tracks: { messages_per_call: 30, seconds_per_call: { claude_cli: { haiku: 4.2, sonnet: 4.5 }, ollama: { default: 31.0 } }, chars: { base: 2700, per_track: 500, per_message: 90 }, output_share: 0.03, share_read: 0.97, model: { claude_cli: { haiku: 'sonnet' } } },
  estimate: { overhead: 1, engines: { claude_cli: { calls_at_once: 3, reads_up_to: 2000 }, ollama: { calls_at_once: 1, reads_up_to: 2000 } } } };
{
  const T = (tr, o) => trackSource(tr, o);
  const N = (x) => x.toLocaleString();
  ok(T({ by: 'ai', stage: 'final', read: 40, of: 40 }) === LINE.ai && T({ by: 'ai', stage: 'final', read: 1900, of: 2000 }) === `Read by the AI: ${N(1900)} of ${N(2000)} messages. It can be wrong.`, 'the line: "Read by the AI. It can be wrong.", and with fewer messages read than there are, how many');
  ok(T({ by: 'ai', stage: 'final', read: 10, of: 100, windows: 2, windows_failed: 1, left_out: 60 }) === 'Read by the AI: 10 of 40 messages. It can be wrong.' && T({ by: 'ai', stage: 'final', read: 2000, of: 3000, windows: 67, windows_failed: 0, left_out: 1000 }) === `Read by the AI: ${N(2000)} of ${N(3000)} messages. It can be wrong.` && T({ by: 'ai', stage: 'final', read: 40, of: 40, left_out: 0 }) === LINE.ai && T({ by: 'ai', stage: 'final', read: 5, of: 40, left_out: 'x' }) === 'Read by the AI: 5 of 40 messages. It can be wrong.',
    'the line and the sentence of the server under the rows give the same total: with a failed part and messages left out the AI was given "of" minus "left_out" (10 of 40), with no part failed the whole count (2,000 of 3,000)');
  ok(T({ by: 'rules', stage: 'partial' }, { live: true }) === LINE.first && T({ by: 'rules', stage: 'partial' }, { live: false }) === LINE.stopped, 'the line: the first look while the AI reads, and "Word rules only." when it was stopped (the banner, the callout and the note under the rows say why)');
  ok(T({ by: 'rules', stage: 'final' }, { engineKey: 'rules' }) === LINE.rulesOnly && T({ by: 'rules', stage: 'final' }, { engineKey: 'claude_cli' }) === LINE.failed, 'the line: word rules only, with the engine that was chosen, or the AI could not read');
  ok(T(undefined) === null && T(null) === null && T({}) === null && T({ by: 'other' }) === null && T('x') === null, 'the line: nothing without tracks_read (an older server) or with a word it does not know');
  ok(T({ by: 'ai' }) === LINE.ai && T({ by: 'ai', read: 'x', of: null }) === LINE.ai && T({ by: 'rules' }, { engineKey: 'rules' }) === LINE.rulesOnly && T({ by: 'rules' }, {}) === LINE.failed, 'the line: a field that is missing (read, of or stage) never gives a wrong number or a crash');
  ok([LINE.ai, T({ by: 'ai', read: 1900, of: 2000 }), LINE.first, LINE.rulesOnly, LINE.failed, LINE.stopped].every((l) => words(l) <= 14 && !BANNED.test(l)) && LINE.rulesOnly.endsWith(CHOOSE) && !LINE.ai.includes(CHOOSE), 'every line is short and never says safe, toxic, proof or a diagnosis; only the Word rules line sends the person to an AI engine');
  // the Tracks pass of the estimate. The pins are the server's own numbers (estimate.py, for_chat with 2 ticked tracks, compared with it below): for 1,000 messages it is 33 calls of 30 messages: Haiku +46.2 s, Sonnet +49.5 s, Ollama
  // (one call at a time) +1,023 s; for 100 messages 4 calls (+6.0 s for Haiku: the pass is read by Sonnet, the stronger model, whatever the run uses)
  const em = EM;
  const near = (a, b, tol) => Math.abs(a - b) <= tol;
  const sonnet = trackPass(em, 'claude_cli', 'sonnet', 1000, 2), haiku = trackPass(em, 'claude_cli', 'haiku', 100, 2), ollama = trackPass(em, 'ollama', 'qwen2.5:7b', 1000, 2), cap = trackPass(em, 'claude_cli', 'haiku', 5000, 2);
  ok(sonnet.calls === 33 && sonnet.reads === 970 && near(sonnet.seconds, 49.5, 0.01) && near(haiku.seconds, 6.0, 0.01) && haiku.calls === 4 && near(ollama.seconds, 1023, 0.01), 'the Tracks pass: calls of 30 messages, the seconds of the server (49.50, 6.00 for Haiku because Sonnet reads the tracks, and 1,023.00)', { sonnet, haiku, ollama });
  { // a server that sends no table of models (an older one) keeps the model of the run: Haiku reads them in 4.2 s a call
    const old = trackPass({ ...EM, tracks: { ...EM.tracks, model: undefined } }, 'claude_cli', 'haiku', 100, 2);
    ok(near(old.seconds, 5.6, 0.01) && old.calls === 4, 'an older server sends no table of models: the page keeps the model of the run (Haiku, +5.60 s)', old);
  }
  ok(cap.reads === 2000 && cap.calls === 67, 'the Tracks pass reads 2,000 messages at most, however long the chat is', cap);
  ok(trackPass(em, 'rules', null, 1000, 2).seconds === 0 && trackPass(em, 'claude_cli', 'haiku', 1000, 0).seconds === 0 && trackPass(em, 'claude_cli', 'haiku', 0, 2).seconds === 0 && trackPass({}, 'claude_cli', 'haiku', 1000, 2).seconds === 0 && trackPass(undefined, 'claude_cli', 'haiku', 1000, 2).seconds === 0,
    'nothing is added with word rules, with no track ticked, with no message, or from a server that sent no numbers (an older one)');
  const mode = { key: 'screening', free: false, cost_points: { sonnet: [[0, 0], [100, 0.1093], [350, 0.3115], [1000, 0.7078], [2000, 1.4003]] } };
  const priced = trackPass(em, 'claude_cli', 'sonnet', 1000, 2, mode), free = trackPass(em, 'ollama', 'default', 1000, 2, { key: 'screening', free: true, cost_points: {} });
  ok(near(priced.usd, 0.1267, 0.1267 * 0.03) && free.usd === 0 && trackPass(em, 'claude_cli', 'sonnet', 1000, 2).usd === 0, 'the price of the pass is the server\'s (0.1267 dollars for Sonnet and 1,000 messages) within 3 percent; free stays free', { priced, free });
  const R = { stage: 'rules', summary: { notes: [] }, tracks_note: 'Word rules read English wording and miss a lot. It does not show what anyone meant, and nothing here is proven. The AI is still reading, so this first look uses the word rules only. It will change.' };
  const S2 = settled(R);
  ok(!/still reading|It will change/.test(S2.tracks_note) && /nothing here is proven\. The AI did not finish, so these results come from word rules only\.$/.test(S2.tracks_note) && settled({ tracks_note: 'Fine.' }).tracks_note === 'Fine.', 'a stopped run: the sentence "the AI is still reading" under the Tracks block gives way to the true one, and a note that has none stays as it is');

  // what the AI changed when it finished: the Tracks count (the first look read them with the word rules, the final result with the AI's marks). Before, only hints, patterns and flags were counted, and a change of the Tracks alone
  // gave "The AI found nothing new, so your results stay the same."
  const base = { hints: [], patterns: [], flags: [], candidates: { flags: [], patterns: [] } };
  const row = (o) => ({ key: 'conflict', hits: 7, read: 40, source: 'rules', ai_hits: 0, ...o });
  const first = { ...base, stage: 'rules', tracks: [row({}), row({ key: 'empathy', hits: 0 })], tracks_read: { by: 'rules', stage: 'partial', read: 40, of: 40 } };
  const final = { ...base, stage: 'final', tracks: [row({ hits: 13, source: 'ai', ai_hits: 13 }), row({ key: 'empathy', hits: 5, source: 'ai', ai_hits: 5 })], tracks_read: { by: 'ai', stage: 'final', read: 40, of: 40 } };
  const say = (a, b) => describeChange(diffResults(a, b));
  ok(say(first, final) === 'The tracks are now read by the AI.' && diffTracks(first, final).tracksChanged === 2 && diffTracks(first, final).tracksByAi === true, 'the AI finished and only the Tracks changed (Conflict 7 to 13, Empathy 0 to 5): the sentence says the tracks are now read by the AI, and never "found nothing new"', say(first, final));
  ok(say(base, base) === 'The AI found nothing new, so your results stay the same.' && say(first, { ...first, stage: 'final', tracks_read: { ...first.tracks_read, stage: 'final' } }) === 'The AI found nothing new, so your results stay the same.' && say({ ...base, tracks: [] }, { ...base, tracks: [] }) === 'The AI found nothing new, so your results stay the same.',
    'nothing changed (no track ticked, or the same tracks read by the word rules both times): "found nothing new" is still said');
  ok(say(first, { ...first, tracks: [row({ hits: 9 }), row({ key: 'empathy', hits: 0 })] }) === '1 track was changed.' && say(first, { ...first, tracks: [row({ hits: 9 }), row({ key: 'empathy', hits: 2 })] }) === '2 tracks were changed.', 'a track that reads differently with no AI behind it: "1 track was changed." and "2 tracks were changed."');
  const hint = { category_id: 'C01', evidence: [{ n: 3 }] };
  ok(say(first, { ...final, hints: [hint] }) === '1 new hint was added. The tracks are now read by the AI.' && changeFrom(diffResults(first, { ...final, hints: [hint] })).text.split(/(?<=\.)\s/)[0] === '1 new hint was added.', 'with other changes the Tracks sentence comes last, so the toast (it shows the first sentence) says what it said before');
  ok(diffTracks(undefined, undefined).tracksChanged === 0 && diffTracks({}, {}).tracksByAi === false && diffTracks({ tracks: [] }, { tracks: [row({})] }).tracksChanged === 1 && say({ ...base, tracks: [row({})] }, { ...base, tracks: [row({})] }) === 'The AI found nothing new, so your results stay the same.', 'a result with no tracks at all (an older server, or none ticked) counts no change in the Tracks');

  // the hint under Track and the sentence on the Review step follow the engine and the server: the AI line only when the server has the AI Tracks pass
  const keep = { options: STATE.options, tracks: STATE.focus.tracks };
  const AI_KEYS = ['claude_cli', 'anthropic', 'openai', 'ollama'];
  ok(AI_KEYS.every((e) => trackHint(e, true) === HINT_AI) && trackHint('rules', true) === HINT_RULES && [...AI_KEYS, 'rules'].every((e) => trackHint(e, false) === HINT_NO_AI), 'the hint: a server with the AI Tracks pass gives the AI hint (and the Word rules one for Word rules); one without it gives the plain one for every engine');
  ok(TRACK_HINT_AI === HINT_AI && TRACK_HINT_RULES === HINT_RULES && TRACK_HINT_NO_AI === HINT_NO_AI, 'the hints are the ones this test pins');
  STATE.options = { engine_modes: { tracks: { messages_per_call: 30 } } };
  const withPass = ['claude_cli', 'rules'].map((e) => trackHint(e));
  STATE.options = { engine_modes: { max_ai_messages: 2000 } }; const without = ['claude_cli', 'rules'].map((e) => trackHint(e));
  STATE.options = null; const noOptions = trackHint('claude_cli');
  ok(withPass[0] === HINT_AI && withPass[1] === HINT_RULES && without.every((x) => x === HINT_NO_AI) && noOptions === HINT_NO_AI, 'the hint reads the options by itself: engine_modes.tracks there or not (and with no options at all it claims nothing)', { withPass, without, noOptions });
  ok([HINT_AI, HINT_RULES, HINT_NO_AI].every((x) => words(x) <= 18 && /Optional\.$/.test(x) && !BANNED.test(x)) && !/\bAI\b/.test(HINT_NO_AI) && !/same text/i.test(HINT_AI) && /grow or fade/.test(HINT_AI), 'every hint is 18 words or fewer and keeps "Optional"; the plain one says nothing about the AI; the AI one does not claim "the same text the run sends" and keeps what a track shows (grow or fade)');
  STATE.options = { engine_modes: { tracks: { messages_per_call: 30 } } };
  STATE.focus.tracks = [];
  const none = trackReview('claude_cli');
  STATE.focus.tracks = ['conflict'];
  const rv = { ai: trackReview('claude_cli'), rules: trackReview('rules') };
  STATE.options = { engine_modes: {} }; const rvOld = { ai: trackReview('claude_cli'), rules: trackReview('rules') };
  ok(none === null && rv.ai === REVIEW_AI && rv.rules === REVIEW_RULES && rvOld.ai === REVIEW_RULES && rvOld.rules === REVIEW_RULES && [REVIEW_AI, REVIEW_RULES].every((x) => words(x) <= 12 && !BANNED.test(x)), 'the Review sentence: none without a ticked track, the AI one with an AI engine on a server that has the pass, the Word rules one otherwise', { none, rv, rvOld });
  STATE.options = keep.options; STATE.focus.tracks = keep.tracks;
}

// ---------- the numbers against the server (server/ptb_app/estimate.py), when Python can read it: the pins above, the fake server's options, the page's four copied price constants, and the sentence of the server under the rows
const SERVER_DIR = fileURLToPath(new URL('../../server', import.meta.url));
const SERVER_PY = `import json, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
from ptb_app import estimate as E, tracks as T
rows = []
for n in (1, 30, 100, 350, 1000, 2000, 2500, 5000):
    for key, model in (('claude_cli', 'haiku'), ('claude_cli', 'sonnet'), ('anthropic', 'claude-sonnet-5-5'), ('openai', 'gpt-5-mini'), ('openai', 'gpt-5'), ('ollama', 'qwen2.5:7b')):
        for mode in ('screening', 'in_depth'):
            for k in (1, 2, 5):
                c0, c1 = E.cost(n, key, model, mode, None, 0), E.cost(n, key, model, mode, None, k)
                rows.append({'n': n, 'key': key, 'model': model, 'mode': mode, 'k': k, 'calls': int(E.track_calls(n, key, k)), 'reads': E.track_reads(n), 'secs': E.seconds(n, key, model, mode, None, k) - E.seconds(n, key, model, mode, None, 0), 'usd': (c1['usd'] - c0['usd']) if (c0 and c1) else None})
print(json.dumps({'block': E.options_block(), 'modes': {k: E.mode_options(k) for k in ('claude_cli', 'anthropic', 'openai', 'ollama')}, 'playable': E.PLAYABLE, 'output_share': E.OUTPUT_SHARE, 'input_chars': E.INPUT_CHARS,
                  'ratios': [o / i for (i, o) in E.PRICE_PER_MTOK.values()], 'rows': rows, 'note': T.note('ai', read=10, of=40, skipped=60, why='the AI took too long to answer'), 'limits': T.LIMITS, 'limit_read': T.LIMIT_READ, 'links': T.LIBRARY_LINKS,
                  'notes': {'rules': T.note('rules'), 'first': T.note('rules', partial=True), 'ai': T.note('ai', read=40, of=40), 'some': T.note('ai', read=30, of=40), 'local': T.note('ai', read=40, of=40, local=True), 'failed': T.note('rules', ran=True, why='the AI took too long to answer')}}))`;
const PYTHONS = [process.env.PTB_PYTHON, '/Users/felixa/Desktop/FELIXA_End_to_End_MVP_Local/Felixa chat/.venv/bin/python', 'python3'].filter(Boolean);
function serverNumbers() {
  for (const py of PYTHONS) {
    if (py.includes('/') && !existsSync(py)) continue;
    try { return JSON.parse(execFileSync(py, ['-B', '-c', SERVER_PY, SERVER_DIR], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024, stdio: ['ignore', 'pipe', 'ignore'], timeout: 60000 })); } catch { /* the next one */ }
  }
  return null;
}
const SRV = serverNumbers();
const NOTES = {};          // the sentence under the rows that the fake server gave in each case (filled by the page checks below, compared with the real server's `tracks.note` at the end)
// the same value, whatever the order of the keys
const canon = (v) => (Array.isArray(v) ? v.map(canon) : v && typeof v === 'object' ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, canon(v[k])])) : v);
const same = (a, b) => JSON.stringify(canon(a)) === JSON.stringify(canon(b));
if (!SRV) console.log('note: the numbers of the server were not read (no Python that can import server/ptb_app/estimate.py was found; PTB_PYTHON sets one), so the pins were not compared with it');
else {
  const row = (n, key, model, k, mode = 'screening') => SRV.rows.find((r) => r.n === n && r.key === key && r.model === model && r.k === k && r.mode === mode);
  const near = (a, b, tol) => Math.abs(a - b) <= tol;
  const blk = SRV.block, t = blk.tracks;
  // the numbers this test gives the page (EM) are the server's
  ok(EM.tracks.messages_per_call === t.messages_per_call && same(EM.tracks.chars, t.chars) && EM.tracks.output_share === t.output_share && EM.tracks.share_read === t.share_read && same(EM.tracks.model.claude_cli, t.model.claude_cli)
    && Object.entries(EM.tracks.seconds_per_call).every(([k, m]) => Object.entries(m).every(([id, s]) => t.seconds_per_call[k] && t.seconds_per_call[k][id] === s))
    && Object.entries(EM.estimate.engines).every(([k, e]) => blk.estimate.engines[k].calls_at_once === e.calls_at_once && blk.estimate.engines[k].reads_up_to === e.reads_up_to) && EM.estimate.overhead === blk.estimate.overhead,
  'the numbers given to the page in this test are the ones of the server (estimate.options_block): calls of 30 messages, seconds per call, characters, output share, calls at once', { em: EM.tracks, server: t });
  // the pins above are the server's sums
  const a = row(1000, 'claude_cli', 'sonnet', 2), b = row(100, 'claude_cli', 'haiku', 2), c = row(1000, 'ollama', 'qwen2.5:7b', 2), d = row(5000, 'claude_cli', 'haiku', 2);
  ok(a.calls === 33 && a.reads === 970 && near(a.secs, 49.5, 0.01) && b.calls === 4 && near(b.secs, 6, 0.01) && near(c.secs, 1023, 0.01) && d.reads === 2000 && d.calls === 67 && near(a.usd, 0.1267, 0.0001), 'the pinned numbers are the server\'s sums (33 calls, +49.50 s for Sonnet, +6.00 s for Haiku at 100 messages (Sonnet reads the tracks), +1,023 s for Ollama, 2,000 messages at most, 0.1267 dollars)', { a, b, c, d });
  // the page's sum against the server's for every row: calls and reads exactly, seconds to a thousandth, the price within 3 percent (and one cent)
  const em = blk, misses = [];
  for (const r of SRV.rows) {
    const m = (SRV.modes[r.key] || []).find((x) => x.key === r.mode), pass = trackPass(em, r.key, r.model, r.n, r.k, m);
    if (pass.calls !== r.calls || pass.reads !== r.reads || Math.abs(pass.seconds - r.secs) > 0.001) misses.push(['count', r, pass]);
    else if (r.usd != null && m && !m.free && Math.abs(pass.usd - r.usd) > 0.01 + 0.03 * r.usd) misses.push(['price', r, pass]);
    else if ((r.usd == null || (m && m.free)) && pass.usd !== 0) misses.push(['free', r, pass]);
  }
  ok(misses.length === 0, `the page works the Tracks pass out like the server for all ${SRV.rows.length} combinations of chat length, engine, model, depth and ticked tracks (calls, reads and seconds exactly, the price within 3 percent)`, misses.slice(0, 3));
  // the page's own copies of four numbers of the price sum
  const pc = PRICE_COPIES, lo = Math.min(...SRV.ratios), hi = Math.max(...SRV.ratios);
  ok(pc.CAN_READ === SRV.playable && pc.FIRST_OUTPUT === SRV.output_share && same(pc.FIRST_READ_CHARS, SRV.input_chars) && pc.OUTPUT_PRICE >= lo && pc.OUTPUT_PRICE <= hi, 'the page\'s copies of the server\'s price constants are the server\'s (INPUT_CHARS, PLAYABLE, OUTPUT_SHARE, and an answer costing 5 to 8 times a question), so a change there is seen here', { page: pc, playable: SRV.playable, output_share: SRV.output_share, ratios: [lo, hi] });
  // the line and the sentence of the server under the rows give the same total
  const said = /read ([\d,]+) of ([\d,]+) messages/.exec(SRV.note), line = trackSource({ by: 'ai', stage: 'final', read: 10, of: 100, windows: 2, windows_failed: 1, left_out: 60 });
  ok(said && line.includes(`${said[1]} of ${said[2]} messages`), 'the line gives the total of the sentence of the server (read 10 of 40, with 60 left out and a part failed)', { said: said && said[0], line });
}

const web = await serveWeb();
const chrome = await launch();
try {
  const p = await chrome.page();
  await p.goto(web.url);
  const at = await p.eval(TO_FOCUS);
  ok(at.step === 'focus', 'the Focus step is reached', at);
  ok(await p.eval(`return document.querySelectorAll('.track-card').length === 5`), 'Track lists five cards');
  ok(await p.eval(`return [...document.querySelectorAll('.track-card .track-name')].map((e) => e.textContent).join('|') === 'Conflict|Escalation|Empathy|Moral disengagement|Passive aggressive'`), 'the five names, in that order');
  ok(await p.eval(`const t = document.querySelector('.track-group'), a = document.querySelector('.all-card'); return !!t && !!a && (t.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0`), 'Track sits above "All categories"');
  ok(await p.eval(`return [...document.querySelectorAll('.track-in')].every((c) => !c.checked)`), 'nothing is ticked at first: the run is as before');
  ok(await p.eval(`return /All categories$/.test(document.querySelector('.focus-sum').textContent.trim())`), 'the summary says nothing about tracks while none is ticked');
  ok(await p.eval(`const r = [...document.querySelectorAll('.track-card, .cat-toggle, .cat-about summary')].map((e) => e.getBoundingClientRect()); return r.every((x) => x.height >= 43.5)`), 'every target of the group and the cards is at least 44 px high');
  {   // who reads the tracks, with the word rules
    const g = await p.eval(`const f = document.querySelector('.track-group'), h = f.querySelector('.hint'); return { text: h.textContent.trim(), described: f.getAttribute('aria-describedby') === h.id };`);
    ok(g.text === HINT_RULES, 'word rules: the hint says that word rules find little here, and to choose an AI engine in the Engine step', g.text);
    ok(words(g.text) <= 18 && /Optional/.test(g.text) && !BANNED.test(g.text) && g.described, 'word rules: the hint is 18 words or fewer, keeps "Optional", and describes the group', g);
  }
  await p.eval(`document.querySelector('.track-card[data-key="conflict"] input').click(); document.querySelector('.track-card[data-key="moral"] input').click();`); await p.sleep(200);
  ok(await p.eval(`return document.querySelector('.track-card[data-key="conflict"]').dataset.on === 'true' && document.querySelector('.track-card[data-key="empathy"]').dataset.on === 'false'`), 'ticking marks the card');
  ok(await p.eval(`return /tracking Conflict, Moral disengagement/.test(document.querySelector('.focus-sum').textContent)`), 'the summary names the ticked tracks');
  ok(await p.eval(`const g = document.querySelector('.cat-grid').getBoundingClientRect(); return document.querySelector('.cat-grid').scrollWidth <= g.width + 1`), 'the cards do not stick out sideways');
  await p.eval(`document.querySelector('.track-card[data-key="conflict"] input').click();`); await p.sleep(100);
  ok(await p.eval(`return /tracking Moral disengagement$/.test(document.querySelector('.focus-sum').textContent.replace(/\\s+/g, ' ').trim()) || /tracking Moral disengagement/.test(document.querySelector('.focus-sum').textContent)`), 'unticking takes it out again');
  // to the results with two tracks ticked
  await p.eval(`document.querySelector('.track-card[data-key="empathy"] input').click(); document.querySelector('.track-card[data-key="moral"] input').click();`); await p.sleep(100);
  const res = await p.eval(`${SLEEP}
    for (let i = 0; i < 3; i++) { click('Next'); await sleep(250); }
    const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run'));
    if (run) run.click();
    for (let i = 0; i < 80; i++) { await sleep(300); if (document.querySelector('article.flag') || document.querySelector('.trk')) break; }
    await sleep(500);
    return { trk: document.querySelectorAll('.trk').length, names: [...document.querySelectorAll('.trk h3')].map((e) => e.textContent) };`);
  ok(res.trk === 1 && res.names[0] === 'Empathy', 'the results show one row for the one track that was ticked', res);
  ok(await p.eval(`const b = document.querySelector('.tracks-block'); return !!b && !document.querySelector('#rp-overview .res-block:not(.print-only) h2')?.textContent.match(/Please keep in mind/);`), 'the Tracks block is on its own tab, and "Please keep in mind" is not on the screen (it is in About)');
  ok(await p.eval(`const t = document.querySelector('.trk'); return !!t.querySelector('.trk-bars[role="img"][aria-label]') && t.querySelectorAll('.trk-bars i').length >= 3`), 'the bars have a text for a screen reader and at least three stretches');
  ok(await p.eval(`const t = document.querySelector('.trk'); return /Went (up|down)|About the same|Too few to say/.test(t.querySelector('.trk-dir').textContent)`), 'the direction is said in words');
  ok(await p.eval(`const t = document.querySelector('.trk'); return getComputedStyle(t).borderTopColor !== getComputedStyle(t).borderBottomColor`), 'the row has the colour of its track');
  ok(await p.eval(`return /It does not show what anyone meant/.test(document.querySelector('.tracks-block').textContent) && !/nothing here is proven/.test(document.querySelector('.tracks-block').textContent)`), 'the block says what it does not show, and no longer repeats "nothing here is proven" (that is in About)');
  ok(await p.eval(`const b = document.querySelector('.tracks-block'); return b.scrollWidth <= b.getBoundingClientRect().width + 1`), 'the block does not stick out sideways');
  ok(await p.eval(`const t = document.querySelector('.trk'), l = t.querySelector('.trk-limit'); return !!l && l.tagName === 'P' && (l.textContent === 'This counts caring wording. It does not say whether anyone answered.' || l.textContent === 'This counts caring wording. The Empathy window also shows how the AI saw distress being answered.') && t.lastElementChild === l && getComputedStyle(l).display !== 'none'`), 'the Empathy row ends with the line that says what it counts (caring wording; with the AI reading, the window also shows how distress was answered)');
  {   // who read them: the word rules only, because no AI engine was chosen
    const b = await p.eval(BLOCK);
    NOTES.rules = b && b.note;
    ok(b && b.line === LINE.rulesOnly && b.lines === 1 && b.by === 'rules' && b.stage === 'final' && b.printed, 'word rules run: one line under the title says "Word rules only. They find little. Choose an AI engine for a fuller reading."', b);
    ok(b && b.order.join() === 'section-title,trk-source,trk-list,small' && /^Word rules read English wording and miss a lot/.test(b.note), 'the line sits under the title, before the rows, and the sentence of the server under the rows stays', b && { order: b.order, note: b.note });
    ok(b && b.read && b.read?.by === 'rules' && b.read?.stage === 'final' && b.read?.read === 40 && b.sources.every(([s, a]) => s === 'rules' && a === 0), 'the fake server follows the contract for word rules: tracks_read by rules (final), source rules, ai_hits 0', b && { read: b.read, sources: b.sources });
    ok(b && b.printedLine === 'Word rules only. They find little.' && b.screenOnly.length === 1 && b.screenOnly[0] === CHOOSE, 'word rules run: the sentence that sends the person to an AI engine is for the screen only (a .no-print part), so the printed report says "Word rules only. They find little."', b && { printedLine: b.printedLine, screenOnly: b.screenOnly });
  }
  await p.close();
  // no track ticked: the results have no block
  const q = await chrome.page();
  await q.goto(web.url);
  await q.eval(TO_FOCUS);
  const none = await q.eval(`${SLEEP}
    for (let i = 0; i < 3; i++) { click('Next'); await sleep(250); }
    const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run'));
    if (run) run.click();
    for (let i = 0; i < 80; i++) { await sleep(300); if (document.querySelector('article.flag')) break; }
    return { flags: document.querySelectorAll('article.flag').length, block: !!document.querySelector('.tracks-block') };`);
  ok(none.flags > 0 && none.block === false, 'with no track ticked the results are as before: no block', none);
  await q.close();

  // ---------- who reads the tracks: the hint with an AI engine, and the hint follows the engine
  {
    const a = await chrome.page();
    await a.goto(web.url);
    await a.eval(OPEN); await a.eval(PICK('claude_cli')); await a.eval(TOFOCUS);
    const h1 = await a.eval(HINT);
    ok(h1 === HINT_AI, 'AI engine (a server that has the AI Tracks pass): the hint says that the AI reads the messages, and what a track shows', h1);
    ok(words(h1) <= 18 && /Optional/.test(h1) && !/same text/i.test(h1) && !BANNED.test(h1), 'AI engine: the hint is 18 words or fewer and keeps "Optional", and does not say "the same text the run sends" (the Tracks pass also reads the short messages the rest of the run sets aside)', h1);
    ok(await a.eval(`return document.querySelectorAll('.track-group input[type=checkbox]').length === 5 && !document.querySelector('.consent')`), 'AI engine: no second tick on the Focus step (the tick of the engine covers it)');
    ok(await a.eval(`try { const k = await import('/js/categories.js'); return ['claude_cli', 'anthropic', 'openai', 'ollama'].every((e) => k.trackHint(e) === ${JSON.stringify(HINT_AI)}) && k.trackHint('rules') === ${JSON.stringify(HINT_RULES)}; } catch (e) { return false; }`), 'every AI engine gets the AI hint, and only the word rules get the other (the page reads engine_modes.tracks by itself)');
    await a.eval(TICK('conflict', 'moral'));
    ok(await a.eval(`return document.querySelector('.focus-sum').textContent.replace(/\\s+/g, ' ').trim() === 'You are asking about: All categories (tracking Conflict, Moral disengagement)'`), 'AI engine: the summary keeps its words ("tracking Conflict, Moral disengagement") and adds none');
    // the Review step, the last page before Run, says who will read the tracks that were ticked (the engine may have been changed after the Focus step): the AI with an AI engine, the word rules with Word rules
    await a.eval(STEP('Review'));
    const cA = await a.eval(CALLOUTS), sA = cA.find((c) => c.title === 'A second look will run'), at = sA ? sA.paras.indexOf(REVIEW_AI) : -1;
    ok(!sA && !cA.some((c) => c.paras.includes(REVIEW_RULES)), 'Review step, an AI engine, two tracks ticked: no long note (owner request 2026-11-09); the time on the row already holds the Tracks pass', cA);
    await a.eval(STEP('Engine')); await a.eval(`document.querySelector('input[name=eng][value=rules]').click(); await new Promise((r) => setTimeout(r, 300)); return true;`);
    await a.eval(STEP('Focus'));
    ok((await a.eval(HINT)) === HINT_RULES, 'the hint follows the engine: back to the Engine step, Word rules, and the Focus step says that word rules find little');
    await a.eval(STEP('Review'));
    const cB = await a.eval(CALLOUTS), sB = cB.find((c) => c.title === 'Hints need an AI engine');
    ok(!sB && !cB.some((c) => c.paras.includes(REVIEW_AI)), 'Review step, Word rules, two tracks ticked: no long note about hints (owner request 2026-11-09)', cB);
    await a.eval(STEP('Engine')); await a.eval(PICK('ollama'));
    await a.eval(STEP('Focus'));
    ok((await a.eval(HINT)) === HINT_AI, 'the hint follows the engine: the local engine (Ollama) is an AI engine too');
    ok(a.logs.length === 0, 'no error on the page', a.logs);
    await a.close();
  }

  // ---------- the estimate: 1,000 messages, Claude Sonnet. Nothing ticked: what it always said. Two tracks ticked: the Tracks pass is added (the server: +49.50 seconds and +0.1267 dollars)
  {
    const e = await chrome.page();
    await e.goto(`${web.url}&msgs=1000`);
    await e.eval(OPEN); await e.eval(PICK('claude_cli', 'sonnet'));
    const M0 = ['About 3 minutes and about $0.71 for your chat. Your Claude plan may cover it', 'About 8 minutes and about $1.60 for your chat. Your Claude plan may cover it'];
    const f0 = await e.eval(FIG);
    ok(f0.sec === 180 && f0.options.join('|') === 'Fastest: Haiku 5.5 (fast, default), about 2 minutes, about $0.04|Best: Sonnet 5.5, about 3 minutes, about $0.71', 'no track ticked: the list of models and the time say what they said before (3 minutes and $0.71)', f0);
    ok(f0.cards.length >= 3 && f0.cards.every((c) => /About \d+ (seconds?|minutes?)/.test(c)) && f0.cards.some((c) => /^Balanced/.test(c)) && f0.cards.some((c) => /^Fastest/.test(c)), 'no track ticked: every engine card says Balanced, Fastest or Best, and its time and price (nothing more)', f0.cards);
    await e.eval(STEP('Volume'));
    ok((await e.eval(`${TXT} return txt('#sec-volume .estimate .txt')[0];`)) === 'Felixa will read 1,000 of 1,000 messages. With the AI this takes about 3 minutes.', 'no track ticked: the Volume step says 3 minutes, as before');
    await e.eval(STEP('Review'));
    const r0 = await e.eval(REVIEW_ROW);
    ok(r0.sub === 'Your text is sent to Anthropic. Takes about 3 minutes for your chat', 'no track ticked: the Review step says 3 minutes', r0);
    ok(!(await e.eval(CALLOUTS)).some((c) => c.paras.some((x) => /tracks you ticked/.test(x))), 'no track ticked: the Review step says nothing about tracks');
    await e.eval(STEP('Engine'));
    const f1 = await e.eval(FIG);                                                      // the Engine step drawn again, with no track: the Claude card now has the model that was picked
    ok(JSON.stringify(f1.modes) === JSON.stringify(f0.modes) && f1.sec === f0.sec && f1.cards[1] === 'BestAbout 3 minutes. About $0.71 (your Claude plan may cover it)', 'no track ticked, the step drawn again: the same numbers (the Claude card now has Sonnet: 3 minutes, $0.71)', f1);
    await e.eval(STEP('Focus')); await e.eval(TICK('conflict', 'moral'));
    await e.eval(STEP('Engine'));
    const f2 = await e.eval(FIG);
    ok(f2.cards.length >= 3, 'two tracks ticked: the engine cards are still there', f2.cards);
    ok(f2.sec !== null && Math.abs((f2.sec - f0.sec) - 49.5) <= 1, 'two tracks ticked: the seconds go up by what the server adds (49.50), not more and not less', { before: f0.sec, after: f2.sec });
    ok(/Sonnet 5\.5, about 4 minutes, about \$0\.83$/.test(f2.options[1]) && /Haiku 5\.5 \(fast, default\), about 3 minutes, about \$0\.16$/.test(f2.options[0]), 'two tracks ticked: the list of models says it too (Haiku costs $0.16 now: the tracks are read, and priced, at the Sonnet price)', f2.options);
    const pass = await e.eval(`try { const S = (await import('/js/state.js')).S, L = await import('/js/live.js'); const m = L.modesOf(S.options.engines.find((x) => x.key === 'claude_cli')).find((x) => x.key === 'screening'); return L.trackPass(S.options.engine_modes, 'claude_cli', 'sonnet', 1000, 2, m); } catch (err) { return null; }`);
    ok(pass && pass.calls === 33 && pass.reads === 970 && Math.abs(pass.seconds - 49.5) < 0.01 && Math.abs(pass.usd - 0.1267) <= 0.1267 * 0.03, 'the page reads the numbers of the server (engine_modes): 970 messages in 33 calls, 49.50 seconds, the price within 3 percent of the server\'s 0.1267 dollars', pass);
    await e.eval(STEP('Volume'));
    ok((await e.eval(`${TXT} return txt('#sec-volume .estimate .txt')[0];`)) === 'Felixa will read 1,000 of 1,000 messages. With the AI this takes about 4 minutes.', 'two tracks ticked: the Volume step says 4 minutes');
    await e.eval(STEP('Review'));
    const r2 = await e.eval(REVIEW_ROW);
    ok(r2.sub === 'Your text is sent to Anthropic. Takes about 4 minutes for your chat', 'two tracks ticked: the Review step says 4 minutes', r2);
    await e.eval(STEP('Focus')); await e.eval(TICK('conflict', 'moral'));
    await e.eval(STEP('Engine'));
    const f3 = await e.eval(FIG);
    ok(JSON.stringify(f3) === JSON.stringify(f1), 'ticked and unticked again: every number is exactly what it was with no track', { f1, f3 });
    // Word rules: no AI, so nothing is added (and the other engines still say what they would take with the ticked tracks)
    await e.eval(STEP('Focus')); await e.eval(TICK('conflict', 'moral'));
    await e.eval(STEP('Engine')); await e.eval(`document.querySelector('input[name=eng][value=rules]').click(); await new Promise((r) => setTimeout(r, 300)); return true;`);
    ok((await e.eval(FIG)).sec === null, 'word rules with two tracks ticked: no AI time at all');
    await e.eval(STEP('Review'));
    const rr = await e.eval(REVIEW_ROW);
    ok(rr.sub === 'Stays on this computer' && rr.needs === null, 'word rules with two tracks ticked: the Review step adds nothing ("Stays on this computer")', rr);
    // the local engine is free: the time goes up, the price stays free
    await e.eval(STEP('Engine')); await e.eval(PICK('ollama'));
    const fo = await e.eval(FIG);
    ok(fo.cards.some((c) => /Free/.test(c)), 'the local engine with two tracks stays free', fo.cards);
    ok(Math.round(fo.sec) === 1423, 'the local engine: 400 seconds and the Tracks pass of 1,023 (the server: +1,023.00, 33 calls of 31 seconds, one at a time)', fo.sec);
    ok(e.logs.length === 0, 'no error on the page', e.logs);
    await e.close();
  }

  // ---------- a server that sends no numbers for the Tracks pass (an older one): nothing is added, the numbers are the same with the tracks ticked
  {
    const o = await chrome.page();
    await o.goto(`${web.url}&msgs=1000&oldtracks=1`);
    await o.eval(OPEN); await o.eval(PICK('claude_cli', 'sonnet'));
    await o.eval(TOFOCUS); await o.eval(STEP('Engine'));
    const g0 = await o.eval(FIG);                                                      // the step drawn again with no track ticked
    await o.eval(STEP('Focus')); await o.eval(TICK('conflict', 'moral')); await o.eval(STEP('Engine'));
    const g2 = await o.eval(FIG);
    ok(JSON.stringify(g0) === JSON.stringify(g2) && g0.sec === 180, 'an older server (no numbers for the Tracks pass): two ticked tracks change no number', { g0, g2 });
    ok(await o.eval(`const S = (await import('/js/state.js')).S; return !!S.options.engine_modes && !S.options.engine_modes.tracks`), 'the fake older server sends engine_modes without tracks');
    await o.close();
  }

  // ---------- an older server has no AI Tracks pass: it reads the tracks with the word rules whatever the engine is (the real one on port 8795 did, with the new page already served). So the hint and the Review step may not say that
  // the AI reads them, and may not send the person to an AI engine for a fuller reading (an AI engine would not give one)
  {
    const o = await chrome.page();
    await o.goto(`${web.url}&oldtracks=1`);
    await o.eval(OPEN); await o.eval(PICK('claude_cli')); await o.eval(TOFOCUS);
    const hA = await o.eval(HINT);
    ok(hA === HINT_NO_AI && !/\bAI\b/.test(hA), 'an older server, Claude chosen: the hint does not say that the AI reads the tracks (only word rules read them here, and they find little)', hA);
    ok(words(hA) <= 18 && /Optional/.test(hA) && !BANNED.test(hA), 'an older server: the hint is 18 words or fewer and keeps "Optional"', hA);
    await o.eval(TICK('conflict', 'moral'));
    await o.eval(STEP('Review'));
    const cA = await o.eval(CALLOUTS);
    ok(!cA.some((c) => c.paras.includes(REVIEW_AI)), 'an older server, Claude chosen: the Review step never says that the AI reads the tracks', cA);
    await o.eval(STEP('Engine')); await o.eval(`document.querySelector('input[name=eng][value=rules]').click(); await new Promise((r) => setTimeout(r, 300)); return true;`);
    await o.eval(STEP('Focus'));
    const hR = await o.eval(HINT);
    ok(hR === HINT_NO_AI && !/AI engine/.test(hR), 'an older server, Word rules chosen: the hint does not send the person to an AI engine for a fuller reading (it would not give one)', hR);
    await o.eval(STEP('Engine')); await o.eval(PICK('ollama')); await o.eval(STEP('Focus'));
    ok((await o.eval(HINT)) === HINT_NO_AI, 'an older server, the local engine: the same plain hint');
    ok(o.logs.length === 0, 'no error on the page', o.logs);
    await o.close();
  }
  // an older server refuses a field it does not know (422): the question about the limit of the AI must not hold `tracks`, or the server's notice would turn into the plain one for a long chat when a track is ticked
  {
    const r = await chrome.page();
    await r.goto(`${web.url}&msgs=3000&oldtracks=1`);
    await r.eval(`window.__est = []; window.__bad = []; const { api } = await import('/js/api.js'); const o = api.estimate; api.estimate = (b) => { window.__est.push(JSON.parse(JSON.stringify(b))); return o(b).catch((e) => { window.__bad.push(e.status); throw e; }); }; return true;`);
    await r.eval(OPEN); await r.eval(PICK('claude_cli', 'haiku')); await r.eval(TOFOCUS);
    await r.eval(TICK('conflict'));
    await r.eval(STEP('Volume')); await r.sleep(900);
    const note = await r.eval(`const c = [...document.querySelectorAll('.callout')].find((x) => /longer than the AI reads at once/.test(x.textContent)); return c ? c.querySelector('p').textContent.trim() : null;`);
    ok(note && /^The AI reads up to 2,000 messages in one run\. This chat has about 2,700 that have something to read\. Choose the latest 2,000 messages/.test(note), 'an older server, 3,000 messages, a track ticked: the notice about the most messages the AI reads is still the server\'s own text', note);
    ok((await r.eval(`return window.__est.length > 0 && window.__est.every((b) => b.tracks === undefined) && window.__bad.length === 0;`)), 'an older server: no question holds `tracks`, so none was refused (422)', await r.eval(`return { est: window.__est.map((b) => [b.engine.key, b.tracks]), bad: window.__bad };`));
    await r.close();
  }
  // the same older server with 2,100 messages: about nine in ten have something to read (1,890), so the server says nothing. A track ticked must not add a notice that was never there (a refused question used to end in the plain notice)
  {
    const r = await chrome.page();
    await r.goto(`${web.url}&msgs=2100&oldtracks=1`);
    await r.eval(OPEN); await r.eval(PICK('claude_cli', 'haiku')); await r.eval(TOFOCUS);
    await r.eval(TICK('conflict'));
    await r.eval(STEP('Volume')); await r.sleep(900);
    const notes = await r.eval(`return [...document.querySelectorAll('.callout')].map((x) => x.textContent.replace(/\\s+/g, ' ').trim());`);
    ok(!notes.some((t) => /longer than the AI reads at once/.test(t)), 'an older server, 2,100 messages (the server says nothing: about 1,890 have something to read), a track ticked: no notice about a long chat appears', notes);
    await r.close();
  }

  // ---------- the questions to the server (POST /api/estimate): the limit of the AI does not depend on the tracks, so no question carries them and a change of tracks asks nothing new
  {
    const r = await chrome.page();
    await r.goto(`${web.url}&msgs=2500`);
    await r.eval(`window.__est = []; const { api } = await import('/js/api.js'); const o = api.estimate; api.estimate = (b) => { window.__est.push(JSON.parse(JSON.stringify(b))); return o(b); }; return true;`);
    await r.eval(OPEN); await r.eval(PICK('claude_cli', 'haiku')); await r.eval(TOFOCUS);
    await r.eval(TICK('moral', 'conflict'));
    await r.eval(STEP('Time frame'));
    await r.eval(`(() => { const s = document.querySelector('select[name=tfpick]'); s.value = [...s.options].find((o) => o.value.startsWith('d:')).value; s.dispatchEvent(new Event('change', { bubbles: true })); })(); await new Promise((r) => setTimeout(r, 700)); document.querySelector('input[name=tfscope][value=all]').click(); await new Promise((r) => setTimeout(r, 300)); return true;`);
    await r.eval(STEP('Review'));
    const ask = () => r.eval(`return window.__est;`);
    const a1 = await ask();
    ok(a1.some((b) => b.engine.key === 'rules') && a1.some((b) => b.engine.key === 'claude_cli') && a1.every((b) => b.tracks === undefined), 'no question to the server carries tracks, with two tracks ticked too: the limit of the AI does not depend on them, the page works the time and the price of the Tracks pass out itself, and an older server refuses a field it does not know', a1.map((b) => [b.engine.key, b.tracks]));
    const n1 = a1.length;
    await r.eval(STEP('Focus')); await r.eval(STEP('Review'));
    ok((await ask()).length === n1, 'the same tracks again: the answer is kept, nothing is asked twice', { n1, now: (await ask()).length });
    await r.eval(STEP('Focus')); await r.eval(TICK('moral')); await r.eval(STEP('Review'));
    ok((await ask()).length === n1, 'one track less: nothing new is asked (a change of tracks is not a new question for the limit)', { n1, now: (await ask()).length });
    // the fake server's answer follows the contract: tracks { ticked, reads, calls, extra_seconds } for an AI engine, nothing with Word rules or with none ticked
    const m = await r.eval(`const { api } = await import('/js/api.js'), S = (await import('/js/state.js')).S, base = { upload_id: S.upload.upload_id, timeframe: { mode: 'all' }, volume: { mode: 'all' } };
      const a = await api.estimate({ ...base, engine: { key: 'claude_cli', model: 'haiku' }, tracks: ['conflict', 'moral'] }), b = await api.estimate({ ...base, engine: { key: 'claude_cli', model: 'haiku' } }), c = await api.estimate({ ...base, engine: { key: 'rules' }, tracks: ['conflict'] });
      let bad = null; try { await api.estimate({ ...base, engine: { key: 'claude_cli' }, tracks: ['nope'] }); } catch (e) { bad = e.status; }
      const o = await api.options(); return { a: a.tracks, b: b.tracks, c: c.tracks, bad, tracks: o.engine_modes && o.engine_modes.tracks, at: o.engine_modes && o.engine_modes.estimate && o.engine_modes.estimate.engines };`);
    ok(JSON.stringify(m.a) === '{"ticked":2,"model":"sonnet","reads":2000,"calls":67,"extra_seconds":101}' && m.b === undefined && m.c === undefined && m.bad === 422, 'the fake server answers like the real one: tracks { ticked 2, model sonnet, reads 2000, calls 67, extra_seconds 101 } for an AI engine, none for Word rules or with no track, 422 for an unknown track', m);
    ok(m.tracks && m.tracks.messages_per_call === 30 && m.tracks.chars.base === 2700 && m.tracks.chars.per_track === 500 && m.tracks.chars.per_message === 90 && m.tracks.output_share === 0.03 && m.tracks.share_read === 0.97 && m.tracks.seconds_per_call.claude_cli.sonnet === 4.5 && m.tracks.seconds_per_call.ollama.default === 31 && m.at.claude_cli.calls_at_once === 3 && m.at.ollama.calls_at_once === 1, 'the fake options carry the numbers of the Tracks pass (engine_modes.tracks)', m.tracks);
    if (SRV) {   // the fake server is the real one's numbers: its answer, and its options
      const w = SRV.rows.find((x) => x.n === 2500 && x.key === 'claude_cli' && x.model === 'haiku' && x.mode === 'screening' && x.k === 2), sb = SRV.block;
      ok(w && m.a.reads === w.reads && m.a.calls === w.calls && m.a.extra_seconds === Math.round(w.secs), 'the fake server\'s answer for 2,500 messages, Haiku and 2 tracks is the real server\'s (2,000 messages, 67 calls, +100.5 seconds: Sonnet reads the tracks)', { fake: m.a, server: w });
      ok(same(m.tracks, sb.tracks) && Object.keys(sb.estimate.engines).every((k) => m.at[k] && m.at[k].calls_at_once === sb.estimate.engines[k].calls_at_once && m.at[k].reads_up_to === sb.estimate.engines[k].reads_up_to), 'the fake options are the real server\'s numbers for the Tracks pass: messages per call, seconds per call for every engine and model, characters, output share, share read, calls at once and the most messages read', { fake: m.tracks, server: sb.tracks });
    }
    await r.close();
  }

  // ---------- the results of an AI run: the first look, then the AI's marks
  {
    const a = await chrome.page();
    await a.goto(`${web.url}&dur=4`);
    await a.eval(OPEN); await a.eval(PICK('claude_cli')); await a.eval(TOFOCUS); await a.eval(TICK('conflict', 'empathy'));
    await a.eval(RUN('quick'));
    const first = await a.eval(BLOCK);
    NOTES.first = first && first.note;
    ok(first && first.line === LINE.first && first.by === 'rules' && first.stage === 'partial' && first.lines === 1, 'the AI is still reading: the line says "First look with word rules." (the banner and the sentence under the rows say that the AI is still reading)', first);
    ok(first && /The AI is still reading, so this first look uses the word rules only/.test(first.note) && first.read?.by === 'rules' && first.read?.stage === 'partial' && first.sources.every(([s, h]) => s === 'rules' && h === 0), 'the first look: the sentence of the server stays, and the fake server follows the contract (by rules, stage partial, source rules, ai_hits 0)', first && { note: first.note, read: first.read, sources: first.sources });
    await a.eval(`${SLEEP} for (let i = 0; i < 120 && document.querySelector('.live-banner'); i++) await sleep(200); await sleep(400); return true;`);
    const fin = await a.eval(BLOCK);
    NOTES.ai = fin && fin.note;
    NOTES.limit = fin && fin.limits && fin.limits[1] ? fin.limits[1][1] : null;
    NOTES.links = fin && fin.links ? Object.fromEntries(fin.links.filter(([, l]) => l)) : null;
    ok(fin && fin.links.length === 2 && fin.links[0][0] === 'conflict' && fin.links[0][1] === '' && fin.links[1][0] === 'empathy' && fin.links[1][1] === 'F01-P01' && fin.linkOnPage === false, 'the fake server gives the link F01-P01 on the Empathy row only, and the page does not show it', fin && { links: fin.links, linkOnPage: fin.linkOnPage });
    ok(fin && fin.limits.length === 2 && fin.limits[0][0] === 'conflict' && fin.limits[0][1] === null && fin.limits[1][0] === 'empathy' && (fin.limits[1][1] === 'This counts caring wording. It does not say whether anyone answered.' || fin.limits[1][1] === 'This counts caring wording. The Empathy window also shows how the AI saw distress being answered.') && fin.limits[1][2] === true, 'two rows (Conflict, Empathy): only the Empathy row has the line that says what it does not say, and it is the last thing in its row', fin && fin.limits);
    ok(fin && fin.line === LINE.sonnet && fin.by === 'ai' && fin.stage === 'final' && fin.lines === 1 && fin.printed && fin.printedLine === LINE.sonnet && fin.screenOnly.length === 0, 'the AI is done: the line says "Read by the AI (Sonnet). It can be wrong." (the run asked for Haiku: the tracks are read by the stronger model) (the caveat is in the line, at the top of the block), and all of it prints', fin);
    ok(fin && /The tracks are now read by the AI\.$/.test(fin.change || ''), 'the AI is done: the sentence of what the AI changed says that the tracks are now read by the AI (the first look had them from the word rules), in S.change (the note on the page is not shown any more)', fin && fin.change);
    ok(fin && /^The AI looked at the messages for this wording\./.test(fin.note) && fin.order.join() === 'section-title,trk-source,trk-list,small', 'the sentence of the server under the rows is the AI one, and the line is under the title', fin && { note: fin.note, order: fin.order });
    ok(fin && fin.read?.by === 'ai' && fin.read?.stage === 'final' && fin.read?.read === 40 && fin.read?.of === 40 && fin.read?.windows === 2 && fin.read?.windows_failed === 0 && fin.sources.every(([s, h, n]) => s === 'ai' && h === n && n > 0), 'the fake server follows the contract for an AI run: tracks_read by ai (final, 40 of 40), source ai, ai_hits as many as hits', fin && { read: fin.read, sources: fin.sources });
    ok(words(fin.line) <= 14 && !BANNED.test(fin.line) && !BANNED.test(fin.note.replace(/nothing here is proven/, '')), 'the line and the note never say safe, toxic, proof or a diagnosis');
    const cAi = await a.eval(CONTRAST);
    ok(cAi.light >= 4.5 && cAi.dark >= 4.5, 'the line "Read by the AI" can be read in the light and in the dark colours (at least 4.5 to 1)', cAi);
    ok(a.logs.length === 0, 'no error on the page', a.logs);
    await a.close();
  }
  {   // the AI is stopped at the first look: the line and the sentence under the rows do not say it is still reading
    const s = await chrome.page();
    await s.goto(`${web.url}&dur=6`);
    await s.eval(OPEN); await s.eval(PICK('claude_cli')); await s.eval(TOFOCUS); await s.eval(TICK('conflict', 'empathy'));
    await s.eval(RUN('stop'));
    const st = await s.eval(BLOCK);
    ok(st && st.line === LINE.stopped && st.lines === 1 && st.stage === 'partial', 'the AI is stopped: the line says "Word rules only." (the callout at the top and the sentence under the rows say that the AI did not finish)', st);
    ok(st && !/still reading|will change/i.test(st.note) && /The AI did not finish, so these results come from word rules only\.$/.test(st.note) && /does not show what anyone meant/.test(st.note), 'the AI is stopped: the sentence under the rows says what is true', st && st.note);
    await s.close();
  }
  {   // the AI read only some of the messages
    const t = await chrome.page();
    await t.goto(`${web.url}&dur=2&trackread=30`);
    await t.eval(OPEN); await t.eval(PICK('claude_cli')); await t.eval(TOFOCUS); await t.eval(TICK('conflict', 'empathy')); await t.eval(RUN('final'));
    const x = await t.eval(BLOCK);
    NOTES.some = x && x.note;
    ok(x && x.line === 'Read by the AI (Sonnet): 30 of 40 messages. It can be wrong.' && x.by === 'ai' && /The AI read 30 of 40 messages\. The others are left out\.$/.test(x.note), 'the AI read 30 of 40 messages: the line says "Read by the AI (Sonnet): 30 of 40 messages. It can be wrong.", and the sentence of the server says the same total and that the others are left out', x);
    await t.close();
  }
  {   // the local engine reads them too: the line is the same, and the whole sentence of the server (it has one more for small local models) is shown
    const t = await chrome.page();
    await t.goto(`${web.url}&dur=2`);
    await t.eval(OPEN); await t.eval(PICK('ollama')); await t.eval(TOFOCUS); await t.eval(TICK('conflict', 'empathy')); await t.eval(RUN('final'));
    const x = await t.eval(BLOCK);
    NOTES.local = x && x.note;
    ok(x && x.line === LINE.local && x.by === 'ai' && /^The AI looked at the messages for this wording\./.test(x.note) && /Small local models find fewer of these than Claude does\.$/.test(x.note), 'the local engine: the line says "Read by the AI (qwen2.5:14b)", the strongest model installed, and the sentence of the server keeps its last words about small local models', x);
    await t.close();
  }
  {   // every part the AI was asked to read failed
    const t = await chrome.page();
    await t.goto(`${web.url}&dur=2&trackfail=1`);
    await t.eval(OPEN); await t.eval(PICK('claude_cli')); await t.eval(TOFOCUS); await t.eval(TICK('conflict', 'empathy')); await t.eval(RUN('final'));
    const x = await t.eval(BLOCK);
    NOTES.failed = x && x.note;
    ok(x && x.line === LINE.failed && x.by === 'rules' && x.stage === 'final' && /^The AI could not read the messages for this \(the AI took too long to answer\), so it used word rules only\./.test(x.note), 'the AI could not read: the line says "Word rules only. The AI could not read this.", and the sentence of the server says the same', x);
    await t.eval(STEP('Engine')); await t.eval(`document.querySelector('input[name=eng][value=rules]').click(); await new Promise((r) => setTimeout(r, 300)); return true;`); await t.eval(STEP('Results'));
    const y = await t.eval(BLOCK);
    ok(y && y.line === LINE.failed, 'the line follows the engine the run used: with Word rules picked now, the results of the Claude run still say "The AI could not read this."', y && y.line);
    await t.close();
  }
  {   // an older server: no tracks_read, so no new line; the block and its sentence are as they were
    const t = await chrome.page();
    await t.goto(`${web.url}&dur=2&oldtracks=1`);
    await t.eval(OPEN); await t.eval(PICK('claude_cli')); await t.eval(TOFOCUS); await t.eval(TICK('conflict', 'empathy')); await t.eval(RUN('final'));
    const x = await t.eval(BLOCK);
    ok(x && x.line === null && x.lines === 0 && x.read === null && x.order.join() === 'section-title,trk-list,small' && /^Word rules read English wording and miss a lot/.test(x.note), 'an older server (no tracks_read): no new line, and the block and its sentence are as they were', x);
    ok(x && x.sources.every(([s, h]) => s == null && h == null), 'an older server: the rows have no source and no ai_hits, and the page draws them all the same', x && x.sources);
    await t.close();
  }

  // ---------- a stretch of the chat with no message read: empty and dashed, "not read" in its label, no division by zero
  {
    const z = await chrome.page({ width: 320, height: 900, touch: true });                // a small phone: nothing may stick out sideways
    await z.goto(`${web.url}&trackzero=1`);
    await z.eval(TO_FOCUS);
    const fx = await z.eval(`const g = document.querySelector('.track-group'), hnt = g.querySelector('.hint'), v = document.documentElement.clientWidth; return { group: g.scrollWidth <= g.clientWidth + 1, hint: hnt.getBoundingClientRect().right <= v + 1 && hnt.getBoundingClientRect().left >= 0, page: document.documentElement.scrollWidth <= v + 1 };`);
    ok(fx.group && fx.hint && fx.page, 'at 320 px wide the hint of the Track group wraps and nothing sticks out', fx);
    await z.eval(TICK('conflict', 'empathy')); await z.eval(RUN('final'));
    const x = await z.eval(`const rows = [...document.querySelectorAll('.trk')], one = rows[0], bars = [...one.querySelectorAll('.trk-bars i')], un = bars.filter((i) => i.classList.contains('unread'));
      const cs = un[0] ? getComputedStyle(un[0]) : null;
      return { rows: rows.length, bars: bars.length, unread: rows.map((r) => r.querySelectorAll('.trk-bars i.unread').length), title: un[0] ? un[0].title : null, label: one.querySelector('.trk-bars').getAttribute('aria-label'), height: un[0] ? un[0].style.height : null,
        border: cs ? cs.borderTopStyle : null, fill: cs ? cs.backgroundColor : null, heights: bars.filter((i) => !i.classList.contains('unread')).map((i) => i.style.height), nan: /NaN|Infinity/.test(document.querySelector('.tracks-block').outerHTML) };`);
    ok(x.rows === 2 && x.unread.join() === '1,1' && x.bars === 10, 'the stretch with no message read is one empty box in each row (10 stretches in all)', x);
    ok(x.title === 'Messages 9 to 12: not read' && /messages 9 to 12: not read/.test(x.label) && /messages 1 to 4: \d+ of 4/.test(x.label), 'its label says "not read" (the others keep their numbers: "N of 4")', { title: x.title, label: x.label });
    ok(x.border === 'dashed' && x.height === '' && x.fill === 'rgba(0, 0, 0, 0)', 'it is drawn empty and dashed, and it has no height of its own', { border: x.border, height: x.height, fill: x.fill });
    ok(!x.nan && x.heights.every((hgt) => /^\d+(\.\d+)?%$/.test(hgt)), 'no NaN and no Infinity anywhere: every other bar has a height in percent', x.heights);
    const w = await z.eval(`const b = document.querySelector('.tracks-block').getBoundingClientRect(), l = document.querySelector('.trk-source').getBoundingClientRect(), v = document.documentElement.clientWidth;
      return { page: document.documentElement.scrollWidth <= v + 1, block: b.left >= 0 && b.right <= v + 1, line: l.left >= 0 && l.right <= v + 1, limit: document.querySelectorAll('.trk-limit').length === 1 && [...document.querySelectorAll('.trk-limit')].every((e) => e.getBoundingClientRect().left >= 0 && e.getBoundingClientRect().right <= v + 1), wide: v };`);
    ok(w.page && w.block && w.line && w.limit, 'at 320 px wide (a small phone) the line, the block and the line under the Empathy row stay inside the screen and the page does not scroll sideways', w);
    const cRules = await z.eval(CONTRAST);
    ok(cRules.light >= 4.5 && cRules.dark >= 4.5, 'the line "Word rules only ..." can be read in the light and in the dark colours (at least 4.5 to 1)', cRules);
    await z.close();
  }
  // the fake server says what the real one says under the rows (server/ptb_app/tracks.py, note): word for word, in the six cases that the page checks above saw. When the server's words change, this is the check that says the fake server must change too.
  if (SRV) ok(Object.keys(SRV.notes).every((k) => NOTES[k] === SRV.notes[k]), 'the sentences under the rows that the fake server gave (word rules, first look, AI, AI with some messages read, local engine, every part failed) are the real server\'s, word for word', Object.fromEntries(Object.keys(SRV.notes).filter((k) => NOTES[k] !== SRV.notes[k]).map((k) => [k, { fake: NOTES[k], server: SRV.notes[k] }])));
  // the fake server's line under the Empathy row is the real server's (tracks.LIMITS), only Empathy has one, and the library entry it links is F01-P01
  if (SRV) ok((NOTES.limit === SRV.limits.empathy || NOTES.limit === SRV.limit_read) && Object.keys(SRV.limits).join() === 'empathy' && same(NOTES.links, SRV.links) && Object.keys(SRV.links).join() === 'empathy' && SRV.links.empathy === 'F01-P01', 'the line under the Empathy row and the link that the fake server gave are the real server\'s, word for word, only Empathy has them, and the link is the library entry F01-P01', { page: NOTES.limit, links: NOTES.links, limits: SRV.limits, limitRead: SRV.limit_read, server: SRV.links });
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `${bad} of ${count} checks failed` : `ok: ${count} page checks passed`);
process.exit(bad ? 1 : 0);
