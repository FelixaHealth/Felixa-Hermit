import { h, mount, nextId, fmtDate, plural, printable, bdi, bdiList } from './dom.js';
import { icon, levelGlyph } from './icons.js';
import { S, levelInfo } from './state.js';
import { callout, toast, announce, askText } from './ui.js';
import { cats, catById, catName, catIcon, resultFocusIds } from './categories.js';
import { bigPictureSection, patternsSection, newTag } from './patterns.js';
import { isPartial, waitText, remainingSeconds, runShare, progressPercent, hintSig, modeLabel, trackSource, TRACK_CHOOSE_AI, trackDirKey, trackDirLabel } from './live.js';
import { hasWindow } from './empathy.js';
import { cueParts, STRENGTH_NAMES, LEAVE_NOTE, DANGER_NOTE, NO_CATEGORY_NOTE, flagWhere, hintWhere, named } from './wording.js';
import { insightsSection } from './strategies.js';
import { hasLens, lensAt, tallies, levelOf, keyOfLevel, minLevel, bigAt } from './lens.js';
import { resultsMeter, unconfirmedTag, checkNote } from './meter.js';
import { capture, restore } from './keep.js';
import { reviewControl, reviewButton, decoratePatterns, setReviewFilter } from './review.js';
import { itemRefOf, engineLabel } from './review_core.js';
import { teachSection } from './teach_check.js';
import { shownKept } from './kept.js';
import { setAbout } from './about_store.js';
import { addRunLine, retryBox } from './settings.js';
import * as askedKit from './asked.js';
import { answerCard, answerPanel, screenOnly } from './asked.js';

// An earlier result (kept.js) is shown read only while a run is going on: Review, Ask Felixa and the pattern buttons act on the newest result and its run, so they are left out, and its own notes and changes are used.
const readOnly = () => !!shownKept();
const curChange = () => (readOnly() ? shownKept().change : S.change);

const LEVEL_NAMES = STRENGTH_NAMES;                                    // the 1 to 5 strength; "Level" is only the meter
const F = { for: null, levels: new Set([1, 2, 3, 4, 5]), family: '', q: '', inContext: true, showOther: false, bucket: null, tab: 'overview', pp: null };
function resetFilters(R) {
  Object.assign(F, { for: R, levels: new Set([1, 2, 3, 4, 5]), family: '', q: '', inContext: true, showOther: false, bucket: null, tab: 'overview', pp: null });
}

// The final results replace the quick ones: keep the filters the person set.
export function adoptResult(R) { F.for = R; }

// The page that is shown writes the date and the level of its printed header again just before the print (app.js calls this), so the paper says what the screen shows.
let printLineNow = null;
export function refreshPrintLine() { if (printLineNow) printLineNow(); }

export const STATIC_PRINCIPLES = [
  'This is about messages in this chat, never about people.',
  'It is a guide to messages worth a second look, not a proof.',
  'No flags does not mean everything is fine. Messages that are too short or unclear are never counted as fine.',
  'Kind moments elsewhere in the chat do not cancel a worry.',
  DANGER_NOTE,                                                        // the server ends its list with the same sentence (pipeline.PRINCIPLES)
];

// Focus: ids of the categories the user asked about (null = all / no focus info)
let FOCUS_IDS = null;
export const useFocusOf = (R) => { FOCUS_IDS = askedKit.focusIdsOf(R); };          // for the pages of the menu that draw flag cards (patterns_page.js)
function outOfFocus(f) {
  if (!FOCUS_IDS) return false;
  return !(f.categories || []).some((c) => FOCUS_IDS.includes(String(c)));
}
// A sentence that tells the reader to use a control of the screen (the meter, a filter, a bar). It is hidden in the printed report: paper has no controls.
const pill = (level, name) => askedKit.pill(level, name || LEVEL_NAMES[level - 1]);
const pct = (v) => `${Math.round((v > 1 ? v / 100 : v) * 100)}%`;

function engineText(e, tracksOnly) {
  if (tracksOnly) return `${engineLabel(e.key)}: ${tracksOnly}, tracks only`;                      // no category was read: only the model that read the tracks did anything (no depth)
  const m = e.model ? `: ${e.model}` : '';
  const base = engineLabel(e.key);                                   // the same names as on the Engine step
  return base + (e.key === 'rules' ? '' : m + (e.mode ? `, ${modeLabel(e.mode)}` : ''));
}

/* ---------- flag card ---------- */
// The engine's line under a message describes the KIND of wording (with example phrases). It is not made of words taken from the message, and the label says so.
function cueLine(cue) {
  const c = cueParts(cue);
  return c ? h('div', { class: 'cue' }, c.label ? h('b', null, c.label) : null, c.text) : null;
}
function meter(risk) {
  const bands = [1, 2, 3, 4, 5].map((n) => h('i', { class: `lv-${n} ${n <= risk.level ? 'on' : ''} ${n === risk.level ? 'cur' : ''}` }));
  const left = Math.min(100, Math.max(0, ((risk.value - 1) / 4) * 100));
  return h('div', { class: 'meter', role: 'img', 'aria-label': `Strength ${risk.level} of 5, ${risk.level_name}. Score ${risk.value.toFixed(2)} on a scale from 1 to 5.` },
    h('div', { class: 'meter-top' }, h('span', { class: 'label' }, 'How strong is this flag?'), h('b', null, risk.value.toFixed(2))),
    h('div', { class: 'meter-bands' }, bands, h('span', { class: 'meter-pin', style: { left: `${left}%` } })),
    h('div', { class: 'meter-names', 'aria-hidden': 'true' }, LEVEL_NAMES.map((n, i) => h('span', { class: i + 1 === risk.level ? 'cur' : null }, n))),
    h('div', null, pill(risk.level, risk.level_name)));
}
function confidence(c) {
  const v = c.value > 1 ? c.value / 100 : c.value, on = Math.round(v * 5);
  return h('div', { class: 'conf' },
    h('div', { class: 'conf-top' }, h('span', { class: 'label' }, 'How sure we are this is real'), h('b', null, `${String(c.band).replace(/_/g, ' ')}, ${pct(c.value)}`)),
    h('span', { class: 'conf-dots', 'aria-hidden': 'true' }, [0, 1, 2, 3, 4].map((i) => h('i', { class: i < on ? 'on' : null }))),
    h('small', null, 'This does not change the strength.'));
}
const changedTag = () => h('span', { class: 'new-tag changed' }, icon('refresh'), 'Changed');
export function flagCard(f, hl = 'h3') {
  const tid = nextId('flag');
  // Each name is a <bdi>: a name written right to left stays in its own island, so the arrow between two such names points from the sender to the receiver (the page is left to right).
  const who = f.target ? [bdi(f.actor, { class: 'dir' }), h('span', { class: 'arrow', 'aria-hidden': 'true' }, ' → '), h('span', { class: 'sr-only' }, ' toward '), bdi(f.target, { class: 'dir' })]
    : [bdi(f.actor, { class: 'dir' }), ' (to the group or no one in particular)'];
  const ev = f.evidence || [];
  return h('article', { class: `flag lv-${f.risk.level}`, id: f.key ? `flag-${f.key}` : null, tabindex: '-1', 'aria-labelledby': tid, 'data-anchor': f.key ? `flag:${f.key}` : null },
    h('div', { class: 'flag-head' },
      h('div', { class: 'flag-title' }, h(hl, { id: tid }, f.behaviour.name), h('span', { class: 'bid', title: 'Flag type' }, f.behaviour.id),
        curChange()?.flags?.has(f.key) ? newTag() : curChange()?.changedFlags?.has(f.key) ? changedTag() : null,
        unconfirmedTag(f),
        f.in_context ? null : h('span', { class: 'out-ctx' }, 'Outside the context you picked'),
        outOfFocus(f) ? h('span', { class: 'out-ctx' }, 'Outside your questions') : null),
      h('div', { class: 'flag-meta' },
        h('span', null, f.behaviour.family_name),
        h('span', { 'aria-label': 'Messages from, toward' }, h('span', { class: 'muted' }, 'Messages: '), who),
        h('span', null, `${plural(f.occurrences, 'time')}, between #${f.first_n} and #${f.last_n}`)),
      checkNote(f),
      (f.categories || []).length ? h('div', { class: 'flag-cats', 'aria-label': 'Questions this flag helps answer' }, h('span', { class: 'muted small' }, 'Helps answer: '), f.categories.map((id) => h('span', { class: 'tag' }, catName(id)))) : null),
    h('div', { class: 'flag-grid' },
      h('div', { class: 'flag-text' },
        h('div', null, h('p', { class: 'sub-h' }, 'What we noticed'), h('p', null, f.what_we_noticed)),
        f.behaviour.shows ? h('div', null, h('p', { class: 'sub-h' }, 'What this flag looks like'), h('p', { class: 'muted' }, f.behaviour.shows)) : null,
        h('div', { class: 'q-box' }, h('p', { class: 'sub-h' }, 'A question to think about'), h('p', null, f.question))),
      h('div', { class: 'flag-gauges' }, meter(f.risk), confidence(f.confidence))),
    h('details', { class: 'evidence', 'data-key': f.key ? `f:${f.key}:ev` : null },
      h('summary', { 'aria-label': named(`Messages that show this (${ev.length})`, f.behaviour.name, flagWhere(f)) }, icon('chevron'), `Messages that show this (${ev.length})`),          // the title and the place come after the visible words: every card has one of these (audit wave 4, PG-06)
      h('div', { class: 'ev-list' }, ev.map((e) => h('div', { class: 'ev' },
        h('span', { class: 'n' }, `#${e.n}`),
        h('div', { class: 'ev-main' },
          h('div', { class: 'who' }, bdi(e.who), e.at ? h('span', null, fmtDate(e.at)) : null),
          h('blockquote', null, e.text),
          cueLine(e.cue)))))),
    f.key && !readOnly() ? reviewControl('flag', f.key, f.behaviour.name, flagWhere(f)) : null);
}

/* ---------- hint card ---------- */
const STRENGTH = ['Faint', 'Clear', 'Strong'];
function hintCard(x) {
  const tid = nextId('hint'), s = Math.max(1, Math.min(3, Number(x.strength) || 1));
  const ev = x.evidence || [];
  const sig = hintSig(x), rvKey = readOnly() ? null : itemRefOf(S.result, 'hint', x);
  return h('article', { class: 'hint-card', 'aria-labelledby': tid, tabindex: '-1', 'data-kind': x.kind || 'hint', 'data-anchor': `hint:${sig}` },
    h('div', { class: 'hint-top' },
      h('span', { class: 'ans-cat' }, icon(catIcon(x.category_id)), x.category_name || catName(x.category_id)),
      curChange()?.hints?.has(sig) ? newTag() : null,
      unconfirmedTag(x),
      h('span', { class: 'badge-weak' }, icon('info'), 'Weaker than a flag'),
      h('span', { class: 'tag' }, x.kind === 'pattern' ? 'Seen more than once' : 'A hint')),
    h('h4', { id: tid, class: 'hint-text' }, x.what_we_noticed),
    checkNote(x),
    h('div', { class: 'hint-strength', role: 'img', 'aria-label': `Strength ${s} of 3, ${STRENGTH[s - 1]}` },
      h('span', { class: 'label' }, 'How clear is it?'),
      h('span', { class: 'conf-dots', 'aria-hidden': 'true' }, [0, 1, 2].map((i) => h('i', { class: i < s ? 'on' : null }))),
      h('span', { class: 'small muted', 'aria-hidden': 'true' }, STRENGTH[s - 1])),
    x.counter_evidence ? h('p', { class: 'hint-counter' }, h('b', null, 'Also in these messages: '), x.counter_evidence) : null,
    ev.length ? h('details', { class: 'evidence hint-ev', 'data-key': `h:${sig}:ev` },
      h('summary', { 'aria-label': named(`Messages that show this (${ev.length})`, x.category_name || catName(x.category_id), hintWhere(x)) }, icon('chevron'), `Messages that show this (${ev.length})`),
      h('div', { class: 'ev-list' }, ev.map((e) => h('div', { class: 'ev' },
        h('span', { class: 'n' }, `#${e.n}`),
        h('div', { class: 'ev-main' },
          h('div', { class: 'who' }, bdi(e.who), e.at ? h('span', null, fmtDate(e.at)) : null),
          h('blockquote', null, e.text)))))) : null,
    rvKey ? reviewControl('hint', rvKey, x.category_name || catName(x.category_id), hintWhere(x)) : null);
}
// hidden: how many hints the level of the meter keeps out of sight (they show at a higher level).
function hintsSection(R, focusIds, hidden = 0) {
  const hints = Array.isArray(R.hints) ? R.hints : [];
  const aiOn = R.summary?.engine_used?.key && R.summary.engine_used.key !== 'rules';
  const inFocus = (x) => !focusIds || focusIds.includes(String(x.category_id));
  const mine = hints.filter(inFocus), other = hints.filter((x) => !inFocus(x));
  const kids = [];
  const quick = isPartial(R), waiting = S.running && quick && !readOnly();                      // quick results: the AI is still reading, or it did not finish
  if (!hints.length && hidden > 0) {
    kids.push(h('div', { class: 'empty' }, icon('eye'),
      h('h3', null, 'No hints at this level.'),
      h('p', null, `${plural(hidden, 'hint')} ${hidden === 1 ? 'shows' : 'show'} at a higher level.`, screenOnly(' Move the meter up.'))));
  } else if (!hints.length && waiting) {
    kids.push(h('div', { class: 'empty live' }, h('span', { class: 'spinner-inline', 'aria-hidden': 'true' }),
      h('h3', null, 'The AI is still reading.'),
      h('p', null, 'Hints come from the second look of the AI. They will show up here when it is done.')));
  } else if (!hints.length && quick) {
    kids.push(h('div', { class: 'empty' }, icon('eye'),
      h('h3', null, 'No hints, because the AI did not finish.'),
      h('p', { class: 'no-print' }, 'Run again with the AI to try the second look for hints.')));
  } else if (!hints.length) {
    kids.push(h('div', { class: 'empty' }, icon('eye'),
      h('h3', null, aiOn ? 'The AI did not add any hints.' : 'No hints, because no AI engine was used.'),
      h('p', null, aiOn ? 'That does not mean nothing is there. Hints only show soft signals the AI could point to by message number.' : ['Hints come from a second look by an AI engine.', screenOnly(' Pick one in the Engine step and run again to try it.')])));
  } else {
    if (mine.length) kids.push(h('div', { class: 'hints' }, mine.map(hintCard)));
    else kids.push(h('p', { class: 'muted' }, 'No hints fit the questions you picked.'));
    if (other.length) kids.push(h('div', { class: 'res-block' }, h('h3', null, `Other hints (${other.length})`),
      h('p', { class: 'small muted' }, 'These are outside the questions you picked.'), h('div', { class: 'hints' }, other.map(hintCard))));
    if (hidden > 0) kids.push(h('p', { class: 'small muted lens-more' }, `${hidden.toLocaleString()} more ${hidden === 1 ? 'hint shows' : 'hints show'} at a higher level.`));
  }
  return h('section', { class: 'res-block hints-block', 'aria-labelledby': 'h-hints', 'data-anchor': 'sec:hints' },
    h('div', { class: 'section-title' }, h('h2', { id: 'h-hints', tabindex: '-1' }, 'Hints from Felixa'),
      h('p', null, 'These are hints from the AI. They are weaker than flags.')),
    h('p', { class: 'muted small' }, 'A hint points to messages. It does not change any strength. Read the messages around it.'),
    kids);
}

/* ---------- the AI is still reading ---------- */
// A slim banner with a meter. The page below is the quick result (word rules); the final result replaces it when the AI is done.
function liveBanner(ctx) {
  const when = h('span', { class: 'lb-when' }), stage = h('span', { class: 'lb-stage small muted' }), fill = h('div');
  const bar = h('div', { class: 'bar slim', role: 'progressbar', 'aria-label': 'How far the AI has read', 'aria-valuemin': '0', 'aria-valuemax': '100', 'aria-valuenow': '0' }, fill);
  const el = h('section', { class: 'live-banner no-print', 'aria-label': 'The AI is still reading' },
    h('div', { class: 'lb-row' },
      h('span', { class: 'spinner-inline', 'aria-hidden': 'true' }),
      h('p', { class: 'lb-text' }, h('b', null, 'The AI is still reading. '), when),
      h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => ctx.stopAi() } }, icon('x'), 'Stop and keep these results')),
    h('div', { class: 'lb-meter' }, bar, stage));
  // what the quick results are: a plain line under the banner (the banner itself stays slim while it sticks to the top)
  const note = h('p', { class: 'small muted lb-what no-print' }, S.result?.focus?.none ? 'You can read these quick results now. They come from word rules. When the AI is done, it reads the tracks again.' : 'You can read these quick results now. They come from word rules. When the AI is done, it can add hints and patterns, or change a flag.');
  function update() {
    const job = S.job;
    if (!job) return;
    const p = job.progress, pct = progressPercent(p);
    when.textContent = waitText(remainingSeconds(job), runShare(job));
    stage.textContent = p && p.stage ? `${p.stage}${p.total > 1 ? `, ${p.done.toLocaleString()} of ${p.total.toLocaleString()}` : ''}` : '';
    fill.style.setProperty('width', `${pct}%`);
    bar.setAttribute('aria-valuenow', String(pct));
    bar.setAttribute('aria-valuetext', `${pct} percent. ${p && p.stage ? p.stage : 'Reading'}`);
  }
  update();
  return { el, note, update };
}
// The AI was stopped, or it could not finish: the quick results stay, and the page says so.
function aiNote(ctx, R) {
  const n = (readOnly() ? shownKept().partialNote : S.partialNote) || {}, failed = n.kind === 'failed', left = n.kind === 'left';        // left: the person went to another site and came Back; the run was stopped when the page left
  return h('div', { class: 'callout warn no-print' }, icon('alert'), h('div', null,
    h('h3', null, failed ? (n.title || 'The AI could not finish') : left ? 'The AI was stopped' : 'You stopped the AI'),
    left ? h('p', null, LEAVE_NOTE) : null,
    h('p', null, `${failed && n.text ? `${n.text} ` : ''}${R?.focus?.none ? 'The tracks come from word rules only.' : 'These results come from word rules only. The AI did not add hints or more patterns.'}`),
    h('div', { class: 'actions' }, h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => ctx.go('review') } }, icon('refresh'), 'Run again with the AI'))));
}
// What the AI changed when it finished. The cards it added carry a "New" tag.
function changeNote() {
  const c = curChange();
  const jump = (id, label) => h('button', { class: 'link-btn', type: 'button', on: { click: () => {
    const el = document.getElementById(id);
    if (!el) return;
    el.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
    el.focus({ preventScroll: true });
  } } }, label);
  const el = h('div', { class: 'callout change-note no-print' }, icon('sparkle'), h('div', null,
    h('h3', null, 'The AI finished'),
    h('p', null, c.text),
    h('div', { class: 'actions' },
      c.hintsAdded ? jump('h-hints', 'See the new hints') : null,
      c.patternsAdded ? jump('h-patterns', 'See the patterns') : null,
      h('button', { class: 'link-btn', type: 'button', on: { click: () => { c.dismissed = true; el.remove(); } } }, 'Dismiss'))));
  return el;
}

/* ---------- main view ---------- */
export function viewResults(ctx) {
  const R = readOnly() ? shownKept().result : S.result, sm = R.summary;
  if (F.for !== R) resetFilters(R);
  FOCUS_IDS = askedKit.focusIdsOf(R);
  const root = h('div', { style: { display: 'grid', gap: '32px' } });
  const quick = isPartial(R), live = S.running && quick && !readOnly();          // quick results from word rules: the AI is still reading (live) or it did not finish
  const none = !!R.focus?.none;                                     // no category was picked: none was looked for. Only the tracks are shown (no meter, no flags, no patterns, no hints, no answers), and the page says so

  // ----- the meter. A run is always made at the widest level (4), every flag, pattern and hint carries min_level (the lowest level that shows it),
  // so moving the meter only filters what is on this page. No new run. The level is S.sensitivity, so it is remembered for the session and "Your setup" follows it.
  // `pick` is what the page lists by default (what fits the context and the questions): the counts are of those, so they match what a person can see.
  const lensOn = hasLens(R);
  const inFocus = (x) => !FOCUS_IDS || FOCUS_IDS.includes(String(x.category_id));
  const pick = { flag: (f) => f.in_context !== false && !outOfFocus(f), pattern: (p) => p.in_focus !== false, hint: inFocus };
  const TL = tallies(R, pick);
  let V = lensAt(R, levelOf(S.sensitivity), pick), LV = levelOf(S.sensitivity);
  setReviewFilter((type, item) => minLevel(item) <= LV);              // the Review queue holds what the meter shows at this level
  const hiddenN = (k) => (Array.isArray(R[k]) ? R[k].length : 0) - V[k].length;       // how many the level keeps out of sight
  // the lowest level above this one at which something more shows (for the "Show Level N" button)
  const nextLevel = (kinds) => { const up = kinds.flatMap((k) => (Array.isArray(R[k]) ? R[k] : [])).map(minLevel).filter((n) => n > LV); return up.length ? Math.min(...up) : null; };
  const shownLevel = () => (lensOn ? S.sensitivity : sm.sensitivity.key);     // an older server cannot filter: the page then says which level the run used
  const lens = resultsMeter({ levels: S.options?.sensitivities, value: shownLevel(), fixed: !lensOn, onChange: (key) => setLevel(key), ...(S.options?.sensitivity_step?.title ? { title: String(S.options.sensitivity_step.title) } : {}) });

  // ----- summary strip
  const lvV = h('div', { class: 'v sm' }), lvSub = h('div', { class: 'sub' });
  // the line under the title of the printed report: the level that is shown now and the time of the printing (it is written again by paintLevelBox and just before printing, see app.js)
  const printLine = h('p');
  function paintPrintLine() { printLine.textContent = `${lensOn && !none ? `Shown at ${levelInfo(shownLevel()).title}. ` : ''}Printed ${new Date().toLocaleString()}.`; }
  function paintLevelBox() { const li = levelInfo(shownLevel()); lvV.textContent = li.title; lvSub.textContent = lensOn ? `Shows: ${li.shows}` : 'The level this run used'; paintPrintLine(); }
  paintLevelBox(); printLineNow = paintPrintLine;
  const strip = h('div', { class: 'summary-strip' },
    sBox('Messages read', `${sm.messages_read.toLocaleString()}`, `out of ${sm.messages_in_scope.toLocaleString()} in your time frame (${sm.messages_total.toLocaleString()} in the file)`),
    sBox('Need a person', sm.messages_handoff.toLocaleString(), 'set aside by Felixa'),
    sBox('People', sm.participants.length.toLocaleString(), sm.participants.length ? (sm.participants.length > 6 ? [...bdiList(sm.participants.slice(0, 6)), `, and ${(sm.participants.length - 6).toLocaleString()} more`] : bdiList(sm.participants)) : '', true),          // a comments section can have hundreds of people
    sBox('Engine', engineText(sm.engine_used, none && sm.engine_used.key !== 'rules' && R.tracks_read?.by === 'ai' && R.tracks_read.model_label ? R.tracks_read.model_label : null), quick ? (live ? 'The AI is still reading' : 'The AI did not finish') : sm.engine_used.key === 'rules' ? '' : none ? (R.tracks_read?.by === 'ai' ? 'Read for the tracks only' : '') : `${plural(sm.engine_used.llm_read, 'message')} read by the AI model`, true),
    sBox('Context', sm.context.label, [sm.context.areas.length ? sm.context.areas.join(', ') : 'No area picked', sm.context.banter_label ? `. Banter: ${sm.context.banter_label}` : ''].join(''), true),
    none ? null : h('div', { class: 'stat' }, h('div', { class: 'k' }, 'Sensitivity'), lvV, lvSub));
  addRunLine(strip);                                                  // "Read in Incognito" or "Names were not hidden", under the engine (js/settings.js)
  function sBox(k, v, sub, small) { return h('div', { class: 'stat' }, h('div', { class: 'k' }, k), h('div', { class: `v ${small ? 'sm' : ''}` }, v), sub ? h('div', { class: 'sub' }, sub) : null); }

  // ----- notices
  const notices = [], careNotes = [];
  if (sm.messages_handoff > 0) {
    const one = sm.messages_handoff === 1;                           // "set aside", the same words as the rest of the app (DANGER_NOTE): the screen reads a line to set it aside, so "did not read" is not what happened
    careNotes.push(callout('care', 'Some messages need a person to look', h('p', null, `${plural(sm.messages_handoff, 'message')} ${one ? 'needs' : 'need'} a real person to look. Felixa set ${one ? 'it' : 'them'} aside and did not use ${one ? 'it' : 'them'} for flags.`),
      h('p', null, 'If someone may be in danger, call your local emergency number.')));
  }
  if (sm.not_assessable > 0) {
    notices.push(callout('warn', 'Too short to judge', h('p', null, `${plural(sm.not_assessable, 'message')} ${sm.not_assessable === 1 ? 'was' : 'were'} too short or unclear for Felixa to judge. That does not mean ${sm.not_assessable === 1 ? 'it is' : 'they are'} fine.`)));
  }
  // Two notes of the server say what the chosen level shows ("Level 2 Balanced. Felixa shows ...", "9 more items show at a higher level."). They would be wrong after the meter moves, and the meter says it live.
  const levelNote = (n) => /^Level [1-4] [^.]+\. Felixa /.test(n) || /(more items? shows?|more items show) at a higher level/.test(n);
  for (const n of sm.notes || []) {
    if (/human attention|needs? a person|emergency number/i.test(n)) continue;
    if (none && n === NO_CATEGORY_NOTE) continue;                   // it is the callout at the top
    if (lensOn && levelNote(n)) continue;
    notices.push(callout('info', null, h('p', null, printable(n))));
  }

  // ----- distribution: how strong the flags at this level are (1 Low to 5 Very high)
  const dist = h('div', { class: 'dist', role: 'list', 'aria-label': 'Flags per strength' });
  function drawDist() {
    mount(dist, V.levels.map((l) => h('div', { class: `dist-item lv-${l.level}`, role: 'listitem', 'data-zero': String(l.count === 0) },
      h('span', { class: 'num' }, String(l.count)), h('span', { class: 'nm' }, levelGlyph(l.level), `${l.level} ${l.name || LEVEL_NAMES[l.level - 1]}`))));
  }

  // ----- timeline
  const tlBars = h('div', { class: 'tl-bars', role: 'group', 'aria-label': 'Timeline of the chat. Pick a stretch to filter the flags.' });
  const tlNote = h('div', { role: 'status' });
  function drawTimeline() {
    mount(tlBars, V.timeline.map((b) => {
      const label = `Messages ${b.from_n === b.to_n ? b.from_n : `${b.from_n} to ${b.to_n}`}: ${b.max_level ? `${plural(b.count, 'flag')}, strongest is ${LEVEL_NAMES[b.max_level - 1]}` : 'no flags'}`;
      return h('button', { class: `tl-b lv-${b.max_level}`, type: 'button', title: label, 'aria-label': label, 'aria-pressed': String(F.bucket === b.bucket),
        on: { click: () => { F.bucket = F.bucket === b.bucket ? null : b.bucket; drawTimeline(); drawList(); } } });
    }));
    const sel = V.timeline.find((b) => b.bucket === F.bucket);
    mount(tlNote, sel ? h('div', { class: 'callout' }, icon('filter'), h('div', null, `Showing flags with messages in ${sel.to_n !== sel.from_n ? `messages ${sel.from_n} to ${sel.to_n}` : `message ${sel.from_n}`}. `,
      h('button', { class: 'link-btn', type: 'button', on: { click: () => { F.bucket = null; drawTimeline(); drawList(); } } }, 'Show all'))) : null);
  }
  const lastN = R.timeline.length ? R.timeline[R.timeline.length - 1].to_n : sm.messages_in_scope;
  const timeline = h('div', { class: 'timeline' }, tlBars,
    h('div', { class: 'tl-axis' }, h('span', null, 'Message 1'), h('span', null, `Message ${lastN.toLocaleString()}`)),
    h('div', { class: 'tl-legend', 'aria-hidden': 'true' }, [0, 1, 2, 3, 4, 5].map((n) => h('span', { class: `lv-${n}` }, h('i'), n ? LEVEL_NAMES[n - 1] : 'No flags'))),
    tlNote);

  // ----- filters
  const sid = nextId('f'), fid = nextId('f');
  const countEl = h('p', { class: 'small muted', role: 'status' });
  const levelsBox = h('div', { class: 'filter-lvls', role: 'group', 'aria-label': 'Strengths to show' }, [1, 2, 3, 4, 5].map((n) =>
    h('button', { class: `lvl-chip lv-${n}`, type: 'button', 'aria-pressed': String(F.levels.has(n)), on: { click: (e) => {
      if (F.levels.has(n)) F.levels.delete(n); else F.levels.add(n);
      e.currentTarget.setAttribute('aria-pressed', String(F.levels.has(n))); drawList();
    } } }, levelGlyph(n), LEVEL_NAMES[n - 1])));
  const search = h('input', { class: 'input', id: sid, type: 'search', placeholder: 'A pattern, a name or a word', value: F.q, on: { input: (e) => { F.q = e.target.value; drawList(); } } });
  const famSel = h('select', { class: 'input', id: fid, on: { change: (e) => { F.family = e.target.value; drawList(); } } });
  function fillFamilies() {                                          // the groups that have a flag at this level
    const fams = [...new Map(V.flags.map((f) => [f.behaviour.family, f.behaviour.family_name])).entries()];
    if (F.family && !fams.some(([id]) => id === F.family)) F.family = '';
    mount(famSel, h('option', { value: '' }, 'All groups'), fams.map(([id, name]) => h('option', { value: id, selected: F.family === id }, name)));
    famSel.value = F.family;
  }
  const ctxChk = h('input', { type: 'checkbox', checked: F.inContext, on: { change: (e) => { F.inContext = e.target.checked; othChk.disabled = !F.inContext; drawList(); } } });
  const othChk = h('input', { type: 'checkbox', checked: F.showOther, disabled: !F.inContext, on: { change: (e) => { F.showOther = e.target.checked; drawList(); } } });
  const filters = h('div', { class: 'filters no-print' },
    h('div', { class: 'filters-row' },
      h('div', { class: 'field' }, h('label', { for: fid }, 'Group'), famSel),
      h('div', { class: 'field', style: { flex: '2' } }, h('span', { class: 'label' }, 'Strength'), levelsBox)),
    h('div', { class: 'switches' },
      h('label', { class: 'check' }, ctxChk, h('span', null, 'Only what fits the context I picked')),
      h('label', { class: 'check' }, othChk, h('span', null, 'Also show other patterns Felixa found'))),
    countEl);

  // ----- lists
  const mainHost = h('div', { class: 'flags' });
  const otherHost = h('div', { class: 'res-block' });
  const matches = (f) => {
    if (!F.levels.has(f.risk.level)) return false;
    if (F.family && f.behaviour.family !== F.family) return false;
    if (F.q) {
      const q = F.q.toLowerCase();
      const hay = [f.behaviour.name, f.behaviour.id, f.behaviour.family_name, f.actor, f.target, f.what_we_noticed, ...(f.evidence || []).map((e) => e.text)].join(' ').toLowerCase();
      if (!hay.includes(q)) return false;
    }
    if (F.bucket != null) {
      const b = V.timeline.find((x) => x.bucket === F.bucket);
      if (b) {
        const ev = f.evidence || [];
        const hit = ev.length ? ev.some((e) => e.n >= b.from_n && e.n <= b.to_n) : (f.first_n <= b.to_n && f.last_n >= b.from_n);
        if (!hit) return false;
      }
    }
    return true;
  };
  const grouped = () => cats().length && R.flags.some((f) => (f.categories || []).length);
  function groupsOf(list) {
    // many-to-many: a flag is listed once, under the first of its categories that is in focus (options order); its other categories show as tags
    const order = cats().map((c) => String(c.id));
    const map = new Map();
    for (const f of list) {
      const mine = (f.categories || []).map(String).filter((c) => !FOCUS_IDS || FOCUS_IDS.includes(c));
      const first = order.find((id) => mine.includes(id)) ?? mine[0] ?? '';
      if (!map.has(first)) map.set(first, []);
      map.get(first).push(f);
    }
    return [...map.entries()].sort((a, b) => (order.indexOf(a[0]) < 0 ? 99 : order.indexOf(a[0])) - (order.indexOf(b[0]) < 0 ? 99 : order.indexOf(b[0])));
  }
  function renderFlags(list) {
    if (!grouped()) return list.map((f) => flagCard(f));
    return groupsOf(list).map(([id, fl]) => {
      const c = catById(id), hid = nextId('grp');
      return h('section', { class: 'flag-group', 'aria-labelledby': hid },
        h('div', { class: 'group-head' }, c ? h('span', { class: 'choice-ico' }, icon(catIcon(id))) : null,
          h('div', null, h('h3', { id: hid }, c ? c.name : 'Not matched to a category'), c ? h('p', { class: 'small muted' }, c.question) : null),
          h('span', { class: 'tag' }, plural(fl.length, 'flag'))),
        h('div', { class: 'flags' }, fl.map((f) => flagCard(f, 'h4'))));
    });
  }
  function isShownMain(f) { return F.inContext ? (f.in_context && !outOfFocus(f)) : true; }
  function drawList() {
    const all = V.flags;
    const shown = all.filter((f) => matches(f) && isShownMain(f));
    const others = F.inContext && F.showOther ? all.filter((f) => matches(f) && !isShownMain(f)) : [];
    const hiddenOthers = F.inContext && !F.showOther ? all.filter((f) => !isShownMain(f)).length : 0;
    const filtersOn = F.levels.size < 5 || F.family || F.q || F.bucket != null;
    const more = hiddenN('flags');
    countEl.textContent = `Showing ${shown.length + others.length} of ${all.length} flags.${more ? ` ${more.toLocaleString()} more ${more === 1 ? 'shows' : 'show'} at a higher level.` : ''}`;
    const kids = [];
    if (!all.length) {
      kids.push(emptyState());
    } else if (!shown.length) {
      kids.push(h('div', { class: 'empty' }, icon('search'), h('h3', null, filtersOn ? 'No flags match these filters' : 'No flags fit your context and questions'),
        h('p', null, filtersOn ? [screenOnly('Try clearing a filter. '), 'Hidden flags are not gone.'] : ['Felixa also found patterns outside your context or questions.', screenOnly(' Turn on the switch above to see them.')]),
        filtersOn ? h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => { Object.assign(F, { levels: new Set([1, 2, 3, 4, 5]), family: '', q: '', bucket: null }); rebuildFilters(); } } }, 'Clear filters') : null));
    } else kids.push(...renderFlags(shown));
    mount(mainHost, kids);
    mount(otherHost, F.inContext && (others.length || hiddenOthers) ? [
      h('div', { class: 'section-title' }, h('h2', null, `Other patterns found${F.showOther ? ` (${others.length})` : ''}`),
        h('p', null, 'These are outside the context or questions you picked. They are listed apart so they do not mix with your answers.')),
      F.showOther ? h('div', { class: 'flags' }, others.map((f) => flagCard(f))) : h('p', { class: 'muted' }, `${plural(hiddenOthers, 'other pattern')} found outside your context or questions.`, screenOnly(` Turn on "Also show other patterns Felixa found" to see ${hiddenOthers === 1 ? 'it' : 'them'}.`)),
    ] : null);
  }
  function rebuildFilters() {
    [...levelsBox.children].forEach((b, i) => b.setAttribute('aria-pressed', String(F.levels.has(i + 1))));
    search.value = F.q; famSel.value = F.family; drawTimeline(); drawList();
  }
  function emptyState() {
    const more = hiddenN('flags'), up = nextLevel(['flags']);
    if (more > 0 && up) {
      return h('div', { class: 'empty' }, icon('eye'),
        h('h3', null, 'No flags at this level.'),
        h('p', null, `${plural(more, 'flag')} ${more === 1 ? 'shows' : 'show'} at a higher level. That does not mean nothing is wrong.`),
        h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => { setLevel(keyOfLevel(up)); lens.meter?.focus(); } } }, icon('sliders'), `Show Level ${up}`));
    }
    return h('div', { class: 'empty' }, icon('eye'),
      h('h3', null, 'Not detected in what was read.'),
      h('p', null, 'That does not mean nothing is wrong.'),
      h('p', null, sm.not_assessable > 0 ? `${plural(sm.not_assessable, 'message')} ${sm.not_assessable === 1 ? 'was' : 'were'} too short or unclear to judge. That does not mean ${sm.not_assessable === 1 ? 'it is' : 'they are'} fine.` : 'Messages that are too short or unclear cannot be judged, and that never means safe.'),
      h('p', { class: 'small muted' }, lensOn ? 'No flag shows at any level. You can try another engine or other dates.' : 'You can run it again with a higher level, another engine, or other dates.'),
      sm.engine_used?.key === 'rules' ? h('p', { class: 'small muted' }, 'Word rules (no AI) read English wording. A chat in another language can show nothing.') : null);
  }

  // ----- what you asked
  const askedHost = h('div', { class: 'answers' });
  function jumpTo(keys) {
    const flags = keys.map((k) => V.flags.find((f) => f.key === k)).filter(Boolean);
    if (!flags.length) return;
    // make sure the first flag is on screen: clear filters and show other behaviours when needed
    Object.assign(F, { levels: new Set([1, 2, 3, 4, 5]), family: '', q: '', bucket: null });
    if (!isShownMain(flags[0])) { F.inContext = true; F.showOther = true; ctxChk.checked = true; othChk.checked = true; othChk.disabled = false; }
    rebuildFilters();
    document.getElementById('rt-flags')?.click();                 // the flags are on their own tab
    const el = document.getElementById(`flag-${flags[0].key}`);
    if (el) {
      unfoldFor(el);
      el.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
      el.focus({ preventScroll: true });
      announce(`Showing ${flags[0].behaviour.name}.`);
    }
  }
  const askedCtx = { get flags() { return V.flags; }, onView: (a) => { F.pp = String(a.category_id); drawAsked(true); }, onFlags: (keys) => jumpTo(keys) };
  function drawAsked(keepFocus) {
    const list = V.answers;
    if (!list.length) { mount(askedHost, h('p', { class: 'muted' }, 'There are no answers to show.')); return; }
    let sel = F.pp;
    if (!list.some((a) => String(a.category_id) === sel)) { sel = String((list.find((a) => a.state === 'found') || list[0]).category_id); F.pp = sel; }
    mount(askedHost, h('div', { class: 'pp-wrap' }, h('div', { class: 'pp-grid' }, list.map((a) => answerCard(a, sel, askedCtx))), answerPanel(list.find((a) => String(a.category_id) === sel), askedCtx)));
    if (keepFocus && matchMedia('(max-width: 1179px)').matches) askedHost.querySelector('.pp-panel')?.scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });          // one column: the details are under the cards, so the page goes to them
    else if (keepFocus) askedHost.querySelector('.pp-card.on .pp-view')?.focus({ preventScroll: true });
  }
  const asked = R.focus ? h('section', { class: 'res-block asked', 'aria-labelledby': 'h-asked', 'data-anchor': 'sec:asked' },
    h('div', { class: 'section-title' }, h('h2', { id: 'h-asked', class: 'sr-only' }, 'Pre-toxic Patterns'),          // no visible heading (owner request 2026-11-09): the tab says it
      h('p', null, FOCUS_IDS ? `Your focus: ${FOCUS_IDS.map(catName).join(', ')}.` : 'Your focus: all categories.')),
    askedHost) : null;

  // ----- what is going on: the server wrote one for each level, so the picture never names a pattern that is hidden at this level
  const bigHost = h('div');
  function drawBig() { mount(bigHost, bigPictureSection({ ...R, big_picture: bigAt(R, LV) })); }

  // ----- patterns and hints: drawn again when the meter moves. A shallow copy carries only what shows at this level.
  const patternsHost = h('div'), hintsHost = h('div'), strategiesHost = h('div');
  // The review feature adds its buttons to each pattern card (decoratePatterns). It has to run each time the section is drawn, also when the meter moved.
  const decorate = (node) => (readOnly() ? node : decoratePatterns(node));          // an earlier result is only looked at: no review buttons on its pattern cards
  function drawPatterns() { mount(patternsHost, decorate(patternsSection({ ...R, patterns: V.patterns, pattern_map: V.pattern_map }, { hidden: hiddenN('patterns'), up: nextLevel(['patterns']), lensOn, onUp: (n) => { setLevel(keyOfLevel(n)); lens.meter?.focus(); } }))); }
  function drawHints() { mount(hintsHost, hintsSection({ ...R, hints: V.hints }, FOCUS_IDS, hiddenN('hints'))); mount(strategiesHost, insightsSection(R, V)); }

  // the meter moved: show more or less of this result, with no new run
  function setLevel(key) {
    const snap = capture();                                           // keeps the scroll place and the cards that are open
    S.sensitivity = key; LV = levelOf(key);
    V = lensAt(R, LV, pick);
    setReviewFilter((type, item) => minLevel(item) <= LV);
    paintLevelBox();
    drawBig(); drawDist(); drawTimeline(); fillFamilies(); drawList(); drawAsked(); drawPatterns(); drawHints(); armFold(root);
    lens.update(key, TL);
    restore(snap);                                                    // also draws the new diagrams now, so nothing below them moves later
    ctx.sync();                                                       // "Your setup" shows the new level
  }

  const principles = [...new Set(R.principles && R.principles.length ? R.principles : STATIC_PRINCIPLES)];

  // ----- the AI is still reading / the AI did not finish / what the AI changed
  const banner = live ? liveBanner(ctx) : null;
  const unfinished = quick && !live ? aiNote(ctx, R) : null;
  const changed = curChange() && curChange().text && !curChange().dismissed ? changeNote() : null;

  // ----- the parts of the results are sub tabs: Overview, Flags, Patterns Map, Trends, Insights (Pre-toxic Patterns has its own page in the menu) (one shown at a time; all of them print)
  const distSec = none ? null : h('section', { class: 'res-block', 'aria-labelledby': 'h-dist', 'data-anchor': 'sec:dist' }, h('div', { class: 'section-title' }, h('h2', { id: 'h-dist' }, 'Flags by strength'), h('p', null, 'How strong is each flag? 1 is Low and 5 is Very high.')), dist);
  const tlSec = none ? null : h('section', { class: 'res-block', 'aria-labelledby': 'h-tl', 'data-anchor': 'sec:tl' }, h('div', { class: 'section-title' }, h('h2', { id: 'h-tl' }, 'Along the chat'), h('p', null, 'Each bar is a stretch of the chat. Its colour and pattern show the strongest flag there.', screenOnly(' Pick one to filter.'))), timeline);
  const flSec = none ? null : h('section', { class: 'res-block', 'aria-labelledby': 'h-fl', 'data-anchor': 'sec:flags' }, h('div', { class: 'section-title' }, h('h2', { id: 'h-fl' }, grouped() ? 'Flags by question' : 'Flags'), h('p', null, 'The strongest come first.')), R.flags.length ? filters : null, mainHost, otherHost);
  const principlesSec = h('section', { class: 'res-block print-only' }, h('h2', null, 'Please keep in mind'), h('ul', { class: 'principles' }, principles.map((p) => h('li', null, p))));
  const tracksSec = tracksBlock(R, live, ctx);
  setAbout(principles, notices);                                    // "Please keep in mind" and the notes of this result are shown in About (the window of the round icon at the bottom left)
  const TABS = [
    ['overview', 'Overview', [strip, none ? null : bigHost, principlesSec]],
    none ? null : ['flags', 'Flags', [distSec, tlSec, flSec]],
    none ? null : ['map', 'Patterns Map', [patternsHost]],
    tracksSec ? ['tracks', 'Trends', [tracksSec]] : null,
    none ? null : ['insights', 'Insights', [strategiesHost, hintsHost]],
  ].filter(Boolean);
  if (!TABS.some(([k]) => k === F.tab)) F.tab = 'overview';
  const panelOf = {}, tabOf = {};
  const ALL = !!globalThis.__PTB_NOFOLD;                               // set by the page tests, which look at everything at once: then every tab is open
  const showTab = (k, focus) => { F.tab = k; for (const [id] of TABS) { panelOf[id].hidden = !ALL && id !== k; tabOf[id].setAttribute('aria-selected', String(id === k)); tabOf[id].tabIndex = id === k ? 0 : -1; } if (focus) tabOf[k].focus(); try { tabOf[k].scrollIntoView({ inline: 'nearest', block: 'nearest' }); } catch { /* an old browser: the row just stays where it is */ } };
  const tabBar = h('div', { class: 'tabs rtab-bar no-print', role: 'tablist', 'aria-label': 'Parts of the results' }, TABS.map(([k, label], i) => (tabOf[k] = h('button', { class: 'tab', type: 'button', role: 'tab', id: `rt-${k}`, 'aria-controls': `rp-${k}`, 'aria-selected': String(F.tab === k), tabindex: F.tab === k ? '0' : '-1',
    on: { click: () => showTab(k), keydown: (e) => { const j = e.key === 'ArrowRight' ? (i + 1) % TABS.length : e.key === 'ArrowLeft' ? (i + TABS.length - 1) % TABS.length : e.key === 'Home' ? 0 : e.key === 'End' ? TABS.length - 1 : -1; if (j >= 0) { e.preventDefault(); showTab(TABS[j][0], true); } } } }, label))));
  const panels = h('div', { class: 'rtab-panels', style: { display: 'grid', gap: '32px' } }, TABS.map(([k, , parts]) => (panelOf[k] = h('div', { class: 'rtab-panel', role: 'tabpanel', id: `rp-${k}`, 'aria-labelledby': `rt-${k}`, hidden: !ALL && F.tab !== k, style: { display: 'grid', gap: '32px' } }, parts))));

  mount(root,
    banner ? banner.el : null,
    banner ? banner.note : null,
    h('div', { class: 'print-head' }, h('span', { class: 'wordmark', 'aria-hidden': 'true' }, 'Felixa ', h('b', null, 'PTB')), h('div', null, h('h2', null, 'Pre-Toxic Behaviour (PTB) report'), h('p', null, 'by Felixa'), printLine)),
    unfinished,
    h('div', { class: 'rtab-row' }, tabBar, readOnly() ? null : reviewButton()),          // the tabs, and the Review button (go through the flags, patterns and hints) beside them
    none ? null : lens.el,
    careNotes.length ? h('div', { class: 'notes print-only' }, careNotes) : null,          // on paper only (owner request 2026-11-09)
    none ? callout('info', 'No category was picked', h('p', null, NO_CATEGORY_NOTE)) : null,
    panels,
    notices.length ? h('div', { class: 'notes print-only' }, notices) : null);          // on paper only: on the screen they are in About
  lens.update(shownLevel(), TL);
  drawBig(); drawDist(); drawTimeline(); fillFamilies(); drawList(); drawAsked(); drawPatterns(); drawHints(); armFold(root);
  document.documentElement.classList.toggle('has-live', !!banner);
  if (S.jumpPattern) {                                                  // a bar of the pattern map on a page of the menu: the Patterns Map tab, at that pattern
    const id = S.jumpPattern; S.jumpPattern = null;
    requestAnimationFrame(() => {
      showTab('map');
      const el = id === true ? null : document.getElementById(`pattern-${id}`);
      if (!el) return;
      const other = el.closest('details.pt-other'); if (other) other.open = true;
      for (let n = el.closest('.folded'); n; n = n.parentElement?.closest('.folded')) { n.classList.remove('folded'); n.querySelector(':scope > .section-title .fold-btn')?.setAttribute('aria-expanded', 'true'); }
      el.scrollIntoView({ behavior: 'auto', block: 'start' }); el.focus({ preventScroll: true });
      announce('Showing the pattern.');
    });
  }
  if (S.jumpFlags) { const keys = S.jumpFlags; S.jumpFlags = null; requestAnimationFrame(() => jumpTo(keys)); }          // "See the flags" on the page of one pattern
  return { body: root, hideFoot: true, redraw: banner ? banner.update : undefined, meta: { hidden: true }, title: 'What we noticed', lead: none ? 'A track shows how one kind of wording moves along the chat.' : 'These messages may come before an argument. A flag is a nudge to take a look and read the messages around it. It is not proof.' };
}

// Each block of the results folds: a round button in its title row hides or shows the rest of the block. Most blocks start folded and show only their first line;
// what the person opened stays open when a block is drawn again (the meter moved, a filter changed).
const FOLD_START = new Set(['sec:hints', 'sec:bigpic']);          // the Flags and the Pre-toxic Patterns (and the Patterns Map) start open; each can still be folded
const foldOpen = new Set();
export function unfoldFor(el) {
  for (let n = el?.closest?.('.folded'); n; n = n.parentElement?.closest('.folded')) {
    n.classList.remove('folded'); n.querySelector(':scope > .section-title .fold-btn, :scope > .group-head .fold-btn')?.setAttribute('aria-expanded', 'true');
    foldOpen.add(n.dataset.anchor || n.dataset.fold || '');
  }
}
function armFold(root) {
  root.querySelectorAll('.res-block, .flag-group').forEach((sec) => {
    const title = sec.querySelector(':scope > .section-title') || sec.querySelector(':scope > .group-head');
    if (!title || title.querySelector('.fold-btn')) return;
    const group = sec.classList.contains('flag-group');
    const key = group ? `grp:${title.querySelector('h3')?.textContent || ''}` : (sec.dataset.anchor || '');
    if (group) sec.dataset.fold = key;
    if (key && FOLD_START.has(key) && !foldOpen.has(key) && !globalThis.__PTB_NOFOLD) sec.classList.add('folded');   // __PTB_NOFOLD: set by the page tests, which look at everything at once
    const name = title.querySelector('h2, h3')?.textContent || 'this part';
    const btn = h('button', { class: 'fold-btn no-print', type: 'button', 'aria-expanded': String(!sec.classList.contains('folded')), 'aria-label': `${sec.classList.contains('folded') ? 'Show' : 'Hide'} ${name}`, on: { click: () => {
      const folded = sec.classList.toggle('folded');
      if (key) { if (folded) foldOpen.delete(key); else foldOpen.add(key); }
      btn.setAttribute('aria-expanded', String(!folded)); btn.setAttribute('aria-label', `${folded ? 'Show' : 'Hide'} ${name}`);
    } } }, icon('chevron'));
    title.append(btn);
  });
}

// ----- tracks: only when a track was ticked on the Focus step. One row per track: how often its wording shows in each stretch of the chat, and which way it moved.
// Under the title, one short line says who read them (result.tracks_read: the AI, or only the word rules). An older server sends none, and then there is no line. live: the AI is still reading, so the first look is shown. A row with a `limit` (Empathy) ends with that line: what the row does not say.
// A track in which no message was found says "Not detected" (live.js, TRACK_DIRECTION). A row that could not give a direction says what it would need (the least messages read and with the wording, from the server's `needs`).
// Escalation has its own page (menu), so it is not a row here. The Empathy row has no window any more: its page is in the menu.
function tracksBlock(R, live, ctx) {
  const list = (Array.isArray(R.tracks) ? R.tracks : []).filter((t) => !['moral', 'escalation'].includes(t.key));          // Not among the trends: Moral disengagement (owner, 2026-11-11) and Escalation, which has its own page (owner, 2026-11-11)
  if (!list.length) return null;
  const row = (t) => {
    const series = Array.isArray(t.series) ? t.series : [];
    // A stretch with no message read (read 0) has no share: it is drawn empty and dashed, and its label says "not read" (never 0 of 0, never a division by zero).
    const seen = (s) => Number(s.read) > 0, rate = (s) => (seen(s) ? (Number(s.hits) || 0) / Number(s.read) : 0), said = (s) => (seen(s) ? `${Number(s.hits) || 0} of ${s.read}` : 'not read');
    const top = Math.max(...series.map(rate), 0.0001);
    const desc = series.map((s) => `messages ${s.from_n} to ${s.to_n}: ${said(s)}`).join('; ');
    const bars = h('div', { class: 'trk-bars', role: 'img', 'aria-label': `${t.name}, stretch by stretch. ${desc}.` },
      series.map((s) => h('i', { class: !seen(s) ? 'unread' : s.hits ? 'on' : '', style: seen(s) ? { height: `${s.hits ? Math.max(12, Math.round((rate(s) / top) * 100)) : 4}%` } : null, title: `Messages ${s.from_n} to ${s.to_n}: ${said(s)}` })));
    return h('div', { class: 'trk', 'data-key': t.key, 'data-dir': t.direction, style: { '--tc': `var(--sc-${Math.min(7, Math.max(1, t.colour || 1))})` } },
      h('div', { class: 'trk-head' }, h('h3', null, t.name), h('span', { class: `trk-dir ${trackDirKey(t)}` }, trackDirLabel(t))),
      h('p', { class: 'trk-sum' }, t.summary),
      bars,
      h('div', { class: 'tl-axis' }, h('span', null, `Message ${series[0]?.from_n ?? 1}`), h('span', null, `Message ${(series[series.length - 1]?.to_n ?? 1).toLocaleString()}`)),
      h('p', { class: 'small muted trk-count' }, `${plural(t.hits, 'message')} of ${Number(t.read || 0).toLocaleString()} read${t.evidence?.length && !hasWindow(t) ? `. For example messages ${t.evidence.join(', ')}.` : '.'}`),
      t.direction === 'too_few' && t.needs ? h('p', { class: 'small muted trk-need' }, `A direction needs at least ${Number(t.needs.read).toLocaleString()} messages read and ${Number(t.needs.hits)} with this wording. Here there ${Number(t.read) === 1 ? 'is' : 'are'} ${Number(t.read || 0).toLocaleString()} read and ${Number(t.hits || 0)} with this wording.`) : null,
      t.limit ? h('p', { class: 'small muted trk-limit' }, t.limit) : null);
  };
  const tr = R.tracks_read, said = trackSource(tr, { engineKey: R.summary?.engine_used?.key ?? S.engine.key, live });
  const kind = !said ? '' : tr.by === 'ai' ? 'ai' : tr.stage === 'partial' && live ? 'wait' : 'rules';
  // The sentence that sends the person to the Engine step is for the screen only: a printed report has no Engine step (the text sits in one span, so the line stays one flex item next to its icon).
  const cut = said && said.endsWith(TRACK_CHOOSE_AI) ? said.length - TRACK_CHOOSE_AI.length : -1;
  return h('section', { class: 'res-block tracks-block', 'aria-labelledby': 'h-trk', 'data-anchor': 'sec:tracks' },
    h('div', { class: 'section-title' }, h('h2', { id: 'h-trk' }, 'Trends along the chat'), h('p', null, 'Each bar is a stretch of the chat; a taller bar means more of its messages had that wording.')),
    said ? h('p', { class: 'trk-source', 'data-kind': kind, 'data-by': tr.by, 'data-stage': tr.stage || 'final' }, icon(kind === 'ai' ? 'sparkle' : kind === 'wait' ? 'clock' : 'info'), cut >= 0 ? h('span', null, said.slice(0, cut), screenOnly(TRACK_CHOOSE_AI)) : h('span', null, said)) : null,
    retryBox(R, ctx),                                                  // the model asked to read the tracks could not: the next best one, one button (js/settings.js)
    h('div', { class: 'trk-list' }, list.map(row)),
    R.tracks_note ? h('p', { class: 'small muted' }, R.tracks_note) : null,
    teachSection(R, live));                                                                // after the note: "Check what the AI read" (teach_check.js), only when the run kept it
}

// The two icons at the top of the page (Save results, Print) work on the result that is shown.
// Save asks for the name of the file first. It starts with the name of the chat ("Team chat results"); the person can type any name. The file goes to the downloads of this computer.
export const SAVE_DEFAULT = 'ptb-results.json';
export function saveFileName(typed) {
  const n = String(typed ?? '').replace(/[\\/:*?"<>|\u0000-\u001f\u007f]+/g, ' ').replace(/\s+/g, ' ').trim().replace(/^\.+|\.+$/g, '').replace(/\.json$/i, '').trim();
  return n ? `${n.slice(0, 100).trim()}.json` : SAVE_DEFAULT;
}
export function saveNameStart(filename = S.upload?.filename) {
  const base = String(filename || '').replace(/\.(txt|csv|json|md|log|zip|pdf|docx?|xlsx?)$/i, '').trim();
  return base ? `${base} results` : SAVE_DEFAULT.replace(/\.json$/, '');
}
export async function exportCurrent() {
  const R = readOnly() ? shownKept().result : S.result;
  if (!R) return;
  const typed = await askText({ title: 'Save results', label: 'File name', value: saveNameStart(), confirm: 'Save', text: 'The file goes to your downloads. It has short pieces of the chat, so keep it private.' });
  if (typed === null) return;
  exportJson(R, hasLens(R) && !R.focus?.none ? levelInfo(S.sensitivity) : null, saveFileName(typed));
}
export const hasShownResult = () => !!(readOnly() ? shownKept() : S.result);
function exportJson(R, level, file = SAVE_DEFAULT) {
  const blob = new Blob([JSON.stringify({ notice: 'Pre-Toxic Behaviour (PTB), by Felixa. This file has short pieces of the chat, so keep it private.', ...(level ? { level_shown: { key: level.key, level: level.level, title: level.title } } : {}), ...R }, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = h('a', { href: url, download: file });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
  toast(`Results saved as ${file}`);
  announce('Results saved.');
}
