// Focus helpers: the 12 categories come from GET /api/options. Routing here is a local, keyword-only convenience so the
// Focus step can show where a free question would go. The server routes again and is the authority.
import { S } from './state.js';
import { minBit } from './settings_core.js';

export const cats = () => S.options?.categories || [];
export const catById = (id) => cats().find((c) => String(c.id) === String(id));
export const catName = (id) => catById(id)?.name || String(id);

export const CAT_ICON = ['shield', 'eyeoff', 'megaphone', 'fork', 'userx', 'star', 'press', 'link', 'crown', 'flame', 'zap', 'lock'];
export const catIcon = (id) => CAT_ICON[Math.max(0, cats().findIndex((c) => String(c.id) === String(id)))] || 'circle';

// Keywords per category, in the same order as the 12 categories.
const KW = [
  ['trust', 'doubt', 'believe', 'credib', 'reliab', 'suspic', 'insinuat', 'honest', 'confidence in', 'faith in'],
  ['secret', 'covert', 'subtle', 'steer', 'behind the scenes', 'hidden agenda', 'guilt', 'control'],
  ['influenc', 'persuad', 'convinc', 'opinion', 'follow', 'peer', 'everyone else', 'go along', 'lead'],
  ['sides', 'against each other', 'turn people', 'us versus', 'us vs', 'camp', 'divide', 'split', 'polaris', 'taking side'],
  ['left out', 'exclud', 'isolat', 'ignored', 'invit', 'outsider', 'shut out', 'pushed away', 'leave out'],
  ['reputation', 'look bad', 'rumour', 'rumor', 'gossip', 'competen', 'embarrass', 'perceiv', 'credit', 'smear'],
  ['pressur', 'push', 'refus', 'say no', 'said no', 'comply', 'obliged', 'force', 'insist', 'demand', 'boundar', 'do things they'],
  ['depend', 'rely', 'relies', 'need me', 'only me', 'exclusive', 'attach', 'clingy', 'without me', 'special treatment'],
  ['power', 'boss', 'manager', 'status', 'authority', 'position', 'rank', 'orders', 'hierarch', 'in charge'],
  ['provok', 'upset', 'anger', 'angry', 'bait', 'wind up', 'sarcas', 'mock', 'needle', 'react', 'hurt'],
  ['conflict', 'argument', 'quarrel', 'disagree', 'stir', 'drama', 'tension', 'feud', 'between them', 'problems between'],
  ['hide', 'hiding', 'responsib', 'deny', 'denial', 'accountab', 'deflect', 'excuse', 'cover up', 'not my fault', 'vague', 'avoid'],
];

export function routeText(text) {
  const t = String(text || '').toLowerCase();
  if (t.trim().length < 3) return [];
  const list = cats();
  const score = list.map((c, i) => {
    let s = (KW[i] || []).reduce((n, k) => n + (t.includes(k) ? 1 : 0), 0);
    // also words from the category's own plain question
    for (const w of String(c.question || '').toLowerCase().split(/\W+/)) if (w.length > 5 && t.includes(w)) s += 0.5;
    return { id: c.id, s };
  }).filter((x) => x.s > 0).sort((a, b) => b.s - a.s);
  if (!score.length) return [];
  return score.filter((x) => x.s >= score[0].s * 0.5).slice(0, 3).map((x) => x.id);
}

// Which categories are in focus. null means "all of them", an empty list means none (every card was unticked on purpose: only the tracks are read), and a list is the pick. All twelve ticked by hand are "all".
// A typed question that names categories picks them, and a typed question that names none keeps what the cards say; with nothing ticked and none on, it still asks (the server then uses all twelve and says so).
export function activeCategoryIds() {
  const f = S.focus, explicit = f.cats.map(String), routed = routeText(f.text).map(String), n = cats().length;
  if (explicit.length) { const ids = [...new Set([...explicit, ...routed])]; return n && ids.length >= n ? null : ids; }
  if (routed.length && !f.allForced) return [...new Set([...routed, ...ownersOfSubs()])];          // the categories of the extra questions that are ticked stay in, so those questions are still asked
  return f.none && !f.text.trim() && !f.subs.length ? [] : null;
}
const ownersOfSubs = () => cats().filter((c) => (c.sub_questions || []).some((q) => S.focus.subs.includes(q.id))).map((c) => String(c.id));
export const isNarrowed = () => activeCategoryIds() !== null;
// 'all', 'some' or 'none': what the cards and the "All categories" box show.
export function focusMode() { const ids = activeCategoryIds(); return ids === null ? 'all' : ids.length ? 'some' : 'none'; }
// No category and no track: there is nothing to read. The Focus step and the Review step say so and do not go on.
export const NOTHING_PICKED = 'Pick a question or a track to go on.';
export const focusProblem = () => (focusMode() === 'none' && !tickedTracks().length ? NOTHING_PICKED : null);

export function focusPayload() {
  const ids = activeCategoryIds(), f = S.focus, text = f.text.trim();
  if (ids && !ids.length) return { categories: [], questions: [], none: true };                       // no category is taken under consideration: the server reads only the tracks
  const inIds = (cid) => !ids || ids.includes(String(cid));
  const subs = f.subs.filter((sid) => cats().some((c) => inIds(c.id) && (c.sub_questions || []).some((q) => q.id === sid)));
  if (!ids && !subs.length && !text) return undefined;
  const out = { categories: ids || cats().map((c) => c.id), questions: subs };
  if (text) out.free_text = text;
  return out;
}

export const trackList = () => S.options?.tracks || [];
export const trackNames = () => (S.focus.tracks || []).map((k) => trackList().find((t) => t.key === k)?.name).filter(Boolean);
// The keys of the tracks that are ticked on the Focus step: what the run is sent as `tracks`, and what the time and the price count.
export const tickedTracks = () => (Array.isArray(S.focus?.tracks) ? S.focus.tracks : []);
// The line under "Track" on the Focus step says who reads the tracks. That depends on the server as well as on the engine: only a server that sends engine_modes.tracks has the AI Tracks pass. A server from before it reads the tracks with
// the word rules whatever the engine is, so for it the line may not say that the AI reads them, and may not send the person to an AI engine for a fuller reading (it would not give one). The results page says the same in its own line (live.js, trackSource).
// With an AI engine the AI reads the messages: the tick of the engine covers it, so there is no second tick. The line does not say "the same text the run sends": the Tracks pass also reads the short messages (greetings, thanks, short
// replies) that the rest of the run sets aside, so that would not be exact. It keeps what the line said before the AI read them ("see if they grow or fade"). About 18 words each at most, and "Optional" stays.
export const aiTracksOn = () => { const t = S.options?.engine_modes?.tracks; return !!t && typeof t === 'object'; };
export const TRACK_HINT_AI = 'The AI reads the messages for the tracks you tick. See if they grow or fade. Optional.';
export const TRACK_HINT_RULES = 'Word rules find little here. For a fuller reading, choose an AI engine in the Engine step. Optional.';
export const TRACK_HINT_NO_AI = 'Only word rules read the tracks here. They find little. Optional.';          // a server with no AI Tracks pass: true with any engine
export const trackHint = (engineKey, aiTracks = aiTracksOn(), needed = false) => { const t = !aiTracks ? TRACK_HINT_NO_AI : engineKey === 'rules' ? TRACK_HINT_RULES : TRACK_HINT_AI; return needed ? t.replace(/ Optional\.$/, '') : t; };          // needed: with no category a track is the only thing to read, so it is not optional
// One sentence on the Review step for a person who ticked tracks (the last page before Run): who will read them. It follows the engine and the server like the line on the Focus step, because the engine may have been changed after it.
// null when no track is ticked.
export const TRACK_REVIEW_AI = 'The AI also reads the messages for the tracks you ticked.';
export const TRACK_REVIEW_AI_ONLY = 'The AI reads the messages for the tracks you ticked.';          // with no category the tracks are all it reads ("also" would be wrong)
export const TRACK_REVIEW_RULES = 'Word rules read the tracks you ticked. They find little.';
export const trackReview = (engineKey, aiTracks = aiTracksOn()) => (!tickedTracks().length ? null : engineKey !== 'rules' && aiTracks ? (focusMode() === 'none' ? TRACK_REVIEW_AI_ONLY : TRACK_REVIEW_AI) : TRACK_REVIEW_RULES);

export function focusSummary() {
  const ids = activeCategoryIds(), f = S.focus, text = f.text.trim();
  const q = focusPayload()?.questions?.length || 0;
  const bits = [];
  const tr = trackNames();
  if (tr.length) bits.push(`tracking ${tr.join(', ')}`);
  if (minBit()) bits.push(minBit());                                   // only a number the person changed
  if (q) bits.push(`${q} extra ${q === 1 ? 'question' : 'questions'}`);
  if (text) bits.push('your own question');
  if (!ids) return { v: 'All categories', sub: bits.join(', ') };
  if (!ids.length) return { v: 'No categories', sub: bits.join(', ') };
  const names = ids.map(catName);
  return { v: names.length > 2 ? `${names.length} categories` : names.join(', '), sub: [names.length > 2 ? names.join(', ') : '', ...bits].filter(Boolean).join(' · ') };
}

// Result helpers
export function resultFocusIds(R) {
  const list = R?.focus?.categories;
  if (!Array.isArray(list)) return null;
  return list.map((x) => String(typeof x === 'object' && x ? x.id : x));
}
