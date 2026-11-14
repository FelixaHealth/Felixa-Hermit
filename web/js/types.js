// What a step DOES in the exchange. The server tags every step of a pattern with one of these types.
// A type is always shown with a small picture, a colour AND a word, never colour alone.
// No DOM in this file, so the node tests can load it.
export const TYPES = ['pull', 'push', 'ask', 'limit', 'guilt', 'promise', 'deflect', 'other'];

// side: where the step sits on the warm <-> distant strip (warm, mid or distant)
export const TYPE_INFO = {
  pull: { label: 'Warm', means: 'moves close, with warm or close words', side: 'warm' },
  push: { label: 'Distant', means: 'moves away, or goes cool', side: 'distant' },
  ask: { label: 'Asks', means: 'asks for something, or invites', side: 'mid' },
  limit: { label: 'Limit', means: 'says no, or sets a limit', side: 'distant' },
  guilt: { label: 'Guilt', means: 'says what the no costs, or what was given', side: 'mid' },
  promise: { label: 'Promise', means: 'says that something will happen later', side: 'mid' },
  deflect: { label: 'Dodges', means: 'answers something else, or puts it off', side: 'mid' },
  other: { label: 'Other', means: 'a step that fits none of these', side: 'mid' },
};

// Little pictures on a 24 x 24 box, drawn with a line only. Each one has its own shape, so no type depends on colour.
const dot = (cx, cy, r) => `M${cx - r} ${cy}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0z`;
export const TYPE_PATH = {
  pull: `M2.5 12H9M6 8.5l3 3.5-3 3.5M21.5 12H15M18 8.5l-3 3.5 3 3.5${dot(12, 12, 1.2)}`,          // two arrows toward each other
  push: `M9 12H2.5M5.5 8.5l-3 3.5 3 3.5M15 12h6.5M18.5 8.5l3 3.5-3 3.5${dot(12, 12, 1.2)}`,       // two arrows away from each other
  ask: `${dot(12, 12, 9)}M9.6 9.2a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1.1 1-1.1 1.7M12 17h.01`,           // a question mark in a circle
  limit: `${dot(12, 12, 9)}M7.5 12h9`,                                                            // a "no entry" bar in a circle
  guilt: 'M12 3.5v11M7.5 10.5l4.5 4.5 4.5-4.5M5 20h14',                                           // a weight pressing down
  promise: 'M6 21V4M6 5h12l-3 4 3 4H6',                                                           // a flag for later
  deflect: 'M6 21V13a5 5 0 0 1 5-5h9M16 4l4 4-4 4',                                               // an arrow that turns aside
  other: `${dot(6, 12, 1.4)}${dot(12, 12, 1.4)}${dot(18, 12, 1.4)}`,                              // three dots
};

export const typeOf = (step) => (step && TYPES.includes(step.type) ? step.type : null);

// The types used in a list of steps, in the order they first show up.
export function typesUsed(steps) {
  const out = [];
  for (const s of steps || []) { const t = typeOf(s); if (t && !out.includes(t)) out.push(t); }
  return out;
}

/* ---------- the warm <-> distant strip ---------- */
// Shown when warm steps sit next to distant ones (push and pull, mixed signals, unpredictable warmth).
export const SWING_KEYS = ['push_pull', 'hot_cold', 'intermittent_reward'];
export function showsSwing(steps) {
  const ts = (steps || []).map(typeOf);
  return ts.includes('pull') && (ts.includes('push') || ts.includes('limit'));
}
// Only for the patterns that are about warm and distant (a guilt cycle also has a softening step, but it is not a warm and distant pattern).
export const wantsSwing = (p) => SWING_KEYS.includes(p?.key) && showsSwing(p?.mechanism?.steps);
// One row per step: 0 = warm, 1 = in between, 2 = distant.
export function swingRows(steps) {
  return (steps || []).map((s, i) => {
    const type = typeOf(s) || 'other', side = TYPE_INFO[type].side;
    return { i, n: i + 1, type, row: side === 'warm' ? 0 : side === 'distant' ? 2 : 1 };
  });
}
export function joinAnd(items) {
  const xs = items.map(String);
  return xs.length <= 1 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`;
}
// "Steps 1 and 4 are warm. Steps 3 and 6 are distant. Step 5 is a limit. Step 2 is in between."
export function swingWords(steps) {
  const by = { warm: [], distant: [], limit: [], mid: [] };
  swingRows(steps).forEach((r) => by[r.type === 'limit' ? 'limit' : r.row === 0 ? 'warm' : r.row === 2 ? 'distant' : 'mid'].push(r.n));
  const say = (nums, what) => (nums.length ? `${nums.length === 1 ? 'Step' : 'Steps'} ${joinAnd(nums)} ${nums.length === 1 ? 'is' : 'are'} ${what}.` : '');
  return [say(by.warm, 'warm'), say(by.distant, 'distant'), say(by.limit, 'a limit'), say(by.mid, 'in between')].filter(Boolean).join(' ');
}

/* ---------- asking on after a clear step back ---------- */
export const isStepBackPattern = (p) => /step[ _-]?back|persist/i.test(`${p?.key || ''} ${p?.name || ''}`);
// The limit that was stated, and the asks that came after it.
export function stepBackFlow(p) {
  const steps = p?.mechanism?.steps || [];
  const li = steps.findIndex((s) => typeOf(s) === 'limit');
  if (li < 0) return null;
  const asks = steps.slice(li + 1).filter((s) => typeOf(s) === 'ask');
  return asks.length ? { limit: steps[li], asks } : null;
}
// "message 12", "messages 14 and 16", "messages 14, 16, 19 and 2 more"
export function messageWords(steps, max = 3) {
  const ns = (steps || []).map((s) => s.n).filter((n) => n != null);
  if (!ns.length) return '';
  const shown = ns.slice(0, max).map(String), more = ns.length - shown.length;
  const list = more > 0 ? `${shown.join(', ')} and ${more} more` : joinAnd(shown);
  return `${ns.length === 1 ? 'message' : 'messages'} ${list}`;
}
