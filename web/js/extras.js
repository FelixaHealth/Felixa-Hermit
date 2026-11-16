// The Escalation and Empathy pages show their results even when the track was not ticked on the Focus step. When the run has no row for the track, the page asks the server to read it as well (api.jobTracks: word rules, the same upload with
// the same time frame, volume and context, nothing sent to a model, nothing kept) and adds what comes back to the result it has. The rows the run already had (an AI read them) are never replaced. All in memory.
import { S } from './state.js';
import { api } from './api.js';

const ORDER = ['conflict', 'escalation', 'empathy', 'moral', 'passive'];
const WANTED = ['escalation', 'empathy'];                                    // read together: it is the same pass, and the person may open the other page next
const states = new WeakMap();                                                // result -> { key: 'loading' | 'failed' }
export const hasTrack = (R, key) => (Array.isArray(R && R.tracks) ? R.tracks : []).some((t) => t && t.key === key);

export function merge(R, got) {
  const have = new Set((Array.isArray(R.tracks) ? R.tracks : []).map((t) => t.key));
  R.tracks = [...(Array.isArray(R.tracks) ? R.tracks : []), ...(Array.isArray(got.tracks) ? got.tracks : []).filter((t) => t && !have.has(t.key))].sort((a, b) => ORDER.indexOf(a.key) - ORDER.indexOf(b.key));
  if (got.escalation && !R.escalation) R.escalation = got.escalation;
  if (got.escalation_core && !R.escalation_core) R.escalation_core = got.escalation_core;          // step H: when the app shows FEM's stages, the Core's own answer comes beside it
  if (got.fem && !R.fem) R.fem = got.fem;
  if (got.talk_flow && !R.talk_flow) R.talk_flow = got.talk_flow;
  if (got.times && !R.times) R.times = got.times;
  if (got.tracks_note && !R.tracks_note) R.tracks_note = got.tracks_note;
  if (got.tracks_read && !R.tracks_read) R.tracks_read = got.tracks_read;
}

// 'ready' (the run has the track), 'loading', 'failed', or 'none' (there is no way to read it: no run on the server any more). The first call starts the reading; `ctx.repaint()` draws the page again when it ends.
export function trackState(R, key, ctx) {
  if (hasTrack(R, key)) return 'ready';
  if (!S.jobId || R !== S.result || S.running) return 'none';
  const st = states.get(R) || {};
  if (st[key]) return st[key];
  const keys = WANTED.filter((k) => !hasTrack(R, k)), next = { ...st }; keys.forEach((k) => { next[k] = 'loading'; }); states.set(R, next);
  api.jobTracks(S.jobId, keys).then((got) => {
    if (S.result !== R) return;
    merge(R, got); const s = { ...states.get(R) }; keys.forEach((k) => { delete s[k]; }); states.set(R, s);
    ctx.repaint();
  }).catch(() => {
    if (S.result !== R) return;
    const s = { ...states.get(R) }; keys.forEach((k) => { s[k] = 'failed'; }); states.set(R, s);
    ctx.repaint();
  });
  return 'loading';
}
export function tryAgain(R, ctx) { states.delete(R); ctx.repaint(); }
