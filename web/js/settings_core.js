// What the person can set about the tracks and the privacy of a run, without any DOM (node can test it): the two minimums for a direction, the model that reads the tracks, and Incognito in the words of the Review step and
// the Results page. The boxes that draw these are in js/settings.js. Nothing here is remembered: it all lives in S for the session, like the rest of the setup.
//   the owner, 2026-11-03: "Minimum data means minimum number of messages that indicates certain pattern." / "In terms of AI model, let me always choose and suggest best alternative." / "Also, include 'Incognito' after file is uploaded."
import { S, optionOf } from './state.js';

/* ---------- the words (every sentence 26 words or fewer) ---------- */
export const MIN_LEGEND = 'Minimum messages';
export const MIN_HINT = 'Set how many messages a track needs before it says up or down. Leave a box empty to use the usual number.';
export const MIN_HITS_LABEL = 'Messages with the wording needed before a track says up or down';
export const MIN_READ_LABEL = 'Messages read needed';
export const MIN_WARN = 'Lower numbers give directions that are less reliable.';
export const MIN_FLOOR = 'A direction already needs a few marked messages, so a low number does nothing in a long chat.';
// The numbers are the exact chances that tests/test_tracks_min.py works out with tracks.chance_direction (4 messages with the wording among 60 read, among 120 read).
export const MIN_CHANCE = 'With few messages, chance alone can look like a direction. A calculation, not a test: 4 messages with the wording, placed at random among 60, are called up or down about 1 time in 3. Among 120 it is about 1 time in 45.';
export const MIN_RESET = 'Use the usual numbers';
export const MODEL_LEGEND = 'Which AI reads the tracks';
export const MODEL_HINT = 'The AI you picked in the Engine step reads everything else. Pick the one that reads the tracks. The figures show how often it agreed with AI helpers on made-up chats.';
export const MODEL_RESET = 'Use the suggested one';

/* ---------- the minimums ---------- */
export const MIN_DEFAULT = { hits: 4, read: 12 };                    // tracks.MIN_HITS and tracks.MIN_READ (the server's `needs` says the same)
export const MIN_RANGE = { hits: [1, 200], read: [3, 5000] };        // tracks.MIN_HITS_RANGE and MIN_READ_RANGE: the server refuses a number outside them (422)
const KEY = { hits: 'minHits', read: 'minRead' };
const BAD = { hits: '', read: '' };                                  // the message of a number that was typed and is not good, so the Focus step does not go on with a box that says one thing and a request that says another
const aiTracksOn = () => { const t = S.options?.engine_modes?.tracks; return !!t && typeof t === 'object'; };       // only a server with the AI Tracks pass takes the new fields (the same test as categories.js aiTracksOn)
const ticked = () => (Array.isArray(S.focus?.tracks) ? S.focus.tracks : []);

// null when the text is a good number (or empty: the usual number), else a friendly message.
export function checkMin(kind, raw) {
  const t = String(raw ?? '').trim();
  if (!t) return null;
  const [lo, hi] = MIN_RANGE[kind];
  if (!/^\d+$/.test(t) || Number(t) < lo || Number(t) > hi) return `Please type a whole number from ${lo} to ${hi.toLocaleString('en-US')}, or leave it empty.`;
  return null;
}
// Keeps what the person typed: a good number that is not the usual one, else null (empty, bad, or the usual number: nothing was changed). Returns the message for a bad number.
export function setMin(kind, raw) {
  const problem = checkMin(kind, raw), t = String(raw ?? '').trim();
  BAD[kind] = problem || '';
  S.focus[KEY[kind]] = !problem && t && Number(t) !== MIN_DEFAULT[kind] ? Number(t) : null;
  return problem;
}
export const minValue = (kind) => S.focus[KEY[kind]] ?? null;
export const minChosen = () => minValue('hits') !== null || minValue('read') !== null;
export function resetMin() { S.focus.minHits = null; S.focus.minRead = null; BAD.hits = ''; BAD.read = ''; }
export const clearMinProblems = () => { BAD.hits = ''; BAD.read = ''; };
// A number that was typed and is not good stops the step (only while a track is ticked: the boxes are hidden without one).
export const minProblem = () => (ticked().length && aiTracksOn() ? (BAD.hits || BAD.read || null) : null);
// The request field: only when a track is ticked, the server takes it and the person changed a number. { tracks_min: { hits?, read? } } or {}.
export function minPayload() {
  if (!ticked().length || !aiTracksOn() || !minChosen()) return {};
  const o = {};
  if (minValue('hits') !== null) o.hits = minValue('hits');
  if (minValue('read') !== null) o.read = minValue('read');
  return { tracks_min: o };
}
// For the Focus line and the Review row: "needs 3 messages with the wording", "needs 20 messages read", only for a number that is not the usual one and only while a track is ticked. '' otherwise.
export function minBit() {
  if (!ticked().length || !aiTracksOn()) return '';
  const n = (x) => x.toLocaleString('en-US');
  return [minValue('hits') !== null ? `needs ${n(minValue('hits'))} ${minValue('hits') === 1 ? 'message' : 'messages'} with the wording` : '', minValue('read') !== null ? `needs ${n(minValue('read'))} messages read` : ''].filter(Boolean).join(', ');
}

/* ---------- the model that reads the tracks ---------- */
const engineOf = (key) => optionOf(S.options?.engines, key);
// The models the person may pick for the tracks on this engine, the suggested one first: engines[].tracks_options of the server ({ id, label, suggested, measured, why, seconds_per_call, usd_per_1000_messages }). [] for the word rules and for a server that sends none.
export const tracksOptions = (key = S.engine.key) => (key === 'rules' || !aiTracksOn() ? [] : (Array.isArray(engineOf(key)?.tracks_options) ? engineOf(key).tracks_options.filter((o) => o && typeof o.id === 'string') : []));
export const suggestedTrack = (key = S.engine.key) => { const l = tracksOptions(key); return l.find((o) => o.suggested) || l[0] || null; };
export const trackLabel = (o) => String((o && (o.label || o.id)) || '').split(' (')[0];
// The model the person chose: null when none was chosen, when it is the suggestion, or when the list does not have it (the engine was changed, the list changed).
export function chosenTracksModel(engine = S.engine) {
  const id = engine && engine.tracksModel, l = tracksOptions(engine.key), s = suggestedTrack(engine.key);
  return id && l.some((o) => o.id === id) && !(s && s.id === id) ? id : null;
}
// Choosing the suggested one is the same as choosing nothing: the server's suggestion reads them, as it always did. (Decision: the request carries `tracks_model` only for a model that is not the suggestion.)
export function pickTracksModel(id) {
  const s = suggestedTrack(), ok = tracksOptions().some((o) => o.id === id);
  S.engine.tracksModel = ok && !(s && s.id === id) ? id : null;
}
// The request field: only when a track is ticked, the engine is an AI engine, the server has the list and the person chose a model other than the suggestion.
export const tracksModelPayload = () => (ticked().length && S.engine.key !== 'rules' ? chosenTracksModel() : null);
// The one sentence of the Review step when the person chose. null when not.
export function tracksChoiceLine(engine = S.engine) {
  if (!ticked().length || !engine || engine.key === 'rules') return null;
  const id = chosenTracksModel(engine); if (!id) return null;
  const l = tracksOptions(engine.key), me = l.find((o) => o.id === id), s = suggestedTrack(engine.key);
  return `The tracks are read with ${trackLabel(me)}, your choice. ${trackLabel(s)} is suggested.`;
}
// A run whose AI could not read the tracks at all (every part failed, so the word rules read them): the choice to run again with the next best model. null when it does not apply.
// `ranWith` is the id of the model that was asked. Next best: the first model of the list that is not that one (the list is in the order of what was measured, the suggestion first).
export function couldNotRead(R, ranWith, key = S.run?.engine || S.engine.key) {
  const tr = R && R.tracks_read;
  if (!tr || tr.by !== 'rules' || tr.stage === 'partial' || !(Number(tr.windows) > 0) || Number(tr.windows_failed) !== Number(tr.windows) || key === 'rules') return null;
  const l = tracksOptions(key), s = suggestedTrack(key), failed = l.find((o) => o.id === (ranWith || (s && s.id))), next = l.find((o) => !failed || o.id !== failed.id);
  if (!failed || !next || next.id === failed.id) return null;
  return { failed, next, text: `${trackLabel(failed)} could not read the tracks. ${trackLabel(next)} is the next best choice. Run again with it?` };
}
// The engine changed (or the list no longer has the model): the choice goes back to the suggestion.
export function clearTracksModel() { S.engine.tracksModel = null; }
export function keepTracksModelValid() { if (S.engine.tracksModel && !tracksOptions().some((o) => o.id === S.engine.tracksModel)) S.engine.tracksModel = null; }

/* ---------- Incognito ---------- */
// What the last run was asked, kept at the start of the run so the Results page can say it: { incognito, engine, tracksModel }. Word rules send nothing anywhere, so Incognito does nothing for them.
export function noteRun(p) {
  const ai = !!p && p.engine && p.engine.key !== 'rules';
  S.run = { engine: p?.engine?.key || 'rules', incognito: ai && p.engine.incognito === true, tracksModel: ai ? (p.engine.tracks_model || null) : null };
}
export function incognitoOnReview() { return S.engine.key === 'rules' ? '' : (S.incognito !== false ? 'Incognito on' : 'Incognito off'); }
// The line of the Results page, in the strip where it says which engine read the chat. '' for the word rules or when the run is not known.
export function incognitoRunLine(run = S.run) {
  if (!run || run.engine === 'rules') return '';
  return run.incognito ? 'Read in Incognito' : 'Names were not hidden';
}
