// Checks for reading pictures of a chat (js/ocr_core.js, js/ocr.js, js/ocr_mock.js, css/ocr.css). check.mjs runs these.
// Run alone: node web/tests/ocr_checks.mjs
import { readFileSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

export async function ocrChecks({ need, read, root }) {
  for (const f of ['js/ocr.js', 'js/ocr_core.js', 'js/ocr_mock.js', 'css/ocr.css', 'mock/ocr.json']) need(existsSync(join(root, f)), `ocr: ${f} exists`);
  const core = await import('../js/ocr_core.js');
  const errors = await import('../js/errors.js');
  const ocr = read('js/ocr.js'), mockOcr = read('js/ocr_mock.js'), css = read('css/ocr.css'), steps = read('js/steps.js'), api = read('js/api.js'), mockjs = read('js/mock.js'), idx = read('index.html');
  const file = (name, size = 1000, type = '', lastModified = 1) => ({ name, size, type, lastModified });

  // ---- the page: wiring, words, and nothing that leaks
  need(/css\/ocr\.css/.test(idx) && !/blob:/.test(idx), 'ocr: the page links ocr.css and the content security policy does not need blob: addresses');
  need(!/createObjectURL|FileReader|readAsDataURL/.test(ocr), 'ocr: no address for a file is ever made (small previews are drawn with a canvas)');
  need(/createImageBitmap/.test(ocr) && /toDataURL/.test(ocr), 'ocr: previews are made in memory');
  need(/createPictures/.test(steps) && /planFiles/.test(steps) && /multiple: true/.test(steps) && /Drop a file or pictures of the text/.test(steps), 'upload step: several files, pictures, and the new drop words');
  need(/pics\.offerExtra\(error, lastFiles\)/.test(steps) && /pics\.fromNote\(\)/.test(steps) && /pics\.reason\(\)/.test(steps), 'upload step: the offer to read the pictures, the note on the result, and the words in the foot');
  need(core.NOTE === 'Felixa reads the words in pictures on this computer. It does not judge faces or photos. Pictures are not kept.' && /core\.NOTE/.test(ocr), 'ocr: the one-line note');
  for (const t of ['Read the pictures', 'Looks right, continue', 'Check the text', 'Check this', 'Swap sides', 'Who is on the left?', 'Who is on the right?', 'Move earlier', 'Move later', 'Merge with the previous', 'Back to the pictures', 'Read the pictures on this computer', 'Next to check', 'It is right', 'Show picture', 'Undo', 'Stop']) need(ocr.includes(`'${t}'`) || ocr.includes(`\`${t}`) || ocr.includes(`${t}'`), `ocr: the words "${t}"`);
  need(core.FIRST_TIME === 'Getting the text reader ready, first time only' && /FIRST_TIME/.test(read('js/ocr_core.js')), 'ocr: the first-time words');
  need(/aria-label/.test(ocr) && /role: 'radiogroup'/.test(ocr) && /role: 'alert'/.test(ocr) && /aria-live/.test(ocr) && /aria-invalid/.test(ocr) && /inert/.test(ocr) && /aria-expanded/.test(ocr), 'ocr: names for screen readers, a group of choices, alerts, a live counter, invalid fields, a busy state and an open/closed button');
  need(/Pictures are not kept/.test(ocr + read('js/ocr_core.js')), 'ocr: says pictures are not kept');
  need(/api\.ocrConfirm\(id[\s\S]{0,260}letGoText\(id\)/.test(ocr) && /release\('ocr', id, keepalive\)/.test(ocr) && !/localStorage|sessionStorage|indexedDB|\.download|showSaveFilePicker/.test(ocr + read('js/ocr_core.js')), 'ocr: the reading is deleted on the server after "Looks right, continue" (through forget.js, so a delete that fails is tried again), and nothing of it is kept in the browser');
  need(/ptb:reset/.test(ocr) && /pagehide/.test(ocr) && /beforeunload/.test(ocr) && /btn-restart/.test(ocr), 'ocr: forgets everything on reset, on leaving the page and on Start over');
  need(/ocrStart/.test(api) && /ocrStatus/.test(api) && /ocrConfirm/.test(api) && /ocrForget/.test(api) && /\/api\/ocr/.test(api) && /f\.append\('files'/.test(api) && /keepalive/.test(api), 'api: four calls for the picture reader, the files go in the order they were chosen');
  need(/f\.append\('ocr_id', id\)/.test(api) && /ocrPrepare/.test(api) && /\/api\/ocr\/prepare/.test(api), 'api: the page picks the id of a read, and can ask the server to get the reader ready');
  need(/watchProgress/.test(ocr) && /newId\(\)/.test(ocr) && /warmUp/.test(ocr) && /first_time/.test(read('js/ocr_core.js')) && /answerOf/.test(ocr), 'ocr: one open request, progress asked meanwhile, the reader got ready early, the first time from the flag of the server');
  need(/who: m\.named|out\.who/.test(read('js/ocr_core.js')) && /nameIn/.test(ocr) && /boxes/.test(ocr) && /pv-line/.test(ocr) && /pv-line/.test(css), 'ocr: a message with a name of its own has a name box, and the lines of the message that has the focus are framed on the picture');
  need(/ocr_mock\.js/.test(mockjs) && /ocrRoute/.test(mockjs) && /withOcr/.test(mockjs) && /refuseUpload/.test(mockjs), 'mock: the fake picture reader is hooked in');
  need(/import \{ ocrError \} from '\.\/ocr_core\.js'/.test(read('js/errors.js')), 'errors: the picture reader has its own words');
  need(!/#[0-9a-fA-F]{3,8}\b/.test(css) && !/@keyframes|animation:/.test(css) && !/https?:\/\//.test(css), 'ocr.css: only colour tokens (light and dark follow the page), no motion, no outside address');
  need(/\.pic-actions \{[^}]*flex-wrap: wrap/.test(css) && /\.pic-actions \.btn \{[^}]*min-width: 44px/.test(css) && /\.pic-actions \.btn[^{]*\{ min-height: 44px; \}|\.pic-actions \.btn, [^{]*\{ min-height: 44px; \}/.test(css), 'ocr.css: the three buttons of a picture are at least 44 px wide (the row wraps when they do not fit) and 44 px high on a phone');
  need(/\.pv-msg\[data-side="right"\]/.test(css) && /\.pv-msg\[data-side="left"\]/.test(css) && /\.pv-msg\[data-side="unknown"\]/.test(css) && /\(max-width: 520px\)/.test(css) && /\.pic-list/.test(css), 'ocr.css: two sides, a side not picked yet, and a narrow layout');
  need(/\?mock=1/.test(read('README-front.md')) === true && /ocrdemo/.test(read('README-front.md')) && /Pictures/.test(read('README-front.md')), 'README-front: documents the pictures and the mock switches');

  // ---- all kinds of file: the chips, the folder sentence, and the offer to turn the speech of a sound into text (js/kindsMod.js)
  const kindsMod = await import('../js/kinds.js');
  need(['Messages or WhatsApp database', '7z or rar', 'LibreOffice', 'PowerPoint', 'JSON Lines', 'Subtitles', 'Old Excel and PowerPoint', 'Outlook message', 'Ebook', 'Pages, Numbers, Keynote'].every((c) => kindsMod.MORE_KINDS.includes(c)) && /\.\.\.MORE_KINDS/.test(readFileSync(new URL('../js/kinds.js', import.meta.url), 'utf8')) && !/accept:/.test(steps.split('function dropzone')[1].split('input);')[0]), 'kinds: the new kinds are in the list (shown in How to read this) and the file dialog has no accept filter');
  need(/'Word', 'Excel', 'Web page', 'RTF', 'Zip, gzip or tar'/.test(readFileSync(new URL('../js/kinds.js', import.meta.url), 'utf8')), 'kinds: every chip that was there is still there');
  const wordsOf = (t) => t.split(/(?<=[.!?])\s+/).map((x) => x.split(/\s+/).length);
  need([kindsMod.DB_HELP, kindsMod.IS_FOLDER, kindsMod.VOICE_OFFER].every((t) => Math.max(...wordsOf(t)) <= 26) && !/\b(SQLite|zip|xml|binary|bytes?)\b/i.test(kindsMod.MORE_KINDS.join(' ') + kindsMod.DB_HELP + kindsMod.IS_FOLDER), 'kinds: plain words, 26 or fewer in a sentence, none of the jargon');
  need(kindsMod.DB_HELP === 'A Messages or WhatsApp database holds many chats. Felixa reads the biggest one.' && kindsMod.IS_FOLDER === 'This is a folder, and Felixa reads files. Compress the folder into one archive (right-click, then Compress), and choose that.', 'kinds: the two sentences of the map');
  const entry = (dir) => ({ kind: 'file', webkitGetAsEntry: () => ({ isDirectory: dir }) });
  need(kindsMod.droppedFolder({ items: [entry(true)] }) === true && kindsMod.droppedFolder({ items: [entry(false), entry(true)] }) === true && kindsMod.droppedFolder({ items: [entry(false)] }) === false && kindsMod.droppedFolder({ items: [{ kind: 'file' }] }) === false
    && kindsMod.droppedFolder({ items: [{ kind: 'file', webkitGetAsEntry: () => null }] }) === false && kindsMod.droppedFolder({ items: [{ kind: 'string' }] }) === false && kindsMod.droppedFolder(null) === false && kindsMod.droppedFolder({}) === false
    && kindsMod.droppedFolder({ items: [{ kind: 'file', webkitGetAsEntry() { throw new Error('x'); } }] }) === false, 'kinds: a dropped folder is told from a file, and a browser that cannot tell says no');
  need(/droppedFolder\(e\.dataTransfer\)/.test(steps) && /onFolder/.test(steps), 'upload step: the drop handler looks for a folder inside the drop event');
  const voice = errors.describeError({ code: 'not_a_text_file', message: 'This is a sound file. Felixa can turn speech into text on the Transcribe tab. Use that, then check the text.', offer: 'transcribe' });
  need(voice.offer === 'transcribe' && voice.title === 'This file has sound in it' && /This is a sound file/.test(voice.text) && !errors.describeError({ code: 'not_a_text_file', message: 'x' }).offer, 'errors: a sound with the offer "transcribe" carries it, one without does not');
  need(errors.describeError({ code: 'is_a_picture', offer: 'ocr' }).offer === 'ocr', 'errors: the offer to read pictures is as it was');
  need(/voiceOffer\(error\)/.test(steps) && /data-voice-offer/.test(steps) && /VOICE_OFFER/.test(steps) && /transcribeFile\(file\)/.test(steps), 'upload step: the error box has the button that turns the refused sound into text');
  need(/\.weirdvoice/.test(mockOcr) && /transcribe/.test(mockOcr), 'mock: the fake server refuses a sound the page does not know, with the offer when Transcribe is there');

  // ---- what a file is, and where it goes
  need(core.kindOf(file('a.PNG')) === 'image' && core.kindOf(file('b.jpeg')) === 'image' && core.kindOf(file('c.heic', 5, '')) === 'image' && core.kindOf(file('x', 5, 'image/webp')) === 'image' && core.kindOf(file('scan.TIFF')) === 'image', 'kind: pictures, by name or by type');
  need(core.kindOf(file('chat.pdf')) === 'pdf' && core.kindOf(file('x', 5, 'application/pdf')) === 'pdf', 'kind: PDF');
  need(['chat.txt', 'a.csv', 'b.docx', 'c.xlsx', 'd.json', 'logo.svg', 'noext'].every((n) => core.kindOf(file(n)) === 'other') && core.kindOf(file('x.png', 5, 'image/svg+xml')) === 'other', 'kind: everything else goes to the normal upload (and a drawing is not a picture of a chat)');
  const ready = { available: true }, notReady = { available: false, reason: 'Reading pictures works only on a Mac.' };
  need(core.planDrop([file('chat.txt')], { info: ready }).route === 'upload' && core.planDrop([file('chat.pdf')], { info: ready }).route === 'upload', 'drop: one chat file or one PDF goes to the normal upload');
  need(core.planDrop([file('a.png'), file('b.png')], { info: ready }).route === 'pictures' && core.planDrop([file('a.png')], { info: ready }).route === 'pictures', 'drop: pictures go to the picture list');
  need(core.planDrop([file('a.txt'), file('b.txt')], { info: ready }).error === core.ERR.many && core.planDrop([file('a.png'), file('b.txt')], { info: ready }).error === core.ERR.mixed && core.planDrop([file('a.png'), file('b.pdf')], { info: ready }).error === core.ERR.mixed, 'drop: several chat files, or pictures with files, are said no to in plain words');
  need(core.planDrop([file('a.png')], { info: notReady }).route === 'error' && core.planDrop([file('a.png')], { info: notReady }).error.text === 'Reading pictures works only on a Mac.' && core.planDrop([file('a.png')], { info: null }).route === 'error' && core.planDrop([file('a.txt')], { info: notReady }).route === 'upload', 'drop: with no reader, pictures say why (the reason of the server), a chat file still works');
  need(core.planDrop([file('b.png')], { info: ready, activeKind: 'image' }).route === 'pictures' && core.planDrop([file('b.pdf')], { info: ready, activeKind: 'image' }).error === core.ERR.pdfAlone && core.planDrop([file('b.png')], { info: ready, activeKind: 'pdf' }).error === core.ERR.pdfFirst && core.planDrop([file('a.txt')], { info: ready, activeKind: 'image' }).error === core.ERR.mixed && core.planDrop([], { info: ready }).route === 'none', 'drop: while pictures are chosen only more pictures can be added');
  const MB = 1048576, upload = 10 * MB;
  const named = { available: true, max_file_mb: 25 };          // a server from before the limits were taken away names 25 MB for a picture; its number is used as it is sent
  need(core.planDrop([file('big.pdf', 12 * MB, 'application/pdf')], { info: named, uploadBytes: upload }).route === 'pictures' && core.planDrop([file('huge.pdf', 30 * MB, 'application/pdf')], { info: named, uploadBytes: upload }).route === 'upload' && core.planDrop([file('small.pdf', 2 * MB, 'application/pdf')], { info: named, uploadBytes: upload }).route === 'upload' && core.planDrop([file('big.pdf', 12 * MB, 'application/pdf')], { info: notReady, uploadBytes: upload }).route === 'upload' && core.planDrop([file('big.txt', 12 * MB, 'text/plain')], { info: named, uploadBytes: upload }).route === 'upload', 'drop: a PDF too big for the normal upload but not for the picture reader is read as pictures (a server that names 25 MB)');
  need(core.planDrop([file('huge.pdf', 300 * MB, 'application/pdf')], { info: ready, uploadBytes: upload }).route === 'pictures' && core.planDrop([file('huge.pdf', 300 * MB, 'application/pdf')], { info: ready, uploadBytes: 0 }).route === 'upload', 'drop: with no limit named for pictures, a PDF over the limit that was set for the chat upload is read as pictures, and with no limit at all it goes to the normal upload');
  need(core.planDrop([file('voice.m4a', 5 * MB, 'audio/mp4')], { info: ready }).route === 'sound' && core.planDrop([file('talk.mp3', 5 * MB)], { info: ready }).route === 'sound' && core.planDrop([file('clip.mp4', 5 * MB, 'video/mp4')], { info: ready }).route === 'sound' && core.planDrop([file('a.wav'), file('b.wav')], { info: ready }).route === 'error' && core.planDrop([file('x.m4a', 5, 'audio/mp4')], { info: ready, activeKind: 'image' }).route === 'error' && core.planDrop([file('chat.txt')], { info: ready }).route === 'upload' && core.isSound(file('Voice.OGG')) && !core.isSound(file('chat.zip')) && !core.isSound(file('chat.pdf', 5, 'application/pdf')), 'drop: one voice file, sound or video goes to Transcribe; nothing else does (several files are still said no to)');

  // ---- the list of pictures
  const lim = core.limitsFrom({ max_files: 3, max_pages: 10, max_file_mb: 2 });
  need(lim.files === 3 && lim.pages === 10 && lim.mb === 2 && lim.bytes === 2 * 1048576 && core.limitsFrom(null).files === 0 && core.limitsFrom(null).pages === 0 && core.limitsFrom({}).mb === 0 && core.limitsFrom({}).bytes === 0 && core.limitsFrom({ max_mb: 7 }).mb === 7 && !('DEFAULTS' in core), 'limits: from options.ocr; a number that the server does not name is 0, which means no limit (they were 20, 60 and 25 before)');
  const none = core.limitsFrom({ available: true });
  const many = core.addItems([], Array.from({ length: 40 }, (_, i) => file(`${i}.png`, 30 * 1048576, '', i + 1)), none);
  need(many.items.length === 40 && many.left.length === 0, 'list: with no limit named, 40 pictures of 30 MB each are all added');
  need(core.leftOutText([{ name: 'x.png', why: 'big' }], none) === 'x.png is too big for the memory of this computer, so it was left out.' && /^2 files are too big for the memory of this computer/.test(core.leftOutText([{ name: 'a', why: 'big' }, { name: 'b', why: 'big' }], none)), 'list: with no number named, the words for a picture that is too big name the memory');
  let r = core.addItems([], [file('1.png', 100, '', 1), file('2.png', 100, '', 2), file('3.png', 100, '', 3), file('4.png', 100, '', 4)], lim);
  need(r.items.map((x) => x.name).join() === '1.png,2.png,3.png' && r.left.length === 1 && r.left[0].why === 'many', 'list: the order of the person is kept, and the extra picture is left out');
  r = core.addItems(r.items, [file('1.png', 100, '', 1), file('big.png', 3 * 1048576), file('empty.png', 0), file('x.txt', 5)], core.limitsFrom({ max_files: 9, max_file_mb: 2 }));
  need(r.items.length === 3 && r.left.map((x) => x.why).join() === 'same,big,empty,kind', 'list: a copy of the same file, a picture that is too big, an empty file and a file that is not a picture are left out');
  r = core.addItems([], [file('chat.pdf', 100, 'application/pdf')], lim);
  need(r.items.length === 1 && r.items[0].kind === 'pdf' && core.addItems(r.items, [file('a.png')], lim).left[0].why === 'pdf' && core.addItems(core.addItems([], [file('a.png')], lim).items, [file('b.pdf')], lim).left[0].why === 'pdf', 'list: a PDF is read on its own');
  need(core.leftOutText([{ name: 'x.png', why: 'big' }], { mb: 25, files: 20 }) === 'x.png is over 25 MB, so it was left out.' && /2 files are over 25 MB/.test(core.leftOutText([{ name: 'a', why: 'big' }, { name: 'b', why: 'big' }], { mb: 25, files: 20 })) && /Only 20 pictures fit\. 3 were left out\./.test(core.leftOutText([1, 2, 3].map((n) => ({ name: String(n), why: 'many' })), { mb: 25, files: 20 })) && core.leftOutText([], { mb: 25, files: 20 }) === '', 'list: plain words for what was left out');
  const three = core.addItems([], [file('a.png', 5, '', 1), file('b.png', 5, '', 2), file('c.png', 5, '', 3)], lim).items;
  need(core.moveItem(three, 0, 1).map((x) => x.name).join() === 'b.png,a.png,c.png' && core.moveItem(three, 2, 1).map((x) => x.name).join() === 'a.png,c.png,b.png' && core.moveItem(three, 0, -1) === three && core.moveItem(three, 2, 3) === three && three.map((x) => x.name).join() === 'a.png,b.png,c.png', 'list: move earlier and later, never past the ends, and the old list is not changed');
  need(new Set(three.map((x) => x.id)).size === 3, 'list: every picture has its own id');
  need(core.sizeText(512) === '512 B' && core.sizeText(2048) === '2 KB' && core.sizeText(1.5 * 1048576) === '1.5 MB' && core.sizeText(30 * 1048576) === '30 MB', 'sizes in plain units');
  need(core.footReason('choose') === 'Press "Read the pictures" to continue.' && core.footReason('check') === 'Check the text, then press "Looks right, continue".' && core.footReason('idle') === 'Add a chat to continue.', 'the foot of the step says what to do next');

  // ---- progress words
  need(core.stageText('preparing') === core.FIRST_TIME && core.stageText('reading') === 'Reading the words' && core.stageText('') === 'Reading the pictures' && core.stageText('weird_code') === 'Reading the pictures' && core.stageText('Reading picture 2 of 4.') === 'Reading picture 2 of 4', 'progress: codes and sentences become plain words');
  need(core.progressText({ stage: 'preparing', message: 'Getting the text reader ready, first time only.' }) === core.FIRST_TIME && core.progressText({ stage: 'reading', message: 'Reading the pictures on this computer.' }) === 'Reading the pictures on this computer' && core.progressText({ stage: 'reading' }) === 'Reading the words' && core.progressText(null) === 'Reading the pictures', 'progress: the sentence of the server wins, without its full stop');
  need(core.isFirstTime({ stage: 'preparing', first_time: true }) && !core.isFirstTime({ stage: 'preparing', message: 'Reading the pictures on this computer.', first_time: false }) && core.isFirstTime({ stage: 'reading', message: 'Getting the text reader ready, first time only.' }) && !core.isFirstTime({ stage: 'reading', message: 'Reading the pictures on this computer.' }) && !core.isFirstTime({ stage: 'preparing' }) && !core.isFirstTime(null), 'progress: the first time is told apart (the server starts every read at "preparing", so only its own flag counts)');
  need(core.languageNames({ languages: ['English', 'Polish'] }).join() === 'English,Polish' && core.languageNames({ languages: ['en', 'pl'] }, 'en').join() === 'English,Polish' && core.languageNames({ language_codes: ['de'] }, 'en').join() === 'German' && core.languageNames({}).length === 0 && core.languageNames(null).length === 0, 'languages: names or codes become words');

  // ---- the text, as the person edits it
  const res = {
    ocr_id: 'x', pages: 2, files: [{ name: 'a.png', pages: 1 }, { name: 'b.png', pages: 1 }],
    draft: [
      { n: 1, side: 'left', text: 'Hello there', t: '10:42', confidence: 0.97, check: false, page: 1 },
      { n: 2, side: 'right', text: 'Hi!', t: '10:43', confidence: 0.9, check: false, page: 1 },
      { n: 3, side: 'unknown', text: 'Ok', t: null, confidence: 0.6, check: true, page: 2 },
      { n: 4, side: 'left', text: 'continues here', t: '2026-10-12T10:44', confidence: 0.5, check: true, page: 2 },
    ],
    summary: { pages: 2, lines: 6, messages: 4, low_confidence: 2, overlaps_removed: 3, times_found: true }, suggested_names: { left: 'Maya', right: ' Jonas ' },
  };
  const E = core.newEdit(res);
  need(E.msgs.length === 4 && E.names.left === 'Maya' && E.names.right === 'Jonas' && E.msgs[2].side === 'unknown' && E.msgs[0].t === '10:42' && E.msgs[2].t === null && E.msgs[3].flag && !E.msgs[3].checked && E.msgs.every((m, i) => m.key === `k${i}` && m.orig === m.text), 'edit: the draft becomes messages with keys, sides, times and flags');
  need(core.newEdit({ draft: [{ text: 5, side: 'sideways', page: 'x' }] }).msgs[0].side === 'unknown' && core.newEdit({ draft: [{ text: 5, side: 'sideways', page: 'x' }] }).msgs[0].page === 1 && core.newEdit({}).msgs.length === 0 && core.newEdit(null).names.left === '', 'edit: odd data from the server does no harm');
  need(JSON.stringify(core.counts(E)) === '{"messages":4,"toCheck":2,"unknown":1,"empty":0}' && core.countText(core.counts(E)) === '4 messages, 2 to check' && core.countText({ messages: 1, toCheck: 1 }) === '1 message, 1 to check', 'counter: "N messages, M to check"');
  need(core.countText({ messages: 1, toCheck: 0 }) === '1 message. Read every line before you continue.' && core.countText({ messages: 19, toCheck: 0 }) === '19 messages. Read every line before you continue.' && !/0 to check/.test(core.countText({ messages: 5, toCheck: 0 }) + core.checkSaid({ toCheck: 0 })) && core.checkSaid({ toCheck: 0 }) === core.READ_EVERY && core.checkSaid({ toCheck: 3 }) === '3 to check.', 'counter: with nothing marked it never says "0 to check" as if the text were checked, it says to read every line');
  need(/core\.checkSaid/.test(ocr) && !/ to check\.`/.test(ocr) && /core\.MARKED_NOTE/.test(ocr) && /core\.NOT_MARKED_NOTE/.test(ocr) && /Other lines can be wrong too/.test(core.MARKED_NOTE) && /still get a word wrong/.test(core.NOT_MARKED_NOTE), 'ocr: the page says it can be wrong when nothing is marked, and that other lines can be wrong when some are');
  need(!core.isDirty(E), 'edit: nothing changed yet');
  core.setText(E.msgs[3], 'continues here, fixed');
  need(E.msgs[3].checked && core.counts(E).toCheck === 1 && core.isDirty(E), 'edit: changing the words counts as checked');
  core.markRight(E.msgs[2]);
  need(core.counts(E).toCheck === 0 && core.nextToCheck(E, 'k0') === null, 'edit: "It is right" clears the badge');
  const E2 = core.newEdit(res);
  need(core.nextToCheck(E2, 'k0').key === 'k2' && core.nextToCheck(E2, 'k2').key === 'k3' && core.nextToCheck(E2, 'k3').key === 'k2' && core.nextToCheck(E2, undefined).key === 'k2', 'edit: next to check goes on, and round to the start');
  core.setSide(E2.msgs[2], 'right'); core.setSide(E2.msgs[2], 'sideways');
  need(E2.msgs[2].side === 'right' && core.counts(E2).unknown === 0, 'edit: a side is left or right, nothing else');
  core.swapNames(E2);
  need(E2.names.left === 'Jonas' && E2.names.right === 'Maya', 'edit: swap sides swaps the names');
  need(core.swapPage(E2, 2) === 2 && E2.msgs[2].side === 'left' && E2.msgs[3].side === 'right' && E2.msgs[0].side === 'left' && core.swapPage(E2, 9) === 0, 'edit: swap sides in one picture');
  // delete, merge, undo
  const E3 = core.newEdit(res);
  need(core.previousKept(E3, 'k0') === null && core.previousKept(E3, 'k2').key === 'k1' && core.mergePrev(E3, 'k0') === null, 'merge: the first message has nothing before it');
  core.removeMsg(E3, 'k1');
  need(core.previousKept(E3, 'k2').key === 'k0' && core.counts(E3).messages === 3 && core.removeMsg(E3, 'k1') === false, 'delete: a deleted message is skipped, and not deleted twice');
  need(core.restore(E3, 'k1') && core.counts(E3).messages === 4 && !E3.msgs[1].gone && core.restore(E3, 'k1') === false, 'delete: undo brings it back');
  const prev = core.mergePrev(E3, 'k3');
  need(prev.key === 'k2' && prev.text === 'Ok continues here' && E3.msgs[3].gone === 'merged' && prev.flag && !prev.checked && core.counts(E3).messages === 3, 'merge: the words go to the end of the message before, and it still says Check this');
  need(core.restore(E3, 'k3') && E3.msgs[2].text === 'Ok' && E3.msgs[3].text === 'continues here' && !E3.msgs[3].gone, 'merge: undo puts both back exactly');
  core.mergePrev(E3, 'k3'); core.setText(E3.msgs[2], 'Okay continues here'); core.restore(E3, 'k3');
  need(E3.msgs[2].text === 'Okay' && E3.msgs[3].text === 'continues here', 'merge: undo after the first part was changed takes out only the part that was added');
  core.mergePrev(E3, 'k3'); core.setText(E3.msgs[2], 'Ok continues here and more'); core.restore(E3, 'k3');
  need(E3.msgs[2].text === 'Ok continues here and more' && !E3.msgs[3].gone, 'merge: undo after the end was changed leaves the message before as it is (nothing the person typed is lost)');
  need(core.joinText('a ', ' b') === 'a b' && core.joinText('', 'b') === 'b' && core.joinText('a', '') === 'a', 'merge: words are joined with one space');
  // the page a message is on
  need(core.groupByPage(E.msgs).map((g) => `${g.page}:${g.msgs.length}`).join() === '1:2,2:2' && core.pageLabel('image', 2) === 'Picture 2' && core.pageLabel('pdf', 3) === 'Page 3', 'pages: messages are grouped by the picture they are on');
  need(core.pageSource(res.files, 1).index === 0 && core.pageSource(res.files, 2).index === 1 && core.pageSource(res.files, 3) === null && core.pageSource([{ name: 'p.pdf', pages: 4 }], 3).pageInFile === 3 && core.pageSource([{ name: 'p.pdf', pages: 4 }], 3).pages === 4 && core.pageSource(undefined, 1) === null, 'pages: which file a page came from');
  // times
  need(core.timeLabel('17:58') === '17:58' && core.timeLabel('5:58') === '5:58' && core.timeLabel(null) === '' && core.timeLabel('') === '' && /2026/.test(core.timeLabel('2026-10-12T10:44')) && /10:44|10.44/.test(core.timeLabel('2026-10-12T10:44')) && !/10:44/.test(core.timeLabel('2026-10-12')) && core.timeLabel('garbage text').length > 0, 'times: time of day as it is, an ISO time as a date and time');
  need(core.factTags(res, 'image').join() === '2 pictures,Times found' && core.factTags({ pages: 1, summary: { times_found: false } }, 'pdf').join() === '1 page' && core.factTags(null, 'image').length === 0, 'facts: pictures and times, never a made-up fact');
  const kinds = (sum) => core.timesKind({ summary: sum });
  need(kinds({ times: 'date_and_time', times_found: 5 }) === 'date_and_time' && kinds({ times: 'time_of_day', times_found: 5 }) === 'time_of_day' && kinds({ times: 'mixed', times_found: 5 }) === 'mixed' && kinds({ times: 'none', times_found: 0 }) === 'none' && kinds({ times_found: 7 }) === 'found' && kinds({ times_found: 0 }) === 'none' && kinds({ times_found: true }) === 'found' && kinds({}) === null && core.timesKind(null) === null, 'times: the word of the server (and a count, or a yes or no)');
  need(core.factTags({ summary: { pages: 2, times: 'date_and_time', times_found: 9 } }, 'image').join() === '2 pictures,Dates and times found' && core.factTags({ summary: { pages: 2, times: 'time_of_day', times_found: 9 } }, 'image').join() === '2 pictures' && core.factTags({ summary: { pages: 2, times: 'mixed', times_found: 9 } }, 'image').join() === '2 pictures', 'times: a tag when all is there, a sentence (not a tag) when something is missing');
  need(/cannot use the times/.test(core.noTimesNote({ summary: { times: 'time_of_day' } })) && /no date/.test(core.noTimesNote({ summary: { times: 'mixed' } })) && core.noTimesNote({ summary: { times: 'date_and_time' } }) === null, 'times: a time without a date is said plainly');
  need(core.serverNotes({ summary: { notes: ['Picture 2 looks like it comes before picture 1. Check the order.', '', 5, 'b', 'c', 'd'] } }).length === 3 && core.serverNotes({ summary: { notes: ['x'.repeat(500)] } })[0].length === 200 && core.serverNotes(null).length === 0, 'notes: the plain sentences of the reader are shown, a few and short');
  need(core.overlapNote(res) === 'Some pictures overlapped. Felixa removed 3 repeated lines.' && core.overlapNote({ summary: { overlaps_removed: 1 } }) === 'Some pictures overlapped. Felixa removed 1 repeated line.' && core.overlapNote({ summary: { overlaps_removed: 0 } }) === null && core.overlapNote(null) === null, 'facts: how many repeated lines were removed');
  need(/No times were found/.test(core.noTimesNote({ summary: { times_found: false } })) && core.noTimesNote(res) === null && core.noTimesNote({ summary: {} }) === null, 'facts: no times is said honestly, and not when it is not known');
  need(core.leadText(res, E, 'image') === 'Felixa read 4 messages in 2 pictures.' && core.leadText({ summary: { pages: 1 } }, core.newEdit({ draft: [{ text: 'x' }] }), 'pdf') === 'Felixa read 1 message in 1 page.', 'lead: how many messages in how many pictures');

  // ---- a message that has a name of its own (a group chat, a list with names)
  need(core.nameProblem('Maya') === null && core.nameProblem('Ana Maria de la Cruz') === null && core.nameProblem('') === 'empty' && core.nameProblem('a:b') === 'colon' && core.nameProblem('one two three four five six') === 'words' && core.nameProblem('12345') === 'letters' && core.nameProblem('Zoë') === null && core.nameProblem('Łukasz') === null && core.nameProblem('Мария') === null, 'names: one to five words, letters, no colon (like the server)');
  const GR = {
    draft: [
      { n: 1, side: 'left', who: 'Priya', text: 'Hello all', t: null, confidence: 0.9, check: false, page: 1, boxes: [[1, 0.1, 0.2, 0.5, 0.05], [1, 0.1, 0.26, 0.4, 0.05]] },
      { n: 2, side: 'right', who: null, text: 'Hi Priya', t: null, confidence: 0.9, check: false, page: 1, boxes: [] },
      { n: 3, side: 'left', who: 'Sam', text: 'Morning', t: null, confidence: 0.9, check: false, page: 1 },
      { n: 4, side: 'left', who: 'Weekend walk', text: 'follows the side', t: null, confidence: 0.9, check: false, page: 1 },
      { n: 5, side: 'right', who: 'a:b', text: 'bad name is no name', t: null, confidence: 0.9, check: false, page: 1 },
    ],
    suggested_names: { left: 'Weekend walk', right: null },
  };
  const G = core.newEdit(GR);
  need(G.msgs[0].named && G.msgs[0].who === 'Priya' && G.msgs[0].hadWho && G.msgs[2].named && !G.msgs[1].named && !G.msgs[1].hadWho && !G.msgs[3].named && G.msgs[3].hadWho && G.msgs[3].who === '' && !G.msgs[4].named && !G.msgs[4].hadWho, 'who: a name of its own, a name that is the one of its side (it follows the side), and no name or a name that cannot be one');
  need(core.speaker(G, G.msgs[0]) === 'Priya' && core.speaker(G, G.msgs[1]) === '' && core.speaker(G, G.msgs[3]) === 'Weekend walk' && core.needsName(G, 'right') && core.needsName(G, 'left'), 'who: the speaker is its own name, else the name of its side, and a side needs a name when a message follows it');
  need(core.validate(G).field === 'right' && core.validate(G).reason === 'Type who is on the right.', 'who: the right side needs a name because a message follows it');
  G.names.right = 'Jonas';
  need(core.validate(G).ok, 'who: names of their own do not need a side, and a bad name is dropped');
  const GL = core.newEdit({ draft: [{ n: 1, side: 'left', who: 'Priya', text: 'a' }, { n: 2, side: 'right', who: 'Sam', text: 'b' }], suggested_names: { left: 'Priya', right: 'Sam' } });
  need(!GL.msgs[0].named && !GL.msgs[1].named && GL.msgs[0].hadWho, 'who: in a list of two people the names follow the sides, so the boxes at the top rename them');
  GL.names.left = 'Mia'; GL.names.right = 'Tom';
  const GB = core.buildConfirm(GL);
  need(GB.messages[0].who === 'Mia' && GB.messages[1].who === 'Tom' && GB.left_name === 'Mia', 'who: a renamed side is sent as the name of its messages (the server would use the name it found)');
  core.swapNames(GL);
  need(core.buildConfirm(GL).messages[0].who === 'Tom', 'who: swap sides renames them too');
  // a group chat in which one message has no name (its name line was cut off at the top of a picture): the name is asked at that message, only there, and the left side as a whole needs none
  const GM = core.newEdit({ draft: [{ n: 1, side: 'left', who: null, text: 'cut off', page: 1 }, { n: 2, side: 'left', who: 'Maya', text: 'a', page: 1 }, { n: 3, side: 'left', who: 'Omar', text: 'b', page: 1 }, { n: 4, side: 'right', who: null, text: 'c', page: 1 }], suggested_names: { left: null, right: null } });
  need(GM.msgs[0].named && GM.msgs[0].who === '' && !core.needsName(GM, 'left') && core.needsName(GM, 'right') && !GM.msgs[3].named, 'who: in a group chat a message with no name gets a name box of its own, and the left side needs no name');
  GM.names.right = 'Jonas';
  const GV = core.validate(GM);
  need(!GV.ok && GV.field === 'k0' && GV.part === 'name' && GV.short === 'Type a name for this message.' && GV.reason === 'Check the name of message 1.', 'who: the missing name is asked at its message ("Pick who wrote this"), not for the whole left side');
  core.setWho(GM.msgs[0], 'Maya');
  need(core.validate(GM).ok && core.buildConfirm(GM).messages[0].who === 'Maya' && core.buildConfirm(GM).left_name === undefined, 'who: once the name is typed it goes with that message only');
  const NG = core.newEdit({ draft: [{ n: 1, side: 'left', who: null, text: 'a', page: 1 }, { n: 2, side: 'left', who: 'Maya', text: 'b', page: 1 }, { n: 3, side: 'right', who: null, text: 'c', page: 1 }], suggested_names: { left: null, right: null } });
  need(!NG.msgs[0].named && core.needsName(NG, 'left') && NG.msgs[1].named, 'who: with only one name on the left it is not a group, so a message with no name still follows the side');
  need(/const missing = m\.named \? !who : !known/.test(ocr) && /r\.pick\.hidden = !missing/.test(ocr), 'ocr: "Pick who wrote this" shows only when a side is not picked or a name box is empty');
  need(core.LANGUAGES_LABEL === 'Languages the picture reader can read' && !/Languages Felixa can read/.test(ocr + read('js/ocr_core.js')), 'ocr: the list of languages is the one of the picture reader, and says so');
  core.setSide(GL.msgs[0], 'right');
  need(core.buildConfirm(GL).messages[0].who === 'Mia' && core.buildConfirm(GL).messages[0].side === 'right', 'who: a message moved to the other side takes that name');
  const GB2 = core.buildConfirm(G);
  need(GB2.messages[0].who === 'Priya' && !('who' in GB2.messages[1]) && GB2.messages[3].who === 'Weekend walk' && !('who' in GB2.messages[4]) && GB2.right_name === 'Jonas' && GB2.left_name === 'Weekend walk', 'who: its own name is sent, a message with no name sends none');
  core.setWho(G.msgs[0], 'Priya Rao');
  need(core.buildConfirm(G).messages[0].who === 'Priya Rao' && core.isDirty(G), 'who: the name of one message can be changed');
  core.setWho(G.msgs[0], '');
  need(core.validate(G).field === 'k0' && core.validate(G).part === 'name' && core.validate(G).short === 'Type a name for this message.', 'who: a name box left empty stops it, next to the box');
  core.setWho(G.msgs[0], 'a:b');
  need(core.validate(G).part === 'name' && /colon/.test(core.validate(G).short), 'who: a name with a colon stops it');
  need(core.cleanBoxes([[1, 0.1, 0.2, 0.5, 0.05], [2, 1.4, -1, 0.5, 0.05], [0, 0.1, 0.1, 0.1, 0.1], [1, 0.1, 0.1, 0, 0.1], 'x', [1, 0.1]]).length === 2 && core.cleanBoxes([[1, 1.4, -1, 0.5, 0.05]])[0].x === 1 && core.cleanBoxes([[1, 1.4, -1, 0.5, 0.05]])[0].y === 0 && core.cleanBoxes(null).length === 0 && G.msgs[0].boxes.length === 2 && G.msgs[0].boxes[0].page === 1 && G.msgs[2].boxes.length === 0, 'boxes: the lines of a message are kept as shares of the picture, and odd ones are dropped');
  const longE = core.newEdit({ draft: [{ n: 1, side: 'left', text: 'x'.repeat(4001) }], suggested_names: { left: 'A', right: 'B' } });
  need(core.validate(longE).short === 'This message is too long. Cut it down, or delete it.' && core.validate(core.newEdit({ draft: [{ n: 1, side: 'left', text: 'x'.repeat(4000) }], suggested_names: { left: 'A', right: 'B' } })).ok, 'validate: a message holds at most 4,000 characters (the server cuts there)');
  need(core.validate(core.newEdit({ draft: [{ n: 1, side: 'left', text: 'a' }], suggested_names: { left: 'A' } })).ok && !core.needsName(core.newEdit({ draft: [{ n: 1, side: 'left', text: 'a' }] }), 'right'), 'validate: a side that no message follows needs no name');

  need(core.pictureUpload({ filename: 'Ewa and Ting (pictures).csv', format: 'csv', messages: 3 }).filename === 'Ewa and Ting (pictures)' && core.pictureUpload({ filename: 'x.CSV', format: 'csv' }).format === 'Text read from pictures' && core.pictureUpload({}).from_pictures === true && core.pictureUpload(null).filename === 'Pictures' && core.pictureUpload({ filename: 'a.csv', messages: 3 }).messages === 3 && /pictureUpload/.test(steps), 'upload: the checked text is shown as text read from pictures, not as a csv file');

  // ---- what stops "Looks right, continue", and what goes to the server
  const V = (mut) => { const e = core.newEdit(res); core.setSide(e.msgs[2], 'left'); mut && mut(e); return e; };
  need(core.validate(V()).ok, 'validate: a good text passes');
  need(core.validate(V((e) => { e.names.left = ' '; })).field === 'left' && core.validate(V((e) => { e.names.right = ''; })).field === 'right', 'validate: both names are needed');
  need(core.validate(V((e) => { e.names.left = 'Dr: Who'; })).reason === 'Please leave the colon (:) out of the names.' && core.validate(V((e) => { e.names.right = 'a:b'; })).field === 'right', 'validate: no colon in a name');
  need(core.validate(V((e) => { e.names.right = 'maya'; })).reason === 'Use two different names.', 'validate: two different names (capital letters do not make a difference)');
  need(core.validate(core.newEdit(res)).field === 'k2' && core.validate(core.newEdit(res)).short === 'Pick who wrote this message.' && core.validate(core.newEdit(res)).reason === 'Pick who wrote message 3.', 'validate: a side that is not picked stops it, and says which message');
  need(core.validate(V((e) => { e.msgs[1].text = '  '; })).field === 'k1' && /empty/.test(core.validate(V((e) => { e.msgs[1].text = '  '; })).short), 'validate: an empty message stops it');
  need(core.validate(V((e) => e.msgs.forEach((m) => { m.gone = 'deleted'; }))).field === 'none', 'validate: no messages left');
  need(core.validate(V((e) => { e.msgs[1].text = ''; core.removeMsg(e, 'k1'); })).ok, 'validate: a deleted message is not checked');
  const body = core.buildConfirm(V((e) => { core.removeMsg(e, 'k1'); core.setText(e.msgs[0], '  Hello there!  '); e.names.left = '  Maya  '; }));
  need(body.left_name === 'Maya' && body.right_name === 'Jonas' && body.messages.length === 4 && body.messages[0].text === 'Hello there!' && body.messages[1].delete === true && body.messages[1].text === 'Hi!' && !('delete' in body.messages[0]) && body.messages.map((m) => m.n).join() === '1,2,3,4' && body.messages.every((m) => ['left', 'right'].includes(m.side)), 'confirm: names, every message in order, edits trimmed, a deleted one says so');
  need(Object.keys(body).sort().join() === 'left_name,messages,right_name' && Object.keys(body.messages[0]).sort().join() === 'n,side,text', 'confirm: only the fields the server accepts');

  // ---- errors in plain words
  const e = (code, extra = {}) => errors.describeError({ code, message: code, ...extra }, { maxPicMb: 25, maxPages: 60 });
  need(e('ocr_timeout').title === 'That took too long' && !/engine/i.test(e('ocr_timeout').text), 'errors: a picture reader timeout is not the engine timeout');
  for (const c of ['ocr_unavailable', 'ocr_no_text', 'ocr_timeout', 'file_too_big', 'too_many_pages', 'too_many_files', 'not_a_picture', 'pdf_locked', 'ocr_failed', 'ocr_not_found', 'is_a_picture', 'invalid_names', 'same_names', 'names_needed', 'sides_needed', 'nothing_left', 'ocr_not_ready']) need(e(c).title && e(c).text && e(c).text.length > 20 && e(c).text.length < 200 && !/ocr|code|http/i.test(e(c).title + e(c).text), `errors: ${c} has a title and plain words`);
  need(errors.describeError({ code: 'no_text_in_file', message: 'This PDF is made of pictures of pages. Felixa can read the words in them on this computer.', data: { offer: 'ocr' } }).text === 'This PDF is made of pictures of pages. Felixa can read the words in them on this computer.' && errors.describeError({ code: 'unreadable', message: 'This does not look like a chat.', data: { offer: 'ocr' } }).title === 'No chat found in the text', 'errors: for a file with pictures in it, the offer and the words of the server');
  need(errors.describeError({ code: 'ocr_unavailable', message: 'Reading pictures works only on a Mac.' }).text === 'Reading pictures works only on a Mac.' && errors.describeError({ code: 'file_too_big', message: 'That file is too big. Each picture or PDF can be up to 25 MB.' }).text.startsWith('That file is too big'), 'errors: the plain words of the server are used when it sends them');
  need(/25 MB/.test(e('file_too_big').text) && /60 pages/.test(e('too_many_pages').text) && e('ocr_not_found').action === 'pictures', 'errors: numbers come from the limits');
  need(e('no_text_in_file', { data: { offer: 'ocr' } }).offer === 'ocr' && e('is_a_picture', { offer: 'ocr' }).offer === 'ocr' && e('is_a_picture').offer === undefined && e('unreadable', { data: { offer: 'ocr' } }).offer === 'ocr', 'errors: a picture-only file or a picture gets the offer to read it');
  need(errors.describeError({ code: 'no_text_in_file', message: 'This PDF is made of pictures of pages, so there is no text for Felixa to read. Save the chat as a text file, or copy and paste the text.' }).title === 'We could not read that file' && core.ocrError({ code: 'network' }) === null && errors.describeError({ code: 'network' }).action === 'retry' && errors.describeError({ code: 'unreadable', message: 'x' }).action === 'upload', 'errors: other codes go on as before');

  need(errors.describeError({ code: 'file_too_big', message: 'The words of the server.' }, {}).text === 'The words of the server.', 'errors: the words of the server are used when it sends them');
  const bare = (code) => errors.describeError({ code, message: code }, {});
  need(/memory of this computer/.test(bare('file_too_big').text) && !/\d/.test(bare('file_too_big').text) && !/\d/.test(bare('too_many_pages').text) && !/\d/.test(bare('too_many_files').text), 'errors: with no limit named, the words for a picture that is too big, or too many, say no number');

  // ---- no limit, a way to stop, and every kind of file (the upload step, the server calls and the fake server)
  need(/const input = h\('input', \{ type: 'file', hidden: true, multiple: true, on: \{ change:/.test(steps) && !/accept: ?`|accept,|accept:/.test(steps.slice(steps.indexOf('function dropzone()'), steps.indexOf('// Transcribe: a voice file'))), 'upload step: the drop box has no filter on what can be chosen');
  need(/Number\(S\.options\?\.limits\?\.max_upload_mb\) > 0/.test(steps) && /if \(maxMb && file\.size > maxMb/.test(steps) && /maxMb \? `Up to \$\{maxMb\} MB\. ` : ''/.test(steps), 'upload step: a size is shown and checked only when the server names one');
  need(/read_id/.test(api) && /signal: read\.signal/.test(api) && /readingState/.test(api) && /\/api\/reading\//.test(api) && /stopReading/.test(api) && /AbortError/.test(api) && /'cancelled'/.test(api), 'api: a reading has an id the page picks, a signal to stop it, and two calls (how far, and stop)');
  need(/beginRead/.test(steps) && /stopRead/.test(steps) && /data-read-stop/.test(steps) && /data-read-note/.test(steps) && /READING_LONG/.test(steps) && /watchRead/.test(steps) && /e\.code === 'cancelled'/.test(steps) && /finally \{ READING\.n--; endRead\(mine\); \}/.test(steps), 'upload step: a long reading shows its words and a bar, has a Stop, and the count of files being read always comes down');
  need(/mockRequest = |export async function mockRequest\(method, path, \{ json, form, signal \}\)/.test(mockjs) && /slowread/.test(mockjs) && /\/api\/reading\/:id/.test(mockjs) && /maxmb/.test(mockjs) && /oldocr/.test(mockOcr), 'mock: the fake server can read slowly (with a Stop), name a size limit, and be an old server');
  const W = await import('../js/wording.js');
  need(W.READING_NOTE === 'Reading on this computer.' && W.READING_LONG === 'Still reading. A long file can take a few minutes. You can stop it.' && W.READING_STOPPED === 'Stopped. Nothing was added.' && W.SOUND_NOT_READY === 'Felixa cannot turn speech into text on this computer yet.', 'wording: the words of a long reading, a Stop and a sound that cannot be read');
  const d = (code, message, ctx = {}) => errors.describeError({ code, message }, ctx);
  need(d('too_large', 'This file is too big for the memory of this computer. Cut the chat into smaller parts.').text === 'This file is too big for the memory of this computer. Cut the chat into smaller parts.' && d('too_large', '', { maxMb: 10 }).text.startsWith('Files can be up to 10 MB.') && /memory of this computer/.test(d('too_large', '').text) && !/\d/.test(d('too_large', '').text), 'errors: a file that is too big says what the server says; a number only when the page knows one; else the memory');
  need(d('not_a_text_file', 'This is a 7z archive. Felixa cannot open that kind. Unpack it and choose the chat file inside.').title === 'We could not read that file' && d('not_a_text_file', 'This is a 7z archive. Felixa cannot open that kind. Unpack it and choose the chat file inside.').text.startsWith('This is a 7z archive.') && d('cancelled', 'Reading was stopped.').title === 'Stopped', 'errors: a file of a kind that cannot be read says what it is, and a stopped reading says so');

  // ---- the fake reader and its made-up chat
  const src = JSON.parse(read('mock/ocr.json'));
  need(src.draft.length >= 16 && src.draft.every((d, i) => d.n === i + 1 && ['left', 'right', 'unknown'].includes(d.side) && d.text.length > 1 && typeof d.check === 'boolean' && d.page >= 1 && d.page <= 4 && d.confidence > 0 && d.confidence <= 1), 'mock: the made-up chat is in order with sides, pages and confidence');
  need(src.draft.some((d) => d.check) && src.draft.some((d) => d.side === 'unknown') && src.draft.some((d) => d.t === null) && src.draft.filter((d) => d.side === 'left').length > 3 && src.draft.filter((d) => d.side === 'right').length > 3, 'mock: it has messages to check, a side to pick, a message without a time and both sides');
  need(src.draft.every((d) => (d.confidence < 0.6) === d.check || !d.check), 'mock: only unsure messages say Check this');
  need(!/toxic person|manipulator|\bliar\b|narcissist|abuser|risk score/i.test(JSON.stringify(src)), 'mock: no forbidden words in the made-up chat');
  need(/ocrfail=notext\|timeout\|big\|pages\|unavailable\|gone/.test(mockOcr) && /ocrdemo=choose\|read\|check\|one\|pdf/.test(mockOcr), 'mock: the switches are listed at the top of ocr_mock.js');

  // ---- "This may not be a chat": asked first when the pages hold no sign of a conversation
  need(core.looksLikeNoChat({ summary: { chat_like: false } }) === true && core.looksLikeNoChat({ summary: { chat_like: true } }) === false && core.looksLikeNoChat({ summary: { chat_like: null } }) === false && core.looksLikeNoChat({ summary: {} }) === false && core.looksLikeNoChat(null) === false, 'no chat: only a clear no from the server asks the question (an unsure or missing answer never does)');
  need(core.GATE_TITLE === 'This may not be a chat' && /^Felixa found no left and right messages in these pictures\. They may be a document, a list or a table\.$/.test(core.gateText('image')) && /in these pages\./.test(core.gateText('pdf')) && core.footReason('check', true) === 'Go back, or show the text anyway.' && core.footReason('check') === 'Check the text, then press "Looks right, continue".' && core.footReason('choose', true) === core.footReason('choose'), 'no chat: plain words for pictures and for pages, and the foot of the step');
  need(/function gateView/.test(ocr) && /'Show the text anyway'/.test(ocr) && /'Back to the pictures'/.test(ocr) && /looksLikeNoChat\(res\)/.test(ocr) && /P\.gate = false/.test(ocr) && /\.pv-gate|pv-gate/.test(ocr), 'no chat: the page asks first, can go back, can show the text anyway, and forgets the question when the check is left');
  need(/ocrreport=1/.test(mockOcr) && /chat_like/.test(mockOcr), 'mock: a report that is not a chat is there to try the question');
  need(/No message is on the \$\{side\}\./.test(ocr) && !/Every message on the \$\{side\} has a name of its own\.`;\s*\n\s*if \(h2\.note/.test(ocr), 'names: a side that has no message says so (it does not say every message on it has a name)');
  need(/began: \(\) => \{ error = null; lastFiles = null; \}/.test(steps) && /hooks\.began/.test(ocr), 'upload step: the refusal that offered the read is forgotten when the read starts (it was shown above the pictures)');
}

// run alone
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const root = join(dirname(fileURLToPath(import.meta.url)), '..');
  let bad = 0;
  const need = (cond, m) => { if (!cond) { console.error('FAIL', m); bad++; } };
  const read = (f) => readFileSync(join(root, f), 'utf8');
  await ocrChecks({ need, read, root });
  console.log(bad ? `${bad} problem(s)` : 'ok: picture reader checks passed');
  process.exit(bad ? 1 : 0);
}
