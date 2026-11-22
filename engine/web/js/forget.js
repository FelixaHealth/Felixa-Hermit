// Lets the server go of what it holds for this page, and keeps the page honest about it. No DOM in this file, so node can test it.
//
// The server keeps two things in memory for up to an hour: the UPLOAD (the chat text) and the JOB (a run that is going on, or the results of one that has finished).
// The page knows both ids: S.upload.upload_id, and S.jobId (set when a run starts and kept after it ends; S.job is only the run that is going on, and is null once it has ended).
// So deleting the upload, starting over, using a different chat, running again and leaving the page must all let go of BOTH, with DELETE /api/jobs/<id> and DELETE /api/uploads/<id>.
// The third thing the server holds for the page is the TEXT READ FROM PICTURES (DELETE /api/ocr/<id>, ocr.js): it goes through the same release() and the same owed list, so a delete that fails is tried again.
// Only ids are handled here, never any text. After a reload the page cannot show the chat or the results again, so the page lets go of them when it goes away.
//
// Three more things keep the page honest about it:
//   - GIVEN: every upload id the server gave this page. Two files can be read at once (a second drop, the sample button, a picture that was confirmed), so an upload that the page does not keep is let go of as soon as the answer is in.
//   - OWED: an id whose deletion did not work (the server said no, was not reached, or did not answer). It stays in the note in sessionStorage and is tried again about 3 seconds later, a little later again, when the page
//     goes away, and by the next page of the tab. The page never says "deleted" for it.
//   - a run that is going on is stopped when the person leaves for another site (pagehide, even when the page goes into the back/forward cache), because nobody will read it and the AI would go on for minutes.
import { S, resetState } from './state.js';
import { api, MOCK } from './api.js';
import { empathyClose } from './empathy_hook.js';
import { clearRecords } from './workplace_runs.js';

const KEY = 'ptb-held';                                               // in sessionStorage: the two ids (no text) and the name of this page. See noteHeld and cleanStale.
const LOCK = 'ptb-page-';                                             // a Web Lock held for as long as this page lives: it tells a page that starts later that the page that wrote the ids is gone
const PAGE = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}`;
export const okId = (x) => typeof x === 'string' && /^[\w-]{4,80}$/.test(x);

let epoch = 0;
// Counts the times the page let go of a chat. A slow answer (Ask Felixa) that was asked before that must not be shown after it.
export const epochNow = () => epoch;
// The talk with Ask Felixa belongs to the result that is shown: when another one is shown the talk starts again, and an answer that is still on its way is not shown.
export function chatReset() { S.chat.messages = []; S.chat.sugg = null; epoch++; }

// The ids the page holds now.
export const idsOf = (s = S) => ({ job: (okId(s.jobId) && s.jobId) || (s.job && okId(s.job.id) && s.job.id) || null, upload: (s.upload && okId(s.upload.upload_id) && s.upload.upload_id) || null });

// The ids of the earlier results the page keeps (kept.js): they are runs on the server too, and go when the chat goes.
export const keptIds = (s = S) => (Array.isArray(s.kept) ? s.kept : []).map((k) => k && k.jobId).filter(okId);

// The id of the run that is going on (not the results of one that has finished, and not one that failed: its error screen stays), or null.
export const runningId = (s = S) => (s.running && s.job && !s.job.error && okId(s.job.id) ? s.job.id : null);

// What to ask the server when the page goes away. A page that really goes away (persisted false: a reload, the tab closes, the address changes): one call for the run and one for the upload.
// A page that only goes into the back/forward cache (persisted true, for example the person went to another site and may come Back) keeps the results and the upload for that Back,
// but a run that is going on stops (running true): nobody is there to read it, and the AI would go on reading for minutes.
export function leavePlan(ids, persisted, running = false) {
  const out = [];
  if (persisted) { if (running && ids && ids.job) out.push({ kind: 'job', id: ids.job }); return out; }
  if (ids && ids.job) out.push({ kind: 'job', id: ids.job });
  for (const id of (ids && Array.isArray(ids.jobs) ? ids.jobs : [])) if (okId(id) && id !== (ids && ids.job)) out.push({ kind: 'job', id });          // the earlier results the page keeps (ids.jobs, optional) go too
  if (ids && ids.upload) out.push({ kind: 'upload', id: ids.upload });
  return out;
}

/* ---------- letting go of one id, and what is still owed ---------- */
// What one DELETE came to. gone: the server let go (or had let go already: 404). refused: it answered with an error (500, 403 ...). unreachable: nothing came back (the network failed).
// silent: it did not answer within answerMs (the call may still finish; the page does not wait for it). Only gone is "deleted": every other answer is "could not delete".
export const GONE = 'gone', REFUSED = 'refused', UNREACHABLE = 'unreachable', SILENT = 'silent';
const given = new Set();                                              // upload ids the server gave this page and that are not let go of yet
const liveOcr = new Set();                                            // ids of text read from pictures that the server holds for this page now (ocr.js adopts them; release() lets go)
const liveReads = new Set();                                          // ids of the chat files, texts and voice files the server is reading for this page now (steps.js: adoptRead when a reading begins, releaseRead when it ends)
const owed = new Map();                                               // 'kind:id' -> { kind, id }: the page asked for a delete and the server has not said it is gone
const inflight = new Map();                                           // 'kind:id' -> the answer that is on its way (a second ask for the same id waits for the same call)
const keyOf = (kind, id) => `${kind}:${id}`;
let answerMs = 10000, retryMs = [3000, 10000, 30000], retried = 0, retryTimer = null;      // how long a delete may take before the page calls it unanswered, and when it tries again

// An upload the server gave this page. The page keeps one at a time (S.upload); keepOnly lets go of the others.
export function adoptUpload(id) { if (okId(id)) given.add(id); }
// The text the picture reader holds for this page (ocr.js tells forget.js the id as soon as it exists). It is in the note too, so a page that dies is cleaned up by the next page of the tab.
export function adoptOcr(id) { if (okId(id)) { liveOcr.add(id); noteHeld(); } }

// A file that is being read. When the page goes away the server is told to stop (it also notices the closed request, but the page does not count on that: a long PDF or recording would go on for minutes for nobody).
export function adoptRead(id) { if (okId(id)) liveReads.add(id); }
export function releaseRead(id) { liveReads.delete(id); }

function ask(kind, id, keepalive) {
  const call = kind === 'job' ? api.cancelJob(id, keepalive) : kind === 'ocr' ? api.ocrForget(id, keepalive) : api.deleteUpload(id, keepalive);
  return call.then(() => GONE, (e) => (e && e.status === 404 ? GONE : e && e.status > 0 ? REFUSED : UNREACHABLE));
}
// Lets go of one run or one upload on the server. Resolves with what came of it (see above), never rejects. Until the server says gone, the id stays owed: it stays in the note in sessionStorage and is tried again.
export function release(kind, id, keepalive = false) {
  if (!okId(id)) return Promise.resolve(GONE);
  const k = keyOf(kind, id);
  if (kind === 'upload') given.delete(id);
  if (kind === 'ocr') liveOcr.delete(id);
  if (inflight.has(k)) return inflight.get(k);
  owed.set(k, { kind, id }); noteHeld();
  let seen, timer;
  const real = ask(kind, id, keepalive).then((r) => {
    if (inflight.get(k) === seen) inflight.delete(k);
    if (r === GONE) owed.delete(k); else later();
    if (!owed.size) { retried = 0; clearTimeout(retryTimer); retryTimer = null; }
    noteHeld();
    return r;
  });
  const quiet = new Promise((res) => { timer = setTimeout(() => res(SILENT), answerMs); });
  seen = Promise.race([real, quiet]).then((r) => {
    clearTimeout(timer);
    if (r === SILENT) { if (inflight.get(k) === seen) inflight.delete(k); later(); }          // no answer: the next try sends a new call (the old one may still finish; a second delete of the same id says 404, which is gone)
    return r;
  });
  inflight.set(k, seen);
  return seen;
}
// Another try for everything that is owed: about 3 seconds after a failure, then 10, then 30 (and when the page goes away, and from the next page of the tab).
function later() {
  if (retryTimer || retried >= retryMs.length || !owed.size) return;
  retryTimer = setTimeout(() => { retryTimer = null; retried++; retryOwed(); }, retryMs[retried]);
}
export function retryOwed(keepalive = false) {
  return Promise.all([...owed.values()].map((v) => release(v.kind, v.id, keepalive))).then((r) => r.every((x) => x === GONE));
}
// The page keeps one upload. Every other upload the server gave it (a file that was read while another was, a picture that was confirmed) is let go of now.
export function keepOnly(id) {
  return Promise.all([...given].filter((x) => x !== id).map((x) => release('upload', x))).then((r) => r.every((x) => x === GONE));
}

// true when the server let go (or had let go already: 404), false when it could not (see above). Never throws.
export const dropJob = (id, keepalive = false) => (id ? release('job', id, keepalive).then((r) => r === GONE) : Promise.resolve(true));
export const dropUpload = (id, keepalive = false) => (id ? release('upload', id, keepalive).then((r) => r === GONE) : Promise.resolve(true));
export const dropOcr = (id, keepalive = false) => (id ? release('ocr', id, keepalive).then((r) => r === GONE) : Promise.resolve(true));
// The text read from pictures that the server was asked to forget and has not (yet) said it did: tried again now. true when none is left.
const dropOwedOcr = () => Promise.all([...owed.values()].filter((v) => v.kind === 'ocr').map((v) => release('ocr', v.id))).then((r) => r.every((x) => x === GONE));
// The run and the upload of the chat that goes, every other upload the page was given, and any text from pictures that is still on the server. true when the server let go of all of them.
export const dropBoth = (ids) => Promise.all([dropJob(ids.job), dropUpload(ids.upload), keepOnly(null), dropOwedOcr()]).then((r) => r.every(Boolean));

// The page forgets the run: the results, the job and the talk with Ask Felixa about them. The upload and the setup stay. (The chat is only wiped when there was a run to forget.)
export function clearRun() {
  const had = !!(idsOf().job || S.result || S.upload);
  const earlier = keptIds();
  S.running = false; S.job = null; S.jobId = null; S.result = null; S.partialNote = null; S.change = null; S.leftNote = false; S.run = null;
  S.kept = []; S.view = null; S.madeWith = null; S.finishedAt = null; S.unseen = false;          // the earlier results are results of this chat: they go with it, on the server too
  for (const id of earlier) dropJob(id);
  if (had) { S.chat.messages = []; S.chat.sugg = null; epoch++; }
  empathyClose();                                                       // the window over the results has nothing to show any more
  noteHeld();
}

// "Use a different chat", and an upload that is replaced: the upload and the run go, on the server too. The setup stays. Returns true when the server answered.
export function letGoOfChat() {
  const ids = idsOf(), earlier = keptIds();
  clearRun();                                                           // while the upload is still there, so a chat that was only uploaded counts as something to let go of
  S.upload = null;
  noteHeld();
  return Promise.all([dropBoth(ids), ...earlier.map((id) => dropJob(id))]).then((r) => r.every(Boolean));          // (clearRun asked for the earlier results already: the same answer comes back)
}

// "Delete my upload" and "Start over": the page forgets everything (the setup too, but not a cloud key held for the session), and the server lets go of the run and the upload. Returns true when the server answered.
export function letGoOfAll() {
  const ids = idsOf(), key = S.keyHeld, earlier = keptIds();
  resetState(); S.keyHeld = key;
  clearRecords();          // "Delete my upload" and "Start over": the Workplace folders of this visit go too
  epoch++;
  empathyClose();
  noteHeld();
  return Promise.all([dropBoth(ids), ...earlier.map((id) => dropJob(id))]).then((r) => r.every(Boolean));
}

/* ---------- a page that goes away ---------- */
// pagehide with persisted false: the page really unloads (a reload, the tab closes, the address changes). After that the page cannot show this chat again, so the server lets go of it now.
// keepalive lets the calls finish while the page closes. The ids stay in sessionStorage, so the next page repeats the calls if one was lost (see cleanStale).
// pagehide with persisted true: the page goes into the back/forward cache (for example to another site) and may come back with Back. The results and the upload wait for that Back (the server forgets them
// after 60 minutes), but a run that is going on is stopped on the server: nobody will read it, and the AI would go on for minutes. The page forgets the run at once (so nothing asks the server about a run that is gone)
// and, when the person comes Back, app.js says so (takeLeft, LEAVE_NOTE).
let left = false;
export function takeLeft() { const x = left; left = false; return x; }
export function onPageHide(e) {
  const persisted = !!(e && e.persisted), run = runningId();
  if (MOCK && !(persisted && run)) return;                              // the fake server dies with the page; it only needs the stop, to show what the page does when the person comes Back
  for (const id of liveReads) api.stopReading(id, true).catch(() => {});          // a file that is being read is stopped on the server (a gone page, or one put aside, has nobody to read it for)
  for (const c of leavePlan({ ...idsOf(), jobs: keptIds() }, persisted, !!run)) (c.kind === 'job' ? dropJob : dropUpload)(c.id, true);
  const mine = idsOf().upload;
  for (const id of [...given]) if (!persisted || id !== mine) release('upload', id, true);          // a file the page was given and does not keep
  for (const v of [...owed.values()]) release(v.kind, v.id, true);                                 // what did not work before: one more try while the page can still send it
  if (persisted && run) { S.running = false; S.job = null; S.jobId = null; left = true; noteHeld(); }
}

/* ---------- a page that died without saying goodbye ---------- */
// The two ids (no text) are kept in sessionStorage, so a page that was killed without pagehide (a crash, a phone that threw the tab away) can be cleaned up by the next page of the same tab.
// A copy of the tab (Duplicate tab) copies sessionStorage too, so the new page first asks whether the page that wrote the ids is still alive: that page holds a Web Lock while it lives.
let locked = false;
function holdLock() {
  if (locked || typeof navigator === 'undefined' || !navigator.locks || !navigator.locks.request) return;
  locked = true;
  try { navigator.locks.request(LOCK + PAGE, () => new Promise(() => {})).catch(() => {}); } catch { locked = false; }
}
// The ids the note holds: the ones the page holds now, else the ones it asked the server to let go of and that are not gone yet (owed). The note keeps its shape: the page, one run and one upload,
// and one text from pictures when there is one (the key is left out when there is none).
function noted() {
  const now = idsOf(), first = (kind) => { for (const v of owed.values()) if (v.kind === kind) return v.id; return null; };
  const job = now.job || first('job');
  const jobs = [...new Set([...keptIds(), ...[...owed.values()].filter((v) => v.kind === 'job').map((v) => v.id)])].filter((id) => id !== job);          // the earlier results the page keeps, and runs that are still owed
  return { job, upload: now.upload || first('upload'), ocr: [...liveOcr][0] || first('ocr'), jobs };
}
export function noteHeld() {
  if (MOCK || typeof sessionStorage === 'undefined') return;
  const ids = noted();
  try {
    if (!ids.job && !ids.upload && !ids.ocr && !ids.jobs.length) sessionStorage.removeItem(KEY);
    else { sessionStorage.setItem(KEY, JSON.stringify({ page: PAGE, job: ids.job, upload: ids.upload, ...(ids.ocr ? { ocr: ids.ocr } : {}), ...(ids.jobs.length ? { jobs: ids.jobs } : {}) })); holdLock(); }
  } catch { /* the safety net is optional */ }
}
// The lock of a page that has just been reloaded can still show for a moment, so a lock that is held is asked about a few times before the page is called alive.
async function ownerGone(page) {
  if (typeof navigator === 'undefined' || !navigator.locks || !navigator.locks.query) return false;          // cannot tell: leave it alone
  try {
    for (let i = 0; i < 4; i++) {
      const q = await navigator.locks.query();
      if (!(q.held || []).concat(q.pending || []).some((l) => l && l.name === LOCK + page)) return true;
      await new Promise((r) => setTimeout(r, 80));
    }
    return false;
  } catch { return false; }
}
// At the start of a page: the ids an earlier page of this tab left behind are let go of, quietly. Returns true when there were some (so the page can say the chat is not kept after a reload).
export async function cleanStale() {
  if (MOCK || typeof sessionStorage === 'undefined') return false;
  let rec = null;
  try { rec = JSON.parse(sessionStorage.getItem(KEY) || 'null'); } catch { rec = null; }
  if (!rec || typeof rec !== 'object' || rec.page === PAGE) return false;
  const job = okId(rec.job) ? rec.job : null, upload = okId(rec.upload) ? rec.upload : null, ocr = okId(rec.ocr) ? rec.ocr : null;
  const jobs = (Array.isArray(rec.jobs) ? rec.jobs : []).filter(okId).slice(0, 20);
  if (!job && !upload && !ocr && !jobs.length) { try { sessionStorage.removeItem(KEY); } catch { /* none */ } return false; }
  if (!(await ownerGone(String(rec.page)))) return false;
  if (job) owed.set(keyOf('job', job), { kind: 'job', id: job });
  for (const id of jobs) owed.set(keyOf('job', id), { kind: 'job', id });
  if (upload) owed.set(keyOf('upload', upload), { kind: 'upload', id: upload });
  if (ocr) owed.set(keyOf('ocr', ocr), { kind: 'ocr', id: ocr });
  noteHeld();                                                           // the note is this page's now, and stays until the server says the ids are gone (a lost call is tried again, here and by the next page)
  retryOwed();
  return true;
}

/* ---------- for the tests only ---------- */
export const _testing = {
  reset() { given.clear(); liveOcr.clear(); liveReads.clear(); owed.clear(); inflight.clear(); clearTimeout(retryTimer); retryTimer = null; retried = 0; left = false; answerMs = 10000; retryMs = [3000, 10000, 30000]; },
  timings({ answer, retry } = {}) { if (answer) answerMs = answer; if (retry) retryMs = retry; },
  given: () => [...given],
  live: () => [...liveOcr],
  reads: () => [...liveReads],
  owed: () => [...owed.values()].map((v) => keyOf(v.kind, v.id)),
};
