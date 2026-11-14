// Checks for the fourth wave of fixes of the page (check.mjs runs these). They need no browser:
//   PG-01  a finger drag on the meter: the capture that passes from the thumb to the meter is not the end of the drag     PG-02  a press on a level label takes that label's level
//   PG-03, PG-04, PG-05  the style sheets: the header wraps, the tabs wrap, the tag and the buttons may wrap, the chat box follows the text size, the name boxes stack, the layout follows the text size
//   PG-06  every button has a name of its own (where the item is, in words) that starts with its visible words     PG-07  the page says "ticked" only when the box is ticked
//   PG-08  the picture text is kept when the page goes into the back/forward cache      PG-09  no "Stop the AI?" dialog any more     MC-02  the glossary and the teaching words do not promise that names are gone      R3A-CLK-01  the toast
// The page itself is tried in a real Chrome with tests/wave4_ui.mjs (the fake backend, touch events, big text).
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

// The agreed words of this wave. Every one is checked letter for letter, here and in the page (tests/wave4_ui.mjs); the server's twins are in tests/test_audit4_page.py.
export const WORDS4 = {
  MASKED_QUOTE: 'A short piece of a message. Felixa hides names, links, emails and phone numbers where it can see them, and it can miss one. The speakers are P1, P2 and so on.',
  CONTAINS: 'Short quotes only (at most 240 characters each). The speakers are P1, P2 and so on. Felixa hides names, links, emails and phone numbers where it can see them. It can miss one. Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some. Pasted text and whole chats are left out. Look at the quotes before you share a file.',
  EVAL_CLAUDE: 'To test with an AI, tick the box that says it may read the short quotes. Names and contact details are hidden where Felixa can see them. It can miss one. With Claude the quotes are sent to Anthropic.',
  EVAL_LOCAL: 'To test with an AI, tick the box that says it may read the short quotes. Names and contact details are hidden where Felixa can see them. It can miss one. With the local AI they stay on this computer.',
  EVAL_TICK_CLOUD: 'The held-back short quotes go to the cloud engine I picked. Names and contact details are hidden where Felixa can see them. It can miss one.',
  TOAST: 'PTB could not delete it. It forgets the chat within about an hour.',
  BOX_UNTICKED_TITLE: 'Nothing is sent until you tick the box',
  BOX_TICKED_TITLE: 'Your text will be sent to Anthropic',
};

// a very small stand-in for the DOM, enough for dom.js and meter.js: elements with children, attributes, events and text
class Nd { }
class Txt extends Nd { constructor(t) { super(); this.data = String(t); } get textContent() { return this.data; } }
class El extends Nd {
  constructor(tag) {
    super(); this.tag = tag; this.attrs = {}; this.kids = []; this.on = {}; this.dataset = {}; this.hidden = false; this.rect = { left: 0, width: 400 }; this.styles = {}; this.focused = 0; this.captured = [];
    const self = this;
    this.style = { setProperty: (k, v) => { self.styles[k] = v; } };
    this.classList = { toggle: (c, on) => { const s = new Set((self.attrs.class || '').split(/\s+/).filter(Boolean)); if (on === undefined ? !s.has(c) : on) s.add(c); else s.delete(c); self.attrs.class = [...s].join(' '); }, add: (c) => self.classList.toggle(c, true), remove: (c) => self.classList.toggle(c, false), contains: (c) => (self.attrs.class || '').split(/\s+/).includes(c) };
  }
  set className(v) { this.attrs.class = v; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  append(...n) { n.forEach((x) => this.kids.push(x)); }
  addEventListener(e, fn) { (this.on[e] ||= []).push(fn); }
  get lastChild() { return this.kids[this.kids.length - 1]; }
  set textContent(v) { this.kids = [new Txt(v)]; }
  get textContent() { return this.kids.map((k) => k.textContent).join(''); }
  getBoundingClientRect() { return this.rect; }
  focus() { this.focused++; }
  setPointerCapture(id) { this.captured.push(id); }
  fire(e, ev = {}) { (this.on[e] || []).forEach((fn) => fn({ preventDefault() { this.stopped = true; }, ...ev })); }
}
const walk = (n, f) => { f(n); (n.kids || []).forEach((k) => walk(k, f)); };
const findAll = (root, pred) => { const out = []; walk(root, (n) => { if (n instanceof El && pred(n)) out.push(n); }); return out; };
const cls = (c) => (n) => (n.attrs.class || '').split(/\s+/).includes(c);

export async function wave4Checks({ need, read, root }) {
  const code = (f) => read(f).replace(/^\s*\/\/.*$/gm, '').replace(/^\s*\/\*[\s\S]*?\*\//gm, '').replace(/\s\/\/ .*$/gm, '');
  const css = (f) => read(f).replace(/\/\*[\s\S]*?\*\//g, '');
  const meterSrc = code('js/meter.js'), steps = code('js/steps.js'), ocr = code('js/ocr.js'), ui = code('js/ui.js'), app = code('js/app.js'), review = code('js/review.js'), results = code('js/results.js'), patterns = code('js/patterns.js');
  const W = await import('../js/wording.js');
  const core = await import('../js/review_core.js');
  const mockSrc = read('js/review_mock.js'), admin = code('js/review_admin.js');

  /* ---------- PG-01, PG-02: the meter, with a finger and with labels ---------- */
  need(/e\.type === 'lostpointercapture' && e\.target !== hit\) return;/.test(meterSrc), 'PG-01: meter.js ignores a lostpointercapture whose target is not the meter itself');
  need(/e\.isPrimary === false\) return;/.test(meterSrc) && /pid = e\.pointerId/.test(meterSrc) && /e\.pointerId !== pid/.test(meterSrc), 'PG-01: a second finger is not followed (one pointer id)');
  need(/closest\('\.lm-label'\)/.test(meterSrc) && /label !== i\) return \{ i: label, pos: at\(label, n\) \}/.test(meterSrc), 'PG-02: a press on a label takes the level of that label when the place along the rail says another');
  {
    const was = { document: globalThis.document, Node: globalThis.Node };
    globalThis.Node = Nd;
    globalThis.document = { createElement: (t) => new El(t), createTextNode: (t) => new Txt(t), createElementNS: (ns, t) => new El(t) };
    try {
      const { levelMeter } = await import('../js/meter.js');
      const opt = JSON.parse(read('mock/options.json'));
      const seen = [];
      const m = levelMeter({ levels: opt.sensitivities, value: 'balanced', onChange: (k, l) => seen.push(`${k}:${l.level}`), labelledBy: 'step-title' });
      const hit = findAll(m.el, cls('lm-hit'))[0], thumb = findAll(m.el, cls('lm-thumb'))[0], labels = findAll(m.el, cls('lm-label'));
      need(hit && thumb && labels.length === 4, 'PG-01: (set-up) the stand-in has the meter, its thumb and four labels');
      // a finger goes down on the thumb (it holds the finger from the start), moves sideways (the meter takes the finger, so the thumb loses it: that event comes up to the meter), and goes on
      hit.fire('pointerdown', { pointerType: 'touch', clientX: 150, clientY: 10, pointerId: 3, isPrimary: true, target: thumb });
      hit.fire('pointermove', { pointerId: 3, clientX: 190, clientY: 10, target: thumb });
      need(hit.captured.includes(3), 'PG-01: the meter takes the finger after a sideways move of 8 px or more');
      hit.fire('lostpointercapture', { pointerId: 3, type: 'lostpointercapture', target: thumb });
      hit.fire('pointermove', { pointerId: 3, clientX: 390, clientY: 10, target: hit });
      need(m.get() === 'very_sensitive', 'PG-01: after the thumb lost its hold, the drag goes on and the level follows the finger (Level 4)');
      hit.fire('pointermove', { pointerId: 3, clientX: 20, clientY: 10, target: hit });
      need(m.get() === 'careful', 'PG-01: and back to Level 1');
      // a second finger that lifts does not end it
      hit.fire('pointerdown', { pointerType: 'touch', clientX: 300, clientY: 10, pointerId: 4, isPrimary: false, target: hit });
      hit.fire('pointerup', { pointerId: 4, type: 'pointerup', clientX: 300, clientY: 10, target: hit });
      hit.fire('pointermove', { pointerId: 3, clientX: 200, clientY: 10, target: hit });
      need(m.get() === 'balanced' || m.get() === 'sensitive', 'PG-01: a second finger that touches and lifts does not end the drag of the first');
      // the end: the meter itself loses the capture, or the finger goes up
      hit.fire('lostpointercapture', { pointerId: 3, type: 'lostpointercapture', target: hit });
      hit.fire('pointermove', { pointerId: 3, clientX: 390, clientY: 10, target: hit });
      need(m.get() !== 'very_sensitive', 'PG-01: when the meter itself loses the finger, the drag is over');
      // PG-02: labels two by two. A press with the mouse on the label of Level 3 at x = 100 (the place of Level 1 along the rail) gives Level 3, and a shake of 3 px keeps it
      m.set('balanced'); const t0 = seen.length;
      hit.fire('pointerdown', { pointerType: 'mouse', button: 0, clientX: 100, pointerId: 1, isPrimary: true, target: { closest: (s) => (s === '.lm-label' ? labels[2] : null) } });
      need(m.get() === 'sensitive' && seen.length === t0 + 1, 'PG-02: a press on the label of Level 3 gives Level 3, whatever the place along the rail says');
      hit.fire('pointermove', { pointerId: 1, clientX: 103, clientY: 10, target: hit });
      need(m.get() === 'sensitive', 'PG-02: a shake of 3 px after a press on a label keeps that level');
      hit.fire('pointermove', { pointerId: 1, clientX: 340, clientY: 10, target: hit });
      need(m.get() === 'very_sensitive', 'PG-02: a sideways drag of 8 px or more follows the pointer along the rail again');
      hit.fire('pointerup', { pointerId: 1, type: 'pointerup' });
      // a tap with a finger on a label
      m.set('very_sensitive'); const t1 = seen.length;
      hit.fire('pointerdown', { pointerType: 'touch', clientX: 100, clientY: 10, pointerId: 6, isPrimary: true, target: { closest: (s) => (s === '.lm-label' ? labels[2] : null) } });
      hit.fire('pointerup', { pointerId: 6, type: 'pointerup', clientX: 101, clientY: 11, target: hit });
      need(m.get() === 'sensitive' && seen.length === t1 + 1, 'PG-02: a tap with a finger on the label of Level 3 gives Level 3');
      // a press on the rail (no label) still goes by its place
      hit.fire('pointerdown', { pointerType: 'mouse', button: 0, clientX: 30, pointerId: 1, isPrimary: true, target: { closest: () => null } });
      need(m.get() === 'careful', 'PG-02: a press on the rail goes by its place (Level 1 at the far left)');
      hit.fire('pointerup', { pointerId: 1, type: 'pointerup' });
    } finally { globalThis.document = was.document; globalThis.Node = was.Node; }
  }

  /* ---------- PG-07: the box says "ticked" only when it is ticked ---------- */
  {
    const t = W.cloudRunNote('claude_cli', true), u = W.cloudRunNote('claude_cli', false), a = W.cloudRunNote('anthropic', true), b = W.cloudRunNote('anthropic', false);
    need(t.title === WORDS4.BOX_TICKED_TITLE && /^You ticked the box for this run\. It goes through your Claude login\./.test(t.text), 'PG-07: with the tick the box says so, and how the text goes (Claude login)');
    need(u.title === WORDS4.BOX_UNTICKED_TITLE && !/ticked the box for this run/.test(u.text + u.title) && /^Tick the box in the Engine step\./.test(u.text) && /Claude login/.test(u.text), 'PG-07: without the tick the box never says "You ticked the box" and says what to do');
    need(/Your own key is used and billed\./.test(a.text) && /Your own key is used and billed\./.test(b.text) && !/ticked the box for this run/.test(b.text), 'PG-07: the Anthropic API box names the key, ticked or not');
    need(W.cloudEngineSub(true, 'claude_cli') === 'Your text is sent to Anthropic' && W.cloudEngineSub(false, 'claude_cli') === 'Nothing is sent until you tick the box', 'PG-07: the line under the engine in the list of choices follows the tick');
    need(/cloudRunNote\(S\.engine\.key, !!S\.engine\.consent\)/.test(steps) && /cloudEngineSub\(S\.engine\.consent, S\.engine\.key\)/.test(steps) && !/You ticked the box for this run/.test(steps), 'PG-07: steps.js takes both from wording.js and has no "You ticked" of its own');
    need(/\(cloud \? 'Nothing leaves this computer, unless you tick the box below\.' : 'Nothing leaves this computer\.'\)/.test(admin), 'PG-07: the Evaluate paragraph names the exception only when there is a cloud engine to tick');
    const all = ['app', 'steps', 'results', 'chat', 'review', 'review_admin', 'patterns', 'ui', 'ocr', 'ocr_core', 'errors', 'live'].map((n) => code(`js/${n}.js`)).join('\n');
    need((all.match(/ticked the box/g) || []).length === 0 && (W.cloudRunNote('claude_cli', true).text.match(/ticked the box/g) || []).length === 1, 'PG-07: "ticked the box" is said in one place only, and that place checks the tick');
  }

  /* ---------- PG-06: names ---------- */
  {
    need(W.whereWords({ from: 15, to: 17, who: 'Aisha', toward: 'Tomas' }) === 'messages 15 to 17, Aisha to Tomas' && W.whereWords({ from: 7, to: 7, who: 'Maya' }) === 'message 7, Maya' && W.whereWords({ from: 7 }) === 'message 7' && W.whereWords({}) === '' && W.whereWords() === '', 'PG-06: whereWords says which messages and which people');
    need(W.flagWhere({ first_n: 17, last_n: 19, actor: 'Aisha', target: 'Tomas' }) === 'messages 17 to 19, Aisha to Tomas' && W.flagWhere({ first_n: 4, last_n: 4, actor: 'Maya', target: null }) === 'message 4, Maya' && W.flagWhere(null) === '', 'PG-06: a flag is told apart by its messages and its people');
    need(W.patternWhere({ span: { from_n: 3, to_n: 9 }, roles: { asking: 'Maya', answering: 'Jonas' } }) === 'messages 3 to 9, Maya and Jonas' && W.patternWhere({ mechanism: { steps: [{ n: 12 }, { n: 8 }, { n: null }] }, roles: { asking: 'Maya', answering: 'Maya' } }) === 'messages 8 to 12, Maya' && W.patternWhere(null) === '', 'PG-06: a pattern is told apart by its first and last message and its people');
    need(W.hintWhere({ evidence: [{ n: 30, who: 'Lena' }, { n: 28, who: 'Omar' }] }) === 'messages 28 to 30, Lena' && W.hintWhere({ evidence: [] }) === '' && W.hintWhere({}) === '', 'PG-06: a hint is told apart by the messages that show it');
    need(/reviewControl\(type, key, name, where = ''\)/.test(review) && /this \$\{TYPE_LABEL\[type\]\.toLowerCase\(\)\}: \$\{name\}\$\{where \? `, \$\{where\}` : ''\}/.test(review) && /patternWhere\(p\)/.test(review), 'PG-06: the Review control takes the place of its item, and the pattern cards pass it');
    need(/flagWhere\(f\)/.test(results) && /hintWhere\(x\)/.test(results) && /Explain this pattern: \$\{p\.name\}\$\{where \? `, \$\{where\}` : ''\}/.test(patterns), 'PG-06: flags, hints and the Explain button pass or use the place');
    need(/More questions \(\$\{total\}\) about \$\{c\.name\}/.test(steps) && /Swap sides here, \$\{label\.toLowerCase\(\)\}/.test(ocr) && /Theme: switch to light mode/.test(app) && /aria-label="Theme: switch to dark mode"/.test(read('index.html')), 'PG-06: the visible words come first in the names of More questions, Swap sides here and Theme');
    need(W.named('Messages that show this (3)', 'Guilt appeal', 'messages 15 to 17, Aisha to Tomas') === 'Messages that show this (3), Guilt appeal, messages 15 to 17, Aisha to Tomas' && W.named('How this pattern works', 'Guilt cycle', '') === 'How this pattern works, Guilt cycle' && W.named('Read these steps as a list', null, undefined) === 'Read these steps as a list', 'PG-06: named() puts the visible words first and leaves out what is missing');
    need(/summary', \{ 'aria-label': named\(`Messages that show this \(\$\{ev\.length\}\)`, f\.behaviour\.name, flagWhere\(f\)\)/.test(results) && /named\(`Messages that show this \(\$\{ev\.length\}\)`, x\.category_name/.test(results) && /named\('How this pattern works', p\.name, where\)/.test(patterns) && /named\('Read these steps as a list', spec\.title, spec\.where\)/.test(patterns), 'PG-06: the lists that open under a card carry the title and the place of the card in their names');
    const opt = JSON.parse(read('mock/options.json'));
    const names = opt.categories.map((c) => `More questions (${c.sub_questions.length}) about ${c.name}`);
    need(names.length === 12 && new Set(names).size === 12 && names.every((n) => n.startsWith('More questions (')), 'PG-06: the twelve names in the mock are twelve different names that start with the visible words', names);
  }

  /* ---------- PG-08, PG-09 ---------- */
  need(/export function textOnPageHide\(e\) \{\s*if \(e && e\.persisted\) return false;/.test(ocr) && /addEventListener\('pagehide', \(e\) => \{ if \(!MOCK\) textOnPageHide\(e\); \}\)/.test(ocr), 'PG-08: the picture text is let go of on a real unload only; a page that goes into the back/forward cache (persisted) keeps it');
  need(/const asking = new Map\(\)/.test(ui) && /if \(asking\.has\(key\)\) return asking\.get\(key\);/.test(ui) && /nextId\('dlg-t'\)/.test(ui) && !/'aria-labelledby': 'dlg-t'/.test(ui), 'PG-09: confirmDialog shares one dialog per question and gives every title an id of its own');
  need(!/confirmDialog\(\{ title: 'Stop the AI\?'/.test(app) && !/Stop the AI and leave/.test(app), 'PG-09: no way out of a run asks "Stop the AI?" any more (free navigation: a run goes on), so there is no dialog to stack');

  /* ---------- PG-03, PG-04, PG-05: the style sheets ---------- */
  {
    const layout = css('css/layout.css'), comps = css('css/components.css'), meter = css('css/meter.css'), chat = css('css/chat.css'), ocrCss = css('css/ocr.css'), reviewCss = css('css/review.css'), pat = css('css/patterns.css'), base = css('css/base.css');
    const rule = (sheet, sel) => { const m = sheet.match(new RegExp(`(?:^|\\n)\\s*${sel.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\s*\\{([^}]*)\\}`)); return m ? m[1] : ''; };
    need(/flex-wrap:\s*wrap/.test(rule(layout, '.topbar-in')) && !/white-space:\s*nowrap/.test(rule(layout, '.brand-name b')), 'PG-03: the header row wraps, and the name may break between its words');
    need(/@media \(max-width: 22rem\) \{ \.brand \{ min-width: min-content; \} \}/.test(layout), 'PG-03: on a phone with big text the name keeps room for its longest word (22 rem is 352 px at the normal size, so 360 px is as it was)');
    need(/@media \(max-width: 1179px\), \(max-width: 73\.6875rem\)/.test(layout), 'PG-05: the stepper goes to the top when the three columns do not fit, counted in the text size as well');
    need(/flex-wrap:\s*wrap/.test(rule(comps, '.tabs')) && /border-radius:\s*1\.5rem/.test(rule(comps, '.tabs')), 'PG-05: the Upload tabs wrap');
    need(!/white-space:\s*nowrap/.test(rule(meter, '.unconf')) && /max-width:\s*100%/.test(rule(meter, '.unconf')), 'PG-04: the "Not confirmed" tag may wrap');
    need(/max-width:\s*100%/.test(rule(reviewCss, '.rv-start')) && /flex-wrap:\s*wrap/.test(rule(reviewCss, '.rv-start')), 'PG-04: the Review button may wrap its count');
    need(/min-width:\s*2\.375rem/.test(rule(pat, '.pmap-bar')) && !/min-width:\s*38px/.test(rule(pat, '.pmap-bar')) && /\.pmap-bar \{ top: 0; bottom: 0; min-width: max\(44px, 2\.375rem\); \}/.test(pat), 'PG-04: the bars of the pattern map keep their room in rem (also on a touch screen, where a bar is at least 44 px)');
    need(/min-height:\s*max\(44px,\s*calc\(1\.4em \+ 20px\)\)/.test(rule(chat, 'textarea.input.chat-input')) && !/[^-]height:\s*44px/.test(rule(chat, 'textarea.input.chat-input')) && /parseFloat\(getComputedStyle\(input\)\.maxHeight\)/.test(code('js/chat.js')), 'PG-04: the Ask Felixa box is one line of the text high, not 44 px, and the page takes its cap from the style sheet');
    need(/@media \(max-width: 25rem\) \{ \.pv-names \{ grid-template-columns: minmax\(0, 1fr\); \} \}/.test(ocrCss) && ocrCss.indexOf('max-width: 25rem') > ocrCss.indexOf('max-width: 700px'), 'PG-04: the two name boxes of the picture check stack on a narrow screen (and the rule comes after the 700 px one)');
    need(/max-width:\s*100%/.test(rule(base, '.btn')), 'PG-04: a button is never wider than its box');
  }

  /* ---------- MC-02, R3A-CLK-01: the words ---------- */
  {
    const word = core.FALLBACK_GUIDE.words.find((w) => w.term === 'Masked quote');
    need(word && word.text === WORDS4.MASKED_QUOTE && !/taken out|No names/i.test(JSON.stringify(core.FALLBACK_GUIDE)), 'MC-02: the glossary says names and contact details are hidden where Felixa can see them, and that it can miss one (letter for letter the server\'s guide)');
    const m = mockSrc.match(/contains: `([^`]*)`/), danger = W.DANGER_NOTE;
    const contains = m ? m[1].replace('${DANGER_NOTE}', danger) : '';
    need(contains === WORDS4.CONTAINS && !/No names/.test(mockSrc) && contains.includes(danger), 'MC-02: what the stand-in for the server says the teaching files hold is the server\'s CONTAINS, letter for letter, with the danger sentence from wording.js');
    need(mockSrc.includes('To test with an AI, tick the box that says it may read the short quotes. Names and contact details are hidden where Felixa can see them. It can miss one. ${ai.key === \'ollama\' ? \'With the local AI they stay on this computer.\' : \'With Claude the quotes are sent to Anthropic.\'}'), 'MC-02: the stand-in\'s consent message for Evaluate says names can stay (the server\'s words)');
    need(WORDS4.EVAL_CLAUDE.endsWith('With Claude the quotes are sent to Anthropic.') && WORDS4.EVAL_LOCAL.endsWith('With the local AI they stay on this computer.'), 'MC-02: (the agreed sentences end the way the server\'s two messages end)');
    need(admin.includes(WORDS4.EVAL_TICK_CLOUD) && !/held-back masked quotes/.test(admin), 'MC-02: the tick under "Evaluate against my reviews" says that a name can stay when the quotes go to a cloud engine');
    need(W.DELETE_FAILED_TOAST === WORDS4.TOAST && /within about an hour/.test(W.DELETE_FAILED_TOAST), 'R3A-CLK-01: the failed-delete toast says "within about an hour" (the server drops what has expired once a minute, so the longest a chat lives is an hour and a minute)');
    need(/forgotten after 60 minutes/.test(code('js/ui.js')) && /forgets a chat after 60 minutes/.test(code('js/errors.js')) && /forgotten after 60 minutes/.test(code('js/ui.js')) && /forgotten after an hour/.test(code('js/ocr_core.js')), 'R3A-CLK-01: the other sentences still say "after an hour" or "after 60 minutes" (true now that the server has a timer: store.Sweeper)');
  }
}
