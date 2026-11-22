// The fake picture reader for ?mock=1. No file is ever read: only its name and kind are used. The text comes from mock/ocr.json.
// It speaks like the real server: POST /api/ocr stays open until the reading is done (the page picks the id, so it can ask GET /api/ocr/{id}/status how far it is meanwhile),
// the answer is { ocr_id, pages, files, draft, summary, suggested_names }, and confirm answers like a normal upload.
// Switches (add them to the address with &):
//   ocr=0              the reader is not available on this computer (the reason is shown)
//   ocrcold=1          first time: the reader is not ready, and gets ready (in the background, or during the first read) for a few seconds
//   ocrslow=1          a slow read (12 seconds), to watch the progress
//   ocrmany=1          a long chat (about 80 messages), to try scrolling
//   ocrdates=1         the messages have dates and times, not only times of day
//   ocrtimes=0         no times at all
//   ocrnames=0         the reader suggests no names
//   ocrgroup=1         a group chat: the messages on the left have the names of two people, the ones on the right have no name
//   ocrgroup=gap       the same, but the first message on the left has no name (its name line was cut off at the top of the picture): the page asks for that name at the message
//   ocrlist=1          a list with names above every message (two people)
//   ocrfail=notext|timeout|big|pages|unavailable|gone     what goes wrong (pages: the old "more than 60 pages" of a server from before the limits were taken away)
//   oldocr=1           a server from before the limits were taken away: it names 20 files, 60 pages and 25 MB (the real one names none)
//   ocrreport=1        the pages are a report or a table, not a chat: no sides, no names, and the server says chat_like is false (the page asks "This may not be a chat" first)
//   ocrpdf=1           every PDF that is added to the Upload step is only pictures
//   a file named *.weirdvoice is a sound the server refuses (the page's own list does not know the name); with &transcribe=1 the refusal carries offer: 'transcribe', as the real server's does when this computer can transcribe
//   ocrdemo=choose|read|check|one|pdf     start with made-up pictures already added (choose: in the list, read: reading, check: the text is ready)
const q = new URLSearchParams(location.search);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const fail = (status, code, message, offer) => {
  const e = new Error(message); e.code = code; e.status = status;
  e.data = { code, message, ...(offer ? { offer } : {}) };
  return e;
};
const reads = new Map();
export const heldOcr = () => [...reads.keys()];                      // the text of pictures that the fake reader still holds (the page tests ask). Like the real server, it holds it until the page says forget: a confirm does not let go of it.
const prep = { until: 0, ready: q.get('ocrcold') !== '1' };
let source = null;
const load = async () => source || (source = await (await fetch('mock/ocr.json', { cache: 'no-store' })).json());
const isPdf = (f) => /pdf/i.test(String((f && f.type) || '')) || /\.pdf$/i.test(String((f && f.name) || ''));
const isImage = (f) => /^image\//i.test(String((f && f.type) || '')) || /\.(png|jpe?g|heic|heif|tiff?|gif|bmp|webp)$/i.test(String((f && f.name) || ''));
const isReady = () => { if (!prep.ready && prep.until && Date.now() >= prep.until) prep.ready = true; return prep.ready; };

/* ---------- options, and the answer of the normal upload ---------- */
export function withOcr(o) {
  const names = ['English', 'Polish', 'Spanish', 'French', 'German', 'Russian', 'Ukrainian', 'Portuguese', 'Italian'];
  o.ocr = q.get('ocr') === '0'
    ? { available: false, ready: false, reason: 'Reading pictures works only on a Mac, because Felixa uses the text reader that comes with macOS. Use a text file, or copy and paste the text.', languages: [], language_codes: [] }
    : { available: true, ready: isReady(), languages: names, language_codes: ['en', 'pl', 'es', 'fr', 'de', 'ru', 'uk', 'pt', 'it'] };
  if (q.get('oldocr') === '1') Object.assign(o.ocr, { max_files: 20, max_pages: 60, max_file_mb: 25 });          // a server from before the limits were taken away
  return o;
}
// What POST /api/upload says to a picture, or to a PDF that is only pictures: no garbage, and an offer.
export function refuseUpload(file) {
  if (!file) return;
  if (/\.weirdvoice$/i.test(String(file.name || ''))) throw fail(422, 'not_a_text_file', 'This is a sound file. Felixa can turn speech into text on the Transcribe tab. Use that, then check the text.', q.get('transcribe') === '1' ? 'transcribe' : undefined);
  if (isImage(file)) throw fail(422, 'is_a_picture', 'This is a picture. Felixa can read the words in pictures on a Mac. It does not judge faces or photos.', 'ocr');
  if (isPdf(file) && (q.get('ocrpdf') === '1' || /scan|picture|image|photo|screenshot|ocr/i.test(String(file.name || '')))) {
    throw fail(422, 'no_text_in_file', 'This PDF is made of pictures of pages. Felixa can read the words in them on this computer.', 'ocr');
  }
}

/* ---------- the routes ---------- */
export async function ocrRoute(method, path, { json, form } = {}) {
  const m = /^\/api\/ocr(?:\/([^/]+))?(?:\/(status|confirm))?$/.exec(path);
  if (!m) throw fail(404, 'not_found', 'Not found.');
  const [, id, sub] = m;
  if (id === 'prepare' && !sub) return prepare(method);
  if (method === 'POST' && !id) return read(form);
  if (method === 'GET' && id && sub === 'status') return status(id);
  if (method === 'POST' && id && sub === 'confirm') return confirm(id, json);
  if (method === 'DELETE' && id && !sub) { const r = reads.get(id); if (r) { r.cancelled = true; reads.delete(id); } return { ok: true }; }
  throw fail(404, 'not_found', 'Not found.');
}

function prepare(method) {
  if (q.get('ocr') === '0') return { available: false, ready: false, preparing: false, reason: 'Reading pictures works only on a Mac.' };
  if (method === 'POST' && !isReady() && !prep.until) prep.until = Date.now() + 3200;
  const ready = isReady();
  return { available: true, ready, preparing: !ready && !!prep.until };
}

// The whole reading, in one open request. The record is kept so that the status can say how far it is.
async function read(form) {
  const files = form ? form.getAll('files') : [];
  if (!files.length) throw fail(422, 'not_a_picture', 'Choose at least one picture or PDF.');
  const f = q.get('ocrfail');
  if (f === 'big') throw fail(413, 'file_too_big', 'This is too big for the memory of this computer. Pictures are read in memory and never kept. Read fewer or smaller pictures at a time.');
  if (f === 'pages') throw fail(422, 'too_many_pages', 'That is more than 60 pages. Read fewer pictures at once.');
  if (f === 'unavailable') throw fail(503, 'ocr_unavailable', 'To read pictures, this Mac needs Apple\'s free developer tools. Open Terminal, type xcode-select --install and press Return. Then try again.');
  const info = files.map((x) => ({ name: String((x && x.name) || 'picture').slice(0, 120), pages: isPdf(x) ? 4 : 1 }));
  const pages = info.reduce((a, b) => a + b.pages, 0);
  const given = form.get('ocr_id');
  const id = typeof given === 'string' && /^[A-Za-z0-9_-]{8,64}$/.test(given) ? given : `mock-ocr-${Date.now().toString(36)}${Math.floor(Math.random() * 1e4)}`;
  const cold = isReady() ? 0 : 3200, span = q.get('ocrslow') === '1' ? 12000 : 2600;
  const rec = { t0: Date.now(), files: info, pages, cold, span, cancelled: false, state: 'running', result: null, error: null };
  reads.set(id, rec);
  await sleep(cold + span);
  if (rec.cancelled) throw fail(409, 'ocr_cancelled', 'Reading was stopped.');
  if (cold) { prep.ready = true; }
  if (f === 'notext') { rec.state = 'error'; throw fail(422, 'ocr_no_text', 'Felixa could not find any words in the pictures. Try a sharper picture, or one that shows only the chat.'); }
  if (f === 'timeout') { rec.state = 'error'; throw fail(504, 'ocr_timeout', 'Reading the pictures took too long, so Felixa stopped. Try fewer pictures at once.'); }
  const built = await draftFor(pages);
  rec.state = 'done'; rec.result = { ocr_id: id, pages, files: info, ...built };
  return rec.result;
}

function status(id) {
  const r = reads.get(id);
  if (!r) throw fail(404, 'ocr_not_found', 'That reading is gone. Please add the pictures again.');
  const t = Date.now() - r.t0;
  const out = { ocr_id: id, state: r.state, progress: null };
  if (r.state === 'done') { out.progress = { stage: 'done', message: 'Done.', done: 1, total: 1, percent: 100, first_time: false }; out.result = r.result; return out; }
  if (r.state === 'error') { out.progress = { stage: 'done', message: 'Done.', done: 1, total: 1, percent: 100, first_time: false }; return out; }
  if (t < r.cold) { out.progress = { stage: 'preparing', message: 'Getting the text reader ready, first time only.', done: 0, total: 1, percent: 2, first_time: true }; return out; }
  const f = Math.min(1, (t - r.cold) / r.span);
  if (f < 0.9) { const total = r.pages, done = Math.floor((f / 0.9) * total); out.progress = { stage: 'reading', message: 'Reading the pictures on this computer.', done, total, percent: Math.round(5 + 88 * done / total), first_time: false }; }
  else out.progress = { stage: 'arranging', message: 'Putting the messages in order.', done: 1, total: 1, percent: 94, first_time: false };
  return out;
}

// A made-up chat spread over the pages. A page that has no text of its own repeats one of the four.
async function draftFor(pages) {
  const src = await load();
  const times = q.get('ocrtimes') !== '0', dates = q.get('ocrdates') === '1';
  const group = q.get('ocrgroup') === '1' || q.get('ocrgroup') === 'gap', list = q.get('ocrlist') === '1', report = q.get('ocrreport') === '1';
  const again = q.get('ocrmany') === '1' ? 4 : 1;
  const draft = [];
  let who2 = 0;
  for (let p = 1; p <= pages; p++) {
    const mine = src.draft.filter((d) => d.page === ((p - 1) % 4) + 1);
    let y = 116;
    for (let k = 0; k < again; k++) {
      for (const d of mine) {
        const t = !times || d.t == null ? null : dates ? `2026-10-${String(10 + Math.floor((p - 1) / 2)).padStart(2, '0')}T${d.t}:00` : d.t;
        // where the lines are on a made-up screenshot (the same picture the demo draws), as shares of the picture
        const lines = Math.max(1, Math.ceil(d.text.length / 26)), hgt = lines * 22 + 16, w = Math.min(250, 28 + Math.min(d.text.length, 28) * 7.2), x = d.side === 'right' ? 390 - 16 - w : 16;
        const box = [p, +(x / 390).toFixed(4), +(y / 780).toFixed(4), +(w / 390).toFixed(4), +(hgt / 780).toFixed(4)];
        y += hgt + 10;
        let who = null;
        if (group && d.side === 'left') { who = who2 % 2 === 0 ? 'Priya' : 'Sam'; who2 += 1; if (q.get('ocrgroup') === 'gap' && who2 === 1) who = null; }
        if (list) who = d.side === 'right' ? src.names.right : d.side === 'left' ? src.names.left : null;
        draft.push({ ...d, n: draft.length + 1, t: report ? null : t, page: p, who: report ? null : who, side: report ? 'unknown' : d.side, check: report ? true : d.check, boxes: y > 700 ? [] : [box] });          // a report has no sides, no names and no times
      }
    }
  }
  const low = draft.filter((d) => d.check).length, timed = draft.filter((d) => d.t).length, iso = draft.filter((d) => d.t && d.t.includes('T')).length;
  const kind = !timed ? 'none' : iso === timed ? 'date_and_time' : iso === 0 ? 'time_of_day' : 'mixed';
  const names = q.get('ocrnames') === '0' || report ? { left: null, right: null } : group ? { left: 'Weekend walk', right: null } : { left: src.names.left, right: list ? src.names.right : null };
  return {
    draft,
    summary: { pages, lines: Math.round(draft.length * 1.6), messages: draft.length, low_confidence: low, to_check: low, overlaps_removed: pages > 1 ? pages - 1 : 0, times_found: timed, times: kind,
      sides: { left: draft.filter((d) => d.side === 'left').length, right: draft.filter((d) => d.side === 'right').length, unknown: draft.filter((d) => d.side === 'unknown').length }, layout: report ? 'mixed' : list ? 'list' : group ? 'group' : 'bubbles', notes: [], dropped: {}, chat_like: report ? false : true },
    suggested_names: names,
  };
}

// Checks the body like the real server does (nothing is echoed back), then answers like a normal upload.
async function confirm(id, body) {
  const r = reads.get(id);
  if (q.get('ocrfail') === 'gone' || !r) throw fail(404, 'ocr_not_found', 'That reading is gone. Please add the pictures again.');
  if (r.state !== 'done') throw fail(409, 'ocr_not_ready', 'The pictures are still being read. Please wait a moment.');
  const okMsg = (m) => m && typeof m === 'object' && Number.isInteger(m.n) && m.n >= 1 && (m.side === undefined || ['left', 'right', 'unknown'].includes(m.side)) && (m.text === undefined || (typeof m.text === 'string' && m.text.length <= 4000))
    && (m.who === undefined || (typeof m.who === 'string' && m.who.length <= 60)) && (m.delete === undefined || typeof m.delete === 'boolean') && Object.keys(m).every((k) => ['n', 'side', 'text', 'who', 'delete'].includes(k));
  const okBody = body && typeof body === 'object' && Object.keys(body).every((k) => ['left_name', 'right_name', 'messages', 'swap'].includes(k)) && (body.messages === undefined || (Array.isArray(body.messages) && body.messages.every(okMsg)));
  if (!okBody) throw fail(422, 'invalid_request', 'That did not work. Check your choices and try again.');
  const clean = (v) => { if (v == null) return null; const n = String(v).replace(/\s+/g, ' ').trim(); if (!n) return null; if (/:/.test(n) || n.split(' ').length > 5 || n.length > 40 || !/\p{L}/u.test(n)) throw fail(422, 'invalid_names', 'Write a short name for each person: letters, up to 40 characters, and no colon.'); return n; };
  const left = clean(body.left_name), right = clean(body.right_name);
  if (left && right && left.toLowerCase() === right.toLowerCase()) throw fail(422, 'same_names', 'The two names must be different.');
  const by = new Map((body.messages || []).map((m) => [m.n, m]));
  const flip = { left: 'right', right: 'left', unknown: 'unknown' };
  const out = [];
  for (const d of r.result.draft) {
    const e = by.get(d.n);
    if (e && e.delete) continue;
    let side = (e && e.side) || d.side;
    if (body.swap) side = flip[side];
    const text = String(e && e.text != null ? e.text : d.text).trim();
    if (!text) continue;
    let who = null; try { who = clean(e && e.who != null ? e.who : d.who); } catch { who = null; }
    const name = who || (side === 'left' ? left : side === 'right' ? right : null);
    if (!who && side === 'unknown') throw fail(422, 'sides_needed', 'Some messages have no side yet. Choose left or right for each one, or delete it.');
    if (!name) throw fail(422, 'names_needed', 'Write who is on the left and who is on the right.');
    out.push({ who: name, text });
  }
  if (!out.length) throw fail(422, 'nothing_left', 'No messages are left to read. Keep at least one.');
  const counts = {};
  out.forEach((m) => { counts[m.who] = (counts[m.who] || 0) + 1; });
  const times = q.get('ocrtimes') !== '0', dated = times && q.get('ocrdates') === '1';
  const base = r.files[0].name.replace(/\.(pdf|png|jpe?g|heic|tiff?|gif|bmp|webp)$/i, '');
  return {
    upload_id: `mock-ocr-up-${Date.now()}`,
    filename: r.files.length === 1 ? `${base.slice(0, 90) || 'Pictures'} (pictures).csv` : `Pictures (${r.files.length}).csv`,
    format: 'Table (CSV)',
    messages: out.length,
    participants: Object.entries(counts).map(([name, messages]) => ({ name, messages })),
    ignored: { media: 0, system: 0 },
    first_at: dated ? '2026-10-10 10:42' : null, last_at: dated ? '2026-10-12 18:07' : null, has_times: dated,
    preview: out.slice(0, 6).map((m, i) => ({ n: i + 1, who: m.who, text: m.text.slice(0, 240), at: null })),
    warnings: ['Felixa read this chat from pictures on this computer. Some words may still be wrong.', ...(times && !dated ? ['Felixa saw times in the pictures but no dates, so it cannot use the times.'] : [])],
  };
}

/* ---------- made-up pictures, to try the screens with (?mock=1&ocrdemo=...) ---------- */
const wrap = (g, text, width) => {
  const out = [];
  let line = '';
  for (const w of String(text).split(/\s+/)) {
    const next = line ? `${line} ${w}` : w;
    if (g.measureText(next).width > width && line) { out.push(line); line = w; } else line = next;
  }
  if (line) out.push(line);
  return out;
};
function drawPage(msgs, index) {
  const W = 390, H = 780, c = document.createElement('canvas');
  c.width = W; c.height = H;
  const g = c.getContext('2d');
  g.fillStyle = '#ffffff'; g.fillRect(0, 0, W, H);
  g.fillStyle = '#f6f6f6'; g.fillRect(0, 0, W, 92);
  g.fillStyle = '#111111'; g.font = '600 15px -apple-system, Helvetica, Arial, sans-serif'; g.fillText('9:41', 24, 28);
  g.font = '600 17px -apple-system, Helvetica, Arial, sans-serif'; g.textAlign = 'center'; g.fillText('Maya', W / 2, 66); g.textAlign = 'left';
  g.fillStyle = '#d0d0d0'; g.fillRect(0, 92, W, 1);
  g.font = '16px -apple-system, Helvetica, Arial, sans-serif';
  let y = 116;
  for (const m of msgs) {
    const lines = wrap(g, m.text, 220);
    const w = Math.min(250, Math.max(...lines.map((l) => g.measureText(l).width)) + 28), hgt = lines.length * 22 + 16;
    const right = m.side === 'right', x = right ? W - 16 - w : 16;
    g.fillStyle = right ? '#0b84fe' : '#e9e9eb';
    g.beginPath(); g.roundRect(x, y, w, hgt, 18); g.fill();
    g.fillStyle = right ? '#ffffff' : '#111111';
    lines.forEach((l, i) => g.fillText(l, x + 14, y + 24 + i * 22));
    y += hgt + 10;
    if (y > H - 80) break;
  }
  g.fillStyle = '#f6f6f6'; g.fillRect(0, H - 56, W, 56);
  g.fillStyle = '#9a9a9a'; g.font = '15px -apple-system, Helvetica, Arial, sans-serif'; g.fillText('iMessage', 28, H - 22);
  return new Promise((resolve) => c.toBlob((b) => resolve(new File([b], `Screenshot 2026-10-10 at 10.${40 + index}.00.png`, { type: 'image/png', lastModified: Date.UTC(2026, 9, 10, 10, 40 + index) })), 'image/png'));
}
// n pictures that look like chat screenshots (the words are the made-up chat), or one PDF when n is 0.
export async function demoFiles(n) {
  if (n === 0) return [new File([new Uint8Array(4096)], 'chat-screenshots.pdf', { type: 'application/pdf', lastModified: Date.UTC(2026, 9, 10) })];
  const src = await load();
  const out = [];
  for (let i = 0; i < n; i++) out.push(await drawPage(src.draft.filter((d) => d.page === (i % 4) + 1 && d.side !== 'unknown'), i));
  return out;
}
