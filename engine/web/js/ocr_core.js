// Reading the words in pictures: the rules and the numbers behind the screens.
// No DOM in this file, so the node tests can load it. The screens are in ocr.js, the fake reader for ?mock=1 is in ocr_mock.js.

export const NOTE = 'Felixa reads the words in pictures on this computer. It does not judge faces or photos. Pictures are not kept.';
export const FIRST_TIME = 'Getting the text reader ready, first time only';
export const IMAGE_EXT = ['png', 'jpg', 'jpeg', 'heic', 'heif', 'tif', 'tiff', 'gif', 'bmp', 'webp'];
export const MAX_NAME = 40;

const pl = (n, one, many) => `${Number(n).toLocaleString()} ${n === 1 ? one : (many || `${one}s`)}`;
const int = (v) => (Number.isFinite(Number(v)) && Number(v) > 0 ? Math.floor(Number(v)) : 0);

/* ---------- limits, from options.ocr ---------- */
// There is no limit on the number of pictures, the pages or the size of a picture: the server sends none, and a number is 0 here (no limit). A server from before that change sent 20 files, 60 pages and 25 MB;
// its numbers are used as it sends them, so the page and an old server still agree.
export function limitsFrom(info) {
  const mb = int(info && (info.max_file_mb || info.max_mb));
  return { files: int(info && info.max_files), pages: int(info && info.max_pages), mb, bytes: mb * 1024 * 1024 };
}
export const ready = (info) => !!(info && info.available === true);

export const LANGUAGES_LABEL = 'Languages the picture reader can read';
// The languages the reader knows, as words. The server sends names ("English") and codes ("en"); codes are turned into names here.
export function languageNames(info, locale) {
  const given = Array.isArray(info && info.languages) ? info.languages.filter((c) => typeof c === 'string' && c.trim()) : [];
  const isCode = (c) => /^[a-z]{2,3}(-[A-Za-z0-9]+)?$/.test(c);
  const list = given.length ? given : (Array.isArray(info && info.language_codes) ? info.language_codes.filter((c) => typeof c === 'string') : []);
  let dn = null;
  try { dn = new Intl.DisplayNames(locale || undefined, { type: 'language' }); } catch { dn = null; }
  const out = [];
  for (const c of list) {
    let name = c.trim();
    if (isCode(name)) { try { name = (dn && dn.of(name)) || name; } catch { /* keep the code */ } }
    if (!out.includes(name)) out.push(name.slice(0, 40));
  }
  return out;
}

export function sizeText(bytes) {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  if (n < 1048576) return `${Math.max(1, Math.round(n / 1024))} KB`;
  return `${(n / 1048576).toFixed(n < 10485760 ? 1 : 0)} MB`;
}

/* ---------- what a file is ---------- */
export function extOf(name) {
  const m = /\.([a-z0-9]+)$/i.exec(String(name || ''));
  return m ? m[1].toLowerCase() : '';
}
export const SOUND_EXT = ['mp3', 'm4a', 'm4b', 'wav', 'ogg', 'oga', 'opus', 'aac', 'flac', 'aif', 'aiff', 'caf', 'wma', 'amr', 'mp4', 'm4v', 'mov', 'webm', 'mkv'];
// A voice or sound file (or a video, whose sound can be heard): it goes to Transcribe, not to the chat reader. Decided by the type the browser gives and by the ending of the name; the server judges by the content in any case.
export function isSound(file) {
  const type = String((file && file.type) || '').toLowerCase();
  return type.startsWith('audio/') || type.startsWith('video/') || SOUND_EXT.includes(extOf(file && file.name));
}
// 'image' and 'pdf' can go to the picture reader. 'other' goes to the normal upload, which knows how to say no.
export function kindOf(file) {
  const ext = extOf(file && file.name), type = String((file && file.type) || '').toLowerCase();
  if (ext === 'svg' || type === 'image/svg+xml') return 'other';
  if (type === 'application/pdf' || ext === 'pdf') return 'pdf';
  if (type.startsWith('image/') || IMAGE_EXT.includes(ext)) return 'image';
  return 'other';
}

/* ---------- plain messages for what cannot be added ---------- */
export const ERR = {
  mixed: { title: 'Pictures and files do not mix', text: 'Add pictures only, or one chat file.' },
  many: { title: 'One chat file at a time', text: 'Add one chat file, or several pictures.' },
  pdfAlone: { title: 'A PDF is read on its own', text: 'Remove the pictures first, then add the PDF.' },
  pdfFirst: { title: 'A PDF is read on its own', text: 'Remove the PDF first, then add pictures.' },
};

// What to do with files that were dropped or chosen.
// route: 'upload' (one chat file: the normal upload decides), 'pictures' (add them to the picture list), 'error' (say why not), 'none'.
// activeKind: 'image' or 'pdf' when pictures are already chosen. uploadBytes: the most the normal upload takes.
export function planDrop(files, { activeKind = null, info = null, uploadBytes = 0 } = {}) {
  const list = Array.from(files || []);
  if (!list.length) return { route: 'none' };
  const kinds = list.map(kindOf);
  const imgs = kinds.filter((k) => k === 'image').length;
  const pdfs = kinds.filter((k) => k === 'pdf').length;
  if (activeKind === 'pdf') return { route: 'error', error: ERR.pdfFirst };
  if (!activeKind && list.length === 1 && isSound(list[0]) && !imgs && !pdfs) return { route: 'sound', files: list };
  if (activeKind === 'image') {
    if (imgs !== list.length) return { route: 'error', error: pdfs && !imgs ? ERR.pdfAlone : ERR.mixed };
    return { route: 'pictures', files: list };
  }
  if (!imgs) {
    if (list.length > 1) return { route: 'error', error: ERR.many };
    // a PDF too big for the normal upload, but not too big for the picture reader: read it as pictures
    const lim = limitsFrom(info);
    if (pdfs === 1 && uploadBytes && list[0].size > uploadBytes && ready(info) && (!lim.bytes || list[0].size <= lim.bytes)) return { route: 'pictures', files: list };
    return { route: 'upload', files: list };
  }
  if (imgs !== list.length) return { route: 'error', error: ERR.mixed };
  if (!ready(info)) return { route: 'error', error: ocrError({ code: 'ocr_unavailable', message: info && info.reason }) };
  return { route: 'pictures', files: list };
}

/* ---------- the picture list ---------- */
let seq = 0;
export function makeItem(f) {
  seq += 1;
  return { id: `p${seq}`, file: f, kind: kindOf(f), name: String((f && f.name) || 'picture').slice(0, 200), size: Number(f && f.size) || 0, modified: Number(f && f.lastModified) || 0, thumb: null, view: null, state: 'wait' };
}

// Adds files to the list, in the order they came. Returns the new list and what was left out, with the reason.
export function addItems(items, files, lim) {
  const out = items.slice(), left = [];
  for (const f of files) {
    const name = String((f && f.name) || 'picture');
    const kind = kindOf(f);
    if (kind === 'other') { left.push({ name, why: 'kind' }); continue; }
    if (!(Number(f.size) > 0)) { left.push({ name, why: 'empty' }); continue; }
    if (lim.bytes && f.size > lim.bytes) { left.push({ name, why: 'big' }); continue; }
    if (out.some((x) => x.name === name && x.size === f.size && x.modified === (Number(f.lastModified) || 0))) { left.push({ name, why: 'same' }); continue; }
    if (kind === 'pdf' && out.length) { left.push({ name, why: 'pdf' }); continue; }
    if (out.length && out[0].kind === 'pdf') { left.push({ name, why: 'pdf' }); continue; }
    if (lim.files && out.length >= lim.files) { left.push({ name, why: 'many' }); continue; }
    out.push(makeItem(f));
  }
  return { items: out, left };
}

// One short sentence per reason. A name is only used when one file was left out for that reason.
export function leftOutText(left, lim) {
  const by = {};
  for (const x of left) (by[x.why] = by[x.why] || []).push(x.name);
  const one = (why, single, many) => { const a = by[why]; return a ? (a.length === 1 ? single(a[0]) : many(a.length)) : null; };
  return [
    one('kind', (n) => `${n} is not a picture, so it was left out.`, (c) => `${c} files are not pictures, so they were left out.`),
    lim.mb ? one('big', (n) => `${n} is over ${lim.mb} MB, so it was left out.`, (c) => `${c} files are over ${lim.mb} MB, so they were left out.`)
      : one('big', (n) => `${n} is too big for the memory of this computer, so it was left out.`, (c) => `${c} files are too big for the memory of this computer, so they were left out.`),
    one('empty', (n) => `${n} is empty, so it was left out.`, (c) => `${c} files are empty, so they were left out.`),
    one('same', (n) => `${n} was already added.`, (c) => `${c} files were already added.`),
    one('many', () => `Only ${lim.files} pictures fit. One was left out.`, (c) => `Only ${lim.files} pictures fit. ${c} were left out.`),
    one('pdf', () => 'A PDF is read on its own, so it was left out.', () => 'A PDF is read on its own, so those files were left out.'),
  ].filter(Boolean).join(' ');
}

export function moveItem(items, from, to) {
  if (from === to || from < 0 || to < 0 || from >= items.length || to >= items.length) return items;
  const a = items.slice();
  const [x] = a.splice(from, 1);
  a.splice(to, 0, x);
  return a;
}

// What the foot of the Upload step says while the pictures are on their way. `gate` is true while the page asks "This may not be a chat".
export function footReason(phase, gate = false) {
  if (phase === 'choose') return 'Press "Read the pictures" to continue.';
  if (phase === 'reading') return 'Reading the pictures.';
  if ((phase === 'check' || phase === 'sending') && gate) return 'Go back, or show the text anyway.';
  if (phase === 'check' || phase === 'sending') return 'Check the text, then press "Looks right, continue".';
  return 'Add a chat to continue.';
}

/* ---------- "This may not be a chat" ---------- */
// The server says `summary.chat_like` is false when the pages hold no sign of a conversation: no messages on a left and a right side, no names that come again (a report, a table, columns of text), or one side only
// with the look of a document (long paragraphs, a list, headings) and no sign of a chat app, at any number of messages.
// Only a clear no asks the question. An unsure answer (null, too few messages) or a missing one never does, and the person can always go on.
export const looksLikeNoChat = (res) => !!(res && res.summary && res.summary.chat_like === false);
export const GATE_TITLE = 'This may not be a chat';
export const gateText = (kind) => `Felixa found no left and right messages in ${kind === 'pdf' ? 'these pages' : 'these pictures'}. They may be a document, a list or a table.`;
export const GATE_HELP = 'You can add pictures of the chat itself. Or look at the text anyway.';

/* ---------- the progress words ---------- */
const STAGES = {
  starting: 'Getting started', opening: 'Opening the pictures', rendering: 'Opening the pages', reading: 'Reading the words', recognising: 'Reading the words', recognizing: 'Reading the words',
  layout: 'Putting the messages in order', building: 'Putting the messages in order', finishing: 'Almost done', done: 'Done',
  compiling: FIRST_TIME, preparing: FIRST_TIME, getting_ready: FIRST_TIME, warming_up: FIRST_TIME,
};
export function stageText(stage) {
  const s = String(stage == null ? '' : stage).trim();
  if (!s) return 'Reading the pictures';
  if (/\s/.test(s)) return s.replace(/\.$/, '').slice(0, 120);              // a sentence from the server is shown as it is
  return STAGES[s.toLowerCase()] || 'Reading the pictures';
}
// progress is { stage, message?, done, total }. A plain sentence from the server wins over the words made here.
export function progressText(p) {
  const msg = p && typeof p.message === 'string' ? p.message.trim().replace(/\.$/, '') : '';
  return msg ? msg.slice(0, 120) : stageText(p && p.stage);
}
export function isFirstTime(p) {
  if (p && typeof p.first_time === 'boolean') return p.first_time;           // the server says it (its first stage is "preparing" even when the reader is ready)
  const msg = String((p && p.message) || ''), stage = String((p && p.stage) || '').toLowerCase();
  return /first time/i.test(msg) || /first time/i.test(stage) || ['compiling', 'getting_ready', 'warming_up'].includes(stage);
}

/* ---------- the answer of the reader, as the page edits it ---------- */
export const cleanName = (s) => String(s == null ? '' : s).replace(/\s+/g, ' ').trim().slice(0, MAX_NAME);
export const MAX_TEXT = 4000;                                      // the most characters one message may hold (the server cuts there)
// What is wrong with a name, or null. A name has 1 to 5 words, letters in it and no colon. The server holds names to the same.
export function nameProblem(name) {
  const n = cleanName(name);
  if (!n) return 'empty';
  if (/:/.test(n)) return 'colon';
  if (n.split(' ').length > 5) return 'words';
  if (!/\p{L}/u.test(n)) return 'letters';
  return null;
}
const NAME_WORDS = { colon: 'Please leave the colon (:) out of the names.', words: 'Use up to 5 words for a name.', letters: 'A name needs letters.' };
const okName = (s) => { const raw = String(s == null ? '' : s).trim(); return raw && raw.length <= MAX_NAME && !nameProblem(raw) ? cleanName(raw) : ''; };

// The lines the reader found for a message, as places on a picture: [page, left, top, width, height], all as shares of the picture.
export function cleanBoxes(raw) {
  if (!Array.isArray(raw)) return [];
  const share = (v) => (Number.isFinite(Number(v)) ? Math.min(1, Math.max(0, Number(v))) : null);
  const out = [];
  for (const b of raw.slice(0, 60)) {
    if (!Array.isArray(b) || b.length < 5) continue;
    const page = Math.floor(Number(b[0])), x = share(b[1]), y = share(b[2]), w = share(b[3]), h = share(b[4]);
    if (!(page >= 1) || x === null || y === null || !w || !h) continue;
    out.push({ page, x, y, w, h });
  }
  return out;
}

// A message either follows the name of its side ("Who is on the left?"), or has a name of its own: a third person in a group chat, or a list with names above the messages.
export function newEdit(res) {
  const sug = (res && res.suggested_names) || {};
  const names = { left: okName(sug.left), right: okName(sug.right) };
  const draft = Array.isArray(res && res.draft) ? res.draft : [];
  // A group chat: the messages on the left have the names of two people or more above them. A message on the left with no name (the name was cut off at the top of a picture) is a person too, so its name is asked
  // at the message, not once for the whole left side.
  const group = new Set(draft.filter((d) => d && d.side === 'left' && okName(d.who)).map((d) => okName(d.who).toLowerCase())).size >= 2;
  const msgs = draft.map((d, i) => {
    const text = String((d && d.text) == null ? '' : d.text);
    const side = d && (d.side === 'left' || d.side === 'right') ? d.side : 'unknown';
    const who = okName(d && d.who);
    const named = (!!who && !(side !== 'unknown' && names[side] && who.toLowerCase() === names[side].toLowerCase())) || (group && side === 'left' && !who);
    return {
      key: `k${i}`, n: Number.isFinite(Number(d && d.n)) ? Number(d.n) : i + 1,
      side, side0: side, named, who: named ? who : '', who0: named ? who : '', hadWho: !!who,
      text, orig: text, t: d && d.t != null && d.t !== '' ? String(d.t) : null,
      conf: d && typeof d.confidence === 'number' && Number.isFinite(d.confidence) ? d.confidence : null,
      flag: !!(d && d.check), checked: false,
      page: Number.isFinite(Number(d && d.page)) && Number(d.page) > 0 ? Math.floor(Number(d.page)) : 1,
      boxes: cleanBoxes(d && d.boxes), gone: null, undo: null,
    };
  });
  return { names, names0: { ...names }, msgs };
}
// True when the person has changed something (so going back or leaving should ask first).
export function isDirty(edit) {
  if (!edit) return false;
  if (cleanName(edit.names.left) !== edit.names0.left || cleanName(edit.names.right) !== edit.names0.right) return true;
  return edit.msgs.some((m) => m.gone || m.text !== m.orig || m.side !== m.side0 || m.checked || cleanName(m.who) !== m.who0);
}

export const sideKnown = (m) => m.side === 'left' || m.side === 'right';
// Who wrote a message, as the page will say it: its own name, else the name of its side, else nobody yet.
export function speaker(edit, m) {
  if (m.named) return cleanName(m.who);
  return sideKnown(m) ? cleanName(edit.names[m.side]) : '';
}
// A side needs a name when a message that follows it is kept.
export const needsName = (edit, side) => edit.msgs.some((m) => !m.gone && !m.named && m.side === side);

export const needsCheck = (m) => !m.gone && m.flag && !m.checked;
export const kept = (edit) => edit.msgs.filter((m) => !m.gone);
export function counts(edit) {
  const k = kept(edit);
  return { messages: k.length, toCheck: k.filter(needsCheck).length, unknown: k.filter((m) => !m.named && !sideKnown(m)).length, empty: k.filter((m) => !m.text.trim()).length };
}
// "0 to check" would sound like "checked". Felixa can read a letter wrong and not know it (a small L for a capital I, a lost accent), so with nothing marked the counter says to read every line.
export const READ_EVERY = 'Read every line before you continue.';
export const countText = (c) => (c.toCheck > 0 ? `${pl(c.messages, 'message')}, ${c.toCheck.toLocaleString()} to check` : `${pl(c.messages, 'message')}. ${READ_EVERY}`);
export const checkSaid = (c) => (c.toCheck > 0 ? `${c.toCheck.toLocaleString()} to check.` : READ_EVERY);
export const MARKED_NOTE = 'A message that says "Check this" is one Felixa was not sure about. Other lines can be wrong too.';
export const NOT_MARKED_NOTE = 'No message says "Check this", but Felixa can still get a word wrong.';
// The check step shows the person's own text in full, so that every word can be checked. The Upload step that follows shows a line the hand-off screen sets aside as [message withheld]. The first two sentences say why the text is
// shown here and what happens to those words later; the last one is the second half of the danger sentence of the whole app (wording.js DANGER_NOTE), so the limit is said the same way everywhere.
export const THREAT_NOTE = 'This is the text read from your picture. Words about threats or self-harm are set aside later and not analysed. It works best in English, Polish and Spanish, and it can miss some.';

export function setText(m, text) {
  m.text = String(text);
  if (m.flag) m.checked = true;                                   // a person who changes the words has looked at them
}
export function setSide(m, side) { if (side === 'left' || side === 'right') m.side = side; }
export function setWho(m, name) { m.who = String(name == null ? '' : name); }
export function markRight(m) { m.checked = true; }
export function removeMsg(edit, key) {
  const m = edit.msgs.find((x) => x.key === key);
  if (!m || m.gone) return false;
  m.gone = 'deleted'; m.undo = null;
  return true;
}
export function joinText(a, b) {
  const x = String(a == null ? '' : a).replace(/\s+$/, ''), y = String(b == null ? '' : b).replace(/^\s+/, '');
  return !x ? y : !y ? x : `${x} ${y}`;
}
export function previousKept(edit, key) {
  const i = edit.msgs.findIndex((m) => m.key === key);
  if (i < 1) return null;
  for (let j = i - 1; j >= 0; j--) if (!edit.msgs[j].gone) return edit.msgs[j];
  return null;
}
// The words of this message go to the end of the one before it. The message stays in the list as "merged", so it can come back.
export function mergePrev(edit, key) {
  const m = edit.msgs.find((x) => x.key === key);
  const prev = m && !m.gone ? previousKept(edit, key) : null;
  if (!prev) return null;
  m.undo = { into: prev.key, before: prev.text, after: '', flag: prev.flag, checked: prev.checked, conf: prev.conf };
  const needs = needsCheck(prev) || needsCheck(m);
  prev.text = joinText(prev.text, m.text);
  m.undo.after = prev.text;
  if (needs) { prev.flag = true; prev.checked = false; }
  if (m.conf != null) prev.conf = prev.conf == null ? m.conf : Math.min(prev.conf, m.conf);
  m.gone = 'merged';
  return prev;
}
export function restore(edit, key) {
  const m = edit.msgs.find((x) => x.key === key);
  if (!m || !m.gone) return false;
  if (m.gone === 'merged' && m.undo) {
    const p = edit.msgs.find((x) => x.key === m.undo.into);
    if (p) {
      if (p.text === m.undo.after) p.text = m.undo.before;       // nothing was changed since: put it back exactly
      else { const tail = ` ${m.text.trim()}`; if (m.text.trim() && p.text.endsWith(tail)) p.text = p.text.slice(0, -tail.length); }
      p.flag = m.undo.flag; p.checked = m.undo.checked; p.conf = m.undo.conf;
    }
  }
  m.gone = null; m.undo = null;
  return true;
}
export function swapNames(edit) { const t = edit.names.left; edit.names.left = edit.names.right; edit.names.right = t; }
// Every message of one picture changes sides (for example a screenshot taken on the other phone).
export function swapPage(edit, page) {
  let n = 0;
  for (const m of edit.msgs) if (!m.gone && m.page === page && (m.side === 'left' || m.side === 'right')) { m.side = m.side === 'left' ? 'right' : 'left'; n += 1; }
  return n;
}
// The next message that still says "Check this", after the given one, going round to the start.
export function nextToCheck(edit, afterKey) {
  const list = edit.msgs.filter(needsCheck);
  if (!list.length) return null;
  const at = edit.msgs.findIndex((m) => m.key === afterKey);
  return list.find((m) => edit.msgs.indexOf(m) > at) || list[0];
}
export function groupByPage(msgs) {
  const out = [];
  for (const m of msgs) {
    const g = out[out.length - 1];
    if (g && g.page === m.page) g.msgs.push(m); else out.push({ page: m.page, msgs: [m] });
  }
  return out;
}

// What stops "Looks right, continue". field: 'left' | 'right' | a message key | 'none'. reason says it in full, short says it next to the field.
// A side needs a name only when a message follows it, and every name is held to the rules the server holds it to.
export function validate(edit) {
  const bad = (field, reason, short, part) => ({ ok: false, field, reason, short: short || reason, ...(part ? { part } : {}) });
  const L = cleanName(edit.names.left), R = cleanName(edit.names.right);
  for (const [side, v] of [['left', L], ['right', R]]) {
    if (!v) { if (needsName(edit, side)) return bad(side, `Type who is on the ${side}.`); continue; }
    const p = nameProblem(v);
    if (p) return bad(side, NAME_WORDS[p]);
  }
  if (L && R && L.toLowerCase() === R.toLowerCase()) return bad('right', 'Use two different names.');
  const k = kept(edit);
  if (!k.length) return bad('none', 'There are no messages left. Go back and add the pictures again.');
  for (const m of k) {
    const text = m.text.trim();
    if (!text) return bad(m.key, `Message ${m.n} is empty. Type the words, or delete it.`, 'This message is empty. Type the words, or delete it.');
    if (text.length > MAX_TEXT) return bad(m.key, `Message ${m.n} is too long. Cut it down, or delete it.`, 'This message is too long. Cut it down, or delete it.');
    if (m.named) {
      const p = nameProblem(m.who);
      if (p) return bad(m.key, `Check the name of message ${m.n}.`, p === 'empty' ? 'Type a name for this message.' : NAME_WORDS[p], 'name');
    } else if (!sideKnown(m)) return bad(m.key, `Pick who wrote message ${m.n}.`, 'Pick who wrote this message.');
  }
  return { ok: true };
}
// The body of POST /api/ocr/{id}/confirm. Every message goes back, in order. A deleted one says so. A message that had a name in the draft says its name again, so the name of its side (which the
// person may have changed) is the one that is used.
export function buildConfirm(edit) {
  const L = cleanName(edit.names.left), R = cleanName(edit.names.right);
  const body = {
    messages: edit.msgs.map((m) => {
      if (m.gone) return { n: m.n, side: m.side, text: m.orig, delete: true };
      const out = { n: m.n, side: m.side, text: m.text.trim() };
      if (m.named) out.who = cleanName(m.who);
      else if (m.hadWho && sideKnown(m)) out.who = cleanName(edit.names[m.side]);
      return out;
    }),
  };
  if (L) body.left_name = L;
  if (R) body.right_name = R;
  return body;
}

// The answer of confirm is an ordinary upload, and the server calls the checked text a table (a name ending in .csv, the format "csv"). The page says what it is: text read from pictures.
export function pictureUpload(u) {
  const o = u && typeof u === 'object' ? u : {};
  return { ...o, from_pictures: true, format: 'Text read from pictures', filename: String(o.filename || 'Pictures').replace(/\.csv$/i, '') };
}

/* ---------- words for the screen ---------- */
// An ISO time, "2026-10-12 09:00", or just the time of day ("17:58").
export function timeLabel(t) {
  if (t == null || t === '') return '';
  const s = String(t).trim();
  if (/^\d{1,2}:\d{2}(:\d{2})?$/.test(s)) return s.split(':').slice(0, 2).join(':');
  const d = new Date(/^\d{4}-\d{2}-\d{2}$/.test(s) ? `${s}T00:00` : s.replace(' ', 'T'));
  if (Number.isNaN(d.getTime())) return s.slice(0, 20);
  const withTime = /[T ]\d{1,2}:\d{2}/.test(s);
  return d.toLocaleString(undefined, withTime ? { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' } : { day: 'numeric', month: 'short', year: 'numeric' });
}
export const pageLabel = (kind, n) => `${kind === 'pdf' ? 'Page' : 'Picture'} ${n}`;
export function leadText(res, edit, kind) {
  const sum = (res && res.summary) || {};
  const pages = int(sum.pages) || int(res && res.pages) || 0;
  const n = edit ? kept(edit).length : int(sum.messages);
  const unit = kind === 'pdf' ? 'page' : 'picture';
  return `Felixa read ${pl(n, 'message')}${pages ? ` in ${pl(pages, unit)}` : ''}.`;
}
// Which kind of times the reader found: none, dates and times, times of day only, a mix, or "found" when the server does not say which. null when it is not said at all.
// The server sends summary.times as a word and summary.times_found as a number; a yes or no is understood too.
export function timesKind(res) {
  const sum = (res && res.summary) || {};
  if (['none', 'date_and_time', 'time_of_day', 'mixed'].includes(sum.times)) return sum.times;
  const f = sum.times_found;
  if (f === true || (typeof f === 'number' && f > 0)) return 'found';
  if (f === false || f === 0) return 'none';
  return null;
}
const TIMES_TAG = { date_and_time: 'Dates and times found', found: 'Times found' };             // when something is missing, a sentence says it (noTimesNote), so there is no tag
// Small facts under the heading, each one short. What was removed or is missing gets its own sentence (overlapNote, noTimesNote).
export function factTags(res, kind) {
  const sum = (res && res.summary) || {};
  const out = [];
  const pages = int(sum.pages) || int(res && res.pages);
  if (pages) out.push(pl(pages, kind === 'pdf' ? 'page' : 'picture'));
  const t = TIMES_TAG[timesKind(res)];
  if (t) out.push(t);
  return out;
}
// The truth about times, in one sentence, when it is not "all there".
export function noTimesNote(res) {
  const t = timesKind(res);
  if (t === 'none') return 'No times were found in the pictures. Felixa only knows the order of the messages.';
  if (t === 'time_of_day') return 'The pictures show times but no dates, so Felixa cannot use the times.';
  if (t === 'mixed') return 'Some times have no date, so Felixa cannot use those times.';
  return null;
}
// Plain sentences the reader added about the pictures (for example that two pictures may be in the wrong order).
export function serverNotes(res) {
  const n = res && res.summary && res.summary.notes;
  return Array.isArray(n) ? n.filter((x) => typeof x === 'string' && x.trim()).map((x) => x.trim().slice(0, 200)).slice(0, 3) : [];
}
export function overlapNote(res) {
  const o = int(res && res.summary && res.summary.overlaps_removed);
  return o ? `Some pictures overlapped. Felixa removed ${pl(o, 'repeated line')}.` : null;
}

// Which file a page came from: files is [{name, pages}] in the order the person chose.
export function pageSource(files, page) {
  let start = 1;
  const list = Array.isArray(files) ? files : [];
  for (let i = 0; i < list.length; i++) {
    const p = Math.max(1, int(list[i] && list[i].pages) || 1);
    if (page >= start && page < start + p) return { index: i, pageInFile: page - start + 1, pages: p };
    start += p;
  }
  return null;
}

/* ---------- errors: plain words for the codes of the picture reader ---------- */
// Returns { title, text, action, offer? } for the codes of this feature, else null (errors.js then goes on with the old rules).
export function ocrError(err, ctx = {}) {
  const code = String((err && err.code) || '').toLowerCase();
  const server = err && err.message && err.message !== err.code ? String(err.message) : '';
  const offered = err && (err.offer || (err.data && err.data.offer));
  const offer = offered === 'ocr' ? 'ocr' : undefined;
  if (offered === 'transcribe') return { title: 'This file has sound in it', text: server || 'Felixa can turn speech into text on this computer. Use the Transcribe tab, then check the text.', action: 'upload', offer: 'transcribe' };          // a sound or a video that reached the server
  const lim = limitsFrom({ max_file_mb: ctx.maxPicMb, max_pages: ctx.maxPages, max_files: ctx.maxFiles });
  // the server's words are plain and hold nothing from a picture, and they say what to do; ours are the same idea for when it sends none
  const make = (title, text, extra = {}) => ({ title, text: server || text, action: 'upload', ...extra });
  switch (code) {
    case 'ocr_unavailable': return make('Pictures cannot be read here', 'The text reader is not set up on this computer. Save the chat as a text file, or paste the text.');
    case 'ocr_no_text': return make('No words found', 'Felixa could not find any words in the pictures. Try sharper pictures, or paste the text.');
    case 'ocr_timeout': return make('That took too long', 'Reading the pictures took too long. Try fewer pictures at a time.');
    case 'file_too_big': return make('A picture is too big', lim.mb ? `Each picture can be up to ${lim.mb} MB. Use a smaller one.` : 'This is too big for the memory of this computer. Use fewer or smaller pictures at a time.');
    case 'too_many_pages': return make('Too many pages', lim.pages ? `Felixa reads up to ${lim.pages} pages at a time. Use fewer pictures, or a shorter PDF.` : 'That has more pages than Felixa was asked to read. Use fewer pictures, or a shorter PDF.');
    case 'too_many_files': return make('Too many files', lim.files ? `Read ${lim.files} or fewer at a time.` : 'That is more files than Felixa was asked to read. Read fewer at a time.');
    case 'not_a_picture': return make('A file could not be read', 'Only pictures and PDF files can be read here. Take out the other files.');
    case 'pdf_locked': return make('This PDF is locked', 'Save an unlocked copy, or add pictures of the pages instead.');
    case 'ocr_failed': return make('The text reader stopped', 'Nothing was saved. Please try again.');
    case 'invalid_names': return make('Check the names', 'Write a short name for each person: letters, up to 40 characters, and no colon.');
    case 'same_names': return make('Use two different names', 'The two names must be different.');
    case 'names_needed': return make('Add the names', 'Write who is on the left and who is on the right.');
    case 'sides_needed': return make('Pick a side', 'Some messages have no side yet. Choose left or right for each one, or delete it.');
    case 'nothing_left': return make('No messages are left', 'Keep at least one message.');
    case 'ocr_not_ready': return make('Still reading', 'The pictures are still being read. Please wait a moment.');
    case 'ocr_not_found': return make('The text was forgotten', 'Pictures and text are forgotten after an hour. Please read the pictures again.', { action: 'pictures' });
    case 'is_a_picture': return make('This is a picture', 'Felixa can read the words in pictures on this computer.', offer ? { offer } : {});
    default: break;
  }
  if (offer) return { title: code === 'unreadable' ? 'No chat found in the text' : 'This file is made of pictures', text: server || 'There is no text in it, only pictures. Felixa can read the words in pictures on this computer.', action: 'upload', offer };
  return null;
}
