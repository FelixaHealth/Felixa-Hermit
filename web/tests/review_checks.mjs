// Checks for Review and teaching (js/review*.js, css/review.css). check.mjs runs these.
// What they cover: the files and the wiring, the words (the closed lists, the consent line, the plain texts), the colours of the four answers in light and dark,
// the logic that needs no page (keys, queue, numbers, export, names) and the fake review store, which answers like the server (consent, strict bodies, no echo, change of answer, split, delete).
// The page itself is tried in a real browser with tests/review_ui.mjs (it needs Chrome and a static server, so it is not part of this run).
import { existsSync } from 'node:fs';
import { join } from 'node:path';

export async function reviewChecks({ need, read, root, ratio }) {
  for (const f of ['js/review.js', 'js/review_core.js', 'js/review_kit.js', 'js/review_mock.js', 'js/review_admin.js', 'css/review.css']) need(existsSync(join(root, f)), `review: ${f} exists`);
  const core = await import('../js/review_core.js');
  const mock = await import('../js/review_mock.js');
  const rv = read('js/review.js'), adm = read('js/review_admin.js'), kit = read('js/review_kit.js'), css = read('css/review.css'), idx = read('index.html');
  const results = read('js/results.js'), app = read('js/app.js'), chat = read('js/chat.js'), api = read('js/api.js'), mockjs = read('js/mock.js'), readme = read('README-front.md');
  const R = JSON.parse(read('mock/result.json'));

  // ---------- the page: wiring
  need(/css\/review\.css/.test(idx) && /id="btn-teach"/.test(idx) && /id="review-root"/.test(idx), 'review: index.html links review.css and has the Review and teaching button and the review root');
  need(/Nothing is stored unless you keep your reviews, make teaching files or save your organization setup/.test(read('js/ui.js')), 'review: the privacy line (in About) says what is kept (only reviews or teaching files the person chose to keep)');
  need(/initReview\(/.test(app) && /import \{ initReview \} from '\.\/review\.js'/.test(app), 'review: app.js starts the review feature');
  need(/reviewButton\(\)/.test(results) && /reviewControl\('flag'/.test(results) && /reviewControl\('hint'/.test(results) && /decoratePatterns\(/.test(results), 'review: results.js has the Review button and a control on every flag, hint and pattern card');
  need(/class: 'hint-card'[^}]{0,160}tabindex: '-1'/.test(results), 'review: a hint card can be focused, so the keys 1 to 4 work on it');
  need(/setReviewFilter\(/.test(results), 'review: the queue follows what the sensitivity meter shows');
  need(/review_mock\.js/.test(mockjs) && /currentResult/.test(mockjs) && /\/api\/review/.test(mockjs), 'review: the mock hooks in the fake review store');
  for (const fn of ['reviewStatus', 'reviewVocab', 'review:', 'reviewSession', 'reviewStats', 'reviewContext', 'reviewList', 'reviewGuide', 'reviewExport', 'reviewEvaluate', 'reviewEvaluation', 'reviewDelete:', 'reviewDeleteAll']) need(api.includes(fn), `review: api.js has ${fn}`);
  need(/e\.data|err\.data/.test(api), 'review: api errors carry the extra fields (have and need)');
  need(/REVIEW_IDEA/.test(chat) && /REVIEW_HELP/.test(chat) && /How do I review\?/.test(read('js/review_core.js')) && /ideas\(\)/.test(chat) && /slice\(0, 3\)/.test(chat), 'review: the chat gets one more idea in the results stage, "How do I review?"');
  need(/review/i.test(mockjs) && /REVIEW_HELP/.test(mockjs), 'review: the mock chat can explain how to review');
  need(/Review and teaching/.test(readme) && /review_core\.js/.test(readme) && /review_admin\.js/.test(readme) && /reviews=40/.test(readme), 'review: README-front.md describes the files and the mock switches');

  need(/If another program, such as iCloud, copies this folder, it may copy the file too/.test(adm), 'review: the page says plainly that a program that syncs the folder (iCloud) may copy the file, so "nothing is sent anywhere" is not oversold');

  // ---------- nothing a person types can reach a review
  need(!/h\('textarea'|createElement\('textarea'/.test(rv + adm + kit), 'review: no text area anywhere (a review has no free text)');
  need((rv.match(/type: 'text'/g) || []).length === 1 && (adm.match(/type: 'text'/g) || []).length === 1 && /maxlength: String\(core\.NAME_MAX\)/.test(rv) && /maxlength: String\(core\.NAME_MAX\)/.test(adm), 'review: the only text boxes are the short name on the reviews, 24 characters at most');
  need(!/['"]?contenteditable['"]?\s*:/i.test(rv + adm + kit) && !/\bprompt\(/.test(rv + adm + kit), 'review: no editable areas and no prompts');
  need(/item_type: type, item_key: String\(key\)|item_key: name/.test(rv) && /verdict, reasons: \[\.\.\.reasons\], reviewer: getReviewer\(\)/.test(rv) && !/\btext:/.test((rv.match(/const body = \{[^}]*\}/) || [''])[0]), 'review: the request holds the run, the item, the answer and the reasons, never text');
  need(!/sessionStorage|indexedDB|document\.cookie/.test(rv + adm + kit + read('js/review_core.js')), 'review: nothing is kept in the browser but the short name');
  need(/localStorage/.test(kit) && !/localStorage/.test(rv + adm + read('js/review_core.js')) && /'ptb-reviewer'/.test(kit), 'review: the name is the only thing the browser remembers, and only in review_kit.js');
  need(!/innerHTML|insertAdjacentHTML|outerHTML/.test(rv + adm + kit) && !/https?:\/\/(?!www\.w3\.org)/.test(rv + adm + kit + css), 'review: no HTML from data and no outside address');

  // ---------- the closed lists, exactly as asked
  const vocab = core.normaliseVocab(core.DEFAULT_VOCAB), by = (k) => vocab.verdicts.find((x) => x.key === k);
  need(vocab.verdicts.map((v) => v.label).join('|') === 'Right|Partly right|Wrong|Not sure', 'vocab: Right, Partly right, Wrong, Not sure, in that order');
  need(JSON.stringify(by('right').reasons.map((r) => r.label)) === JSON.stringify(['The quote shows it', 'The pattern repeats', 'The mechanism fits']), 'vocab: the reasons for Right');
  need(JSON.stringify(by('partly').reasons.map((r) => r.label)) === JSON.stringify(['Real but too strong', 'Real but too weak', 'Right idea, wrong person', 'Needs more context']), 'vocab: the reasons for Partly right');
  need(JSON.stringify(by('wrong').reasons.map((r) => r.label)) === JSON.stringify(['Friendly or joking', 'Normal request', 'Not what the words mean', 'Wrong person', 'Quote taken out of context', 'Just a media or system line']), 'vocab: the reasons for Wrong');
  need(JSON.stringify(by('not_sure').reasons.map((r) => r.label)) === JSON.stringify(['Need earlier messages', 'Need to know the people', 'Cannot tell']), 'vocab: the reasons for Not sure');
  need(core.MAX_REASONS === 3 && new Set(vocab.verdicts.flatMap((v) => v.reasons.map((r) => r.code))).size === 16, 'vocab: at most 3 reasons, 16 different reason codes');
  const diskShape = { verdicts: ['right', 'partly', 'wrong', 'not_sure'].map((code, i) => ({ code, label: core.VERDICT_LABEL[code], key: String(i + 1) })), reasons: Object.fromEntries(vocab.verdicts.map((v) => [v.key, v.reasons])), max_reasons: 3 };
  need(JSON.stringify(core.normaliseVocab(diskShape)) === JSON.stringify(vocab), 'vocab: the server shape with "code" and a separate reasons list reads the same');
  need(core.normaliseVocab(null) === null && core.normaliseVocab({ verdicts: [{ key: 'right' }] }) === null, 'vocab: an answer that is not usable gives null (the page then uses its own copy)');
  need(core.reasonProblem(vocab, 'wrong', []) !== '' && core.reasonProblem(vocab, 'wrong', ['wrong_person']) === '' && core.reasonProblem(vocab, 'not_sure', []) === 'Pick 1 to 3 reasons.', 'reasons: 1 to 3 are needed');
  need(core.reasonProblem(vocab, 'wrong', ['wrong_person', 'normal_request', 'friendly_or_joking', 'not_what_words_mean']) !== '' && core.reasonProblem(vocab, 'right', ['wrong_person']) !== '' && core.reasonProblem(vocab, 'wrong', ['wrong_person', 'wrong_person']) !== '' && core.reasonProblem(vocab, 'maybe', []) !== '', 'reasons: not 4, not from another answer, not twice, and the answer must be one of the four');

  // ---------- the words
  need(core.CONSENT_TEXT === 'Keep my reviews on this computer so Felixa can learn from them. Only short masked quotes are kept. You can delete everything any time.', 'words: the consent line, exactly');
  need(/Hide the engine's strength and confidence until I have given my view/.test(rv), 'words: the switch that hides the engine until the person has answered');
  need(core.engineSaid('flag', 3, 0.8) === 'The engine said: strength 3 of 5, confidence 80%.' && core.engineSaid('pattern', 2, 'likely') === 'The engine said: strength 2 of 5, confidence Likely.' && core.engineSaid('hint', 2, null) === 'The engine said: strength 2 of 3.' && core.engineSaid('flag', null, null) === 'The engine gave no strength for this.' && !/\bLevel\b/.test(core.engineSaid('flag', 4, 0.5)), 'words: "The engine said: strength N of 5, confidence X" (Level is only the meter)');
  need(core.agreementWords(true) === 'You and the engine agree.' && core.agreementWords(false) === 'You see it differently.' && core.agreementWords(null) === '', 'words: agree, see it differently, or nothing when it cannot be told');
  need(core.summaryText({ total: 14, right: 9, partly: 3, wrong: 2, not_sure: 0 }) === 'You reviewed 14 items: 9 right, 3 partly, 2 wrong.' && core.summaryText({ total: 1, wrong: 1 }) === 'You reviewed 1 item: 1 wrong.' && core.summaryText({ total: 0 }) === 'You have not reviewed anything yet.', 'words: the little summary ("You reviewed 14 items: 9 right, 3 partly, 2 wrong.")');
  need(core.cautionFor(6) === 'only 6 reviews: too few to trust' && core.cautionFor(1) === 'only 1 review: too few to trust' && core.cautionFor(10) === null && core.cautionFor(0) !== null, 'words: the caution under 10 reviews');
  need(core.cautionFor(0) === 'only Not sure answers so far: nothing to compare yet' && !/0 reviews/.test(core.cautionFor(0)), 'words: reviews that all say Not sure are not "0 reviews" (they say nothing about the engine)');
  need(core.tooFewText(12, 30) === 'Too few reviews to teach anything yet: 12 of 30' && core.MIN_TEACH === 30, 'words: "Too few reviews to teach anything yet: 12 of 30"');
  for (const t of ['Review this', 'Item ', ' of ', 'Skip', 'Back', 'Done', 'Save my view', 'Undo', 'Is this right?', 'Back to results', 'Keep reviewing']) need(rv.includes(t) || kit.includes(t), `words: the page says "${t.trim()}"`);
  for (const t of ['Review and teaching', 'How often you and the engine agree', 'Where the engine is weakest', 'Why the engine was wrong', 'Item by item', 'Delete all my reviews', 'Name on my reviews', 'Make the teaching files', 'Evaluate against my reviews', 'What is kept', 'Look at the reviews that are kept', 'Show all', 'Not proven']) need(adm.includes(t) || core.FALLBACK_GUIDE.limits.join().includes(t), `words: the Review and teaching page says "${t}"`);
  need(/No login here\. "Admin" means the person using this computer\./.test(adm), 'words: "admin" is the person using this computer');
  need(/delete this review|Delete this review/.test(adm) && /confirmDialog/.test(adm) && /Delete all/.test(adm), 'words: deleting asks first');
  const guide = core.FALLBACK_GUIDE, guideText = JSON.stringify(guide);
  need(/does not train anything/.test(guide.intro) && /does not download anything/.test(guide.intro) && /Modelfile/.test(guideText) && /adapter/i.test(guideText) && /ollama create/.test(guideText), 'guide: says nothing is trained or downloaded, and explains the Modelfile and the adapter');
  need(core.normaliseGuide(guide).steps.length === guide.steps.length && core.normaliseGuide({ steps: [] }) === null && core.normaliseGuide(null) === null, 'guide: the server steps are read, a bad answer gives null (the page then uses its own copy)');
  need(!/verdict|held-out|hand-?off/i.test(core.REVIEW_HELP + guideText), 'words: none of the words the page must not show (the language check looks at the page text itself)');
  need(core.REVIEW_HELP.split('\n').filter((l) => /^- /.test(l)).length === 5 && /never type any text/.test(core.REVIEW_HELP) && /Review this/.test(core.REVIEW_HELP) && /Review and teaching/.test(core.REVIEW_HELP), 'chat: the answer to "How do I review?" is a short list that says no text is typed');

  for (const q of ['How do I review?', 'how can I review a flag', 'Where do I review the patterns?', 'How to review hints', 'how do i teach my AI', 'What is Review and teaching?', 'where can I review the flags and hints', 'why can I not review flags?', "Why can't I review the hints", 'Can I review the flags?', 'could we teach the AI']) need(core.asksAboutReview(q), `chat: "${q}" is about reviewing`);
  for (const q of ['What does the review step do?', 'Review my settings', 'Explain my results', 'Why was the top pattern flagged?', 'What should I look at first?', 'Can you review the chat for me', 'Can you review the flags for me', '', null, 'x'.repeat(300)]) need(!core.asksAboutReview(q), `chat: "${String(q).slice(0, 30)}" is not about reviewing`);
  need(/asksAboutReview\(text\)/.test(chat) && /stage\(\) === 'results'/.test(chat), 'chat: a typed question about reviewing is answered in the results stage, by the same fixed text');

  // ---------- colours: each answer has its own picture, word and colour; the colours pass in both themes
  const grab = (block) => Object.fromEntries([...block.matchAll(/--rv-([\w-]+):\s*(#[0-9a-f]{6})/gi)].map((m) => [m[1], m[2].toLowerCase()]));
  const lightT = grab(css.slice(css.indexOf(':root {'), css.indexOf('@media (prefers-color-scheme: dark)')));
  const darkAt = css.indexOf(':root[data-theme="dark"] {'), darkT = grab(css.slice(darkAt, css.indexOf('}', darkAt)));
  const autoT = grab(css.slice(css.indexOf('@media (prefers-color-scheme: dark)'), darkAt));
  const surfaceL = '#fffdf8', surfaceD = '#231a14', inkL = '#2b1a12', inkD = '#fbf1e2';
  for (const [mode, t, surface, ink] of [['light', lightT, surfaceL, inkL], ['dark', darkT, surfaceD, inkD]]) {
    for (const k of ['right', 'partly', 'wrong', 'notsure']) {
      need(t[k] && t[`${k}-t`], `review colours: ${k} (${mode}) is a token with a tint`);
      if (!t[k] || !t[`${k}-t`]) continue;
      need(ratio(t[k], surface) >= 3, `review colours: the ${k} picture and border show on the card (${mode})`);
      need(ratio(ink, t[`${k}-t`]) >= 7, `review colours: text on the ${k} tint (${mode})`);
      need(ratio(t[k], t[`${k}-t`]) >= 3, `review colours: the ${k} picture shows on its own tint (${mode})`);
    }
  }
  need(['right', 'partly', 'wrong', 'notsure'].every((k) => autoT[k] === darkT[k] && autoT[`${k}-t`] === darkT[`${k}-t`]), 'review colours: the automatic dark mode matches the dark theme');
  need(new Set(['right', 'partly', 'wrong', 'notsure'].map((k) => lightT[k])).size === 4, 'review colours: four different colours');
  need(/rva-seg\[data-v="right"\]/.test(css) && /repeating-linear-gradient/.test(css) && /radial-gradient/.test(css) && /rva-seg\[data-v="not_sure"\]/.test(css), 'review css: the bars differ by pattern as well as by colour (solid, stripes, dots, plain)');
  need(/\.rv-tick/.test(css) && /\.rv-chip-ic/.test(css) && /aria-pressed="true"/.test(css) && /input:checked \+ \.rv-vb/.test(css), 'review css: a selected answer and a selected reason show a tick, not only a colour');
  need(/prefers-reduced-motion: reduce/.test(css) && /\.rv-reveal\.fresh, \.rv-overlay \{ animation: none/.test(css), 'review css: the reveal and the layer do not move when motion is reduced');
  need(/max-width: 640px/.test(css) && /max-width: 520px/.test(css) && /env\(safe-area-inset-bottom\)/.test(css) && /grid-template-columns: repeat\(2, minmax\(0, 1fr\)\)/.test(css), 'review css: a phone layout (two answers a row, the foot stays above the edge)');
  need(/@media print \{[^}]*\.rv/.test(css), 'review css: nothing of the review shows in a printed report');
  need(/\.rv-v input \{ position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; opacity: 0/.test(css) && /input:focus-visible \+ \.rv-vb/.test(css), 'review css: the real radio stays in the page (focus ring on the shape), only hidden from sight');

  // ---------- the page: semantics and keys
  need(/role: 'radiogroup'/.test(rv) && /type: 'radio'/.test(rv) && /'aria-pressed'/.test(rv) && /'aria-labelledby'/.test(rv), 'review a11y: the four answers are a radio group, the reasons are toggle buttons, both named');
  need(/role: 'status', 'aria-live': 'polite'/.test(rv) && /rv-admin-live/.test(adm) && /role: 'status'/.test(rv), 'review a11y: changes are said in a live region');
  need(/role: 'dialog', 'aria-modal': 'true'/.test(rv) && /role: 'dialog', 'aria-modal': 'true'/.test(adm) && /inert/.test(kit) && /body\.rv-open/.test(css), 'review a11y: the queue and the page are dialogs, the page behind is inert and does not scroll');
  need(/'Escape'/.test(rv) && /'Escape'/.test(adm) && /\.focus\(\{ preventScroll/.test(rv) && /opener/.test(rv + adm), 'review a11y: Esc closes and focus goes back to the button that opened it');
  need(/aria-keyshortcuts': '1 2 3 4'/.test(rv) && /e\.key\.length === 1 \? Number\(e\.key\)/.test(rv) && /n >= 1 && n <= 4/.test(rv) && /typingIn\(/.test(rv), 'review a11y: keys 1 to 4 answer on a focused card, never while typing');
  need(/LETTERS = 'ABCDEF'/.test(rv) && /k === 's'/.test(rv) && /ArrowRight/.test(rv) && /ArrowLeft/.test(rv), 'review a11y: in the queue, A to F pick reasons, S saves, arrows go on and back');
  need(/data-fkey/.test(rv) && /aria-label': `Review \$\{label\}`/.test(rv) && /aria-label': `Change my review of \$\{label\}`/.test(rv), 'review a11y: the buttons are named for the item they belong to, and keep focus when the page is drawn again');
  need(/role: 'progressbar'/.test(rv) && /aria-valuetext/.test(rv + adm) && /Skipped before/.test(rv), 'review a11y: progress is a named meter with words');
  need(/matchMedia\('\(prefers-reduced-motion: reduce\)'\)/.test(rv), 'review a11y: scrolling to the engine words respects reduced motion');

  // ---------- items, keys and the queue
  const hs = [{ category_id: 'C1', evidence: [{ n: 5 }] }, { category_id: 'C1', evidence: [{ n: 5 }] }, { category_key: 'pressure', category_id: 'C2', evidence: [{ n: 9 }, { n: 12 }] }, { category_id: 'C3', evidence: [] }];
  need(core.hintRefList(hs).join() === 'C1-5,C1-5-2,pressure-9,C3-0', 'keys: a hint is named "<category>-<first message>", and a repeat gets -2 (the same rule as the server)');
  const RR = { flags: [{ key: 'F-A-1', behaviour: { id: 'A', name: 'A' }, risk: { level: 2, value: 2.1 }, first_n: 5 }, { key: 'F-A-2', behaviour: { id: 'A', name: 'A' }, risk: { level: 4, value: 4.2 }, first_n: 2 }],
    patterns: [{ id: 'p1', uid: 'push_pull-6', key: 'push_pull', name: 'P', strength: 3, span: { from_n: 9 } }, { id: 'p2', key: 'x', name: 'X', strength: 5, span: { from_n: 3 } }], hints: hs };
  need(core.findItem(RR, 'flag', 'F-A-2') === RR.flags[1] && core.findItem(RR, 'flag', 'A') === null && core.findItem(RR, 'flag', 'nope') === null, 'keys: a flag is found by its own key, not by the general behaviour id');
  need(core.findItem(RR, 'pattern', 'push_pull-6') === RR.patterns[0] && core.findItem(RR, 'pattern', 'p1') === RR.patterns[0] && core.findItem(RR, 'pattern', 'p2') === RR.patterns[1], 'keys: a pattern is found by its uid or its id');
  need(core.findItem(RR, 'hint', 'C1-5-2') === hs[1] && core.findItem(RR, 'hint', '2') === hs[2] && core.findItem(RR, 'hint', '9') === null, 'keys: a hint is found by its reference, or by its place in the list');
  need(core.itemRefOf(RR, 'pattern', RR.patterns[0]) === 'push_pull-6' && core.itemRefOf(RR, 'pattern', RR.patterns[1]) === 'p2' && core.itemRefOf(RR, 'hint', hs[2]) === 'pressure-9' && core.itemRefOf(RR, 'flag', RR.flags[0]) === 'F-A-1', 'keys: the name of an item is its uid (else its id), its hint reference or its flag key');
  need(core.keyCandidates(RR, 'hint', hs[2]).join() === 'pressure-9,2,pressure' && core.keyCandidates(RR, 'hint', hs[0]).join() === 'C1-5,0' && core.keyCandidates(RR, 'pattern', RR.patterns[0]).join() === 'push_pull-6,p1', 'keys: other names to try when the server cannot find an item (a category only when it names one hint)');
  need(core.sessionTarget(RR, 'flag', 'A') === 'F-A-1' && core.sessionTarget(RR, 'flag', 'A', (r) => r === 'F-A-1') === 'F-A-2' && core.sessionTarget(RR, 'flag', 'A', () => true) === null && core.sessionTarget(RR, 'pattern', 'x') === 'p2' && core.sessionTarget(RR, 'flag', 'F-A-2') === 'F-A-2', 'keys: an answer the server gives by the general key goes to the first item without an answer');
  const qChat = core.buildQueue(RR, 'chat'), qStrong = core.buildQueue(RR, 'strongest');
  need(qChat.map((x) => x.type).join() === 'flag,flag,pattern,pattern,hint,hint,hint,hint' && qChat.slice(0, 2).map((x) => x.key).join() === 'F-A-2,F-A-1' && qChat.slice(2, 4).map((x) => x.key).join() === 'p2,push_pull-6', 'queue: flags, then patterns, then hints; the order of the chat follows the first message');
  need(qStrong.slice(0, 2).map((x) => x.key).join() === 'F-A-2,F-A-1' && qStrong.slice(2, 4).map((x) => x.key).join() === 'p2,push_pull-6' && qStrong.slice(0, 2).every((x, i, a) => !i || a[i - 1].rank >= x.rank), 'queue: strongest first puts the strongest of each kind first');
  need(core.buildQueue(RR, 'chat', (type) => type !== 'hint').length === 4 && core.buildQueue(RR, 'chat', (t, item) => !(t === 'flag' && item.risk.level < 3)).length === 7, 'queue: a filter (the sensitivity meter) takes items out');
  need(core.buildQueue(null).length === 0 && core.buildQueue({}).length === 0 && core.firstUnreviewed(qChat, (tk) => tk === core.typeKey('flag', 'F-A-2')) === 1 && core.firstUnreviewed(qChat, () => true) === 0, 'queue: an empty result gives an empty queue; it starts at the first item without an answer');
  need(core.ORDERS[0].key === 'chat' && core.typeKey('hint', 'a:b') === 'hint:a:b' && core.splitKey('hint:a:b').join('|') === 'hint|a:b', 'queue: the start is the order of the chat (it cannot hint at what the engine thinks); keys can hold a colon');
  const msgs = core.itemMessages('flag', R.flags[0]);
  need(msgs.length === R.flags[0].evidence.length && msgs.every((m) => m.n !== null && m.text) && msgs.map((m) => m.n).join() === [...msgs.map((m) => m.n)].sort((a, b) => a - b).join(), 'queue: the quotes of an item come in message order');
  need(core.contextBefore(msgs, new Map([[R.flags[0].evidence[0].n - 1, { n: 1, who: 'x', text: 'before' }]]), 2).length === 1 && core.contextBefore([], new Map(), 2).length === 0, 'queue: the messages before come from the results when the server gives none');
  const ctx = core.fromContext({ messages: [{ n: 3, who: 'A', text: 'before', role: 'context', kind: 'text' }, { n: 4, who: 'B', text: 'quote', role: 'evidence', kind: 'text' }, { n: 5, who: 'B', text: '[message withheld]', role: 'evidence', kind: 'withheld' }, { n: 6, who: 'B', text: '[pasted text]', role: 'evidence', kind: 'pasted' }] }, [{ n: 4, note: 'a word' }]);
  need(ctx && ctx.ctx.length === 1 && ctx.ctx[0].kind === 'text' && ctx.msgs.length === 3 && ctx.msgs[0].note === 'a word' && ctx.msgs[1].kind === 'withheld' && ctx.msgs[2].kind === 'pasted' && core.fromContext({ messages: [] }) === null, 'queue: messages from the server keep the notes, and withheld or pasted messages stay marked as such');
  const old = core.fromContext({ messages: [{ n: 3, who: 'A', text: 'before', kind: 'context' }, { n: 4, who: 'B', text: 'quote', kind: 'evidence' }] });
  need(old.ctx.length === 1 && old.msgs.length === 1, 'queue: the older shape (the position in "kind") is read too');
  need(/withheld/.test(css) && /\.rvq-q\.ctx/.test(css), 'queue css: context in grey, withheld messages marked');

  // ---------- the engine and the person
  need(JSON.stringify(core.engineInfo('flag', R.flags[0])) === JSON.stringify({ level: R.flags[0].risk.level, conf: R.flags[0].confidence.value }) && core.engineInfo('hint', { strength: 2 }).level === 2 && core.engineInfo('pattern', { strength: 7.4, confidence: 'likely' }).level === 5, 'engine: level and confidence of a flag, a hint and a pattern');
  need(JSON.stringify(core.mergeAgreement({ engine_level: 4, engine_confidence: null, engine_band: 'likely', agrees: false }, { level: 2, conf: 0.5 })) === JSON.stringify({ level: 4, conf: 'likely', agrees: false }) && core.mergeAgreement(null, { level: 2, conf: 0.5 }).agrees === null, 'engine: the server answer wins, the page fills the gaps');
  need(core.agreesLocally('right', []) === true && core.agreesLocally('wrong', ['normal_request']) === false && core.agreesLocally('partly', ['too_strong']) === false && core.agreesLocally('partly', ['needs_more_context']) === null && core.agreesLocally('not_sure', ['cannot_tell']) === null && core.mergeAgreement(null, { level: 3, conf: 0.9 }, true).agrees === true && core.mergeAgreement({ agrees: null }, { level: 3, conf: 0.9 }, true).agrees === null, 'engine: when the run is gone the page says if you agree with the same rule as the server, and the server answer still wins');
  need(core.cleanName('  Anna <b>x</b>  @@ ') === 'Anna bxb' && core.cleanName('') === 'Me' && core.cleanName("O'Neil-Smith Jr.") === "O'Neil-Smith Jr." && core.cleanName('Anna 123456').replace(/\D/g, '').length === 4 && core.cleanName('x'.repeat(40)).length === 24 && core.cleanName('a@b.com') === 'ab.com', 'name: letters, numbers, spaces and . \' - only, at most 4 digits, at most 24 characters, "Me" when nothing is left');

  // ---------- the numbers
  need(core.agreementOf({ right: 2, partly: 2, wrong: 0, not_sure: 5 }) === 0.75 && core.agreementOf({ not_sure: 3 }) === null && core.agreementOf({ wrong: 4 }) === 0, 'numbers: Right counts 1, Partly right a half, Wrong 0, Not sure is left out');
  need(core.rowShares({ right: 1, partly: 1, wrong: 1, not_sure: 0 }).reduce((a, x) => a + x.pct, 0) === 100 && core.rowShares({ right: 3, partly: 3, wrong: 3, not_sure: 1 }).reduce((a, x) => a + x.pct, 0) === 100 && core.rowShares({}).every((x) => x.pct === 0), 'numbers: the shares of a bar add up to 100');
  need(core.rowText({ n: 6, right: 4, partly: 1, wrong: 1 }) === '6 reviews: 4 right, 1 partly right, 1 wrong' && core.rowText({ n: 1, right: 1 }) === '1 review: 1 right', 'numbers: the words under a bar');
  need(core.pctText(0.666) === '67%' && core.pctText(null) === 'Not enough yet' && core.pctText(1) === '100%' && core.pctText(0) === '0%', 'numbers: percents');
  const mk = (id, type, key, verdict, reasons = [], run = 'run-1', eng = 'rules') => ({ id, item_type: type, item_key: key, item_ref: key, name: key, verdict, reasons, reviewer: 'Me', run, job_id: run, engine: { key: eng }, versions: { engine: '1', cues: 'c', risk: 'r' }, agrees: mock.agreesFor(verdict, reasons), saved: true, excerpts: [], context_before: [] });
  const rows = [];
  let n = 1;
  for (const [type, key, vs] of [['flag', 'B01', ['right', 'right', 'wrong', 'wrong', 'wrong', 'partly']], ['flag', 'B02', ['right', 'right', 'right', 'right', 'right', 'wrong']], ['pattern', 'push_pull', ['right', 'wrong', 'not_sure']]]) for (const v of vs) rows.push(mk(n++, type, key, v, v === 'wrong' ? ['normal_request'] : v === 'partly' ? ['too_strong'] : []));
  const st = core.normaliseStats(mock.computeStats(rows));
  need(st.total === 15 && st.counts.right === 8 && st.counts.partly === 1 && st.counts.wrong === 5 && st.counts.not_sure === 1 && st.decided === 14, 'stats: totals');
  need(Math.abs(st.rate - (8 + 0.5) / 14) < 1e-9 && st.caution === null, 'stats: overall agreement is (right + half of partly right) over the answers that are not "not sure"');
  const b1 = st.items.find((x) => x.key === 'B01');
  need(b1.n === 6 && b1.decided === 6 && Math.abs(b1.rate - 2.5 / 6) < 1e-9 && b1.caution === 'only 6 reviews: too few to trust', 'stats: one item has its own counts, rate and caution');
  need(st.weakest.length === 2 && st.weakest[0].key === 'B01' && st.weakest.every((w) => w.decided >= 5) && !st.weakest.some((w) => w.key === 'push_pull'), 'stats: the weakest list needs at least 5 answers, weakest first');
  need(st.wrongReasons.length === 1 && st.wrongReasons[0].code === 'normal_request' && st.wrongReasons[0].n === 5 && st.items[0].n >= st.items[1].n, 'stats: the reasons given when the engine was wrong, and items biggest first');
  need(st.engines.length === 1 && st.engines[0].label === 'Word rules (no AI)' && st.versions.length === 1 && st.versions[0].key === '1' && st.teach === null, 'stats: the engine and version choices come from the answer');
  const taskShape = core.normaliseStats({ total: 8, agreement_rate: 0.7, by_item: [{ item_type: 'flag', key: 'B01', name: 'Pushing', n: 6, right: 3, partly: 1, wrong: 1, not_sure: 1 }], top_wrong_reasons: [{ code: 'wrong_person', label: 'Wrong person', n: 1 }], weakest: [], caution: 'x' });
  need(taskShape.total === 8 && taskShape.decided === 5 && taskShape.items[0].name === 'Pushing' && taskShape.wrongReasons[0].n === 1 && Math.abs(taskShape.rate - 3.5 / 5) < 1e-9, 'stats: the shorter shape from the brief reads the same way');
  need(core.normaliseStats({}).total === 0 && core.normaliseStats({}).rate === null && core.normaliseStats(null).items.length === 0 && core.normaliseStats({ by_key: [{ item_type: 'nope', key: 'a' }, null, { item_type: 'flag' }] }).items.length === 0, 'stats: nothing, or nonsense, gives an empty page and never throws');
  need(core.weakestOf([{ type: 'flag', key: 'a', name: 'A', decided: 5, rate: 0.4 }, { type: 'flag', key: 'b', name: 'B', decided: 4, rate: 0.1 }, { type: 'flag', key: 'c', name: 'C', decided: 9, rate: 1 }]).map((w) => w.key).join() === 'a', 'stats: below 5 answers, or never wrong, is not "weakest"');
  const ex = core.normaliseExport({ ok: true, folder: '/x/exports/2026', files: ['a/train.jsonl', { name: 'eval.jsonl' }], counts: { train: 20, eval: 4, skipped_not_sure: 2, dropped_shared_quote: 1 }, manifest: { split_rule: 'A rule.' }, statement: 'Not proven. Small data.' });
  need(ex.train === 20 && ex.heldout === 4 && ex.files.join() === 'train.jsonl,eval.jsonl' && ex.skippedNotSure === 2 && ex.droppedShared === 1 && ex.statement === 'Not proven. Small data.' && core.normaliseExport({ counts: { heldout: 3 } }).heldout === 3 && /Not proven/.test(core.normaliseExport({}).statement), 'export: the held-back count is read from "eval" or "heldout", and there is always a "not proven" line');
  const real = core.normaliseExport({ ok: true, folder: '/x', files: ['train.jsonl'], counts: { train: 1, eval: 1 }, manifest: { split: { rule: 'About 15 of every 100 chats.', held_out_percent: 15 }, contains: 'Short masked quotes only.' }, statement: 'Not proven.' });
  need(real.rule === 'About 15 of every 100 chats.' && real.contains === 'Short masked quotes only.' && core.normaliseExport({ manifest: { split: { held_out_percent: 15 } } }).rule === '' && !JSON.stringify(core.normaliseExport({ manifest: { split: {}, contains: {} } })).includes('[object'), 'export: the split rule can be a sentence or an object that holds it, and an object is never written as text');
  need(JSON.stringify(core.tooFewFrom({ code: 'too_few_reviews', data: { have: 12, need: 30 } })) === JSON.stringify({ have: 12, need: 30 }) && core.tooFewFrom({ code: 'other', status: 500 }) === null && core.tooFewFrom({ code: 'too_few_reviews' }).need === 30, 'export: "too few" is told from other errors');
  const ev = core.normaliseEval({ id: 'e1', state: 'running', heldout: { examples: 10, runs: 2 }, rules: { method: 'rules', examples: 8, text: 'The word rules agree with you on 50 percent.', agreement: { rate: 0.5, then_rate: 0.6, caution: 'only 8 examples: too few to trust' } },
    ai: { state: 'running', engine: { key: 'ollama', model: 'm' }, progress: { done: 3, total: 10 }, result: null, error: null }, statement: 'Not proven.' });
  need(ev.state === 'running' && ev.runs.length === 1 && ev.runs[0].rate === 0.5 && ev.runs[0].caution && ev.ai.state === 'running' && ev.ai.done === 3 && ev.ai.label === 'Felixa PTB engine: m' && ev.heldout === 10 && ev.chats === 2, 'evaluate: the word rules show at once, the AI shows its progress');
  const ev2 = core.normaliseEval({ state: 'done', heldout: { examples: 10, runs: 2 }, rules: { examples: 8, agreement: { rate: 0.5 } }, ai: { state: 'done', engine: { key: 'ollama' }, progress: { done: 10, total: 10 }, result: { examples: 10, agreement: { rate: 0.7 } } } });
  need(ev2.runs.length === 2 && ev2.runs[1].rate === 0.7 && ev2.ai.state === 'done' && core.normaliseEval(null).runs.length === 0, 'evaluate: when the AI is done its numbers are listed after the rules');
  const lst = core.normaliseList({ total: 3, reviews: [{ id: 1, item_type: 'flag', item_key: 'B01', name: 'Pushing', verdict: 'wrong', reasons: ['normal_request'], excerpts: [{ who: 'P1', text: 'hello' }, { who: 'P2' }], context_before: [{ who: 'P2', text: 'before' }], updated_at: '2026-10-30T10:00:00Z', engine_level: 3, agreement: { agrees: false } }, { id: 'x', verdict: 'nope' }, null] });
  need(lst.total === 3 && lst.reviews.length === 1 && lst.reviews[0].quotes.length === 1 && lst.reviews[0].before.length === 1 && lst.reviews[0].agrees === false, 'list: kept reviews with their masked quotes, bad rows left out');
  need(core.normaliseStatus({ enabled: true, count: 3, path: '/a/b.db', consent_text: 'x' }).path === '/a/b.db' && core.normaliseStatus(null).enabled === false && core.normaliseStatus({}).min_to_teach === 30, 'status: read with defaults');
  need(core.reviewErrorText({ code: 'network' }).startsWith('We could not reach PTB') && core.reviewErrorText({ status: 404, code: 'job_not_found' }).includes('run is gone') && core.reviewErrorText({ status: 409, code: 'result_not_ready' }).includes('no result to review yet') && core.reviewErrorText({ status: 422, code: 'invalid_request' }).includes('not accepted') && !/undefined|null|\[object/.test(core.reviewErrorText({})), 'errors: plain words for each case');

  need(core.reviewErrorText({ status: 500, code: 'review_folder_not_writable' }) === 'Felixa cannot write in the reviews folder, so nothing was kept. Check the folder and the free space on the disk.' && core.reviewErrorText({ status: 503, code: 'review_file_busy' }) === 'The review file is busy. Try again in a moment.' && core.reviewErrorText({ status: 500, code: 'review_file_unreadable' }).startsWith('The review file could not be used'), 'errors: the two new codes of the server have their own plain words');
  // ---------- the fake review store answers like the server
  const call = async (method, path, json, extra = {}) => {
    try { return { ok: true, data: await mock.reviewRequest(method, path, { json, result: R, search: '', ...extra }) }; }
    catch (e) { return { ok: false, status: e.status, code: e.code, message: e.message, data: e.data }; }
  };
  mock.resetMock();
  let r = await call('GET', '/api/review/status');
  need(r.ok && r.data.enabled === true && r.data.consent_given === false && r.data.count === 0 && /ptb_reviews\.db/.test(r.data.path) && /exports/.test(r.data.exports_folder) && r.data.consent_text === core.CONSENT_TEXT, 'store: status says where the file is, and nothing is kept before the tick');
  r = await call('GET', '/api/review/vocab');
  need(JSON.stringify(core.normaliseVocab(r.data)) === JSON.stringify(vocab), 'store: the closed lists come from the vocabulary route');
  const flag = R.flags[0], body = { job_id: 'job-1', item_type: 'flag', item_key: flag.key, verdict: 'wrong', reasons: ['friendly_or_joking'], reviewer: 'Me' };
  r = await call('POST', '/api/review', body, { search: '?reviewfail=2' });
  need(!r.ok && r.status === 500 && r.code === 'review_folder_not_writable' && core.reviewErrorText(r) === r.message, 'store: reviewfail=2 answers like the server when the folder cannot be written, with the words of the page');
  r = await call('POST', '/api/review', body, { search: '?reviewfail=3' });
  need(!r.ok && r.status === 503 && r.code === 'review_file_busy' && core.reviewErrorText(r) === r.message, 'store: reviewfail=3 answers like the server when the file is busy, with the words of the page');
  r = await call('POST', '/api/review', body);
  need(r.ok && r.data.saved === false && r.data.id === null && r.data.consent_given === false && r.data.agreement.agrees === false && r.data.agreement.engine_level === flag.risk.level, 'store: without the tick an answer is not kept, but the engine words come back');
  r = await call('GET', '/api/review/session?job_id=job-1');
  need(r.ok && r.data.items.length === 0, 'store: the session holds nothing that was not kept');
  r = await call('POST', '/api/review', { ...body, consent_keep: true });
  need(r.ok && r.data.saved === true && Number.isInteger(r.data.id) && r.data.consent_given === true && r.data.count === 1 && r.data.kept.quotes >= 1, 'store: with the tick the review is kept');
  const id1 = r.data.id;
  r = await call('POST', '/api/review', { ...body, verdict: 'right', reasons: ['quote_shows_it'] });
  need(r.ok && r.data.id === id1 && r.data.created === false && r.data.count === 1 && r.data.agreement.agrees === true, 'store: a changed answer replaces the first one (same item, last one counts, one review)');
  r = await call('GET', '/api/review/session?job_id=job-1');
  need(r.data.items.length === 1 && r.data.items[0].verdict === 'right' && r.data.items[0].item_ref === flag.key && r.data.items[0].item_key === flag.behaviour.id && r.data.items[0].agreement.agrees === true, 'store: the session gives the item reference, the general key and the engine words');
  r = await call('GET', '/api/review/session?job_id=job-2');
  need(r.data.items.length === 0, 'store: another run has no answers');
  const secret = 'SECRETWORDS';
  for (const [what, b] of [['an unknown field', { ...body, text: secret }], ['a reason from another answer', { ...body, verdict: 'right', reasons: ['friendly_or_joking'] }], ['four reasons', { ...body, reasons: ['friendly_or_joking', 'normal_request', 'not_what_words_mean', 'wrong_person'] }],
    ['the same reason twice', { ...body, reasons: ['normal_request', 'normal_request'] }], ['free words as a reason', { ...body, reasons: [secret] }], ['no run', { ...body, job_id: undefined }], ['an answer that is not one of the four', { ...body, verdict: secret }],
    ['a kind of item that does not exist', { ...body, item_type: secret }], ['a name that is too long', { ...body, reviewer: secret.repeat(5) }], ['a tick that is not true or false', { ...body, consent_keep: secret }]]) {
    r = await call('POST', '/api/review', b);
    need(!r.ok && r.status === 422 && r.code === 'invalid_request' && !JSON.stringify(r).includes(secret) && !/SECRET/i.test(r.message), `store: ${what} is a 422 that does not repeat what was sent`);
  }
  r = await call('POST', '/api/review', { ...body, item_key: 'nothing-like-it' });
  need(!r.ok && r.status === 404 && r.code === 'item_not_found' && !r.message.includes('nothing-like-it'), 'store: an item that is not in the result is a 404');
  r = await call('POST', '/api/review', body, { result: null });
  need(!r.ok && r.status === 404 && r.code === 'job_not_found', 'store: a run that is gone is a 404');
  r = await call('POST', '/api/review', { ...body, item_key: flag.behaviour.id });
  need(r.ok && r.data.item.ref === flag.key, 'store: the general key finds the first item of that kind too');
  const pat = R.patterns[0], hint = R.hints[0], hintRef = core.hintRefList(R.hints)[0];
  r = await call('POST', '/api/review', { job_id: 'job-1', item_type: 'pattern', item_key: core.patternRef(pat), verdict: 'partly', reasons: ['too_strong'] });
  need(r.ok && r.data.saved && r.data.agreement.agrees === false, 'store: a pattern is reviewed by its reference');
  r = await call('POST', '/api/review', { job_id: 'job-1', item_type: 'hint', item_key: hintRef, verdict: 'not_sure', reasons: ['cannot_tell'] });
  need(r.ok && r.data.saved && r.data.agreement.agrees === null, 'store: a hint is reviewed by its reference, and "not sure" says nothing about agreement');
  r = await call('GET', '/api/review/list?limit=50');
  const kept = r.data.reviews;
  need(r.data.total === 3 && kept.length === 3 && kept.every((x) => x.excerpts.length >= 1 && x.excerpts.length <= 3 && x.context_before.length <= 2 && x.excerpts.every((q) => /^P\d+$/.test(q.who) && q.text.length <= 240)), 'store: a kept review holds up to 3 short quotes with P labels (never a speaker name as the label)');
  r = await call('GET', '/api/review/context?job_id=job-1&item_type=flag&item_key=' + encodeURIComponent(flag.key));
  need(r.ok && r.data.messages.some((m) => m.role === 'context') && r.data.messages.some((m) => m.role === 'evidence') && r.data.messages.every((m) => m.kind === 'text') && r.data.has_context === true && r.data.messages.filter((m) => m.role === 'context').length <= 2, 'store: the messages of an item come with up to two before (role "context") and the quotes (role "evidence")');
  r = await call('GET', '/api/review/context?job_id=job-1&item_type=flag&item_key=nope');
  need(!r.ok && r.status === 404 && r.code === 'item_not_found', 'store: the messages of an unknown item are a 404');
  r = await call('GET', '/api/review/context?job_id=x&item_type=flag&item_key=' + encodeURIComponent(flag.key), undefined, { search: 'nocontext=1' });
  need(!r.ok && r.status === 404 && r.code === 'http_404', 'store: nocontext=1 behaves like an older server');
  r = await call('DELETE', `/api/review/${id1}`);
  need(r.ok && r.data.ok === true, 'store: one review can be deleted');
  r = await call('DELETE', `/api/review/${id1}`);
  need(!r.ok && r.status === 404, 'store: deleting it again is a 404');
  r = await call('DELETE', '/api/review');
  need(r.ok && r.data.deleted === 2 && r.data.ok === true, 'store: delete all says how many went');
  r = await call('GET', '/api/review/status');
  need(r.data.count === 0 && r.data.consent_given === false, 'store: nothing is left after delete all, and the consent goes with the file (the box has to be ticked again)');

  mock.resetMock();
  r = await call('GET', '/api/review/status', undefined, { search: 'reviewdamaged=1' });
  need(r.ok && /could not be used/.test(r.data.problem || ''), 'store: reviewdamaged=1 says in the status that the file cannot be used');
  r = await call('GET', '/api/review/stats', undefined, { search: 'reviewdamaged=1' });
  need(!r.ok && r.status === 500 && r.code === 'review_file_unreadable', 'store: a damaged file answers 500 review_file_unreadable');
  r = await call('DELETE', '/api/review', undefined, { search: 'reviewdamaged=1' });
  need(r.ok && r.data.ok === true, 'store: Delete all works on a damaged file');
  r = await call('GET', '/api/review/stats', undefined, { search: 'reviewdamaged=1' });
  need(r.ok, 'store: and the file is fine again afterwards');

  // export, the held-back part, and the minimum
  mock.resetMock();
  r = await call('POST', '/api/review/export', undefined, { search: 'reviews=12' });
  need(!r.ok && r.status === 422 && r.code === 'too_few_reviews' && r.data.need === 30 && Number.isInteger(r.data.have) && r.data.have < 12 + 1 && r.message === core.tooFewText(r.data.have, 30), 'export: refused with fewer than 30 usable reviews, in the words "Too few reviews to teach anything yet: N of 30"');
  mock.resetMock();
  r = await call('GET', '/api/review/list?limit=200', undefined, { search: 'reviews=60' });
  const all = r.data.reviews, usable = all.filter((x) => x.verdict !== 'not_sure'), held = usable.filter((x) => mock.heldOut(x.run)), trained = usable.filter((x) => !mock.heldOut(x.run));
  r = await call('POST', '/api/review/export');
  need(r.ok && r.data.ok && r.data.counts.train === trained.length && r.data.counts.eval === held.length && r.data.counts.train + r.data.counts.eval === usable.length, 'export: every usable review goes to the teaching file or to the held-back file');
  need(new Set(trained.map((x) => x.run)).size > 0 && held.length > 0 && !trained.some((x) => mock.heldOut(x.run)) && !held.some((x) => !mock.heldOut(x.run)) && [...new Set(held.map((x) => x.run))].every((run) => !trained.some((x) => x.run === run)), 'export: a held-back chat is never in the teaching file (the same run always lands on the same side)');
  need(r.data.counts.skipped_not_sure === all.length - usable.length && /Not proven/.test(r.data.statement) && /held back|held-back/.test(r.data.text) && r.data.files.includes('train.jsonl') && r.data.files.includes('eval.jsonl') && r.data.files.includes('manifest.json') && /exports/.test(r.data.folder), 'export: not sure is skipped, the manifest files are named, the folder is under exports, and the statement is "not proven"');
  const runs = Array.from({ length: 400 }, (_, i) => `run-${i + 1}`), share = runs.filter(mock.heldOut).length / runs.length;
  need(share > 0.08 && share < 0.25 && runs.every((x) => mock.heldOut(x) === mock.heldOut(x)), 'export: about 15 of every 100 runs are held back, and the choice is stable');
  r = await call('GET', '/api/review/stats');
  need(r.data.teach.have === trained.length && r.data.teach.need === 30 && r.data.exports.length === 1 && r.data.exports[0].folder === (await call('POST', '/api/review/export')).data.folder.replace(/\d{8}-\d{6}$/, r.data.exports[0].name), 'stats: the teaching numbers and the earlier exports come with the stats');

  // evaluate: the word rules at once, the AI only with the tick, and in the background
  r = await call('POST', '/api/review/evaluate', { engine: { key: 'rules' } });
  const view = core.normaliseEval(r.data);
  need(r.ok && view.runs.length === 1 && view.runs[0].label === 'The word rules' && view.runs[0].n > 0 && view.ai === null && view.state === 'done' && view.heldout === held.length, 'evaluate: the word rules are tried on the held-back reviews');
  r = await call('POST', '/api/review/evaluate', { engine: { key: 'ollama', model: 'qwen2.5:7b' } });
  need(!r.ok && r.status === 400 && r.code === 'consent_required' && /tick the box/.test(r.message), 'evaluate: an AI is not asked without the tick');
  r = await call('POST', '/api/review/evaluate', { engine: { key: 'ollama', model: 'qwen2.5:7b' }, consent: true });
  const run1 = core.normaliseEval(r.data);
  need(r.ok && run1.state === 'running' && run1.ai.state === 'running' && run1.runs.length === 1 && run1.id, 'evaluate: with the tick the AI starts in the background and the word rules are there already');
  let last = run1;
  for (let i = 0; i < 6 && last.state === 'running'; i++) last = core.normaliseEval((await call('GET', `/api/review/evaluate/${run1.id}`)).data);
  need(last.state === 'done' && last.runs.length === 2 && last.runs[1].label === 'Felixa PTB engine: qwen2.5:7b', 'evaluate: asking again until it is done gives the AI numbers too');
  r = await call('POST', '/api/review/evaluate', { engine: { key: 'rules', consent_cloud: true } });
  need(!r.ok && r.status === 422, 'evaluate: the body is strict (the tick belongs outside the engine)');
  r = await call('GET', '/api/review/guide');
  need(r.ok && core.normaliseGuide(r.data).steps.length >= 5, 'store: the guide comes from the server');
  r = await call('GET', '/api/review/status', undefined, { search: 'reviewsoff=1' });
  mock.resetMock();
  r = await call('GET', '/api/review/status', undefined, { search: 'reviewsoff=1' });
  need(r.ok && r.data.enabled === false, 'store: reviewsoff=1 is an older server (the feature stays out of sight)');
  r = await call('GET', '/api/review/vocab', undefined, { search: 'reviewsoff=1' });
  need(!r.ok && r.status === 404, 'store: every other route is a 404 when the feature is off');
  mock.resetMock();
}
