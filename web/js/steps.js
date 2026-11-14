import { h, mount, clear, nextId, fmtDate, parseDate, plural, clamp, bdi, randomId } from './dom.js';
import { icon } from './icons.js';
import { S, optionOf, labels, banterOf, defaultModel, isCloud, levelInfo } from './state.js';
import { cats, catIcon, routeText, activeCategoryIds, focusMode, focusProblem, NOTHING_PICKED, focusPayload, focusSummary, trackList, tickedTracks, trackHint, trackReview, aiTracksOn } from './categories.js';
import { api, MOCK } from './api.js';
import { describeError } from './errors.js';
import { createPictures, planFiles, ocrReady, pictureUpload } from './ocr.js';
import { callout, announce, toast, clearToast } from './ui.js';
import { MAX_MESSAGES, checkCount } from './apply.js';
import { modesOf, modeText, modeLabel, modeKey, modeReads, AI_CAP, modeSeconds, modeCost, trackPass, tracksModelOf, recommend, dollars, approx, cap, isPartial, diffResults, diffTracks, changeFrom, progressPercent, settled } from './live.js';
import { runFigures } from './live_estimate.js';
import { IS_FOLDER, VOICE_OFFER, droppedFolder } from './kinds.js';
import { widest, viewAt, levelOf } from './lens.js';
import { idsOf, dropJob, clearRun, noteHeld, adoptUpload, keepOnly, adoptRead, releaseRead } from './forget.js';
import { teachTick, teachPayload } from './teach_check.js';
import { beginRun, liveRun, madeWithOf, sigOf } from './kept.js';
import { confirmReplace } from './nav_run.js';
import { trackExtras } from './settings.js';
import { minPayload, minProblem, chosenTracksModel, tracksModelPayload, tracksChoiceLine, clearTracksModel, noteRun, incognitoOnReview } from './settings_core.js';
import { TICK_CLAUDE, TICK_ANTHROPIC, TICK_OPENAI, DANGER_NOTE, NO_CATEGORY_REVIEW, LEAVE_NOTE, ONE_FILE_NOTE, FOCUS_HINT_RULES, FOCUS_HINT_AI, cloudRunNote, cloudEngineSub, INCOGNITO_LEAD, INCOGNITO_NOTE, TRANSCRIBE_NOTE, TRANSCRIBE_ROUGH, READING_NOTE, READING_LONG, READING_STOPPED, SOUND_NOT_READY } from './wording.js';

export const STEP_META = {
  workplace: { label: 'Workplace', icon: 'landmark', title: 'Workplace', lead: '' },
  home: { label: 'Home', icon: 'heart', title: 'Home', lead: '' },
  patterns: { label: 'Pre-toxic Patterns', icon: 'layers', title: 'Pre-toxic Patterns', lead: '' },
  pattern: { label: 'Pattern', icon: 'layers', title: 'Pattern', lead: '' },
  escalation: { label: 'Escalation', icon: 'flame', title: 'Escalation', lead: '' },
  empathy: { label: 'Empathy', icon: 'heart', title: 'Empathy', lead: '' },
  conflict: { label: 'Conflict', icon: 'fork', title: 'Conflict', lead: '' },
  predictions: { label: 'Predictions', icon: 'trend', title: 'Predictions', lead: '' },
  safety: { label: 'High Risk', icon: 'shield', title: 'High Risk', lead: '' },
  upload: { label: 'Upload', icon: 'upload', title: 'Add your chat', lead: 'Upload a file or paste the text. It is read on this computer.' },
  timeframe: { label: 'Time frame', icon: 'clock', title: 'Pick the time frame', lead: 'Choose which dates of the chat Felixa should read.' },
  volume: { label: 'Volume', icon: 'layers', title: 'How many messages?', lead: 'Choose how many messages Felixa reads. A small number is quick, which is handy for testing.' },
  sensitivity: { label: 'Sensitivity', icon: 'sliders', title: 'Choose sensitivity level.', lead: 'Felixa is always careful. Pick how much it shows.' },
  engine: { label: 'Engine', icon: 'cpu', title: 'Pick an engine', lead: '' },
  context: { label: 'Context', icon: 'compass', title: 'Context', lead: 'The context changes what is listed first. It also sets how much banter Felixa lets pass when it reads escalation.' },
  focus: { label: 'Focus', icon: 'target', title: 'What would you like to find out?', lead: 'Pick the questions you care about, or leave them all on.' },
  review: { label: 'Review & run', icon: 'play', title: 'Check and run', lead: 'Look over your choices. Nothing is read until you press Run.' },
  results: { label: 'Results', icon: 'eye', title: 'Results', lead: '' },
};
export const ORDER = ['upload', 'context', 'focus', 'engine', 'review', 'results'];          // Engine comes after every other choice, so its time and price are worked out from them

// Time frame and Volume are no steps of their own: they sit on the Upload page, under the chat, as two cards. An address or a button that names them opens that page at that card.
export const SECTIONS = ['timeframe', 'volume'];

/* ---------- shared builders ---------- */
function card({ type = 'radio', name, value, checked, disabled, ico, title, text, extra, onChange }) {
  const input = h('input', { type, name, value, checked, disabled, on: { change: onChange } });
  return h('label', { class: 'choice' }, input,
    h('div', { class: 'choice-body' },
      h('div', { class: 'choice-top' },
        ico ? h('span', { class: 'choice-ico' }, icon(ico)) : null,
        h('span', { class: 'choice-title' }, title),
        h('span', { class: 'choice-tick' }, icon('check'))),
      text ? h('p', { class: 'choice-text' }, text) : null,
      extra || null));
}
function seg(name, label, items, current, onPick) {
  return h('div', { class: 'seg', role: 'radiogroup', 'aria-label': label },
    items.map((it) => h('label', null,
      h('input', { type: 'radio', name, value: String(it.value), checked: String(it.value) === String(current), on: { change: () => onPick(it.value) } }),
      h('span', null, it.label))));
}
const fieldId = () => nextId('f');

/* ---------- 1 Upload ---------- */
const READING = { n: 0 };                                          // chats being read now, across every draw of this step (a second draw must not start a second read)
// Incognito sits on the Upload page and covers everything that is added there. It is on at first and can be switched off.
// Drawn as the row of Community Health: a bordered row with a native checkbox, the bold word and a lead, and a muted note under it that the checkbox is described by.
function incognitoBox() {
  const iid = fieldId(), nid = fieldId();
  return h('div', { class: 'incognito-box' },
    h('label', { class: 'incognito-pill', for: iid, title: `Incognito: ${INCOGNITO_LEAD}` }, h('input', { type: 'checkbox', id: iid, 'aria-label': 'Incognito', 'aria-describedby': nid, checked: S.incognito !== false, on: { change: (ev) => { S.incognito = ev.target.checked; } } }), icon('eyeoff'), h('b', null, 'Incognito')),
    h('p', { class: 'sr-only incognito-note', id: nid }, `${INCOGNITO_LEAD} ${INCOGNITO_NOTE}`));          // the words are folded: a tip on the pill, and read out by a screen reader
}

// How a chat file is read: the page picks an id for the reading, asks the server now and then how far it is ("Reading page 120 of 3,000.") and can stop it. There is no limit on the size or the time. The reading of the file in a
// moment is `read`: { id, ctl (to cancel the request), t0 }. Its words and bar are updated in place (the whole step is not drawn again, so a button keeps its focus).
const READ_POLL_MS = 1000;
const STOP_SHOWN_MS = 1500;                                        // a reading that takes less than this has no Stop button: it would only flash
const LONG_MS = 6000;                                              // after this long the page says that a long file can take a few minutes

const DEMO_CHATS = [
  ['sample', 'Try the sample chat', 'sparkle', 'A made-up work chat.', 'Loading the sample chat'],
  ['sentinel', 'Try the demo chat of 20 people', 'users', 'A made-up chat of a cybersecurity firm. It has conflict, escalation and care in it.', 'Loading the demo chat'],
  ['hate', 'Try the violence and hate demo', 'flag', 'A made-up guild chat with threats and hateful claims, and some lookalikes that are not hate. High Risk reads it with the AI.', 'Loading the violence and hate demo'],
  ['gaming', 'Try the toxic gaming chat', 'flag', 'A made-up gaming guild chat with insults, pressure and threats. High Risk holds matches and shows black flags.', 'Loading the gaming chat demo'],
  ['black_flags', 'Try the black flags demo', 'flag', 'A made-up chat of a closed group, with pressure, secrecy and threats. A message with a threat is set aside.', 'Loading the black flags demo'],
];
export function viewUpload(ctx) {
  const maxMb = Number(S.options?.limits?.max_upload_mb) > 0 ? Number(S.options.limits.max_upload_mb) : 0;          // 0: the server names no limit (a server from before that change named 10 MB, and its number is used)
  const root = h('div', { class: 'panel-body-in', style: { display: 'grid', gap: '24px' } });
  let tab = 'file';
  let prefill = '', prefillName = '', voiceNote = null;       // Transcribe: the text of a voice file waits in the paste box until the person checks it; the name box is put back the same way when a reading is stopped
  let busy = false;
  let read = null;                      // the chat file, text or voice file that is being read now (see READ_POLL_MS)
  let readNodes = null;                 // its words, bar and Stop button on the page now
  let error = null;
  let lastFiles = null;                 // the file the server said is only pictures, kept so "Read the pictures on this computer" can use it
  // Pictures of a chat are chosen, read and checked inside this step (js/ocr.js). The checked text then comes back as a normal upload.
  const pics = createPictures(ctx, { root, redraw: () => draw(), onFiles: (list) => onFiles(list), began: () => { error = null; lastFiles = null; }, onUploaded: (u) => ingest(() => Promise.resolve(pictureUpload(u)), 'Reading the text', { made: true }) });       // began: the refusal of the normal upload is old news once its pictures are being read

  // One chat file is read at a time. The drop box, the paste button and the sample button stay live while a file is read, and a second file that started now would leave an upload on the server that nobody
  // can delete (the page keeps one). So a new file is not taken until the first answer is in. An upload that already exists (the picture reader made it) is always taken: it is one more answer, and the
  // page keeps only the last one. After each answer every other upload this page was given is let go of (forget.js, keepOnly).
  async function ingest(fn, label, { made = false, long = false, onStop = null } = {}) {
    if (READING.n && !made) { toast(ONE_FILE_NOTE, true); announce(ONE_FILE_NOTE); return; }
    READING.n++;
    const mine = long ? beginRead() : null;
    let kept = true;                                                   // false: the person did not want the new chat to replace the results (below)
    try {
      busy = label; error = null; draw();
      const u = await fn(mine ? { id: mine.id, signal: mine.ctl.signal } : {});
      adoptUpload(idsOf().upload); adoptUpload(u.upload_id);            // the chat that is there now goes with any other one: only the new answer is kept
      if (S.upload && !(await confirmReplace())) { kept = false; keepOnly(idsOf().upload); throw Object.assign(new Error('kept'), { code: 'kept' }); }          // a chat is there and has results (or a run): the new one replaces them only when the person says so
      const run = idsOf().job;                                          // read now: the page may have changed while the file was read
      if (run) dropJob(run);                                            // the results of the chat that was there before go too
      clearRun();
      S.upload = u; S.lost = false;
      S.timeframe = { mode: 'all', days: 30, from: '', to: '' };
      S.volume = { mode: 'all', n: 50 };
      S.visited.add('upload');
      keepOnly(idsOf().upload);                                         // after the new upload is the one that is kept
      announce(`${plural(u.messages, 'message')} found in ${u.filename}.`);
    } catch (e) {
      if (e && e.code === 'kept') { /* the old chat and its results stay */ } else if (e && e.code === 'cancelled') { if (onStop) onStop(); toast(READING_STOPPED); announce(READING_STOPPED); } else error = describeError(e, { maxMb });          // (a text that was pasted is put back in the box)
    } finally { READING.n--; endRead(mine); }
    busy = false; draw(); ctx.sync();
    if (!kept) return;
    const hd = root.querySelector('[data-found]') || root.querySelector('.callout.error, .callout-error');
    if (hd) hd.focus({ preventScroll: true });
  }
  // The reading of one chat file, text or voice file: an id for the server, a way to stop it, and a timer that asks how far it is.
  function beginRead() {
    const rd = { id: randomId(), ctl: new AbortController(), t0: Date.now(), done: false, stopped: false };
    read = rd; adoptRead(rd.id); watchRead(rd);
    return rd;
  }
  function endRead(rd) {
    if (!rd) return;
    rd.done = true; releaseRead(rd.id);
    if (read === rd) { read = null; readNodes = null; }
  }
  // Stop: the request is cancelled here, and the server is told (it also notices the closed request) so the reading ends at its next step. Nothing was added, and the file can be chosen again.
  function stopRead() {
    const rd = read;
    if (!rd || rd.stopped) return;
    rd.stopped = true;
    api.stopReading(rd.id).catch(() => {});
    rd.ctl.abort();
  }
  async function watchRead(rd) {
    while (!rd.done) {
      await new Promise((r) => setTimeout(r, READ_POLL_MS));
      if (rd.done) return;
      try { const st = await api.readingState(rd.id); if (!rd.done) paintRead(rd, st && st.progress); } catch { /* not there yet, or not asked here (mock): the page keeps its own words */ }
    }
  }
  function paintRead(rd, p) {
    const n = readNodes;
    if (!n || read !== rd) return;
    const msg = p && typeof p.message === 'string' && p.message.trim() ? p.message.trim() : '';
    if (msg && n.note.textContent !== msg) n.note.textContent = msg;
    const pct = p && Number.isFinite(Number(p.percent)) && p.percent !== null ? Math.max(0, Math.min(100, Number(p.percent))) : null;
    n.bar.hidden = pct === null;
    if (pct !== null) { n.fill.style.width = `${pct}%`; n.bar.setAttribute('aria-valuenow', String(Math.round(pct))); }
  }
  // The box shown while a file is read: what it is doing, a bar when the server knows how far it is, and Stop.
  function busyBox() {
    const rd = read;
    if (!rd) return h('div', { class: 'callout', role: 'status' }, h('span', { class: 'spinner-inline', style: { color: 'var(--accent)', marginTop: '2px' } }), h('div', null, h('b', null, busy), h('p', { class: 'muted small' }, 'Reading on this computer. This only takes a moment.')));
    const note = h('p', { class: 'muted small', 'data-read-note': '1' }, READING_NOTE);
    const long = h('p', { class: 'muted small', 'data-read-long': '1', hidden: true }, READING_LONG);
    const fill = h('div');
    const bar = h('div', { class: 'bar slim', role: 'progressbar', 'aria-label': 'Reading progress', 'aria-valuemin': '0', 'aria-valuemax': '100', hidden: true }, fill);
    const stop = h('button', { class: 'btn btn-sm', type: 'button', 'data-read-stop': '1', hidden: true, on: { click: stopRead } }, 'Stop');
    readNodes = { note, long, bar, fill, stop };
    const late = Math.max(0, STOP_SHOWN_MS - (Date.now() - rd.t0)), tooLong = Math.max(0, LONG_MS - (Date.now() - rd.t0));
    setTimeout(() => { if (read === rd && readNodes) readNodes.stop.hidden = false; }, late);
    setTimeout(() => { if (read === rd && readNodes) readNodes.long.hidden = false; }, tooLong);
    return h('div', { class: 'callout', role: 'status' }, h('span', { class: 'spinner-inline', style: { color: 'var(--accent)', marginTop: '2px' } }),
      h('div', { style: { display: 'grid', gap: '6px', flex: '1' } }, h('b', null, busy), note, bar, long, h('div', null, stop)));
  }
  // One chat file goes to the normal upload. Pictures, or a PDF the server says is only pictures, go to the picture reader (see ocr.js).
  const onFiles = (list) => {
    const files = [...(list || [])];
    if (!files.length) return;
    if (READING.n) { toast(ONE_FILE_NOTE, true); announce(ONE_FILE_NOTE); return; }          // pictures too: one thing is read at a time
    const plan = planFiles(files, maxMb);
    if (plan.route === 'error') { if (pics.active()) pics.warn(plan.error); else { error = plan.error; draw(); } return; }
    if (plan.route === 'sound') { transcribeFile(plan.files[0]); return; }          // a voice file, a sound or a video: Transcribe turns the speech into text (any length)
    if (plan.route === 'pictures') {
      error = null; lastFiles = null;
      const r = pics.add(plan.files);
      if (!r.added && !pics.active()) { error = { title: 'Nothing was added', text: r.notice || 'Those files could not be added.' }; draw(); }
      return;
    }
    const file = plan.files[0];
    lastFiles = [file];
    if (maxMb && file.size > maxMb * 1024 * 1024) { error = describeError({ code: 'too_large' }, { maxMb }); draw(); return; }          // only when a limit was set on purpose
    ingest((r) => api.uploadFile(file, r), `Reading ${file.name}`, { long: true });
  };

  // A folder was dropped: the browser gives it as a file that cannot be read. Felixa says what it is and what to do (walking the folder is a later step).
  function onFolder() {
    if (READING.n) { toast(ONE_FILE_NOTE, true); announce(ONE_FILE_NOTE); return; }
    const e = { title: 'This is a folder', text: IS_FOLDER };
    if (pics.active()) pics.warn(e); else { error = e; lastFiles = null; draw(); }
  }

  function dropzone() {
    const withPictures = ocrReady();
    const input = h('input', { type: 'file', hidden: true, multiple: true, on: { change: () => { const f = [...input.files]; input.value = ''; onFiles(f); } } });          // no `accept`: every file can be chosen, and Felixa says what it is if it cannot read it
    const choose = () => { if (READING.n) { toast(ONE_FILE_NOTE, true); announce(ONE_FILE_NOTE); } else input.click(); };       // no new file dialog while one is read
    const zone = h('div', {
      class: 'dropzone', role: 'button', tabindex: '0', 'aria-disabled': READING.n ? 'true' : null,
      'aria-label': withPictures ? 'Choose a chat file or pictures of the chat, or drop them here' : 'Choose a chat file, or drop one here',
      on: {
        click: choose,
        keydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(); } },
        dragover: (e) => { e.preventDefault(); zone.classList.add('over'); },
        dragleave: () => zone.classList.remove('over'),
        drop: (e) => { e.preventDefault(); zone.classList.remove('over'); if (droppedFolder(e.dataTransfer)) { onFolder(); return; } onFiles([...e.dataTransfer.files]); },
      },
    },
      h('span', { class: 'big-ico' }, icon('upload')),
      h('b', null, withPictures ? 'Drop a file or pictures of the text' : 'Drop a file here, or choose one'),
      h('span', { class: 'muted small' }, `${withPictures ? 'Or click to choose. ' : ''}${maxMb ? `Up to ${maxMb} MB. ` : ''}Nothing leaves this computer unless you pick a cloud engine and tick the box.`),
      input);
    return zone;
  }
  // A sound or a video that reached the server (an odd name, or more than one file) and this computer can transcribe: the same button as for pictures, for the file that was refused.
  function voiceOffer(err) {
    if (!err || err.offer !== 'transcribe' || !lastFiles || !lastFiles.length) return null;
    const file = lastFiles[0];
    return h('div', { class: 'actions' }, h('button', { class: 'btn btn-primary', type: 'button', 'data-voice-offer': '', on: { click: () => transcribeFile(file) } }, icon('upload'), VOICE_OFFER));
  }
  // Transcribe: a voice file becomes text on this computer (transcribe.py). The text is put in the paste box; the analysis is the same as for any pasted chat.
  async function transcribeFile(file) {
    if (READING.n) { toast(ONE_FILE_NOTE, true); announce(ONE_FILE_NOTE); return; }
    const t = S.options?.transcribe || {};
    if (S.options?.transcribe && !t.available) { error = { title: 'This is a sound file', text: `${SOUND_NOT_READY} ${t.reason || ''}`.trim() }; draw(); return; }          // a sound file, and this computer cannot turn speech into text yet
    READING.n++;
    const mine = beginRead();
    try {
      busy = `Turning ${file.name} into text`; error = null; draw();
      const r = await api.transcribe(file, { id: mine.id, signal: mine.ctl.signal });
      prefill = r.text || ''; voiceNote = r.rough ? TRANSCRIBE_ROUGH : null; tab = 'paste';
      if (!prefill.trim()) error = { title: 'No words were found', text: 'Felixa could not hear any speech in that file. Try a clearer recording.' };
      else announce('The voice file is now text. Please check it.');
    } catch (e) {
      if (e && e.code === 'cancelled') { toast(READING_STOPPED); announce(READING_STOPPED); } else error = describeError(e, { maxMb });
    } finally { READING.n--; endRead(mine); }
    busy = false; draw();
  }
  function voicePanel() {
    const t = S.options?.transcribe || {};
    const input = h('input', { type: 'file', hidden: true, accept: 'audio/*,.mp3,.m4a,.wav,.ogg,.oga,.opus,.aac,.flac,.aif,.aiff,.caf,.wma', on: { change: () => { const f = input.files[0]; input.value = ''; if (f) transcribeFile(f); } } });
    return h('div', { class: 'field' },
      h('p', null, TRANSCRIBE_NOTE),
      t.available ? h('div', null, h('button', { class: 'btn btn-primary', type: 'button', disabled: !!busy, on: { click: () => input.click() } }, icon('upload'), 'Choose a voice file'), input,
        h('p', { class: 'hint' }, 'mp3, m4a, wav, ogg or flac, of any length. ' + (t.english && !t.other ? 'English only.' : t.other && !t.english ? 'Other languages are read roughly.' : 'English is read best.')))
        : callout('warn', 'Transcribe is not ready', h('p', null, t.reason || 'This computer cannot turn voice into text yet.')));
  }
  function pasteBox() {
    const id = fieldId(), nid = fieldId();
    const ta = h('textarea', { class: 'input', id, placeholder: 'Maya: Can you send the draft by Wednesday?\nJonas: I will see.', spellcheck: 'false' });
    const nameIn = h('input', { class: 'input', id: nid, type: 'text', maxlength: '80', placeholder: 'Pasted text', autocomplete: 'off', spellcheck: 'false', 'data-paste-name': '1' });
    if (prefill) { ta.value = prefill; prefill = ''; }
    if (prefillName) { nameIn.value = prefillName; prefillName = ''; }
    const read = () => { if (ta.value.trim()) { const text = ta.value, name = nameIn.value.trim(); ingest((r) => api.uploadText(text, r, name), 'Reading the text', { long: true, onStop: () => { prefill = text; prefillName = name; } }); } else ta.focus(); };
    return h('div', { class: 'field' },
      h('label', { for: id }, 'Paste the chat'),
      ta,
      voiceNote ? h('p', { class: 'hint' }, voiceNote) : null,
      h('p', { class: 'hint' }, 'Put one message on each line, like "Name: message". A date and time in front is fine, like "2026-11-06 18:00 | Name: message". Text from WhatsApp, Slack or Teams works too.'),
      h('div', { class: 'field paste-name' }, h('label', { for: nid }, 'Name this chat (optional)'), nameIn),
      h('div', null, h('button', { class: 'btn btn-primary', type: 'button', on: { click: read } }, 'Read this text')));
  }
  function ignoredNote(u) {
    const m = u.ignored?.media || 0, s = u.ignored?.system || 0;
    if (!m && !s) return null;
    return callout('info', 'Pictures, calls and system lines were left out',
      h('p', null, `Felixa ignored ${(m + s).toLocaleString()} media and system lines (${m.toLocaleString()} media, ${s.toLocaleString()} system). Examples are "image omitted", calls and "this message was edited".`),
      h('p', { class: 'small muted' }, 'Message numbers count only the messages that were kept.'));
  }
  const tile = (ico, k, v, extra) => h('div', { class: 'found-tile' }, h('span', { class: 'ico' }, icon(ico)), h('span', { class: 'txt' }, h('span', { class: 'k' }, k), h('span', { class: 'v' }, v)), extra || null);
  function loaded(u) {
    return h('div', { style: { display: 'grid', gap: '12px' } },
      h('h2', { class: 'sr-only', tabindex: '-1', 'data-found': '1' }, 'Here is what we found'),
      h('div', { class: 'found-row' },
        tile('file', 'File', u.filename, h('button', { class: 'btn btn-ghost btn-icon edit-file', type: 'button', 'aria-label': 'Edit', title: 'Edit: use a different file', on: { click: async () => { if (await ctx.useDifferentChat()) draw(); } } }, icon('edit'))),          // it asks first when there are results to lose, so the page is drawn again only when the person said yes
        incognitoBox()),
      h('div', { class: 'found-tiles' },
        tile('layers', 'Format', u.format),
        tile('message', 'Messages', u.messages.toLocaleString()),
        tile('clock', 'Dates', u.has_times ? `${fmtDate(u.first_at, false)} to ${fmtDate(u.last_at, false)}` : 'No usable dates')),
      ctx.belowDrop || null,
      h('ul', { class: 'who-list', 'aria-label': `People in this chat (${u.participants.length})` }, [...u.participants.slice(0, 12).map((p) => h('li', { class: 'who-pill' }, bdi(p.name), h('b', null, plural(p.messages, 'msg', 'msgs')))), u.participants.length > 12 ? h('li', { class: 'who-pill more' }, `and ${(u.participants.length - 12).toLocaleString()} more people`) : null]),          // a comments section can have hundreds of people: the first twelve are named
      ignoredNote(u),
      u.from_pictures ? pics.fromNote() : null,
      u.warnings?.length ? callout('warn', 'Please note', ...u.warnings.map((w) => h('p', null, w))) : null);
  }

  function draw() {
    const u = S.upload;
    const kids = [];
    // (No note about a reload and no welcome banner on this page: the strip under the header already says that nothing is kept; owner request 2026-11-09.)
    if (busy) kids.push(busyBox());
    if (error) {
      const box = callout('error', error.title, h('p', null, error.text), pics.offerExtra(error, lastFiles) || voiceOffer(error));
      box.setAttribute('tabindex', '-1');                       // so the focus can go to the error, and to the button that offers to read the pictures
      kids.push(box);
    }
    if (!u && pics.active()) {
      kids.push(pics.node);
    } else if (!u) {
      const tabs = h('div', { class: 'tabs', role: 'tablist', 'aria-label': 'How to add the chat' },
        ['file', 'paste', ...(S.options?.transcribe ? ['voice'] : [])].map((t) => h('button', {
          class: 'tab', role: 'tab', type: 'button', id: `tab-${t}`, 'aria-selected': String(tab === t), 'aria-controls': 'upload-panel',
          on: { click: () => { tab = t; draw(); }, keydown: (e) => { if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { const all = ['file', 'paste', ...(S.options?.transcribe ? ['voice'] : [])]; tab = all[(all.indexOf(tab) + (e.key === 'ArrowRight' ? 1 : all.length - 1)) % all.length]; draw(); root.querySelector(`#tab-${tab}`).focus(); } } },
        }, t === 'file' ? 'Upload a file' : t === 'paste' ? 'Paste text' : 'Transcribe')));
      kids.push(tabs,
        h('div', { id: 'upload-panel', role: 'tabpanel', 'aria-labelledby': `tab-${tab}` }, tab === 'file' ? [dropzone(), pics.dropNote()] : tab === 'voice' ? voicePanel() : pasteBox()),
        ctx.belowDrop || null,
        incognitoBox(),
        MOCK ? h('div', { class: 'or-row' }, 'or') : null,          // the demo chats are not offered here: the built-in demo results and the Chats folder of the demo organization stand for them (the page tests, on the fake backend, still use these buttons)
        MOCK ? h('div', { class: 'demo-pills', role: 'group', 'aria-label': 'Demo chats' },
          ...DEMO_CHATS.map(([key, label, icoName, hint, loading]) => h('button', { class: 'btn', type: 'button', disabled: !!busy, 'data-demo': key === 'sample' ? null : key, title: hint, 'aria-describedby': `demo-hint-${key}`, on: { click: () => ingest(() => api.demo(key === 'sample' ? undefined : key), loading) } }, icon(icoName), label, h('span', { class: 'sr-only', id: `demo-hint-${key}` }, `. ${hint}`)))) : null);          // the hint is read with the button (the black flags one says that the chat has threats in it) and shows on hover
    } else {
      kids.push(loaded(u));
    }
    mount(root, kids);
    if (!u && pics.active()) pics.draw();
  }
  draw();
  if (S.pendingDemo != null) { const k = S.pendingDemo; S.pendingDemo = null; const d = DEMO_CHATS.find((x) => x[0] === k); if (d) setTimeout(() => ingest(() => api.demo(k === 'sample' ? undefined : k), d[4]), 0); }          // a demo chat from the Chats folder of the demo organization
  if (S.pendingFile) { const f = S.pendingFile; S.pendingFile = null; setTimeout(() => onFiles([f]), 0); }          // a saved chat from the Workplace folder: it is read like a file that was just added
  return { body: root, lead: pics.lead(), canNext: () => (S.upload ? { ok: true } : { ok: false, reason: pics.reason() }) };
}
const stat = (k, v, size) => h('div', { class: 'stat' }, h('div', { class: 'k' }, k), h('div', { class: `v ${size || ''}` }, v));

/* ---------- time helpers ---------- */
function span() {
  const u = S.upload;
  const a = parseDate(u?.first_at), b = parseDate(u?.last_at);
  return a && b && b > a ? { a, b, ms: b - a } : null;
}
function windowFrac() {
  const sp = span(), t = S.timeframe;
  if (!sp || t.mode === 'all') return [0, 1];
  if (t.mode === 'last_days') return [clamp((sp.b - t.days * 864e5 - sp.a) / sp.ms, 0, 1), 1];
  const f = parseDate(t.from + 'T00:00'), to = parseDate(t.to + 'T23:59');
  if (!f || !to) return [0, 1];
  return [clamp((f - sp.a) / sp.ms, 0, 1), clamp((to - sp.a) / sp.ms, 0, 1)];
}
export function estimateInScope() {
  const u = S.upload;
  if (!u) return 0;
  const [a, b] = windowFrac();
  const bars = u.histogram;
  if (bars?.length) {
    const n = bars.length; let sum = 0;
    bars.forEach((c, i) => { sum += c * Math.max(0, Math.min(b, (i + 1) / n) - Math.max(a, i / n)) * n; });
    return Math.round(sum);
  }
  return Math.round(u.messages * Math.max(0, b - a));
}
export function estimateRead() {
  const scope = estimateInScope(), v = S.volume;
  return v.mode === 'all' ? scope : Math.min(scope, v.n);
}
// The time and the price of one run of an engine (its key), one depth of it (a mode of the options) and a model, for n messages that will be read: what the depth says (the server gives seconds per 100 messages and the
// price at a few points), plus the Tracks pass when a track is ticked on the Focus step and the engine is an AI engine (live.js, trackPass: the server's own numbers). With no track ticked, with Word rules, or from a
// server that sends no numbers for the pass, nothing is added, so the figures are the depth's own. null for what is not known.
function figures(key, m, model, n) {
  const ticked = tickedTracks();
  return runFigures(S.options?.engine_modes, { key, mode: m, model, n, ticked: ticked.length, empathy: ticked.includes('empathy'), chosen: key === S.engine.key ? chosenTracksModel() : undefined, none: focusMode() === 'none' });
}
// Seconds the AI is expected to need for the messages that will be read (Screening or In-depth, with the Tracks pass when tracks are ticked).
// null with Word rules (no AI), or when the server gave no number.
export function engineEstimate(key = S.engine.key, mode = S.engine.mode) {
  if (key === 'rules') return null;
  const ms = modesOf(optionOf(S.options.engines, key));
  return figures(key, ms.find((m) => m.key === mode) || ms[0], key === S.engine.key ? S.engine.model : undefined, estimateRead()).sec;
}
// The AI reads every message that has something to read (greetings, thanks and very short replies are skipped), up to 2,000 in one run. Only the server knows how many messages of this chat have
// something to read, so a chat with more messages than that is checked with POST /api/estimate (once for each choice of messages) before the page says anything. Without an answer (an older server) the plain count is used.
// redraw runs when the answer is here. Returns null with Word rules (no AI), when the AI reads everything, and while the answer is on its way.
const LIMITS = new Map();                                          // what was asked -> the server's ai_limit, or false (no answer), or 'asking'
function limitBody() {
  const p = payload(), e = p.engine;
  // Only what the limit depends on: the chat, the time frame, the volume and the engine. The ticked tracks are not in it. The answer's ai_limit does not depend on them (the Tracks pass shares the cap of the run), the page works the time and the price
  // of the pass out itself (figures), and a server from before the Tracks pass refuses a field it does not know (422), which would quietly turn the server's notice into the plain one and add a notice that was not there.
  return { upload_id: p.upload_id, timeframe: p.timeframe, volume: p.volume, engine: e.key === 'rules' ? { key: 'rules' } : { key: e.key, ...(e.model ? { model: e.model } : {}) } };
}
export function aiLimit(redraw) {
  const key = S.engine.key;
  if (key === 'rules' || !S.upload) return null;
  const base = Number(S.options.limits?.max_ai_messages) > 0 ? Number(S.options.limits.max_ai_messages) : AI_CAP;      // the server's own limit, when it says it
  const ms = modesOf(optionOf(S.options.engines, key)), max = ms.length ? modeReads(ms.find((m) => m.key === S.engine.mode) || ms[0], base) : base, read = estimateRead();
  if (read <= max) return null;                                     // however many have something to read, they are not more than the AI reads
  const body = limitBody(), sig = JSON.stringify(body), seen = LIMITS.get(sig);
  if (seen === undefined) {
    LIMITS.set(sig, 'asking');
    api.estimate(body).then((r) => LIMITS.set(sig, r && r.ai_limit && typeof r.ai_limit === 'object' ? r.ai_limit : false)).catch(() => LIMITS.set(sig, false)).then(() => { if (redraw) redraw(); });
    return null;
  }
  if (seen === 'asking') return null;
  if (seen === false) return { cap: max, read, text: '', suggest: { mode: 'last', n: max } };           // no answer: the plain count
  const over = Number(seen.over) || 0, top = Number(seen.max_messages) > 0 ? Number(seen.max_messages) : max, sv = seen.suggest && seen.suggest.volume;
  return over > 0 ? { cap: top, read: Number(seen.substantive) || read, text: String(seen.text || ''), suggest: sv && sv.mode && sv.n ? { mode: sv.mode, n: sv.n } : { mode: 'last', n: top } } : null;
}
// The plain notice, with one button that takes the suggestion (the latest 2,000). onUse runs after the volume was changed.
function capNotice(lim, onUse) {
  const n = lim.suggest.n.toLocaleString();
  return callout('warn', 'This chat is longer than the AI reads at once',
    h('p', null, lim.text || `The AI reads up to ${lim.cap.toLocaleString()} messages per run. Your chat has ${lim.read.toLocaleString()} to read. Felixa suggests the latest ${n}.`),
    h('div', { class: 'actions' }, h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => { S.volume = { mode: lim.suggest.mode, n: lim.suggest.n }; onUse(); announce(`Now reading the latest ${n} messages.`); } } }, icon('clock'), `Use the latest ${n}`)));
}

/* ---------- 2 Time frame ---------- */
export function viewTimeframe(ctx) {
  const u = S.upload, tf = S.options.timeframes;
  const noTimes = !u.has_times;
  if (noTimes && S.timeframe.mode === 'last_days') S.timeframe.mode = 'all';          // "the last days" needs dates in the chat; a calendar range can still be picked
  const root = h('div', { style: { display: 'grid', gap: '24px' } });
  const detail = h('div');
  const pick = (mode) => {
    S.timeframe.mode = mode;
    if (mode === 'range' && !S.timeframe.from) { S.timeframe.from = noTimes ? '' : (u.first_at || '').slice(0, 10); S.timeframe.to = noTimes ? '' : (u.last_at || '').slice(0, 10); }
    syncScope();
    if (mode === 'range') { const f0 = rangeBox.querySelector('input[type=date]'); try { f0.focus({ preventScroll: true }); if (f0.showPicker) f0.showPicker(); } catch { /* the browser has no picker to open from here */ } }          // the calendar of the first date opens at once
    drawDetail(); ctx.sync();
  };
  const lastOpts = optionOf(tf, 'last_days')?.options || [7, 30, 90, 365];
  const stats = h('div', { style: { display: 'grid', gap: '16px' } });
  // The exact number of messages in the time frame comes from the server (it counts them); until it answers, or without an answer, the page's own guess from the histogram is used.
  const COUNTS = viewTimeframe.counts || (viewTimeframe.counts = new Map());
  function exactCount() {
    const t = S.timeframe;
    if (t.mode === 'range' && (!t.from || !t.to || t.from > t.to)) return null;
    const tfb = t.mode === 'last_days' ? { mode: 'last_days', days: t.days } : { mode: 'range', from: t.from, to: t.to }, sig = `${u.upload_id}|${JSON.stringify(tfb)}`;
    if (COUNTS.has(sig)) return COUNTS.get(sig);
    COUNTS.set(sig, null);
    api.estimate({ upload_id: u.upload_id, timeframe: tfb, volume: { mode: 'all' }, engine: { key: 'rules' } }).then((r) => { if (r && Number.isFinite(r.messages_in_scope)) COUNTS.set(sig, r.messages_in_scope); }).catch(() => {}).then(() => { if (COUNTS.get(sig) != null) drawStats(); });
    return null;
  }
  function drawStats() {
    const t = S.timeframe, kids = [];
    if (t.mode === 'range' && t.from && t.to && t.from > t.to) kids.push(callout('warn', null, h('p', null, 'The start date comes after the end date. Please swap them.')));
    if (u.has_times) kids.push(histogram());
    const sure = t.mode === 'all' || !u.has_times, counted = sure ? null : exactCount();
    const exact = sure || counted != null;
    kids.push(h('div', { class: 'estimate', role: 'status' }, h('span', { class: 'num' }, `${exact ? '' : '~'}${(sure ? u.messages : counted != null ? counted : estimateInScope()).toLocaleString()}`),
      h('span', { class: 'txt' }, `of ${u.messages.toLocaleString()} messages are in this time frame.${exact || u.histogram ? '' : ' This is a guess that treats the messages as evenly spread.'}`)));
    mount(stats, kids);
  }
  function drawDetail() { drawStats(); mount(detail, h('div', { class: 'areas' }, stats)); }
  function histogram() {
    const n = u.histogram?.length || 40, [a, b] = windowFrac();
    const mx = Math.max(...(u.histogram || [1]), 1);
    const bars = Array.from({ length: n }, (_, i) => {
      const on = Math.min(b, (i + 1) / n) - Math.max(a, i / n) > 0.0001;
      return h('i', { class: on ? 'on' : null, style: u.histogram ? { height: `${Math.max(6, (u.histogram[i] / mx) * 100)}%` } : null });
    });
    return h('div', { class: 'hist', role: 'img', 'aria-label': u.histogram ? 'Messages over time. Your time frame is highlighted.' : 'The dates of the chat. Your time frame is highlighted.' },
      h('div', { class: `hist-bars ${u.histogram ? '' : 'flat'}` }, bars),
      h('div', { class: 'hist-axis' }, h('span', null, fmtDate(u.first_at, false)), h('span', { class: 'muted' }, u.histogram ? 'Messages over time' : 'Dates of the chat'), h('span', null, fmtDate(u.last_at, false))));
  }
  // One row: All, and a menu "Pick dates" (the last 7, 30 or 90 days, the last year, or between two dates). The modes below are what the server knows.
  const DAYS = { 7: 'Last week', 14: 'Last 2 weeks', 30: 'Last month', 90: 'Last 3 months' };
  const dayList = [...new Set([7, 14, 30, 90, S.timeframe.mode === 'last_days' ? S.timeframe.days : null].filter((d) => Number.isFinite(d) && d >= 1))].sort((a, b) => a - b);
  const selValue = () => (S.timeframe.mode === 'all' ? '' : S.timeframe.mode === 'range' ? 'range' : `d:${S.timeframe.days}`);
  const sel = h('select', { class: 'seg-select', name: 'tfpick', 'aria-label': 'Pick dates', on: { change: (e) => { const v = e.target.value; if (v === 'range') pick('range'); else if (v.startsWith('d:')) { S.timeframe.days = Number(v.slice(2)); pick('last_days'); } } } },
    h('option', { value: '', disabled: true, hidden: true }, 'Pick dates'),
    noTimes ? null : dayList.map((d) => h('option', { value: `d:${d}` }, DAYS[d] || `Last ${d} days`)), h('option', { value: 'range' }, 'Pick from the calendar'));
  const allRadio = h('input', { type: 'radio', name: 'tfscope', value: 'all', checked: S.timeframe.mode === 'all', on: { change: () => pick('all') } });
  const pickLabel = h('label', { class: 'seg-pick' }, sel);
  // The dates can only be picked inside the dates of the chat. A chat with no dates lets any date be picked (from 1990 to today).
  const today = new Date(), min = noTimes ? '1990-01-01' : (u.first_at || '').slice(0, 10), max = noTimes ? `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}` : (u.last_at || '').slice(0, 10), fid = fieldId(), tid = fieldId();
  const clampDay = (v) => (v && v < min ? min : v && v > max ? max : v);          // a date typed outside the dates of the chat is moved to the nearest one
  const rangeBox = h('div', { class: 'pick-range' },
    h('label', { for: fid, class: 'sr-only' }, 'From'), h('input', { class: 'input', type: 'date', id: fid, min, max, value: S.timeframe.from || '', 'aria-label': 'From', on: { change: (e) => { e.target.value = clampDay(e.target.value); S.timeframe.from = e.target.value; fixRange('from'); drawStats(); ctx.sync(); } } }),
    h('span', { 'aria-hidden': 'true' }, 'to'),
    h('label', { for: tid, class: 'sr-only' }, 'To'), h('input', { class: 'input', type: 'date', id: tid, min, max, value: S.timeframe.to || '', 'aria-label': 'To', on: { change: (e) => { e.target.value = clampDay(e.target.value); S.timeframe.to = e.target.value; fixRange('to'); drawStats(); ctx.sync(); } } }));
  // The two dates keep each other right: the end is never before the start (the one that was not just changed moves), and each calendar only offers the days that fit.
  function fixRange(changed) {
    const t = S.timeframe, f = rangeBox.querySelectorAll('input[type=date]');
    if (t.from && t.to && t.from > t.to) { if (changed === 'from') { t.to = t.from; f[1].value = t.to; } else { t.from = t.to; f[0].value = t.from; } }
    f[1].min = t.from && t.from > min ? t.from : min; f[0].max = t.to && t.to < max ? t.to : max;
  }
  const cards = h('div', { class: 'pick-row' }, h('div', { class: 'seg pick-seg', role: 'group', 'aria-label': 'Time frame' }, h('label', null, allRadio, h('span', null, 'All')), pickLabel), rangeBox);
  function syncScope() {
    const m = S.timeframe.mode; allRadio.checked = m === 'all'; sel.value = selValue(); pickLabel.classList.toggle('on', m !== 'all'); rangeBox.hidden = m !== 'range';
    const f = rangeBox.querySelectorAll('input'); if (f[0]) f[0].value = S.timeframe.from || ''; if (f[1]) f[1].value = S.timeframe.to || '';
  }
  syncScope();
  mount(root,
    noTimes ? callout('info', 'This chat has no dates', h('p', null, 'You can pick any dates, but with no dates in the chat every message is read.')) : null,
    cards, detail);
  drawDetail();
  return { body: root, canNext: () => { const r = timeframeProblem(); return r ? { ok: false, reason: r } : { ok: true }; } };
}
// The rule of the Time frame step, also checked by Run: a range needs both dates, the start first. null when the time frame is fine.
export function timeframeProblem() {
  const t = S.timeframe;
  return t.mode === 'range' && (!t.from || !t.to || t.from > t.to) ? 'Pick a start date and an end date, with the start first.' : null;
}

/* ---------- 3 Volume ---------- */
const QUICK = [10, 20, 50, 100, 200, 500];
// The most messages that can be asked for: the whole file (the time frame can only be an estimate), and the server cap.
const volumeMax = () => {
  const u = S.upload, t = S.timeframe, exact = t.mode === 'all' || !u.has_times;
  return Math.max(1, Math.min(MAX_MESSAGES, exact ? estimateInScope() : u.messages));
};
export function viewVolume(ctx) {
  const root = h('div', { style: { display: 'grid', gap: '24px' } });
  const detail = h('div');
  let problem = null;
  const pick = (mode) => { S.volume.mode = mode; syncRadios(); problem = null; drawDetail(); ctx.sync(); };
  const est = h('div', { style: { display: 'grid', gap: '12px' } });
  function drawEst() {
    const read = estimateRead(), scope = estimateInScope();
    const sec = engineEstimate();                                   // the time with the AI you picked (Screening or In-depth), when there is one
    const lim = aiLimit(drawEst);                                   // a chat longer than the AI reads in one run: say so, and suggest the latest 2,000
    mount(est, h('div', { class: 'estimate', role: 'status' }, h('span', { class: 'num' }, read.toLocaleString()),
      h('span', { class: 'txt' }, `Felixa will read ${read.toLocaleString()} of ${scope.toLocaleString()} messages${S.volume.mode === 'sample' ? '. A sample is spread evenly, so the start and the end are both covered.' : '.'}`,
        sec ? ` With the AI this takes ${approx(sec)}.` : '')),
      lim ? capNotice(lim, () => { syncRadios(); drawDetail(); if (isOpen) drawPop(); ctx.sync(); }) : null);
  }
  function drawDetail() { drawEst(); mount(detail, h('div', { class: 'areas' }, est)); }
  // One row: All, and a button "Number of messages". The button opens a small window: how many messages there are, a box to type the number, and 20, 100, 250, 500 or 1,000.
  const PRESETS = [20, 100, 250, 500, 1000];
  const allRadio = h('input', { type: 'radio', name: 'volscope', value: 'all', checked: S.volume.mode === 'all', on: { change: () => pick('all') } });
  const btn = h('button', { class: 'seg-select pick-btn', type: 'button', name: 'volpick', 'aria-haspopup': 'true', 'aria-expanded': 'false', on: { click: () => toggle() } }, 'Number of messages');
  const pickLabel = h('div', { class: 'seg-pick' }, btn);
  const pop = h('div', { class: 'pick-pop', role: 'group', 'aria-label': 'Number of messages', hidden: true, on: { keydown: (e) => { if (e.key === 'Escape') { e.stopPropagation(); closePop(true); } } } });
  const volCards = h('div', { class: 'pick-row pick-anchor' }, h('div', { class: 'seg pick-seg', role: 'group', 'aria-label': 'Volume' }, h('label', null, allRadio, h('span', null, 'All')), pickLabel), pop);
  let isOpen = false;
  function closePop(back) { isOpen = false; pop.hidden = true; btn.setAttribute('aria-expanded', 'false'); if (back) btn.focus(); }
  function toggle() {
    if (isOpen) { closePop(true); return; }
    const v = S.volume, max = volumeMax();
    if (v.mode === 'all') { v.mode = 'last'; v.n = Math.max(1, Math.min(max, 100)); }
    problem = null; syncRadios(); drawDetail(); drawPop(); isOpen = true; pop.hidden = false; btn.setAttribute('aria-expanded', 'true'); ctx.sync();
    pop.querySelector('.num-in')?.focus({ preventScroll: true });
  }
  function drawPop() {
    const v = S.volume, max = volumeMax(), id = fieldId();
    v.n = Math.max(1, Math.min(v.n, max));
    const msg = h('p', { class: 'field-error', id: `${id}-e`, role: 'alert' });
    const num = h('input', { class: 'input num-in', type: 'number', inputmode: 'numeric', min: '1', max: String(max), step: '1', value: String(v.n), 'aria-label': 'Number of messages', 'aria-describedby': `${id}-i ${id}-e`,
      on: { input: () => {
        if (Number(num.value) > max) num.value = String(max);          // never more messages than the chat has (in the time frame)
        problem = checkCount(num.value, max);
        num.setAttribute('aria-invalid', String(!!problem));
        msg.textContent = problem || '';
        if (!problem) { v.n = Number(num.value); syncRadios(); drawEst(); ctx.sync(); }
      }, keydown: (e) => { if (e.key === 'Enter') { e.preventDefault(); if (!problem) closePop(true); } } } });
    const chips = h('div', { class: 'quick', role: 'group', 'aria-label': 'Quick picks' }, PRESETS.filter((n) => n <= max).map((n) => h('button', { class: 'chip', type: 'button', 'aria-pressed': String(v.n === n), on: { click: () => { v.n = n; problem = null; syncRadios(); drawEst(); ctx.sync(); closePop(true); } } }, n.toLocaleString())));
    mount(pop, h('p', { class: 'pick-info', id: `${id}-i` }, `Out of ${max.toLocaleString()} message${max === 1 ? '' : 's'}.`), num, msg, chips);
  }
  function syncRadios() {
    const v = S.volume; allRadio.checked = v.mode === 'all'; pickLabel.classList.toggle('on', v.mode !== 'all');
    btn.textContent = v.mode === 'all' ? 'Number of messages' : `${v.n.toLocaleString()} message${v.n === 1 ? '' : 's'}`;
    if (v.mode === 'all' && isOpen) closePop(false);
  }       // after a button changed the choice
  const away = (e) => { if (!volCards.isConnected) { document.removeEventListener('pointerdown', away, true); return; } if (isOpen && !volCards.contains(e.target)) closePop(false); };
  document.addEventListener('pointerdown', away, true);
  mount(root, volCards, detail);
  drawDetail(); syncRadios();
  return { body: root, canNext: () => (S.volume.mode !== 'all' && problem ? { ok: false, reason: problem } : { ok: true }) };
}

/* ---------- 5 Engine ---------- */
const ENGINE_ICON = { rules: 'zap', ollama: 'cpu', claude_cli: 'terminal', anthropic: 'cloud', openai: 'cloud' };
// The tick says what really leaves (README, "Privacy"). The server has the words (consent_text of the engine) and they win; these are the same words for the mock and for an older server.
const CLOUD_TICK = { claude_cli: TICK_CLAUDE, anthropic: TICK_ANTHROPIC, openai: TICK_OPENAI };            // the words are in wording.js, letter for letter the same as the server's
export function engineProblem(inStep = false) {
  const e = optionOf(S.options.engines, S.engine.key);
  if (!e) return 'Pick an engine in the Engine step.';
  if (S.engine.key === 'ollama' && !(e.available && e.models?.length)) return 'Ollama is not ready. Start it, or pick Word rules (no AI).';
  if (S.engine.key === 'claude_cli' && !e.available) return 'The Claude command was not found. Pick another engine.';
  if (S.engine.key === 'anthropic' && !e.available) return 'Add your Anthropic key, or pick another engine.';
  if (S.engine.key === 'openai' && !e.available) return 'Add your OpenAI key, or pick another engine.';
  if (isCloud(S.engine.key) && !S.engine.consent) return inStep ? 'Tick the box above to say your text may be sent to Anthropic.' : 'Go to the Engine step and tick the box that says your text may be sent to Anthropic.';
  return null;
}
export function viewEngine(ctx) {
  const root = h('div', { style: { display: 'grid', gap: '24px' } });
  const detail = h('div');
  const eng = (k) => optionOf(S.options.engines, k);
  const pick = (key) => {
    if (S.engine.key !== key) { S.engine.consent = false; clearTracksModel(); }
    S.engine.key = key;
    const e = eng(key);
    if (key === 'rules') S.engine.model = null;
    else if (!(e.models || []).some((m) => m.id === S.engine.model)) S.engine.model = defaultModel(e);
    drawDetail(); ctx.sync();
  };
  let repaintTimes = null;                                           // a slower model takes longer: the times on the two depth cards follow the model
  // "Sonnet 5.5, about $0.31": the price of one run for THIS chat, in the list of models (the picked depth). Without a price (Felixa PTB engine, or nothing known) the plain label.
  function modelFigures(e) {
    const ms = modesOf(e), mode = ms.find((x) => x.key === S.engine.mode) || ms[0], n = estimateRead();
    return (e.models || []).map((m) => ({ id: m.id, ...(mode ? figures(e.key, mode, m.id, n) : { sec: null, usd: null }) }));
  }
  function modelLabel(e, m) {
    const base = m.label + (m.size_gb ? ` (${m.size_gb} GB)` : ''), fig = modelFigures(e), me = fig.find((x) => x.id === m.id) || {}, rec = recommend(fig).get(m.id);
    const usd = dollars(me.usd), parts = [me.sec ? approx(me.sec) : null, usd].filter(Boolean);
    return `${rec ? `${rec}: ` : ''}${base}${parts.length ? `, ${parts.join(', ')}` : ''}`;
  }
  function modelSelect(e) {
    const id = fieldId();
    return h('div', { class: 'field' }, h('label', { for: id }, 'AI model'),
      h('select', { class: 'input', id, on: { change: (ev) => { S.engine.model = ev.target.value; drawCards(); ctx.sync(); } } },
        e.models.map((m) => h('option', { value: m.id, selected: m.id === S.engine.model, 'data-label': m.label + (m.size_gb ? ` (${m.size_gb} GB)` : '') }, modelLabel(e, m)))));
  }
  function consentBox(key) {
    const cid = fieldId();
    return h('label', { class: 'check consent', for: cid }, h('input', { type: 'checkbox', id: cid, checked: S.engine.consent, on: { change: (ev) => { S.engine.consent = ev.target.checked; ctx.sync(); } } }),
      h('span', null, String(eng(key)?.consent_text || CLOUD_TICK[key])));
  }
  const modePicker = () => null;                                    // the depth (Screening or Deep dive) is chosen on the Sensitivity step
  function drawDetail() {
    const key = S.engine.key, e = eng(key), kids = [];
    if (!e) { mount(detail); return; }
    if (key === 'rules') {
    }
    if (key === 'ollama') {
      if (e.available && e.models?.length) {
        kids.push(modelSelect(e));
      } else if (e.available) {
        kids.push(callout('warn', 'Ollama is on, but it has no AI model yet', h('p', null, 'Download one, then check again:'), h('div', { class: 'code' }, 'ollama pull qwen2.5:7b'),
          h('div', { class: 'actions' }, h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => recheck() } }, icon('refresh'), 'Check again'))));
      } else {
        kids.push(callout('warn', 'Ollama is not running', h('p', null, 'Ollama is a free app that runs AI models on your computer. Install it and start it, then check again:'),
          h('div', { class: 'code' }, 'brew install ollama\nollama serve\nollama pull qwen2.5:7b'),
          h('p', { class: 'small muted', style: { marginTop: '8px' } }, 'Or pick Word rules (no AI), which always work.'),
          h('div', { class: 'actions' }, h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => recheck() } }, icon('refresh'), 'Check again'))));
      }
    }
    if (key === 'claude_cli') {
      if (e.available) {
        if (e.models?.length) kids.push(modelSelect(e));
        kids.push(consentBox(key));
      } else {
        kids.push(callout('warn', 'The Claude command was not found', h('p', null, 'Install Claude Code and sign in once, then check again. Or pick Word rules (no AI) or Ollama, which stay on this computer.'),
          h('div', { class: 'actions' }, h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => recheck() } }, icon('refresh'), 'Check again'))));
      }
    }
    if (key === 'anthropic' || key === 'openai') {
      const oa = key === 'openai', who = oa ? 'OpenAI' : 'Anthropic', held = oa ? S.keyHeldOpenai : S.keyHeld, setHeld = (v) => { if (oa) S.keyHeldOpenai = v; else S.keyHeld = v; };
      const putKey = oa ? api.setOpenaiKey : api.setKey, dropKey = oa ? api.forgetOpenaiKey : api.forgetKey;
      kids.push(callout('warn', `Your chat text is sent to ${who}`, h('p', null, '`This engine needs your own ${who} key and it costs money. The use is billed to your ${who} account.`')));
      const kid = fieldId();
      const keyInput = h('input', { class: 'input', id: kid, type: 'password', autocomplete: 'off', spellcheck: 'false', placeholder: oa ? 'sk-...' : 'sk-ant-...', 'aria-describedby': kid + '-h' });
      if (e.available) {
        kids.push(h('div', { class: 'callout' }, icon('lock'), h('div', null, h('b', null, held ? 'A key is kept in memory for this session.' : 'A key is already set on this computer.'),
          held ? h('div', { class: 'actions' }, h('button', { class: 'btn btn-sm', type: 'button', on: { click: async () => { await dropKey().catch(() => {}); setHeld(false); await ctx.refreshOptions(); drawDetail(); ctx.sync(); toast('Key forgotten.'); } } }, 'Forget the key')) : null)));
        if (e.models?.length) kids.push(modelSelect(e));
      } else {
        const msg = h('div');
        kids.push(h('div', { class: 'field' }, h('label', { for: kid }, `Your ${who} key`),
          h('div', { class: 'key-row' }, keyInput,
            h('button', { class: 'btn btn-primary', type: 'button', on: { click: async () => {
              const v = keyInput.value.trim(); if (!v) { keyInput.focus(); return; }
              try { await putKey(v); keyInput.value = ''; setHeld(true); await ctx.refreshOptions(); drawDetail(); ctx.sync(); toast('The key is kept in memory.'); }
              catch (er) { const d = describeError(er); mount(msg, callout('error', d.title, h('p', null, d.text))); }
            } } }, 'Use this key')),
          h('p', { class: 'hint', id: kid + '-h' }, 'Kept in memory only while PTB runs. It is never saved or logged.')), msg);
      }
      kids.push(consentBox(key));
    }
    mount(detail, kids.length ? h('div', { class: 'areas' }, kids) : null);          // no empty box when there is nothing to say
  }
  async function recheck() { await ctx.refreshOptions(); drawDetail(); ctx.sync(); }
  function badge(e) {
    if (e.key === 'rules') return h('span', { class: 'tag ok' }, 'Always works');
    if (e.key === 'ollama') return e.available ? h('span', { class: 'tag ok' }, 'Free, on this computer') : h('span', { class: 'tag warn' }, 'Not running');
    if (e.key === 'claude_cli') return e.available ? h('span', { class: 'tag warn' }, 'Sends text to Anthropic') : h('span', { class: 'tag warn' }, 'Claude command not found');
    return e.available ? h('span', { class: 'tag warn' }, 'Key is ready') : h('span', { class: 'tag warn' }, 'Needs your key');
  }
  // The Anthropic API engine is hidden unless a key exists (the owner's rule): no card, and no link that offers one. A key comes from the server (ANTHROPIC_API_KEY), or was set in this session.
  const apiShown = () => { const a = eng('anthropic'); return !!a && (a.available || S.keyHeld || S.engine.key === 'anthropic'); };
  // Under each engine: the time and the price of one run for THIS chat (the messages the AI would read), with the depth that is picked.
  function cardCost(e) {
    if (e.key === 'rules') return h('span', { class: 'tag' }, icon('clock'), 'A few seconds. Free');
    const ms = modesOf(e), m = ms.find((x) => x.key === S.engine.mode) || ms[0];
    if (!m) return null;
    const model = e.key === S.engine.key ? S.engine.model : e.default_model, n = estimateRead(), fig = figures(e.key, m, model, n), sec = fig.sec, usd = dollars(fig.usd);
    const rec = engineRecs().get(e.key);
    return sec ? h('span', { class: 'cost-line' }, rec ? h('span', { class: `tag rec rec-${rec.toLowerCase()}` }, icon(rec === 'Fastest' ? 'zap' : rec === 'Best' ? 'check' : 'sliders'), rec) : null,
      h('span', { class: 'tag' }, icon('clock'), `${cap(approx(sec))}${usd ? `. ${cap(usd)}` : ''}${usd && e.key === 'claude_cli' ? ' (your Claude plan may cover it)' : ''}`)) : null;
  }
  // Fastest, Best and Balanced among the AI engines, from the same time and price shown on each card
  function engineRecs() {
    const n = estimateRead();
    return recommend(['ollama', 'claude_cli', 'anthropic', 'openai'].map((k) => {
      const e = eng(k); if (!e) return null;
      const ms = modesOf(e), m = ms.find((x) => x.key === S.engine.mode) || ms[0]; if (!m) return null;
      const model = k === S.engine.key ? S.engine.model : e.default_model;
      return { id: k, ...figures(k, m, model, n) };
    }));
  }
  const cardsHost = h('div', { class: 'choices' });
  const OTHER_ENGINES = ['rules', 'anthropic', 'openai'], FIRST_ENGINES = ['ollama', 'claude_cli'];
  let otherOpen = false;
  function drawCards() {
    const one = (e) => card({ name: 'eng', value: e.key, checked: S.engine.key === e.key, ico: ENGINE_ICON[e.key], title: e.label, text: null, extra: h('span', null, e.available === false && e.key !== 'rules' ? h('span', { class: 'tag warn' }, 'Not available') : null, cardCost(e)), onChange: () => pick(e.key) });
    const all = S.options.engines.filter((e) => !e.hidden);
    const main = FIRST_ENGINES.map((k) => all.find((e) => e.key === k)).filter(Boolean), other = OTHER_ENGINES.map((k) => all.find((e) => e.key === k)).filter(Boolean);
    const rest = all.filter((e) => !FIRST_ENGINES.includes(e.key) && !OTHER_ENGINES.includes(e.key));
    if (OTHER_ENGINES.includes(S.engine.key)) otherOpen = true;
    const more = other.length ? h('details', { class: 'more-engines', open: otherOpen, on: { toggle: (ev) => { otherOpen = ev.target.open; } } },
      h('summary', null, 'Other'), h('div', { class: 'choices' }, other.map(one))) : null;
    mount(cardsHost, [...main, ...rest].map(one).concat(more ? [more] : []));
  }
  // The depth of the AI's look: Screening or Deep dive, nothing more. (Word rules ignore it.)
  const depth = h('div', { class: 'depth-row' }, h('span', { class: 'label', id: 'depth-l' }, 'Depth'),
    seg('mode', 'Depth', [{ value: 'screening', label: 'Screening' }, { value: 'in_depth', label: 'Deep dive' }], modeKey(S.engine.mode) === 'in_depth' ? 'in_depth' : 'screening', (v) => { S.engine.mode = v; drawCards(); ctx.sync(); }));
  mount(root, depth, cardsHost, detail);
  drawCards(); drawDetail();
  return { body: root, canNext: () => { const r = engineProblem(true); return r ? { ok: false, reason: r } : { ok: true }; } };
}

/* ---------- 6 Context ---------- */
const CTX_ICON = { general: 'grid', workplace: 'briefcase', customer_service: 'headset', online_community: 'users', private: 'heart', public_institutions: 'landmark' };
export function viewContext(ctx) {
  const root = h('div', { style: { display: 'grid', gap: '24px' } });
  const detail = h('div');
  if (!optionOf(S.options.contexts, S.context.key)) S.context = { key: S.options.contexts[0].key, areas: [], banter: S.context.banter ?? null };          // a context the server no longer lists (Government is now Public institutions)
  const pick = (key) => { if (S.context.key !== key) S.context = { key, areas: [], banter: S.context.banter ?? null }; drawDetail(); ctx.sync(); };          // a level the person picked stays picked; otherwise the new context's own level is used
  // Banter: how much friendly teasing the reading of exchanges lets pass. It starts at the level that fits the context (the options say which); the person may pick another one, and it stays picked when the context changes.
  function banterField(c) {
    const L = S.options.banter_levels || [];
    if (L.length < 2) return null;                                          // (a server that does not know banter levels: no control)
    const text = h('p', { class: 'banter-text', id: 'banter-t', 'aria-live': 'polite' }), origin = h('p', { class: 'hint banter-origin' });
    const paint = () => {
      const b = banterOf(); clear(text); text.append(b.text); clear(origin);
      if (b.picked) origin.append('You picked this level. ', h('button', { class: 'link-btn', type: 'button', on: { click: () => { S.context.banter = null; drawDetail(); ctx.sync(); detail.querySelector('input[name=banter]:checked')?.focus(); } } }, `Use the level of ${c.label}`));          // (the button goes with the old group: the focus moves to the level in use, not to the top of the page)
      else origin.append(`Set by your context, ${c.label}. Pick another level if you like.`);
    };
    const group = seg('banter', 'Banter level', L.map((b) => ({ value: b.key, label: b.label })), banterOf().key, (v) => { S.context.banter = v; paint(); ctx.sync(); });
    group.setAttribute('aria-describedby', 'banter-h banter-t');          // a screen reader says what Banter is and what the level in use does when it enters the group
    paint();
    return h('div', { class: 'field banter', 'data-banter': '' }, h('span', { class: 'label', id: 'banter-l' }, 'Banter'),
      h('p', { class: 'hint', id: 'banter-h' }, 'Banter is friendly teasing and rough talk between people who joke. This sets how much of it Felixa lets pass when it reads how exchanges escalate. The Escalation, Conflict, Predictions and Workplace pages follow it. The other results do not change.'),
      group, text, origin);
  }
  function drawDetail() {
    const c = optionOf(S.options.contexts, S.context.key);
    const kids = [h('p', null, h('b', null, `${c.label}: `), c.areas?.length ? 'Patterns that fit this kind of chat are listed first. Other patterns are still found, but listed apart.' : 'Every pattern counts the same.')];
    if (c.areas?.length) {
      kids.push(h('div', { class: 'field' }, h('span', { class: 'label', id: 'areas-l' }, `Pick the areas that fit (optional)`),
        h('p', { class: 'hint', id: 'areas-h' }, 'Areas are notes in your results. They do not change what Felixa finds.'),
        h('div', { class: 'chips', role: 'group', 'aria-labelledby': 'areas-l', 'aria-describedby': 'areas-h' }, c.areas.map((a) => {
          const draw = (btn, on) => { clear(btn); if (on) btn.append(icon('check')); btn.append(a.label); btn.setAttribute('aria-pressed', String(on)); };
          const btn = h('button', { class: 'chip', type: 'button', on: { click: () => {
            const i = S.context.areas.indexOf(a.key);
            if (i >= 0) S.context.areas.splice(i, 1); else S.context.areas.push(a.key);
            draw(btn, i < 0); ctx.sync();
          } } });
          draw(btn, S.context.areas.includes(a.key));
          return btn;
        }))));
    }
    kids.push(banterField(c));
    mount(detail, h('div', { class: 'areas' }, kids.filter(Boolean)));
  }
  mount(root, h('div', { class: 'choices' }, S.options.contexts.map((c) =>
    card({ name: 'ctx', value: c.key, checked: S.context.key === c.key, ico: CTX_ICON[c.key] || 'grid', title: c.label, text: c.description, onChange: () => pick(c.key) }))), detail);
  drawDetail();
  return { body: root, canNext: () => ({ ok: true }) };
}

/* ---------- 7 Focus ---------- */
export function viewFocus(ctx) {
  const F = S.focus, list = cats();
  if (!Array.isArray(F.tracks)) F.tracks = [];
  const root = h('div', { class: 'focus' });
  const refs = [];
  let allEl, routedEl, sumEl, hintEl;

  const lookFor = (c) => Array.isArray(c.looks_for) ? c.looks_for.join(', ') : String(c.looks_for || '');
  const assessTag = (c) => {
    const a = c.assessable || {};
    if (a.active === 0) return h('span', { class: 'tag warn' }, icon('info'), 'Felixa cannot check this yet');
    if (a.active != null) return h('span', { class: 'tag ok' }, icon('check'), `Felixa checks ${plural(a.active, 'flag')} here`);
    return null;
  };
  // With every question on (the default), every card shows ticked. Unticking one leaves the other eleven, unticking the last one leaves none (no category is taken under consideration), and ticking all twelve
  // again is "all" (the list folds). `F.cats` holds a pick only: it is empty for "all" and for "none".
  // When only the words of a typed question pick the categories (no card was ticked by hand), the cards go on showing all twelve ticked and the list stays folded: the question narrows what is asked, and a list that opens
  // by itself would push the box that is being typed in out of sight.
  const viaWords = () => focusMode() === 'some' && !F.cats.length;
  const has = (id) => (focusMode() === 'all' || viaWords() ? true : F.cats.map(String).includes(String(id)));
  function setCat(id, on) {
    const every = list.map((c) => String(c.id));
    let k = focusMode() === 'all' || viaWords() ? every : F.cats.map(String);
    if (on && !k.includes(String(id))) k = [...k, String(id)];
    if (!on) {
      k = k.filter((x) => x !== String(id));
      const c = list.find((x) => String(x.id) === String(id));
      const own = (c?.sub_questions || []).map((q) => q.id);
      F.subs = F.subs.filter((x) => !own.includes(x));
    }
    if (k.length >= every.length) { F.cats = []; F.allForced = true; F.none = false; }
    else if (!k.length) { F.cats = []; F.allForced = false; F.none = true; }
    else { F.cats = list.filter((c) => k.includes(String(c.id))).map((c) => c.id); F.allForced = false; F.none = false; }
  }

  function catCard(c) {
    const tid = nextId('cat'), pid = nextId('subs');
    const input = h('input', { type: 'checkbox', class: 'cat-in', checked: has(c.id), 'aria-describedby': tid + '-q', on: { change: () => { setCat(c.id, input.checked); syncAll(); } } });
    const toggle = h('button', { class: 'cat-toggle', type: 'button', 'aria-expanded': 'false', 'aria-controls': pid, on: { click: () => {
      const open = toggle.getAttribute('aria-expanded') !== 'true';
      setOpen(open);
      F.open = open ? [...new Set([...F.open, String(c.id)])] : F.open.filter((x) => x !== String(c.id));
    } } });
    const subs = h('fieldset', { class: 'cat-subs', id: pid, hidden: true },
      h('legend', null, `Extra questions for ${c.name}`),
      h('p', { class: 'hint' }, 'Tick the ones you care about. If you tick none, Felixa answers the main question.'),
      (c.sub_questions || []).map((q) => {
        const cb = h('input', { type: 'checkbox', checked: F.subs.includes(q.id), on: { change: () => {
          if (cb.checked) { if (!F.subs.includes(q.id)) F.subs.push(q.id); setCat(c.id, true); } else F.subs = F.subs.filter((x) => x !== q.id);
          syncAll();
        } } });
        return h('label', { class: 'check sub' }, cb, h('span', null, q.text));
      }));
    const el = h('div', { class: 'cat' },
      h('label', { class: 'cat-main' }, input,
        h('div', { class: 'cat-body' },
          h('div', { class: 'cat-top' },
            h('span', { class: 'choice-ico' }, icon(catIcon(c.id))),
            h('span', { class: 'cat-name', id: tid }, c.name),
            h('span', { class: 'choice-tick' }, icon('check'))),
          h('p', { class: 'cat-q', id: tid + '-q' }, c.question))),
      h('div', { class: 'cat-more' },
        h('details', { class: 'cat-about', open: !!globalThis.__PTB_NOFOLD }, h('summary', null, 'About this question'),
          h('p', { class: 'cat-ctx' }, c.context),
          h('p', { class: 'cat-look' }, h('b', null, 'Felixa looks for: '), lookFor(c)),
          assessTag(c)),
        toggle, subs));
    function setOpen(open) {
      toggle.setAttribute('aria-expanded', String(open)); subs.hidden = !open; el.dataset.open = String(open);
    }
    function sync() {
      input.checked = has(c.id);
      el.dataset.on = String(has(c.id));
      const n = (c.sub_questions || []).filter((q) => F.subs.includes(q.id)).length;
      const total = (c.sub_questions || []).length;
      mount(toggle, icon('chevron'), `More questions (${total})`, n ? h('span', { class: 'cat-count' }, `${n} ticked`) : null);
      toggle.setAttribute('aria-label', `More questions (${total}) about ${c.name}${n ? `, ${n} ticked` : ''}`);          // twelve buttons that all say "More questions (4)" tell a screen reader nothing: each one names its category. The visible words come first and whole (audit wave 4, PG-06)
      [...subs.querySelectorAll('input')].forEach((cb, i) => { cb.checked = F.subs.includes((c.sub_questions || [])[i].id); });
    }
    setOpen(F.open.includes(String(c.id)));
    refs.push(sync);
    return el;
  }

  function allCard() {
    const input = h('input', { type: 'checkbox', checked: true, on: { change: () => {
      if (!input.checked && F.text.trim()) { input.checked = true; syncAll(CLEAR_FIRST); return; }          // a typed question is always read: with it, "no category" would not be none
      F.cats = []; F.subs = [];
      if (input.checked) { F.allForced = true; F.none = false; }            // ticked (also from the mixed state): every question is on
      else { F.allForced = false; F.none = true; }                           // unticked: no category is taken under consideration
      syncAll();
    } } });
    allEl = input;
    return h('label', { class: 'choice all-card' }, input,
      h('div', { class: 'choice-body' },
        h('div', { class: 'choice-top' }, h('span', { class: 'choice-ico' }, icon('grid')), h('span', { class: 'choice-title' }, 'All categories'), h('span', { class: 'choice-tick' }, icon('check'))),
        h('p', { class: 'choice-text' }, 'The default. Felixa looks at every question below and gives an answer for each. A good place to start. Untick it to look at none.')));
  }

  const TRACK_ICON = { conflict: 'fork', escalation: 'zap', empathy: 'heart', moral: 'eyeoff', passive: 'cloud' };
  let extras = null;                                                         // the boxes the person sets under the tracks (js/settings.js): the minimums and which AI reads them
  function trackGroup() {
    const opts = trackList();
    if (!opts.length) return null;
    const hid = nextId('trk');
    extras = trackExtras({ ticked: tickedTracks, onChange: () => syncAll(), figures: (id) => { const e = optionOf(S.options.engines, S.engine.key), ms = modesOf(e), m = ms.find((x) => x.key === S.engine.mode) || ms[0], t = trackPass(S.options?.engine_modes, S.engine.key, S.engine.model, estimateRead(), tickedTracks().length, m, id, tickedTracks().includes('empathy')); return { sec: t.seconds, usd: t.usd }; } });
    return h('fieldset', { class: 'track-group', 'aria-describedby': hid },
      h('legend', null, 'Track'),
      (hintEl = h('p', { class: 'hint', id: hid }, trackHint(S.engine.key, undefined, focusMode() === 'none'))),          // who reads the tracks: the AI, or only the word rules (also with an AI engine, on a server with no AI Tracks pass); it is drawn again each time the step is shown, so it follows the engine
      h('div', { class: 'track-grid' }, opts.map((t) => {
        const input = h('input', { type: 'checkbox', class: 'track-in', checked: F.tracks.includes(t.key), on: { change: () => {
          F.tracks = input.checked ? [...F.tracks.filter((k) => k !== t.key), t.key] : F.tracks.filter((k) => k !== t.key);
          el.dataset.on = String(input.checked); syncAll();
        } } });
        const el = h('label', { class: 'track-card', 'data-key': t.key, 'data-on': String(F.tracks.includes(t.key)) }, input,
          h('span', { class: 'track-body' },
            h('span', { class: 'track-top' }, h('span', { class: 'choice-ico' }, icon(TRACK_ICON[t.key] || 'circle')), h('span', { class: 'track-name' }, t.name), h('span', { class: 'choice-tick' }, icon('check'))),
            h('span', { class: 'track-about' }, t.about)));
        return el;
      })));
  }

  const tid = nextId('f');
  const ta = h('textarea', { class: 'input', id: tid, rows: '2', maxlength: '300', placeholder: 'For example: do the replies get shorter after I ask for something?', 'aria-describedby': tid + '-h', on: { input: () => {
    F.text = ta.value; if (F.text.trim()) F.allForced = false; syncAll();
  } } });
  ta.value = F.text;
  routedEl = h('div', { class: 'routed', role: 'status' });
  const free = h('div', { class: 'field free' },
    h('label', { for: tid }, 'Or ask in your own words'),
    ta,
    h('p', { class: 'hint', id: tid + '-h' }, `${S.engine.key === 'rules' ? FOCUS_HINT_RULES : FOCUS_HINT_AI} Say what you notice in the messages, not who someone is.`),
    routedEl);
  sumEl = h('div', { class: 'focus-sum', role: 'status' });
  // The list of the twelve questions folds while all of them are on (the default, or all twelve ticked by hand), and opens by itself as soon as one is unticked. The person can open it while all are on. A fold
  // that happens by itself (the last card was ticked) moves the focus to the button, because the card that had it is hidden now, and says so.
  const gridId = nextId('grid');
  const grid = h('div', { class: 'cat-grid', id: gridId }, list.map(catCard));
  const foldNote = h('span', { class: 'cat-fold-note' });
  const foldBtn = h('button', { class: 'btn btn-sm cat-fold-btn', type: 'button', 'aria-controls': gridId, on: { click: () => { F.listOpen = !F.listOpen; syncAll(); } } });
  const foldRow = h('div', { class: 'cat-foldrow' }, foldNote, foldBtn);
  const pickEl = h('div', { class: 'focus-pick', role: 'status' });
  let was = null;                                                          // whether the list was folded away (all questions on) the last time
  const CLEAR_FIRST = 'Clear your own question to untick All categories.';

  function syncAll(note = '') {
    refs.forEach((f) => f());
    const mode = focusMode(), flat = mode === 'all' || viaWords();         // flat: every card shows ticked
    allEl.checked = mode === 'all'; allEl.indeterminate = mode === 'some';
    if (!flat) F.listOpen = false;                                         // when all are on again, the list folds again
    const folded = flat && !F.listOpen && !globalThis.__PTB_NOFOLD, hadFocus = grid.contains(document.activeElement);
    grid.hidden = folded; foldRow.hidden = !flat || !!globalThis.__PTB_NOFOLD;
    foldBtn.setAttribute('aria-expanded', String(!folded));
    mount(foldBtn, icon('chevron'), folded ? 'Show the questions' : 'Hide the questions');
    mount(foldNote, mode === 'all' ? `All ${list.length} questions are on.` : 'Your own question picks some of them.');
    if (folded && was === false) { if (hadFocus) foldBtn.focus({ preventScroll: true }); announce(mode === 'all' ? 'All questions are on. The list is folded.' : 'The list is folded.'); }
    was = flat;
    if (hintEl) hintEl.textContent = trackHint(S.engine.key, undefined, mode === 'none');
    if (extras) extras.refresh();
    const textNote = F.none && F.text.trim() && mode !== 'none' ? 'You unticked all categories. Your own question is read instead. Clear it to read only the tracks.' : '';          // the choice of "none" waits behind the typed words
    mount(pickEl, mode === 'none' && tickedTracks().length ? h('p', { class: 'hint' }, 'No question is asked. Only the tracks you ticked are read.') : (note || textNote) ? h('p', { class: 'hint' }, note || textNote) : null);          // (the foot of the step says what is missing when nothing is picked)
    const routed = routeText(F.text);
    const nm = (id) => cats().find((c) => String(c.id) === String(id))?.name || id;
    if (F.text.trim().length >= 3) {
      mount(routedEl, routed.length ? [h('span', { class: 'muted small' }, 'Closest categories: '), ...routed.map((id) => h('span', { class: 'tag ok' }, nm(id)))]
        : h('span', { class: 'muted small' }, 'No close match. Felixa keeps your words and uses the categories you picked, or all of them.'));
    } else mount(routedEl);
    const sm = focusSummary();
    mount(sumEl, icon('target'), h('span', null, h('b', null, 'You are asking about: '), sm.v, sm.sub ? h('span', { class: 'muted' }, ` (${sm.sub})`) : null));
    ctx.sync();
  }

  sumEl.hidden = true;                                              // the line "You are asking about" is not shown (owner request 2026-11-09); the summary on the Review step says it
  mount(root, trackGroup(), allCard(), foldRow, grid, free, sumEl, pickEl);
  syncAll();
  return { body: root, canNext: () => { const r = focusProblem() || minProblem(); return r ? { ok: false, reason: r } : { ok: true }; }, nextLabel: 'Next' };
}

/* ---------- 7 Review ---------- */
// "Chat: Email, WhatsApp. Comments: Posts and blogs" from the boxes ticked on the Upload page (empty when none is ticked)
export function sourcesLabel() {
  const names = { chat: 'Chat', comments: 'Comments' }, label = { email: 'Email', whatsapp: 'WhatsApp', messenger: 'Messenger', social: 'Social media', posts: 'Posts and blogs', other: 'Other' };
  return ['chat', 'comments'].map((g) => { const ks = (S.sources || []).filter((x) => x.startsWith(`${g}:`)).map((x) => label[x.slice(g.length + 1)]).filter(Boolean); return ks.length ? `${names[g]}: ${ks.join(', ')}` : ''; }).filter(Boolean).join('. ');
}
export function summaries() {
  const u = S.upload, { ctx, areas, eng, model, mode, banter } = labels(), lv = levelInfo();
  const t = S.timeframe, v = S.volume;
  const tf = t.mode === 'all' ? 'Whole chat' : t.mode === 'last_days' ? `Last ${t.days} days` : `${fmtDate(t.from, false)} to ${fmtDate(t.to, false)}`;
  const vol = v.mode === 'all' ? 'All messages' : v.mode === 'last' ? `Latest ${v.n.toLocaleString()} messages` : `Even sample of ${v.n.toLocaleString()} messages`;
  return {
    upload: u ? { v: u.filename, sub: [`${plural(u.messages, 'message')}, ${plural(u.participants.length, 'person', 'people')}`, sourcesLabel(), incognitoOnReview()].filter(Boolean).join(', ') } : null,
    timeframe: u ? { v: tf, sub: S.timeframe.mode === 'all' ? plural(u.messages, 'message') : `about ${estimateInScope().toLocaleString()} messages` } : null,
    volume: u ? { v: vol, sub: `Felixa will read ${v.mode === 'all' ? '' : 'about '}${estimateRead().toLocaleString()} of ${estimateInScope().toLocaleString()} messages` } : null,
    sensitivity: S.options?.sensitivities?.length ? (focusMode() === 'none' ? { v: 'Not used', sub: 'No category is read, so nothing is shown at a level.' } : { v: lv.title, sub: `Shows: ${lv.shows}` }) : null,
    engine: eng ? { v: eng.label + (model ? ` · ${model.label}` : '') + (mode ? ` · ${mode.label || modeLabel(mode.key)}` : ''),
      sub: [isCloud(S.engine.key) ? cloudEngineSub(S.engine.consent, S.engine.key) : 'Stays on this computer', engineEstimate() ? `Takes ${approx(engineEstimate())} for your chat` : null].filter(Boolean).join('. ') } : null,
    context: ctx ? { v: ctx.label + (areas.length ? `: ${areas.join(', ')}` : ''), sub: [areas.length ? '' : (ctx.areas?.length ? 'No specific area chosen' : ''), banter ? `Banter: ${banter.label}` : ''].filter(Boolean).join('. ') } : null,
    focus: u ? focusSummary() : null,
  };
}
export const SETUP_KEYS = ['upload', 'timeframe', 'volume', 'engine', 'context', 'focus'];          // the Sensitivity Meter is on the Results page only (owner request 2026-11-09)
// The model that reads the tracks, in one short sentence for the Review step: the stronger model of the engine (the model chosen for the rest of the run is not changed). null with no track ticked, with Word rules, or when the server did not say.
const EMPATHY_OWN_PASS = 'Empathy is read by the same model, in its own pass.';
export function tracksModelLine(engine = S.engine) {
  if (!tickedTracks().length || !engine || engine.key === 'rules' || !aiTracksOn()) return null;          // a server with no AI Tracks pass reads them with the word rules, whatever the engine is
  const chosen = tracksChoiceLine(engine), own = tickedTracks().includes('empathy') && S.options?.engine_modes?.empathy ? ` ${EMPATHY_OWN_PASS}` : '';          // the person chose a model for the tracks (js/settings_core.js); a server with the Empathy pass reads Empathy in a pass of its own
  if (chosen) return chosen + own;
  const e = optionOf(S.options?.engines, engine.key), id = engine.key === 'ollama' ? (e && e.tracks_models && e.tracks_models[engine.model]) || (e && e.tracks_model) || engine.model : tracksModelOf(S.options?.engine_modes, engine.key, engine.model);
  if (!id) return null;
  const label = String(((e?.models || []).find((x) => x.id === id) || {}).label || id).split(' (')[0];
  return (id === engine.model ? `The tracks are read with ${label}.` : `The tracks are read with ${label}, the ${engine.key === 'ollama' ? 'strongest model installed' : 'stronger model'}.`) + own;
}
export function viewReview(ctx) {
  const sm = summaries(), lim = aiLimit(() => { if (S.step === 'review' && !S.running) ctx.render(); });
  const trk = trackReview(S.engine.key), tml = tracksModelLine();                            // who will read the tracks that were ticked (the engine may have been changed after the Focus step); null when none is ticked
  const rows = SETUP_KEYS.map((k) => h('div', { class: 'review-row' },
    h('span', { class: 'ico' }, icon(STEP_META[k].icon)),
    h('span', { class: 'k' }, STEP_META[k].label),
    h('span', { class: 'v' }, sm[k].v, sm[k].sub ? h('small', null, sm[k].sub) : null),
    h('button', { class: 'link-btn', type: 'button', 'aria-label': `Edit ${STEP_META[k].label}`, on: { click: () => ctx.go(k) } }, 'Edit')));
  // What stops Run, each with the step that mends it. Every step can be reached at any time, so the problems are listed here (and Run stays off until none is left).
  const problems = [['focus', focusProblem() || minProblem()], ['engine', engineProblem()], ['timeframe', timeframeProblem()]].filter(([, text]) => text);          // (a minimum number that is not a whole number in its range is a problem of the Focus step too)
  const body = h('div', { style: { display: 'grid', gap: '24px' } },
    S.leftNote ? callout('info', null, h('p', null, LEAVE_NOTE)) : null,        // the person went to another site while the AI read and came Back: the run was stopped (forget.js, onPageHide)
    h('div', { class: 'review-list' }, rows),
    lim ? capNotice(lim, () => ctx.render()) : null,
    isCloud(S.engine.key) ? (({ title, text }) => callout('warn', title, h('p', null, text)))(cloudRunNote(S.engine.key, !!S.engine.consent)) : null,          // "You ticked the box" only when it is ticked (audit wave 4, PG-07)
    focusMode() === 'none'                                          // no category is read: say so (the server reads only the tracks)
      ? callout('info', 'No category will be read', h('p', null, NO_CATEGORY_REVIEW), trk ? h('p', null, trk) : null, tml ? h('p', null, tml) : null,
        S.engine.key !== 'rules' && engineEstimate() ? h('p', null, `The AI needs ${approx(engineEstimate())} for your chat.`) : null)
      : null,
    teachTick(),                                                       // "Keep what the AI read ..." (teach_check.js): only with an AI engine and a ticked track
    problems.length ? callout('warn', 'Fix this before you run', h('ul', { class: 'bul', 'data-run-problems': '' }, problems.map(([k, text]) => h('li', null, `${text} `, h('button', { class: 'link-btn', type: 'button', 'aria-label': `Edit ${STEP_META[k].label}`, on: { click: () => ctx.go(k) } }, 'Edit'))))) : null);          // last, beside the Run button that it explains
  return { body, canNext: () => { const r = focusProblem() || minProblem() || engineProblem() || timeframeProblem(); return r ? { ok: false, reason: r } : { ok: true }; }, nextLabel: 'Run', nextIcon: 'play', onNext: () => startRun(ctx) };
}

/* ---------- run + progress ---------- */
function payload() {
  const t = S.timeframe, v = S.volume, e = S.engine;
  return {
    upload_id: S.upload.upload_id,
    timeframe: t.mode === 'all' ? { mode: 'all' } : t.mode === 'last_days' ? { mode: 'last_days', days: t.days } : { mode: 'range', from: t.from, to: t.to },
    volume: v.mode === 'all' ? { mode: 'all' } : { mode: v.mode, n: Math.max(1, Math.min(v.n, MAX_MESSAGES)) },
    sensitivity: S.sensitivity,
    engine: e.key === 'rules' ? { key: 'rules' } : { key: e.key, ...(e.model ? { model: e.model } : {}), ...(modesOf(optionOf(S.options.engines, e.key)).length ? { mode: e.mode } : {}), ...(isCloud(e.key) ? { consent_cloud: !!e.consent } : {}), ...(S.incognito ? { incognito: true } : {}), ...(tracksModelPayload() ? { tracks_model: tracksModelPayload() } : {}) },
    context: { key: S.context.key, areas: [...S.context.areas], ...(S.context.banter && (S.options?.banter_levels || []).some((b) => b.key === S.context.banter) ? { banter: S.context.banter } : {}) },          // sent only when the person picked a level: otherwise the server uses the one the context starts at
    ...(focusPayload() ? { focus: focusPayload() } : {}),
    ...(S.focus.tracks?.length ? { tracks: [...S.focus.tracks] } : {}),
    ...minPayload(),
    ...teachPayload(),
  };
}
// What the choices are now, as one text: two runs with the same text were made with the same choices (the level of the meter and the upload are not part of it).
export const choicesSig = () => (S.upload && S.options ? sigOf(payload()) : '');
export async function startRun(ctx) {
  if (liveRun()) return;                                                // one run at a time: while one reads, the Review step shows it and has no Run button
  const token = {};
  const earlier = idsOf().job;                                          // Run again, or Try again: the results of the run before are parked as an earlier result (kept.js); a run that failed is let go of
  const body = payload(); noteRun(body);                                // noteRun: what the run was asked, for the line on the Results page (Incognito, the model of the tracks)
  beginRun(earlier);
  S.running = true; S.result = null; S.jobId = null; S.change = null; S.partialNote = null; S.leftNote = false;
  S.madeWith = madeWithOf(summaries(), body, labels());
  S.job = { token, id: null, stages: [], progress: null, error: null, startedAt: Date.now(), estimate: engineEstimate() };
  ctx.render();
  try {
    const { job_id } = await api.analyse(body);
    if (S.job?.token !== token) { dropJob(job_id); return; }            // the person stopped the run while it was starting: it must not go on in the background
    S.job.id = job_id; S.jobId = job_id; S.job.startedAt = Date.now();
    noteHeld();
    poll(ctx, token);
  } catch (e) {
    if (S.job?.token !== token) return;
    S.job.error = describeError(e); ctx.repaint();
  }
}

// The demo chat of Sentinel Cyber Group (demo), read at once with the word rules and all five tracks, from anywhere (Home, Workplace). The person stays where they are: the results arrive in the menu (a dot on Results) and Home draws them.
// If a chat or results are there, the person is asked first (confirmReplace), like for any other new chat.
export async function runDemo(ctx) {
  if (READING.n || liveRun()) return;                                   // one chat at a time, and one run at a time
  READING.n++;
  try {
    const u = await api.demo('sentinel');
    adoptUpload(idsOf().upload); adoptUpload(u.upload_id);
    if (S.upload && !(await confirmReplace())) { keepOnly(idsOf().upload); return; }
    const run = idsOf().job; if (run) dropJob(run);
    clearRun();
    S.upload = u; S.lost = false;
    S.timeframe = { mode: 'all', days: 30, from: '', to: '' };
    S.volume = { mode: 'all', n: 50 };
    S.engine = { ...S.engine, key: 'rules', model: null, consent: false };
    S.focus.tracks = ['conflict', 'escalation', 'empathy', 'moral', 'passive']; S.focus.none = false;
    S.visited.add('upload');
    keepOnly(idsOf().upload);
    announce(`${plural(u.messages, 'message')} found in ${u.filename}.`);
  } catch (e) { toast(describeError(e).title); return; } finally { READING.n--; }
  ctx.sync();
  await startRun(ctx);
}

// The job gives quick results first (stage "rules", built from word rules in seconds) and the final results when the AI is done.
// The run goes on whatever step is shown: the poll has its own timer and only stops when the run ends or a newer run starts.
async function poll(ctx, token) {
  let delay = 600, fails = 0, lastKey = '';
  while (S.job?.token === token) {
    await new Promise((r) => setTimeout(r, delay));
    if (S.job?.token !== token) return;
    try {
      const j = await api.job(S.job.id);
      if (S.job?.token !== token) return;
      fails = 0;
      if (Number(j.estimate_seconds) > 0) S.job.estimate = Math.round(Number(j.estimate_seconds));
      if (j.state === 'error') { failRun(ctx, j.error || {}, j.result_partial); return; }
      if (j.progress) {
        const st = j.progress.stage;
        if (st && !S.job.stages.includes(st)) { S.job.stages.push(st); if (!S.result && ctx.watching()) announce(st); }          // the stage names are read out only to someone who is looking at the run
        S.job.progress = j.progress;
        const key = `${st}|${j.progress.done}`;
        delay = key === lastKey ? Math.min(2000, Math.round(delay * 1.25)) : 600;
        lastKey = key;
      }
      if (j.state === 'done') { finishRun(ctx, widest(j.result)); return; }          // widest: every flag, pattern and hint down to Level 4, so the meter can go up and down with no new run
      if (!S.result && quickOk(j.result_partial)) showQuick(ctx, widest(j.result_partial));
      ctx.updateProgress();
    } catch (e) {
      if (S.job?.token !== token) return;
      if (++fails >= 3) { failRun(ctx, e); return; }
      delay = Math.min(2000, delay * 1.5);
    }
  }
}
// A quick result must have the parts the Results page needs, else it is ignored and the progress page stays.
const quickOk = (R) => !!R && typeof R === 'object' && !!R.summary && Array.isArray(R.flags) && Array.isArray(R.levels) && Array.isArray(R.timeline);
// A result came while the person is on another step (or is looking at an earlier result): nothing moves. The steps, the line in "Your setup" and a short notice say that it is there.
function arrived(ctx, text) {
  S.unseen = true;
  ctx.swap();
  announce(text); toast(text, true);
}
// The quick results are ready. The AI keeps reading, and the page says so. Where the person is decides what happens: on the Review step (watching the progress) the page stays and offers the quick results, on Results the results are drawn, anywhere else
// nothing moves.
function showQuick(ctx, R) {
  S.result = R;
  S.visited.add('review'); S.visited.add('results');
  if (S.step === 'review') {
    S.view = null;                                                       // the person watches the run on the Review step and stays there until it is finished (owner request 2026-11-09); Results then shows the new result, not an earlier one
    ctx.swap();                                                          // the progress page now offers "Open the quick results"
    announce('Quick results are ready. The AI is still reading, so they will get better.');
  } else if (S.step === 'results' && !S.view) {
    ctx.swap();
    announce('Quick results are ready. The AI is still reading, so they will get better.');
  } else arrived(ctx, 'Quick results are ready. The AI is still reading. Open Results to see them.');
}
// The AI is done. When the quick results are on screen they are swapped for the final ones, and the page says what changed. The note of what changed is made whatever step is shown.
function finishRun(ctx, R) {
  clearToast();                                                        // the toast about the quick results is not true any more
  if (!R) { failRun(ctx, { code: 'engine_error' }); return; }
  const quick = isPartial(S.result) ? S.result : null;
  const here = S.step === 'results' && !S.view, onReview = S.step === 'review';
  S.result = R; S.running = false; S.job = null; S.partialNote = null; S.finishedAt = Date.now();
  S.visited.add('review'); S.visited.add('results');
  if (quick) {
    const lv = levelOf(S.sensitivity), d = diffResults(viewAt(quick, lv), viewAt(R, lv));           // what changed on screen: only what the meter shows now
    Object.assign(d, diffTracks(quick, R));                          // the Tracks are not on the meter, and the views above do not hold them: the first look read them with the word rules, the final result with the AI's marks
    S.change = changeFrom(d);
    const text = `The AI finished. ${S.change.text}`;
    if (here) { announce(text); toast(`The AI finished. ${S.change.text.split(/(?<=\.)\s/)[0]}`, true); ctx.swap({ idMap: d.idMap }); }             // the whole sentence is in the note at the top
    else if (onReview) { S.view = null; ctx.go('results'); announce(text); }
    else arrived(ctx, 'The AI finished. Open Results to see the new results.');
  } else {
    S.change = null;
    if (here || onReview) { if (onReview) S.view = null; ctx.go('results'); announce('Your results are ready.'); }
    else arrived(ctx, 'Your results are ready. Open Results to see them.');
  }
}
// The AI failed. With quick results (on screen, or the page saw them, or the server kept them) they stay and say so; without them the Review step (and Results) shows the error, and the step in the stepper carries a mark.
function failRun(ctx, err, partial) {
  clearToast();
  const d = describeError(err);
  if (!S.result && quickOk(partial)) { S.result = widest(partial); S.visited.add('results'); }          // the server keeps the quick results after an error: a run that failed before the page saw them still gives them
  if (isPartial(S.result)) {
    dropJob(idsOf().job);
    S.running = false; S.job = null; S.jobId = null; S.partialNote = { kind: 'failed', title: d.title, text: d.text }; S.result = settled(S.result);      // the server has no finished result to talk about, and the note "the AI is still reading" is no longer true
    S.finishedAt = Date.now();
    const text = `${d.title}. You keep the quick results.`;
    if (S.step === 'review') { S.view = null; ctx.go('results'); announce(text); }
    else if (S.step === 'results' && !S.view) { announce(text); ctx.swap(); }
    else arrived(ctx, text);
    return;
  }
  S.job.error = d;
  if (ctx.watching()) { announce(`${d.title}.`); ctx.repaint(); } else { ctx.repaint(); announce(`${d.title}. Open the Review step to try again.`); toast(`${d.title}.`, true); }
}
// The run is over (it failed, or the person stopped it): the server lets go of it, and the page is free to show another step.
function endRun() { dropJob(idsOf().job); S.running = false; S.job = null; S.jobId = null; noteHeld(); }
// The page of a run that is going on (or has failed). It is the Review step while a run is on, and Results while there is no result yet. A run goes on whatever the person does: this page is only a window onto it.
// Its words are updated in place on every poll (the buttons stay, so the keyboard keeps its place); the page is built again only when its shape changes (an error, the quick results).
export function viewRunning(ctx, eyebrow = 'Check and run') {
  const root = h('div', { class: 'progress-wrap' });
  let shape = '', n = null;
  const meta = () => (S.job?.error ? { title: 'We could not finish', lead: '' } : { title: 'Reading your chat', lead: 'This stays on your computer unless you picked a cloud engine. You can stop at any time.' });
  function draw() {
    const job = S.job;
    if (!job) return;
    if (job.error) {
      if (shape !== 'error') {
        shape = 'error'; n = null;
        const gone = job.error.action === 'upload';                       // the upload is gone: "Try again" cannot work, and the Upload step must not list the dead file
        const target = job.error.action === 'engine' ? 'engine' : 'review';
        mount(root, callout('error', job.error.title, h('p', null, job.error.text), job.error.code ? h('p', { class: 'small mono' }, job.error.code) : null),
          h('div', { class: 'export-row' }, gone
            ? h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.addChatAgain() } }, icon('upload'), 'Add the chat again')
            : [h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => startRun(ctx) } }, icon('refresh'), 'Try again'),
              h('button', { class: 'btn', type: 'button', on: { click: () => { endRun(); ctx.go(target); } } }, target === 'engine' ? 'Change the engine' : 'Back to review')]));
      }
      return;
    }
    const quick = !!S.result, want = quick ? 'quick' : 'plain';
    if (shape !== want) {
      shape = want;
      const stage = h('p', { class: 'muted', id: 'run-stage' }), fill = h('div'), count = h('p', { class: 'small muted' }), est = h('p', { class: 'small muted' }), list = h('ul', { class: 'stage-list' });
      const bar = h('div', { class: 'bar', role: 'progressbar', 'aria-label': 'Progress', 'aria-valuemin': '0', 'aria-valuemax': '100', 'aria-valuenow': '0' }, fill);
      const pctEl = h('span', { class: 'pulse-pct' }, '0%');
      n = { stage, fill, bar, count, est, list, pctEl };
      mount(root,
        h('div', { class: 'pulse', 'aria-hidden': 'true' }, h('div', { class: 'pulse-ring' }), pctEl),
        h('div', null, h('h2', null, 'Reading the chat'), stage),
        bar, count, est, list,
        h('p', { class: 'hint' }, 'Nothing is saved. You can stop at any time. You can look at other steps while the AI reads.'),
        h('div', { class: 'export-row' },
          quick ? h('button', { class: 'btn btn-primary', type: 'button', 'data-open-quick': '', on: { click: () => ctx.go('results') } }, icon('eye'), 'Open the quick results') : null,
          h('button', { class: 'btn', type: 'button', 'data-cancel-run': '', on: { click: () => { if (S.result) ctx.stopAi({ quiet: true }); else endRun(); announce('Stopped.'); ctx.go('review'); } } }, icon('arrow-left'), 'Cancel and go back')));
    }
    const p = job.progress, pct = progressPercent(p);
    n.stage.textContent = p?.stage || 'Starting';
    n.fill.style.setProperty('width', `${pct}%`);
    n.pctEl.textContent = `${pct}%`;                                  // the percent is in the circle
    n.bar.setAttribute('aria-valuenow', String(pct));
    n.count.textContent = p ? `${p.done.toLocaleString()} of ${p.total.toLocaleString()}` : 'Preparing';
    n.est.textContent = job.estimate ? `With the AI this takes ${approx(job.estimate)}. Quick results from word rules show up first, in a few seconds.` : '';
    n.est.hidden = !job.estimate;
    mount(n.list, job.stages.map((s, i) => h('li', { 'data-s': i === job.stages.length - 1 ? 'doing' : 'done' }, i === job.stages.length - 1 ? h('span', { class: 'dotc' }) : icon('check'), s)));
  }
  draw();
  return { body: root, redraw: draw, hideFoot: true, meta: meta(), eyebrow };
}


/* ---------- 1 Upload, Time frame and Volume on one page ---------- */
// The chat is added in the first card; its Time frame and Volume cards are made when a chat is there (and again when it is another chat). A change of the time frame makes the Volume card count again.
export function viewSetup(ctx) {
  const root = h('div', { class: 'setup-page' });
  const later = h('div', { class: 'setup-later' });
  let tf = null, vol = null, volBox = null, key = null, tfSig = null;
  const own = { ...ctx, sync: () => { ctx.sync(); refresh(); } };
  // Where does it come from? Optional, any number of boxes: conversations (email, WhatsApp, Messenger, social media) and comments (under posts, on social media).
  const SOURCES = [
    ['chat', 'Chat', 'Conversations', [['email', 'Email'], ['whatsapp', 'WhatsApp'], ['messenger', 'Messenger'], ['social', 'Social media'], ['other', 'Other']]],
    ['comments', 'Comments', 'Under posts and articles', [['social', 'Social media'], ['posts', 'Posts and blogs'], ['other', 'Other']]],
  ];
  const kindRow = h('fieldset', { class: 'kind-pick' },
    h('legend', { class: 'sr-only' }, 'Where does it come from? Optional, tick any.'),          // no visible words: the boxes say it (owner request 2026-11-09)
    h('div', { class: 'kind-cols' }, SOURCES.map(([g, title, hint, items]) => h('div', { class: 'kind-col', 'data-group': g },
      h('p', { class: 'kind-head' }, h('b', null, title), h('span', { class: 'small muted' }, hint)),
      h('div', { class: 'kind-checks' }, items.map(([k, label]) => {
        const key = `${g}:${k}`;
        return h('label', { class: 'kind-check' }, h('input', { type: 'checkbox', value: key, checked: S.sources.includes(key), on: { change: (e) => { S.sources = e.target.checked ? [...S.sources.filter((x) => x !== key), key] : S.sources.filter((x) => x !== key); ctx.sync(); } } }), h('span', null, label));
      }))))));
  own.belowDrop = kindRow;                                              // the boxes sit under the upload box (viewUpload puts them there)
  const up = viewUpload(own);
  // Time frame and Volume are two sub tabs: one is shown at a time. An address (#volume) or a button that names one opens that tab.
  const panels = {}, tabs = {};
  const show = (id) => { S.setupTab = id; for (const k of SECTIONS) { panels[k].hidden = k !== id; tabs[k].setAttribute('aria-selected', String(k === id)); tabs[k].tabIndex = k === id ? 0 : -1; } };
  const section = (id, body) => (panels[id] = h('section', { class: 'sx-card', id: `sec-${id}`, role: 'tabpanel', 'aria-labelledby': `tab-${id}`, hidden: (S.setupTab || 'timeframe') !== id },
    STEP_META[id].lead ? h('p', { class: 'lead' }, STEP_META[id].lead) : null, body));
  const tabBar = () => h('div', { class: 'sx-tabs tabs', role: 'tablist', 'aria-label': 'Choose what to read' }, SECTIONS.map((id) => (tabs[id] = h('button', { class: 'tab', type: 'button', role: 'tab', id: `tab-${id}`, 'aria-controls': `sec-${id}`, 'aria-selected': String((S.setupTab || 'timeframe') === id), tabindex: (S.setupTab || 'timeframe') === id ? '0' : '-1',
    on: { click: () => show(id), keydown: (e) => { const i = SECTIONS.indexOf(id), j = e.key === 'ArrowRight' ? (i + 1) % 2 : e.key === 'ArrowLeft' ? (i + 1) % 2 : -1; if (j >= 0) { e.preventDefault(); show(SECTIONS[j]); tabs[SECTIONS[j]].focus(); } } } }, STEP_META[id].label))));
  function refresh() {
    const k = S.upload ? String(S.upload.upload_id) : '';
    if (k !== key) {
      key = k; tfSig = JSON.stringify(S.timeframe);
      if (!S.upload) { tf = vol = volBox = null; mount(later, h('p', { class: 'setup-wait' }, 'Add a chat above. Then you can choose its time frame and how many messages to read.')); return; }
      tf = viewTimeframe(own); vol = viewVolume(own); volBox = h('div', null, vol.body);
      mount(later, h('div', { class: 'setup-two' }, tabBar(), section('timeframe', tf.body), section('volume', volBox)));
      return;
    }
    const now = JSON.stringify(S.timeframe);
    if (S.upload && now !== tfSig) { tfSig = now; vol = viewVolume(own); mount(volBox, vol.body); }
  }
  refresh();
  mount(root, h('section', { class: 'sx-card sx-chat', id: 'sec-upload' }, up.body), later);
  return {
    body: root, lead: up.lead, meta: { hidden: true },          // no heading block on the Upload page (owner request 2026-11-09)
    canNext: () => {
      const a = up.canNext(); if (!a.ok) return a;
      for (const v of [tf, vol]) { const r = v && v.canNext ? v.canNext() : { ok: true }; if (!r.ok) return { ...r, soft: true }; }          // a problem of the Time frame or Volume card is a note beside Next, not a lock (only a missing chat is one)
      return { ok: true };
    },
  };
}
