// The sensitivity meter: its four levels, and the "lens" that shows more or less of one result without a new run.
// Every flag, pattern and hint in a result carries min_level (1 to 4): the lowest level at which it is shown. The run is always made at the widest
// level, so moving the meter only filters. No DOM in this file, so the node tests can load it.
const arr = (x) => (Array.isArray(x) ? x : []);

export const KEYS = ['careful', 'balanced', 'sensitive', 'very_sensitive'];
export const DEFAULT_KEY = 'balanced';
export const LEVEL_COUNT = 4;

// Two short lines for each level. The server sends the same words (GET /api/options sensitivities[].shows and .use_when); these are the fallback.
export const LEVELS = [
  { key: 'careful', level: 1, label: 'Careful', shows: 'Only clear patterns.', use_when: 'A mistake would cost a lot, like a report or a formal complaint.' },
  { key: 'balanced', level: 2, label: 'Balanced', shows: 'Clear and likely patterns.', use_when: 'A normal check of a chat.' },
  { key: 'sensitive', level: 3, label: 'Sensitive', shows: 'Also early signs.', use_when: 'Something feels off, but nothing is clear yet.' },
  { key: 'very_sensitive', level: 4, label: 'Very sensitive', shows: 'Also weak signs and guesses.', use_when: 'You want to explore everything and can ignore some false alarms.' },
];
// What each level adds, for the tiny bar under the meter (one or two words each).
export const ADDS = ['Clear', 'Likely', 'Early signs', 'Weak signs'];

export const levelOf = (key) => KEYS.indexOf(key) + 1 || 2;
export const keyOfLevel = (n) => KEYS[Math.min(LEVEL_COUNT, Math.max(1, Math.round(Number(n)) || 2)) - 1];
export const titleOfLevel = (n, levels) => (levelsFrom(levels).find((l) => l.level === n) || LEVELS[1]).title;

// "only clear patterns" or "Shows: Only clear patterns" -> "Only clear patterns."
export function sentence(text, prefix) {
  let t = String(text == null ? '' : text).trim();
  if (prefix) t = t.replace(prefix, '').trim();
  if (!t) return '';
  t = t.charAt(0).toUpperCase() + t.slice(1);
  return /[.!?]$/.test(t) ? t : `${t}.`;
}

// The four levels in order, from GET /api/options (sensitivities). Anything the server leaves out is filled in from LEVELS.
export function levelsFrom(list) {
  const src = arr(list).filter((s) => s && typeof s.key === 'string');
  return KEYS.map((key, i) => {
    const s = src.find((x) => x.key === key) || {}, d = LEVELS[i];
    const n = Math.round(Number(s.level));
    const level = n >= 1 && n <= LEVEL_COUNT ? n : d.level;
    const label = String(s.label || d.label);
    return {
      key, level, label, title: String(s.title || `Level ${level} ${label}`),
      shows: sentence(s.shows, /^shows:\s*/i) || d.shows,
      use_when: sentence(s.use_when, /^use it when:\s*/i) || d.use_when,
      adds: String(s.adds || ADDS[i]),                                  // the word for the tiny bar: what this level adds to the one before
    };
  }).sort((a, b) => a.level - b.level);
}
// "Level 2 of 4, Balanced": what a screen reader says for the slider.
export const valueText = (l) => `Level ${l.level} of ${LEVEL_COUNT}, ${l.label}`;

/* ---------- the lens ---------- */
// The widest view of a result. A server that also sends `candidates` (every flag, pattern and hint down to Level 4, and one big picture for each level) keeps only what the chosen level shows in
// `flags`, `patterns`, `hints` and `pattern_map`. Those lists give way to the candidates, so the meter can go up as well as down with no new run. `big_pictures` is the big picture of each level.
// A result without `candidates` already holds everything it has, and is returned as it is.
export function widest(R) {
  const c = R && R.candidates;
  if (!c || typeof c !== 'object') return R;
  const all = (k) => (Array.isArray(c[k]) ? c[k] : R[k]);
  const { candidates, ...rest } = R;
  const bigs = c.big_picture && typeof c.big_picture === 'object' && !c.big_picture.headline && Object.keys(c.big_picture).every((k) => /^[1-4]$/.test(k)) ? c.big_picture : null;
  return { ...rest, flags: all('flags'), patterns: all('patterns'), hints: all('hints'), pattern_map: all('pattern_map'), ...(bigs ? { big_pictures: bigs } : {}) };
}
// The big picture ("What is going on") for a level: the server wrote one for each level, else there is the one it sent.
export const bigAt = (R, level) => (R && R.big_pictures && R.big_pictures[String(level)]) || (R && R.big_picture) || null;
// How many items there are at a level, from the server's level_counts: { "1": 3, ... } or a list of rows { level, all, total, ... }. null when it has none.
export function countAt(R, level) {
  const c = R && R.level_counts;
  if (Array.isArray(c)) { const row = c.find((r) => r && Number(r.level) === level); return row ? Number(row.all) : null; }
  return c && c[String(level)] != null ? Number(c[String(level)]) : null;
}
// The lowest level at which an item is shown. An item without one (a result from an older server) is always shown.
export function minLevel(x) {
  const n = Math.round(Number(x && x.min_level));
  return n >= 1 && n <= LEVEL_COUNT ? n : 1;
}
// Does this result carry min_level at all? When it does not, the meter cannot filter and the page says which level the run used.
// A result with no flag, pattern or hint at all still has the server's level_counts when the server knows the meter: then the meter shows (and has nothing to move).
export const hasLens = (R) => [R && R.flags, R && R.patterns, R && R.hints].some((l) => arr(l).some((x) => x && Number.isFinite(Number(x.min_level))))
  || (!!R && (Array.isArray(R.level_counts) ? R.level_counts.length > 0 : !!R.level_counts && typeof R.level_counts === 'object' && Object.keys(R.level_counts).length > 0));

// Every flag, pattern and hint of a result, at every level: what the meter can reach. R is the widest view of a result (see widest), so its lists hold them all; a server result that still has `candidates` holds them there.
const everyItem = (R) => {
  const c = R && R.candidates && typeof R.candidates === 'object' ? R.candidates : null, all = (k) => arr(c && Array.isArray(c[k]) ? c[k] : R && R[k]);
  return { flags: all('flags'), patterns: all('patterns'), hints: all('hints') };
};
// What shows at this level: the flags, patterns, hints and the pattern map. `candidates` is everything the result holds at any level, so a comparison of two views (live.js, diffResults) can tell a finding that a check moved
// to a later level ("moved to a higher level") from one that is gone ("removed"). Without it every finding that is not in the view would look removed.
export function viewAt(R, level) {
  const at = (x) => minLevel(x) <= level;
  const flags = arr(R && R.flags).filter(at), patterns = arr(R && R.patterns).filter(at), hints = arr(R && R.hints).filter(at);
  const ids = new Set(patterns.map((p) => p.id));
  return { flags, patterns, hints, pattern_map: arr(R && R.pattern_map).filter((m) => ids.has(m.pattern_id)), candidates: everyItem(R) };
}

// How many items show at each level: { 1: {flags, patterns, hints, total, all}, ... }. pick says which items the page lists by default
// (for example, flags that fit the context and the questions), so total matches what the person can see. all counts every item at that level,
// also those outside the context or the questions: it is the server's own level_counts.
const yes = () => true;
export function tallies(R, pick = {}) {
  const ok = { flag: pick.flag || yes, pattern: pick.pattern || yes, hint: pick.hint || yes };
  const out = {};
  for (let n = 1; n <= LEVEL_COUNT; n++) {
    const c = (list, f) => arr(list).filter((x) => f(x) && minLevel(x) <= n).length;
    const t = { flags: c(R && R.flags, ok.flag), patterns: c(R && R.patterns, ok.pattern), hints: c(R && R.hints, ok.hint) };
    out[n] = { ...t, total: t.flags + t.patterns + t.hints, all: c(R && R.flags, yes) + c(R && R.patterns, yes) + c(R && R.hints, yes) };
  }
  return out;
}
const many = (n, one, more) => `${n.toLocaleString()} ${n === 1 ? one : more}`;
export const itemsText = (t) => `${many(t.total, 'item', 'items')} at this level`;
// "5 flags, 3 patterns and 3 hints" (nothing is said about a kind with none)
export function partsText(t) {
  const bits = [];
  if (t.flags) bits.push(many(t.flags, 'flag', 'flags'));
  if (t.patterns) bits.push(many(t.patterns, 'pattern', 'patterns'));
  if (t.hints) bits.push(many(t.hints, 'hint', 'hints'));
  return bits.length > 1 ? `${bits.slice(0, -1).join(', ')} and ${bits[bits.length - 1]}` : bits[0] || '';
}
// "2 more are outside your context or your questions." (they are listed apart, under Other patterns found)
export function outsideText(t) {
  const n = t.all - t.total;
  return n > 0 ? `${many(n, 'more is', 'more are')} outside your context or questions.` : '';
}
// "Level 1: 3 · Level 2: 7 · Level 3: 11 · Level 4: 16"
export const countsText = (tl) => Object.keys(tl).map((n) => `Level ${n}: ${tl[n].total}`).join(' · ');

/* ---------- what the other parts of the page show at this level ---------- */
// A flag is in a stretch of the chat when one of its messages is there (or, with no messages, when its first-to-last range reaches it).
export function hitsBucket(f, b) {
  const ev = arr(f && f.evidence);
  return ev.length ? ev.some((e) => e.n >= b.from_n && e.n <= b.to_n) : f.first_n <= b.to_n && f.last_n >= b.from_n;
}
// "Flags by level": how many of these flags are at each strength (1 to 5).
export function distAt(R, flags) {
  const names = ['Low', 'Mild', 'Moderate', 'High', 'Very high'];
  return [1, 2, 3, 4, 5].map((n) => ({ level: n, name: (arr(R && R.levels).find((l) => l.level === n) || {}).name || names[n - 1], count: flags.filter((f) => f.risk && f.risk.level === n).length }));
}
// "Along the chat": the same stretches, with the count and the strongest level of the flags that are shown.
export function timelineAt(R, flags) {
  return arr(R && R.timeline).map((b) => {
    const hit = flags.filter((f) => hitsBucket(f, b));
    return { ...b, count: hit.length, max_level: hit.reduce((m, f) => Math.max(m, f.risk ? f.risk.level : 0), 0) };
  });
}
const strongest = (fl) => { const top = fl.slice().sort((a, b) => b.risk.value - a.risk.value)[0]; return top ? { level: top.risk.level, level_name: top.risk.level_name } : null; };
// "What you asked": an answer that rests on flags that are hidden at this level says so. A question with no answer yet gets one when flags that help answer it show up.
// The server wrote each answer for the level of the run, so only the parts that follow from the flags change here.
export function answersAt(R, flags) {
  const by = new Map(flags.map((f) => [f.key, f]));
  return arr(R && R.focus && R.focus.answers).map((a) => {
    const keys = arr(a.flag_keys), shown = keys.filter((k) => by.has(k));
    if (a.state === 'found') {
      // lens_note is a fact (it is printed); lens_hint tells the reader to use the meter, which paper does not have, so the page hides it in the printed report (results.js)
      if (!shown.length) return { ...a, state: 'nothing_reached_threshold', flag_keys: [], strongest: null, summary: 'Not detected at this level.',
        lens_note: keys.length ? `${many(keys.length, 'flag shows', 'flags show')} at a higher level.` : '', lens_hint: 'Move the meter up to see more.' };
      if (shown.length < keys.length) {
        // The server wrote its sentence for every flag. Some are hidden at this level, so the sentence is written again for the ones that show.
        const fl = shown.map((k) => by.get(k)), top = fl.slice().sort((x, y) => y.risk.value - x.risk.value)[0];
        return { ...a, flag_keys: shown, strongest: strongest(fl), summary: `${many(fl.length, 'flag shows', 'flags show')} for this question at this level. The strongest is "${top.behaviour.name}".`,
          lens_note: `${many(keys.length - shown.length, 'more shows', 'more show')} at a higher level.` };
      }
      return a;
    }
    if (a.state === 'nothing_reached_threshold' && !a.question_id) {
      const mine = flags.filter((f) => arr(f.categories).map(String).includes(String(a.category_id)));
      if (mine.length) {
        const top = mine.slice().sort((x, y) => y.risk.value - x.risk.value)[0];
        return { ...a, state: 'found', flag_keys: mine.map((f) => f.key), strongest: strongest(mine),
          summary: `${many(mine.length, 'flag shows', 'flags show')} for this question at this level. The strongest is "${top.behaviour.name}".` };
      }
    }
    return a;
  });
}

// Everything the Results page redraws when the meter moves. pick says which items the page lists by default. The strength counts ("Flags by strength") are of those flags, like the
// server's own counts (in the context and in the questions). The timeline and the answers come from every flag at this level, as the server wrote them.
export function lensAt(R, level, pick = {}) {
  const v = viewAt(R, level);
  const main = v.flags.filter(pick.flag || yes);
  return { ...v, main, levels: distAt(R, main), timeline: timelineAt(R, v.flags), answers: answersAt(R, v.flags) };
}

// An item a check could not confirm (In-depth looks again, Screening checks it once against its own context). The server marks it with confirmed: false
// and gives the words for the tag in check.label ("Not confirmed on a second look", "Not confirmed in its context", "A plain explanation fits too") and the reason in check.note.
export const isUnconfirmed = (x) => !!x && (x.confirmed === false || x.not_confirmed === true);
export const UNCONFIRMED = 'Not confirmed on a second look';
export function checkLabel(x) {
  const l = x && x.check && typeof x.check.label === 'string' ? x.check.label.trim() : '';
  return l || (isUnconfirmed(x) ? UNCONFIRMED : '');
}
export const checkNoteText = (x) => (x && x.check && typeof x.check.note === 'string' && checkLabel(x) ? x.check.note.trim() : '');
