// Checks for the third wave of fixes (check.mjs runs these). They need no browser:
//   P-06  the Focus hint says typed words MAY go to the AI engine (and that a question with I, me or my often stays on this computer)
//   P-07  every element that holds a name is a <bdi> (dom.js), so a name written right to left cannot turn the arrow round
//   P-08  the logo no longer reloads the page
//   P-09  text read from pictures is let go of through forget.js: a delete that fails is kept and tried again
//   P-10  twelve "More questions" buttons, each named after its category
//   P-12  the key errors no longer send the person to a place that does not exist
//   P-13  "stays on this computer" says the one exception (the box under Evaluate)
//   P-14  the results say "set aside", like the rest of the app
//   DANGER-12 / V2-H1  the sentences that speak about the hand-off screen
//   CO-03  the tick inside Ask Felixa is the server's sentence      V2-REG-LANG  Ask Felixa says "Ask in English."      RF2-01  no "paste the text instead"
// The page itself is tried in a real Chrome with tests/wave3_ui.mjs (the fake backend).
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// The agreed words of this wave. Every one is checked letter for letter, here and in the page (tests/wave3_ui.mjs).
export const WORDS3 = {
  FOCUS_HINT_RULES: 'Felixa matches your words to the closest categories on this computer.',
  FOCUS_HINT_AI: 'Felixa matches your words to the closest categories. Words you type here may go to the AI engine you picked. A question with words like I, me or my often stays on this computer.',
  KEY_INVALID_TEXT: 'Anthropic did not accept the key in ANTHROPIC_API_KEY (or .env). Fix it and start PTB again, or pick Word rules.',
  NO_KEY_TEXT: 'PTB found no key in ANTHROPIC_API_KEY (or .env). Add one and start PTB again, or pick Word rules (no AI) or Ollama.',
  TILE_SUB: 'set aside by Felixa',
  THREAT_NOTE: 'This is the text read from your picture. Words about threats or self-harm are set aside later and not analysed. It works best in English, Polish and Spanish, and it can miss some.',
  CHAT_PLACEHOLDER: 'Type your question in English',
  CHAT_LANG_NOTE: 'Ask in English. A question in another language usually gets a short ready-made reply and is not sent to an AI.',
  STAYS_CLOUD: 'Everything on this page stays on this computer, unless you tick the box under Evaluate.',
  STAYS: 'Everything on this page stays on this computer.',
  NOT_SENT_CLOUD: 'Nothing is sent anywhere by Felixa, unless you tick the box under Evaluate.',
};

// a very small stand-in for the DOM, enough for dom.js: elements with children, attributes and text
class FakeBase {}
class FakeText extends FakeBase { constructor(s) { super(); this.data = s; } get textContent() { return this.data; } }
class FakeEl extends FakeBase {
  constructor(tag) { super(); this.tagName = String(tag).toUpperCase(); this.kids = []; this.attrs = {}; this.className = ''; this.style = { setProperty() {} }; }
  append(...k) { this.kids.push(...k); }
  setAttribute(k, v) { this.attrs[k] = v; }
  addEventListener() {}
  get textContent() { return this.kids.map((c) => c.textContent).join(''); }
}

export async function wave3Checks({ need, read, root }) {
  const code = (f) => read(f).replace(/^\s*\/\/.*$/gm, '').replace(/^\s*\/\*[\s\S]*?\*\//gm, '').replace(/\s\/\/ .*$/gm, '');
  const words = (t) => String(t).trim().split(/\s+/).length;
  const sentencesOf = (t) => String(t).split(/(?<=[.!?])\s+/).filter(Boolean);
  const plain = (t, max = 26) => sentencesOf(t).every((s) => words(s) <= max);
  const steps = code('js/steps.js'), app = code('js/app.js'), chat = code('js/chat.js'), results = code('js/results.js'), ocr = code('js/ocr.js'), ocrCore = code('js/ocr_core.js'), review = code('js/review.js'), patterns = code('js/patterns.js');
  const admin = code('js/review_admin.js'), forgetSrc = code('js/forget.js'), mockSrc = code('js/mock.js'), ocrMock = code('js/ocr_mock.js'), domSrc = code('js/dom.js');
  const W = await import('../js/wording.js');
  const E = await import('../js/errors.js');
  const core = await import('../js/ocr_core.js');

  /* ---------- P-06: the Focus hint ---------- */
  need(W.FOCUS_HINT_RULES === WORDS3.FOCUS_HINT_RULES && W.FOCUS_HINT_AI === WORDS3.FOCUS_HINT_AI, 'P-06: the two Focus hints are the agreed words, letter for letter');
  need(/may go to the AI engine you picked/.test(W.FOCUS_HINT_AI) && !/also go to|always|never|all of them/i.test(W.FOCUS_HINT_AI) && /often stays on this computer/.test(W.FOCUS_HINT_AI), 'P-06: with an AI engine the words "may" go and a question with I, me or my "often" stays (measured: 37 of 50, not all)');
  need(!/AI engine/.test(W.FOCUS_HINT_RULES) && /on this computer/.test(W.FOCUS_HINT_RULES), 'P-06: with word rules nothing goes anywhere, and the hint says so');
  need(plain(W.FOCUS_HINT_AI) && plain(W.FOCUS_HINT_RULES), 'P-06: the hints are short plain sentences');
  need(/S\.engine\.key === 'rules' \? FOCUS_HINT_RULES : FOCUS_HINT_AI/.test(steps) && !/Words you type here also go/.test(steps), 'P-06: the Focus step shows the hints from wording.js and the old sentence is gone');

  /* ---------- P-10: twelve buttons, twelve names ---------- */
  need(/toggle\.setAttribute\('aria-label', `More questions \(\$\{total\}\) about \$\{c\.name\}\$\{n \? `, \$\{n\} ticked` : ''\}`\)/.test(steps), 'P-10: each "More questions" button is named after its category, with the number of questions (and the ones ticked); the visible words come first and whole (wave 4, PG-06)');
  {
    const opt = JSON.parse(read('mock/options.json')), names = opt.categories.map((c) => `More questions (${c.sub_questions.length}) about ${c.name}`);
    need(names.length === 12 && new Set(names).size === 12, 'P-10: the twelve names in the mock are twelve different names', names);
  }

  /* ---------- P-12: the key errors ---------- */
  {
    const bad = /type it|type the key|Engine step|in the page|enter your|paste your key|add your own key/i;
    const KEY_INVALID = ['key_invalid', 'invalid_key', 'auth_failed', 'http_401', 'http_403', 'KEY_INVALID', 'anthropic_invalid_key', 'auth'];
    const NO_KEY = ['no_key', 'anthropic_unavailable', 'not_configured', 'key_missing', 'NO_KEY', 'api_key_missing'];
    for (const c of KEY_INVALID) {
      const d = E.describeError({ code: c, message: 'Add your Anthropic API key first.' });
      need(d.text === WORDS3.KEY_INVALID_TEXT && !bad.test(d.text + d.title) && d.action === 'engine', `P-12: code "${c}": the key is in ANTHROPIC_API_KEY (or .env), nothing says to type it in the page`, d);
    }
    for (const c of NO_KEY) {
      const d = E.describeError({ code: c, message: 'Add your Anthropic API key first.' });
      need(d.text === WORDS3.NO_KEY_TEXT && !bad.test(d.text + d.title) && d.action === 'engine', `P-12: code "${c}": PTB found no key in ANTHROPIC_API_KEY (or .env), nothing says to add one in the page`, d);
    }
    // the other direction: a code that has nothing to do with a key gets none of the two key sentences
    for (const c of ['model_not_found', 'ollama_unavailable', 'claude_cli_missing', 'claude_cli_login', 'upload_not_found', 'job_not_found', 'consent_required', 'chat_busy', 'http_500', 'http_404', 'timeout', 'network', 'ocr_failed', 'invalid_request', 'empty_file', 'rate_limited', 'http_429', 'internal_error', 'review_file_unreadable', 'file_too_big', 'unreadable', 'something_new']) {
      const d = E.describeError({ code: c, message: 'a message from the server' });
      need(!/ANTHROPIC_API_KEY/.test(d.text + d.title), `P-12: code "${c}" has nothing to do with a key and gets neither key sentence`, d);
    }
    need(plain(WORDS3.KEY_INVALID_TEXT) && plain(WORDS3.NO_KEY_TEXT) && !bad.test(code('js/errors.js').split('\n').filter((l) => /key/i.test(l)).join('\n')), 'P-12: both sentences are short, and the lines of errors.js about a key have no old words about a key field');
  }

  /* ---------- RF2-01: a refusal that pasting cannot cure is not followed by "paste the text instead" ---------- */
  {
    const py = readFileSync(join(root, '..', 'server', 'ptb_app', 'file_messages.py'), 'utf8');
    const sent = [...py.matchAll(/^([A-Z_]+) = ("(?:[^"\\\n]|\\.)*")\s*$/gm)].map((m) => [m[1], JSON.parse(m[2])]);
    need(sent.length >= 15 && sent.some(([k]) => k === 'NOT_A_CHAT_HEADINGS') && sent.some(([k]) => k === 'DATES_NOT_READ'), 'RF2-01: the server\'s sentences for a file it cannot read were found (file_messages.py)', sent.length);
    for (const [k, msg] of sent) {
      const d = E.describeError({ code: 'unreadable', message: msg, status: 422 });
      need(d.text === msg && !/paste the text instead/i.test(d.text), `RF2-01: the page shows the server's own words for ${k}, and adds nothing`, d.text);
    }
    const none = E.describeError({ code: 'unreadable', message: 'unreadable' });
    need(/^This does not look like a chat\. Try a WhatsApp export/.test(none.text) && !/paste the text instead/i.test(none.text), 'RF2-01: with no message from the server the page says what the server would say', none.text);
    need(!/paste the text instead/i.test(code('js/errors.js') + code('js/steps.js') + code('js/ocr_core.js') + code('js/mock.js')), 'RF2-01: no page word says "paste the text instead"');
  }

  /* ---------- CO-03: the tick inside Ask Felixa is the server's sentence ---------- */
  {
    const t = read('../tests/test_audit2_words.py');
    const pin = (name) => { const m = new RegExp(`^${name} = "((?:[^"\\\\]|\\\\.)*)"`, 'm').exec(t); return m ? JSON.parse(`"${m[1]}"`) : null; };
    need(pin('CHAT_TICK_CLAUDE') !== null && W.CHAT_TICK_CLAUDE === pin('CHAT_TICK_CLAUDE') && W.CHAT_TICK_ANTHROPIC === pin('CHAT_TICK_ANTHROPIC'), 'CO-03: the page\'s two Ask Felixa ticks are the very sentences that tests/test_audit2_words.py pins for the server (_consent in main.py)');
    need(W.chatTick('claude_cli') === W.CHAT_TICK_CLAUDE && W.chatTick('anthropic') === W.CHAT_TICK_ANTHROPIC && W.chatTick('weird') === W.CHAT_TICK_ANTHROPIC, 'CO-03: chatTick(key) gives the sentence of the engine (the Claude login, else the Anthropic API)');
    need(/through my Claude login/.test(W.chatTick('claude_cli')) && !/through my Claude login/.test(W.chatTick('anthropic')) && !/Testing only/.test(W.chatTick('claude_cli')) && !/^I use|Tick to allow/.test(W.chatTick('claude_cli')), 'CO-03: the Claude sentence names the Claude login, the other does not, and the old "I use ... Tick to allow this" is gone');
    need(/String\(engines\.find\(\(e\) => e\.key === key\)\?\.chat_consent_text \|\| chatTick\(key\)\)/.test(chat), 'CO-03: if the server sends the words (chat_consent_text of the engine) they win, as on the Engine step');
    const eo = JSON.parse(read('mock/options.json')).engines;
    need(eo.find((e) => e.key === 'claude_cli').chat_consent_text === W.CHAT_TICK_CLAUDE && eo.find((e) => e.key === 'anthropic').chat_consent_text === W.CHAT_TICK_ANTHROPIC && !('chat_consent_text' in eo.find((e) => e.key === 'ollama')), 'CO-03: the mock options carry the same two sentences (like the real server: only the two cloud engines have them)');
  }

  /* ---------- V2-REG-LANG: Ask Felixa answers in English ---------- */
  need(W.CHAT_ASK_PLACEHOLDER === WORDS3.CHAT_PLACEHOLDER && W.CHAT_LANG_NOTE === WORDS3.CHAT_LANG_NOTE, 'V2-REG-LANG: the placeholder and the note of the chat box are the agreed words');
  need(/^Ask in English\./.test(W.CHAT_LANG_NOTE) && /not sent to an AI/.test(W.CHAT_LANG_NOTE) && /usually/.test(W.CHAT_LANG_NOTE) && /English/.test(W.CHAT_ASK_PLACEHOLDER) && plain(W.CHAT_LANG_NOTE), 'V2-REG-LANG: it says "Ask in English.", that another language is not sent to an AI, and "usually" (the check is sure or silent: 67 of 86 made-up foreign questions were turned away)');
  need((chat.match(/placeholder: CHAT_ASK_PLACEHOLDER/g) || []).length === 1 && /input\.placeholder = ready \? CHAT_ASK_PLACEHOLDER : 'Tick the box above to start'/.test(chat) && /h\('p', \{ class: 'chat-foot', id: langId, 'data-lang-note': '' \}, CHAT_LANG_NOTE\)/.test(chat) && /'aria-describedby': langId/.test(chat), 'V2-REG-LANG: the chat box shows the placeholder (also after the tick) and a line under it, and a screen reader reads that line with the box');

  /* ---------- P-14, DANGER-12, V2-H1: the hand-off screen, in the words of the whole app ---------- */
  need(/sBox\('Need a person', sm\.messages_handoff\.toLocaleString\(\), 'set aside by Felixa'\)/.test(results) && WORDS3.TILE_SUB === 'set aside by Felixa', 'P-14: the tile says "set aside by Felixa"');
  need(/Felixa set \$\{one \? 'it' : 'them'\} aside and did not use \$\{one \? 'it' : 'them'\} for flags\./.test(results), 'P-14: the care notice says Felixa set the message(s) aside and did not use them for flags');
  {
    const every = ['app', 'steps', 'results', 'chat', 'ui', 'errors', 'live', 'lens', 'mock', 'patterns', 'review', 'review_core', 'review_admin', 'meter', 'wording', 'ocr', 'ocr_core', 'ocr_mock', 'forget', 'categories', 'apply', 'review_mock'].map((n) => [n, code(`js/${n}.js`)]);
    for (const [n, c] of every) need(!/not read by Felixa|did not read (it|them)|were not read\b|was not read\b|Felixa did not read/.test(c), `P-14: ${n}.js never says that a message with danger words was "not read"`);
    // the sentence about the screen lives in two places only (wording.js, ocr_core.js); everywhere else the page uses the constant, so it can never say less than the others
    for (const [n, c] of every) {
      const hits = (c.match(/threats or self-harm/g) || []).length;
      need(hits === (n === 'wording' || n === 'ocr_core' ? 1 : 0), `V2-H1: ${n}.js has the words "threats or self-harm" ${n === 'wording' || n === 'ocr_core' ? 'once' : 'never'} (the other places use DANGER_NOTE)`, hits);
    }
    need(W.DANGER_NOTE.endsWith('It works best in English, Polish and Spanish, and it can miss some.') && W.DANGER_NOTE.startsWith('Felixa sets aside messages that use clear words about threats or self-harm.'), 'V2-H1: the danger sentence is the lead\'s, letter for letter (wording.js)');
    const R = await import('../js/results.js').catch(() => null);          // results.js builds nothing on import, but needs a DOM to load some of its friends: when it cannot be loaded here the source is checked
    const last = R && R.STATIC_PRINCIPLES ? R.STATIC_PRINCIPLES[R.STATIC_PRINCIPLES.length - 1] : null;
    need(last === W.DANGER_NOTE || (R === null && /DANGER_NOTE,\s*\/\/ the server ends its list with the same sentence/.test(read('js/results.js'))), 'V2-H1: the page\'s own list of principles ends with the danger sentence, like the server\'s (pipeline.PRINCIPLES)');
    const mock = JSON.parse(read('mock/result.json'));
    need(mock.principles[mock.principles.length - 1] === W.DANGER_NOTE, 'V2-H1: the mock result ends its principles with the danger sentence too');
    need(/'2 messages have words about danger or hurting someone\. Felixa set them aside\./.test(mockSrc), 'V2-H1: the mock note about messages set aside says "set aside"');
    need(core.THREAT_NOTE === WORDS3.THREAT_NOTE && core.THREAT_NOTE.startsWith('This is the text read from your picture. Words about threats or self-harm are set aside later and not analysed.') && core.THREAT_NOTE.endsWith(W.DANGER_NOTE.split('. ').slice(-1)[0]), 'DANGER-12: the picture check step says why it shows the text, what is set aside later, and the limit (the danger sentence\'s second half)');
    need(plain(core.THREAT_NOTE) && /core\.THREAT_NOTE,\s*core\.overlapNote\(res\)/.test(ocr), 'DANGER-12: it is short, and the check step shows it first among its notes');
  }

  /* ---------- P-13: the one exception is said ---------- */
  need(/const STAYS = \(\) => \(cloudEngine\(\) \? 'Everything on this page stays on this computer, unless you tick the box under Evaluate\.' : 'Everything on this page stays on this computer\.'\)/.test(admin) && /\$\{STAYS\(\)\}/.test(admin), 'P-13: the first line of Review and teaching says "unless you tick the box under Evaluate" when a cloud engine is picked');
  need(/const NOT_SENT = \(\) => \(cloudEngine\(\) \? 'Nothing is sent anywhere by Felixa, unless you tick the box under Evaluate\.' : 'Nothing is sent anywhere by Felixa\.'\)/.test(admin) && /\$\{NOT_SENT\(\)\}/.test(admin), 'P-13: and so does the line about the review file');
  need(/const cloudEngine = \(\) => !!S\.engine && S\.engine\.key !== 'rules' && S\.engine\.key !== 'ollama'/.test(admin) && WORDS3.STAYS_CLOUD.endsWith('unless you tick the box under Evaluate.'), 'P-13: a cloud engine is any engine that is not word rules or Ollama (the same test as the tick under Evaluate)');
  need(!/'No login here\. "Admin" means the person using this computer\. Everything on this page stays on this computer\.'/.test(admin), 'P-13: the old unconditional sentence is gone');

  /* ---------- P-07: names are bdi ---------- */
  {
    const was = { document: globalThis.document, Node: globalThis.Node };
    globalThis.document = { createElement: (t) => new FakeEl(t), createTextNode: (s) => new FakeText(s) }; globalThis.Node = FakeBase;
    try {
      const D = await import('../js/dom.js');
      if (typeof D.bdi !== 'function' || typeof D.bdiList !== 'function') throw new Error('dom.js has no bdi');
      const a = D.bdi('محمد', { class: 'dir' });
      need(a && a.tagName === 'BDI' && a.className === 'dir' && a.textContent === 'محمد', 'P-07: bdi(name) is a <bdi> with the name as text (never as markup) and keeps its class');
      need(D.bdi(null) === null && D.bdi(undefined) === null && D.bdi('') === null && D.bdi('0').textContent === '0', 'P-07: no name, no element (and a name of "0" is a name)');
      const t = D.bdi('<b>x</b>'); need(t.kids.length === 1 && t.kids[0] instanceof FakeText && t.textContent === '<b>x</b>', 'P-07: a name with markup in it stays text');
      const l = D.bdiList(['שרה', 'Maya', 'محمد']);
      need(l.length === 5 && l[0].tagName === 'BDI' && l[1] === ', ' && l[2].tagName === 'BDI' && l[3] === ', ' && l[4].tagName === 'BDI' && l.map((x) => (typeof x === 'string' ? x : x.textContent)).join('') === 'שרה, Maya, محمد', 'P-07: a list of names is names in islands with ", " between them');
      need(D.bdiList(null).length === 0 && D.bdiList([]).length === 0 && D.bdiList(['A']).length === 1 && D.bdiList(['A', 'B'], ' and ').map((x) => (typeof x === 'string' ? x : x.textContent)).join('') === 'A and B', 'P-07: an empty list is empty, one name has no separator, and the separator can be changed');
    } catch (e) { need(false, `P-07: dom.js builds names as <bdi> (bdi and bdiList)`, String(e && e.message)); } finally { if (was.document === undefined) delete globalThis.document; else globalThis.document = was.document; if (was.Node === undefined) delete globalThis.Node; else globalThis.Node = was.Node; }
    // the words of "Messages from A toward B" in the review queue are the same words as before, with the names apart
    const RC = await import('../js/review_core.js');
    if (typeof RC.itemPeopleParts !== 'function') need(false, 'P-07: review_core.js has itemPeopleParts (the words of the line, with the names apart)');
    else {
    const flag = (actor, target) => ({ actor, target });
    const txt = (parts) => parts.map((p) => (typeof p === 'string' ? p : p.name)).join('');
    for (const [item, type, want] of [
      [flag('Maya', 'Omar'), 'flag', 'Messages from Maya toward Omar'], [flag('محمد عبد الرحمن الشمري', 'שרה לוי-כהן'), 'flag', 'Messages from محمد عبد الرحمن الشمري toward שרה לוי-כהן'],
      [flag('Maya', null), 'flag', 'Messages from Maya to the group or no one in particular'], [flag('Maya', ''), 'flag', 'Messages from Maya to the group or no one in particular'],
      [{ roles: { a: 'Maya', b: 'Omar' } }, 'pattern', 'Messages between Maya and Omar'], [{ roles: { a: 'Maya', b: 'Maya' } }, 'pattern', 'Messages between Maya'], [{ roles: { a: 'שרה', b: 'محمد', c: 'Ann' } }, 'pattern', 'Messages between שרה and محمد and Ann'],
      [{ roles: {} }, 'pattern', ''], [{}, 'pattern', ''], [{ category_name: 'x' }, 'hint', ''], [null, 'flag', ''], [undefined, 'pattern', ''],
    ]) {
      need(RC.itemPeople(type, item) === want && txt(RC.itemPeopleParts(type, item)) === want, `P-07: the review queue says "${want || '(nothing)'}" (${type}), as before`);
    }
    need(RC.itemPeopleParts('flag', flag('A', 'B')).filter((p) => typeof p !== 'string').map((p) => p.name).join() === 'A,B' && RC.itemPeopleParts('pattern', { roles: { x: 'A', y: 'B' } }).filter((p) => typeof p !== 'string').length === 2, 'P-07: the parts tell which words are names');
    }
    // where the names are drawn
    need(/bdi\(f\.actor, \{ class: 'dir' \}\)/.test(results) && /bdi\(f\.target, \{ class: 'dir' \}\)/.test(results) && !/h\('span', \{ class: 'dir' \}/.test(results), 'P-07: the two names of a flag are <bdi>, with the same class as before');
    need((results.match(/h\('div', \{ class: 'who' \}, bdi\(e\.who\)/g) || []).length === 2 && /bdiList\(sm\.participants\)/.test(results), 'P-07: the speaker of every shown message, and the list of people, are <bdi>');
    need(/h\('b', null, bdi\(e\.who\)\)/.test(patterns) && /h\('div', \{ class: 'who' \}, bdi\(s\.who\)\)/.test(patterns) && (patterns.match(/bdi\(who\(f\./g) || []).length === 2, 'P-07: in the pattern cards the speakers (the signs pointing the other way, the messages, the two moves) are <bdi>');
    need(/m\.who \? h\('b', null, bdi\(m\.who\)\)/.test(review) && /bdi\(p\.name\)/.test(review) && /bdi\(c\.who\)/.test(review) && /itemPeopleParts/.test(review), 'P-07: in the review queue the speakers, the line about who the messages are from and toward, and the other-way messages are <bdi>');
    need(/bdi\(p\.name\), h\('b'/.test(steps), 'P-07: on the Upload step the people are <bdi> (the first messages are no longer shown)');
    need(/export const bdi = /.test(domSrc) && /'bdi'/.test(domSrc) && !/innerHTML/.test(domSrc), 'P-07: dom.js builds the <bdi> as an element with text, never from markup');
  }

  /* ---------- P-08: the logo ---------- */
  need(/document\.querySelector\('a\.brand'\)\?\.addEventListener\('click', onLogo\)/.test(app) && /function onLogo\(e\)/.test(app), 'P-08: the logo has a handler');
  need(/e\.defaultPrevented \|\| e\.button !== 0 \|\| e\.metaKey \|\| e\.ctrlKey \|\| e\.shiftKey \|\| e\.altKey\) return;\s*e\.preventDefault\(\);/.test(app), 'P-08: a click with a key held (a new tab or window) is left to the browser, a plain click is not a reload');
  {
    const body = /function onLogo\(e\) \{([\s\S]*?)\n\}\n/.exec(app)?.[1] || '';
    need(body.length > 200 && !/location\.(reload|href|assign|replace)|window\.open/.test(body) && /go\('upload'\)/.test(body), 'P-08: the handler goes to the Upload step in the page, with no reload');
    need(!/confirmDialog|Stop the AI|stopAi|dropJob/.test(body) && /S\.step === 'upload'/.test(body), 'P-08: it stops nothing and asks nothing (a run that is going on goes on), and does not draw the Upload step again when it is already there');
  }
  need(/<a class="brand" href="\.\/"/.test(read('index.html')), 'P-08: the logo is still a link (a new tab, a middle click and a page with no script work as before)');

  /* ---------- P-09: the text read from pictures goes through forget.js ---------- */
  need(!/api\.ocrForget\(/.test(ocr) && (ocr.match(/letGoText\(/g) || []).length >= 7 && /release\('ocr', id, keepalive\)/.test(ocr) && (ocr.match(/adoptOcr\(/g) || []).length >= 2, 'P-09: ocr.js no longer asks the server to forget the text by itself; every exit goes through forget.js (confirm, back, stop, error, start over, leave)');
  need(/\(jobs\|uploads\|ocr\)/.test(read('js/mock.js').split('\n').find((l) => /faildelete/.test(l) && /method === 'DELETE'/.test(l)) || ''), 'P-09: the fake server can refuse a delete of picture text too (&faildelete=500)');
  need(/export const heldOcr = /.test(ocrMock) && !/reads\.delete\(id\);\s*\n\s*const times/.test(read('js/ocr_mock.js')), 'P-09: the fake picture reader holds the text until the page says forget, like the real server (a confirm does not let go of it)');
  need(/ocr: \[\.\.\.liveOcr\]\[0\] \|\| first\('ocr'\)/.test(forgetSrc) && /\.\.\.\(ids\.ocr \? \{ ocr: ids\.ocr \} : \{\}\)/.test(forgetSrc) && /if \(ocr\) owed\.set\(keyOf\('ocr', ocr\)/.test(forgetSrc), 'P-09: forget.js keeps one picture text in the note (only when there is one) and a later page of the tab lets go of it');
  {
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
      if (typeof Fg.adoptOcr !== 'function' || typeof Fg.dropOcr !== 'function') throw new Error('forget.js has no way to let go of picture text');
      const { S, defaults } = await import('../js/state.js');
      const fresh = () => { Object.assign(S, defaults()); calls.length = 0; store.clear(); Fg._testing.reset(); Fg._testing.timings({ answer: 80, retry: [25, 50, 75] }); reply = () => OK; setLocks(undefined); };
      const note = () => (store.has('ptb-held') ? JSON.parse(store.get('ptb-held')) : null);
      const OCR = 'ocr-text-1234';

      // what one delete of picture text came to: the same words as for an upload or a run
      for (const [label, r, want] of [['200', OK, Fg.GONE], ['404 (gone already)', status(404), Fg.GONE], ['500', status(500), Fg.REFUSED], ['403', status(403), Fg.REFUSED], ['502', status(502), Fg.REFUSED], ['network down', new Error('down'), Fg.UNREACHABLE], ['no answer', 'hang', Fg.SILENT]]) {
        fresh(); reply = () => r;
        const got = await Fg.release('ocr', OCR);
        need(got === want, `P-09: a ${label} for picture text is "${want}"`, got);
        need((want === Fg.GONE) === (Fg._testing.owed().length === 0), `P-09: ${label}: the id is ${want === Fg.GONE ? 'not owed any more' : 'still owed'}`, Fg._testing.owed());
        need(calls[0] === `DELETE /api/ocr/${OCR}`, `P-09: ${label}: the call is DELETE /api/ocr/<id>`, calls);
        Fg._testing.reset();
      }
      fresh();
      need(await Fg.dropOcr(OCR) === true && await Fg.dropOcr(null) === true && await Fg.dropOcr('../x') === true, 'P-09: dropOcr says true for gone, for nothing to delete and for an id that is not a plain token (nothing is asked for that)');
      // a delete that fails is kept in the note and tried again until the server lets go
      for (const [label, bad] of [['the server says no (500)', status(500)], ['the network is down', new Error('down')], ['the server does not answer', 'hang']]) {
        fresh(); reply = () => bad;
        Fg.adoptOcr(OCR);
        need(Fg._testing.live().join() === OCR && note() && note().ocr === OCR && Object.keys(note()).sort().join() === 'job,ocr,page,upload', `P-09: the id of picture text is in the note from the moment the page has it (${label})`, note());
        await Fg.release('ocr', OCR);
        need(Fg._testing.live().length === 0 && Fg._testing.owed().join() === `ocr:${OCR}` && note() && note().ocr === OCR, `P-09: when ${label}, the id is owed and the note keeps it`, [Fg._testing.owed(), note()]);
        const first = calls.length; reply = () => OK;
        await sleep(260);
        need(calls.length > first && Fg._testing.owed().length === 0 && note() === null, `P-09: when ${label}, the page asks again by itself a little later, and when the server lets go the note is taken away`, [calls, Fg._testing.owed(), note()]);
      }
      {
        fresh(); reply = () => status(500);
        await Fg.release('ocr', OCR); await sleep(400);
        const tries = calls.filter((c) => /ocr\//.test(c)).length;
        need(tries === 4 && Fg._testing.owed().length === 1, 'P-09: the page tries a first time and three times more, then stops; the id stays owed for the next page of the tab', [tries, Fg._testing.owed()]);
        reply = () => OK; calls.length = 0;
        Fg.onPageHide({ persisted: false }); await sleep(20);
        need(calls.includes(`DELETE /api/ocr/${OCR} keepalive`) && note() === null, 'P-09: when the page goes away it asks one more time with keepalive, and the note goes when the server lets go', [calls, note()]);
      }
      // "Delete my upload" and "Use a different chat" do not say the chat is gone while picture text is still on the server
      {
        fresh(); Fg._testing.timings({ answer: 80, retry: [300, 600, 900] }); S.upload = { upload_id: 'up-1234' }; S.jobId = 'job-5678'; reply = (u) => (/\/ocr\//.test(u) ? status(500) : OK);
        await Fg.release('ocr', OCR);
        const answer = await Fg.letGoOfAll();
        need(answer === false && calls.filter((c) => /ocr\//.test(c)).length === 2 && Fg._testing.owed().join() === `ocr:${OCR}`, 'P-09: "Delete my upload" is not a success while picture text could not be deleted, and it tries that text again', [answer, calls]);
        reply = () => OK; await sleep(420);
        need(Fg._testing.owed().length === 0 && note() === null, 'P-09: and the text is deleted when the server is back');
        fresh(); Fg._testing.timings({ answer: 80, retry: [300, 600, 900] }); S.upload = { upload_id: 'up-1234' }; reply = (u) => (/\/ocr\//.test(u) ? status(500) : OK);
        await Fg.release('ocr', OCR); reply = () => OK;
        need(await Fg.letGoOfChat() === true && calls.filter((c) => /ocr\//.test(c)).length === 2 && Fg._testing.owed().length === 0, 'P-09: "Use a different chat" lets go of picture text that is still owed, and says true when the server lets go', calls);
      }
      // nothing owed: nothing more is asked (the existing counts of calls in wave2_checks stay true)
      fresh(); S.upload = { upload_id: 'up-1234' }; S.jobId = 'job-5678';
      await Fg.letGoOfAll();
      need(calls.length === 2 && !calls.some((c) => /ocr/.test(c)) && note() === null, 'P-09: with no picture text owed "Delete my upload" asks for the run and the upload and for nothing else', calls);
      // a page that died: the next page of the tab lets go of the picture text
      {
        const dead = JSON.stringify({ page: 'deadpage1', job: null, upload: null, ocr: 'ocr-old-5678' });
        fresh(); store.set('ptb-held', dead); setLocks({ query: async () => ({ held: [], pending: [] }) }); reply = () => status(500);
        need(await Fg.cleanStale() === true, 'P-09: a page that died with picture text on the server is cleaned up');
        await sleep(10);
        need(note() && note().page !== 'deadpage1' && note().ocr === 'ocr-old-5678' && Fg._testing.owed().join() === 'ocr:ocr-old-5678', 'P-09: if the server says no, the note stays, now under the name of this page', note());
        reply = () => OK; await sleep(120);
        need(note() === null && Fg._testing.owed().length === 0 && calls.some((c) => c === 'DELETE /api/ocr/ocr-old-5678'), 'P-09: and it is tried again until the server lets go', calls);
        fresh(); store.set('ptb-held', JSON.stringify({ page: 'deadpage2', job: null, upload: null, ocr: '../evil' })); setLocks({ query: async () => ({ held: [], pending: [] }) });
        need(await Fg.cleanStale() === false && calls.length === 0 && note() === null, 'P-09: a note with an id that is not a plain token is thrown away and nothing is asked', [calls, note()]);
      }
      // bad ids are not adopted
      fresh(); Fg.adoptOcr('x'); Fg.adoptOcr(null); Fg.adoptOcr(undefined); Fg.adoptOcr('has space');
      need(Fg._testing.live().length === 0 && note() === null, 'P-09: an id that is not a plain token is not adopted');
      // the note keeps its old shape when no picture text is involved (wave2_checks pins the keys)
      fresh(); S.upload = { upload_id: 'up-1234' }; S.jobId = 'job-5678'; Fg.noteHeld();
      need(JSON.stringify(Object.keys(note()).sort()) === '["job","page","upload"]', 'P-09: with no picture text the note has the same keys as before');
    } catch (e) { need(false, 'P-09: forget.js lets go of picture text (release, adoptOcr, dropOcr)', String(e && e.message)); } finally {
      globalThis.fetch = was.fetch;
      if (was.ss === undefined) delete globalThis.sessionStorage; else globalThis.sessionStorage = was.ss;
      if (was.nav) Object.defineProperty(globalThis, 'navigator', was.nav); else delete globalThis.navigator;
      const { S, defaults } = await import('../js/state.js'); Object.assign(S, defaults());
      (await import('../js/forget.js'))._testing.reset();
    }
  }
}
