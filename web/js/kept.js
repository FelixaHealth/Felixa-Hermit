// Earlier results of the same chat, and what each result was made with. No DOM in this file, so node can test it.
//
// A person can keep reading while the AI reads, and can look at the last few results of the chat (for example Claude and Ollama side by side). The newest result lives where it always did (S.result, S.jobId, S.partialNote, S.change,
// plus S.madeWith and S.finishedAt). When the next run starts, that result is PARKED in S.kept (newest first, at most KEEP_MAX): { id, jobId, result, partialNote, change, madeWith, finishedAt }.
//   - With no run going on, picking an earlier result swaps it with the newest one (promote): it is then a result like any other (Review, Ask Felixa and the pattern buttons all work on it).
//   - While a run is going on, an earlier result is shown READ ONLY (S.view is its id): those parts act on S.result and S.jobId, which belong to the run.
// The server holds a finished run for 60 minutes, so an earlier result says until when Felixa can answer about it, and goes when that time is up or when the server says it is gone.
import { S } from './state.js';
import { dropJob, noteHeld, chatReset } from './forget.js';
import { empathyClose } from './empathy_hook.js';
import { modeLabel } from './live.js';

export const KEEP_MAX = 5;
export const FORGET_MS = 60 * 60 * 1000;                              // the server lets go of a finished run 60 minutes after it ended
export const NOW = 'now';                                             // the id of the newest result (the run that is going on, or the last one that finished)
let counter = 0;

// A run is going on: reading, or just starting (it may not have an id yet). A run that failed is not going on (its error is on screen).
export const liveRun = (s = S) => !!(s.running && s.job && !s.job.error);

/* ---------- what a result was made with ---------- */
// The choices that make a result. The level of the meter is not one of them (the page moves it with no new run), and neither is the upload (a new chat clears everything).
export function sigOf(body) {
  const { sensitivity, upload_id, ...rest } = body || {};
  return JSON.stringify(rest);
}
const shortModel = (label) => String(label || '').replace(/\s*\(.*$/, '').trim();            // "Haiku 5.5 (fast, default)" -> "Haiku 5.5"
// sm: the page's own summaries of the setup (steps.js), body: what is sent to the server, lab: labels() of state.js. Taken when Run is pressed.
export function madeWithOf(sm, body, lab, at = Date.now()) {
  const engine = [lab?.eng?.label, shortModel(lab?.model?.label)].filter(Boolean).join(' ');
  const depth = lab?.mode ? String(lab.mode.label || modeLabel(lab.mode.key)) : '';
  const n = 1 + Math.max(0, ...(S.kept || []).map((k) => (k && k.madeWith && k.madeWith.n) || 0));                  // the number of the run among the results of this chat (the tabs would all read the same after six quick runs)
  return { n, at, key: body?.engine?.key || '', engine: engine || 'Word rules', depth, context: sm?.context?.v || '', focus: sm?.focus?.v || '', timeframe: sm?.timeframe?.v || '', volume: sm?.volume?.v || '', sig: sigOf(body) };
}
// Were the choices changed since a result was made (mw: what it was made with, now: the choices as one text)?
export const choicesChanged = (mw, now) => !!(mw && mw.sig && now && mw.sig !== now);
export const hhmm = (ms) => { const d = new Date(ms); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
// "Claude Haiku 5.5, Screening, 14:02": made from the run's own facts.
export function tabLabel(mw) {
  if (!mw) return 'Earlier results';
  const what = [mw.engine, mw.depth, Number.isFinite(mw.at) ? hhmm(mw.at) : ''].filter(Boolean).join(', ');
  return mw.n > 0 ? `Run ${mw.n}: ${what}` : what;
}
// When the server forgets the run (and Felixa can no longer answer about it): "15:02". null when there is no run to ask about or it has not finished.
export function answerUntil(entry) {
  return entry && entry.jobId && Number.isFinite(entry.finishedAt) ? hhmm(entry.finishedAt + FORGET_MS) : null;
}

/* ---------- the newest result and the earlier ones ---------- */
export const newestEntry = () => (S.result ? { id: S.jobId || NOW, jobId: S.jobId || null, result: S.result, partialNote: S.partialNote, change: S.change, madeWith: S.madeWith, finishedAt: S.finishedAt } : null);
export const keptEntry = (id) => (id ? S.kept.find((k) => k.id === id) || null : null);
// The earlier result that is shown (read only), or null when the newest one is.
export const shownKept = () => keptEntry(S.view);
// A result that arrived while the person was not looking at it (the newest one, or one that is now an earlier result).
export const anyUnseen = () => !!(S.unseen || S.kept.some((k) => k.unseen));
// What Ask Felixa talks about: the result that is shown, and the run it came from. running: the AI still reads this result.
export function shownTarget() {
  const k = shownKept();
  return k ? { result: k.result, jobId: k.jobId, running: false, readOnly: true } : { result: S.result, jobId: S.jobId, running: S.running, readOnly: false };
}
// Is there something that a new chat, Start over or Delete would lose: a run, a result, an earlier result.
export const hasResults = () => !!(liveRun() || S.result || S.kept.length);

// The newest result goes into the list of earlier ones, in front. Called when the next run starts.
export function park() {
  const e = newestEntry();
  if (!e) return null;
  e.id = e.jobId || `r${Date.now().toString(36)}${++counter}`;
  S.kept.unshift(e);
  trim();
  noteHeld();
  return e;
}
// At most KEEP_MAX: the oldest goes, and the server lets go of its run.
export function trim() {
  while (S.kept.length > KEEP_MAX) { const old = S.kept.pop(); if (old.jobId) dropJob(old.jobId); if (S.view === old.id) S.view = null; }
}
// Earlier results that the server has forgotten (60 minutes after they finished) go from the page too. Returns how many went.
export function sweep(now = Date.now()) {
  const keep = S.kept.filter((k) => !(k.jobId && Number.isFinite(k.finishedAt) && now > k.finishedAt + FORGET_MS));
  const gone = S.kept.length - keep.length;
  if (gone) { S.kept = keep; if (S.view && !keptEntry(S.view)) S.view = null; noteHeld(); }
  return gone;
}
// The server said an earlier result is gone (404): its tab goes. Returns true when there was one.
export function forgetKept(jobId) {
  const i = S.kept.findIndex((k) => k.jobId === jobId || k.id === jobId);
  if (i < 0) return false;
  const [e] = S.kept.splice(i, 1);
  if (S.view === e.id) S.view = null;
  noteHeld();
  return true;
}
const setNewest = (e) => { S.result = e.result; S.jobId = e.jobId; S.partialNote = e.partialNote; S.change = e.change; S.madeWith = e.madeWith; S.finishedAt = e.finishedAt; };
// With no run going on, an earlier result becomes the newest one, and the newest one takes its place in the list. false when it cannot (a run is going on, or there is no such result).
export function promote(id) {
  if (liveRun() || S.running) return false;
  const i = S.kept.findIndex((k) => k.id === id);
  if (i < 0) return false;
  const [e] = S.kept.splice(i, 1);
  const was = newestEntry();
  if (was) { was.id = was.jobId || `r${Date.now().toString(36)}${++counter}`; was.unseen = S.unseen; S.kept.splice(i, 0, was); }          // a newest result that was not looked at yet keeps its "New" in the list
  setNewest(e);
  e.unseen = false;
  S.view = null; S.unseen = false;
  chatReset(); empathyClose();                                          // the talk and the window belong to the result that is shown
  noteHeld();
  return true;
}
// Before Results is drawn: an earlier result that was shown read only becomes the newest one when the run is over, and when there is no newest result at all (a run that failed) the latest earlier one takes its place.
export function resolveView() {
  sweep();
  if (S.running) return;
  if (S.view) { if (!promote(S.view)) S.view = null; return; }
  if (!S.result && S.kept.length) promote(S.kept[0].id);
}

// A run begins: the newest result is parked (or, when there is none, the run before it that failed is let go of). Called by startRun.
export function beginRun(earlierJob) {
  if (S.result) park(); else if (earlierJob) dropJob(earlierJob);
  S.view = null; S.unseen = false; S.finishedAt = null;
}
