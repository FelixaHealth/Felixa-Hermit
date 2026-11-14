// Single in-memory state object. Nothing here is persisted (the theme choice is the only thing stored, see app.js).
import { defaultMode, modesOf } from './live.js';
import { levelsFrom } from './lens.js';

export const defaults = () => ({
  step: 'upload',
  running: false,
  options: null,
  upload: null,
  timeframe: { mode: 'all', days: 30, from: '', to: '' },
  volume: { mode: 'all', n: 50 },
  sensitivity: 'balanced',                                     // Level 2 of 4. On the results page the meter moves this too (the level shown), so it is kept for the session.
  engine: { key: 'rules', model: null, consent: false, mode: 'screening', tracksModel: null },      // tracksModel: the model the person chose to read the tracks (null = the suggestion)
  sources: [],                                                 // where the text comes from, ticked on the Upload page (optional, any number): 'chat:email', 'chat:whatsapp', 'comments:posts' ...
  incognito: true,                                             // names and personal details are replaced before text goes to an AI engine; set on the Upload page
  teach: false,                                                // the tick on the Review step "Keep what the AI read ..." (teach_check.js): off at first, not remembered
  context: { key: 'general', areas: [], banter: null },          // banter: the level the person picked (strict, standard, relaxed); null = the one the context starts at
  // Focus step. all = no explicit pick. cats/subs are ids. text = free question. allForced = user pressed "All categories" on purpose. none = every card was unticked on purpose: no category is taken under consideration
  // (only the tracks are read). listOpen = the person opened the list of questions while all of them are on (it is folded then).
  focus: { cats: [], subs: [], text: '', allForced: false, none: false, listOpen: false, open: [], tracks: [], minHits: null, minRead: null },       // tracks: keys of the Track group (Conflict, Escalation, Empathy, Moral disengagement); none = nothing added
  // consent: the one small tick asked inside the chat, kept for this session only. sugg: suggestions from the last answer.
  chat: { open: false, messages: [], pending: false, consent: false, simple: false, sugg: null, draft: '' },
  run: null,           // what the last run was asked, for the Results page: { incognito, engine } (settings_core.js, noteRun)
  jobId: null,
  visited: new Set(),
  result: null,
  job: null,
  keyHeld: false,
  keyHeldOpenai: false,
  setupOpen: false,
  // The quick results (from word rules) can be on screen while the AI still reads. S.result is then the quick result: S.result.stage === 'rules'.
  partialNote: null,   // why the quick results are the last ones: { kind: 'stopped' | 'failed', title?, text? }
  change: null,        // what the AI changed when it finished (see live.js changeFrom). Cards it added get a "New" tag.
  still: false,        // true while the page is drawn again when the AI finished: no entrance animation, so nothing jumps
  lost: false,         // the page was reloaded (or left) while it held a chat or results: they are not kept, and the Upload step says so once
  leftNote: false,     // the page came back from another site and the run that was going on had been stopped when it left (forget.js): the Review step says so (LEAVE_NOTE)
  // Free navigation (kept.js, nav_run.js, nav_results.js): the person can leave a run that is going on and look at earlier results.
  kept: [],            // earlier results of the same chat, newest first, at most 5: { id, jobId, result, partialNote, change, madeWith, finishedAt }. Parked when the next run starts.
  view: null,          // the id of a kept result that is shown on Results while a run is going on (read only); null = the newest result
  madeWith: null,      // what the newest result was made with: the choices when Run was pressed (kept.js, madeWithOf)
  finishedAt: null,    // when the newest result was finished (ms); the server forgets it 60 minutes later
  unseen: false,       // a result arrived while the person was on another step: the Results step carries a dot until it is looked at
});
export const S = defaults();
export function resetState() {
  const opts = S.options;
  Object.assign(S, defaults());
  S.options = opts;
  S.engine = initialEngine(opts);
}

// Claude is the default when the local 'claude' command exists, else Word rules (no AI).
export function initialEngine(opts) {
  const cli = (opts?.engines || []).find((e) => e.key === 'claude_cli' && e.available);
  if (cli) return { key: 'claude_cli', model: defaultModel(cli), consent: false, mode: defaultMode(cli), tracksModel: null };
  return { key: 'rules', model: null, consent: false, mode: 'screening', tracksModel: null };
}
// Ollama prefers qwen2.5:7b when present; otherwise the server's default, otherwise the first listed.
export function defaultModel(e) {
  const ms = e?.models || [];
  if (!ms.length) return null;
  const pref = e.key === 'ollama' ? 'qwen2.5:7b' : null;
  return (pref && ms.find((m) => m.id === pref)?.id) || (e.default_model && ms.find((m) => m.id === e.default_model)?.id) || ms.find((m) => m.default)?.id || ms[0].id;
}
export const isCloud = (key) => key === 'claude_cli' || key === 'anthropic' || key === 'openai';

export const optionOf = (list, key) => (list || []).find((x) => x.key === key);

// A level of the sensitivity meter, in the words of the options: { key, level, label, title, shows, use_when }. Without a key it is the one that is picked now.
export const levelInfo = (key = S.sensitivity) => { const L = levelsFrom(S.options?.sensitivities); return L.find((l) => l.key === key) || L[1]; };

// The banter level now: the one the person picked, else the one the context starts at (the options carry both); null when the server does not know banter levels. { key, label, text, picked }.
export const banterOf = (o = S.options, ctx = optionOf(o?.contexts, S.context.key)) => {
  const L = o?.banter_levels || [];
  const key = L.some((b) => b.key === S.context.banter) ? S.context.banter : (ctx?.banter || 'standard');
  const b = L.find((x) => x.key === key);
  return b ? { ...b, picked: key === S.context.banter } : null;
};

export function labels() {
  const o = S.options || {};
  const ctx = optionOf(o.contexts, S.context.key);
  const areas = (ctx?.areas || []).filter((a) => S.context.areas.includes(a.key)).map((a) => a.label);
  const banter = banterOf(o, ctx);
  const eng = optionOf(o.engines, S.engine.key);
  const model = (eng?.models || []).find((m) => m.id === S.engine.model);
  const sens = optionOf(o.sensitivities, S.sensitivity);
  const mode = modesOf(eng).find((m) => m.key === S.engine.mode) || null;     // Screening or In-depth, when the engine has them
  return { ctx, areas, eng, model, sens, mode, banter };
}
