// The Results step with free navigation: it can always be opened, and it holds the last few results of the chat as tabs.
//   - With a result: the results page (results.js), under a line that says what the result was made with.
//   - While the AI has not given anything yet: the progress of the run (the same page as on the Review step).
//   - With nothing at all: a plain note and a way to the Review step.
// More than one result (the newest one and the earlier ones of the same chat, kept.js): a row of tabs. With no run going on, a tab swaps the earlier result with the newest one, and it is a result like any other.
// While a run is going on, an earlier result is shown read only. The place on the page and the cards that were open are remembered for each result, so coming back to Results does not start at the top.
import { h, scroller } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { api } from './api.js';
import { announce, toast } from './ui.js';
import { viewResults } from './results.js';
import { viewRunning } from './steps.js';
import { capture, restore } from './keep.js';
import { chatReset } from './forget.js';
import { empathyClose } from './empathy_hook.js';
import { NOW, liveRun, shownKept, keptEntry, newestEntry, resolveView, promote, forgetKept, tabLabel, answerUntil, choicesChanged } from './kept.js';
import { isPartial } from './live.js';

/* ---------- the place on the page, for each result ---------- */
const places = new WeakMap();                                           // the result (the object) -> where the person was in it: scroll place, cards that were open, focus
const rootOf = () => document.querySelector('#main [data-results-root]');
const shownResult = () => (shownKept() ? shownKept().result : S.result);
export function saveShown() {
  const R = shownResult();
  if (R && rootOf() && rootOf().dataset.resultsRoot === 'on') places.set(R, capture(document.getElementById('main')));
}
// true when a place was put back (the caller then does not scroll to the top)
export function restoreShown() {
  const R = shownResult(), at = R && places.get(R);
  if (!at || !rootOf()) return false;
  restore(at);
  return true;
}

/* ---------- the tabs ---------- */
const NOTE = { stopped: 'Stopped', failed: 'Not finished', left: 'Stopped' };
function entries() {
  const out = [];
  if (S.result || S.running) {
    const live = liveRun();
    const note = live ? 'Reading' : S.unseen ? 'New' : S.partialNote ? NOTE[S.partialNote.kind] || 'Stopped' : '';
    out.push({ id: NOW, label: S.madeWith ? tabLabel(S.madeWith) : 'Newest results', note });
  }
  for (const k of S.kept) out.push({ id: k.id, label: tabLabel(k.madeWith), note: k.unseen ? 'New' : k.partialNote ? NOTE[k.partialNote.kind] || 'Stopped' : '' });
  const at = (t) => (t.id === NOW ? S.madeWith : (S.kept.find((k) => k.id === t.id) || {}).madeWith);
  const n = (t) => (at(t) && at(t).n) || 0;
  return out.sort((a, b) => n(b) - n(a));                                  // always the newest run first, whichever result is shown: picking a tab never moves the others (it is only marked)
}
const tabId = (id) => `rt-${id}`;
export const activeId = () => S.view || NOW;

function tabBar(ctx) {
  const list = entries();
  if (list.length < 2) return null;
  const act = activeId();
  const el = h('div', { class: 'tabs res-tabs no-print', role: 'tablist', 'aria-label': 'Results of this chat' },
    list.map((t) => h('button', {
      class: 'tab', role: 'tab', type: 'button', id: tabId(t.id), 'data-tab': t.id, 'aria-selected': String(t.id === act), 'aria-controls': 'results-panel', tabindex: t.id === act ? null : '-1',
      on: {
        click: () => selectTab(ctx, t.id),
        keydown: (e) => {
          const at = list.findIndex((x) => x.id === t.id), to = e.key === 'ArrowRight' ? (at + 1) % list.length : e.key === 'ArrowLeft' ? (at + list.length - 1) % list.length : e.key === 'Home' ? 0 : e.key === 'End' ? list.length - 1 : -1;
          if (to < 0) return;
          e.preventDefault(); document.getElementById(tabId(list[to].id))?.focus();
        },
      },
    }, t.label, t.note ? h('span', { class: 'tab-note' }, t.note) : null)));
  return el;
}
// The row of tabs is drawn again where it stands (a result arrived, a run ended): the page below it is not touched.
export function paintTabs(ctx) {
  if (S.step !== 'results' || !rootOf()) return;                       // only when the Results step is on the screen
  const old = document.querySelector('#main .res-tabs'), head = document.querySelector('#main .panel-head');
  const nu = tabBar(ctx), panel = rootOf();
  const had = old && document.activeElement && old.contains(document.activeElement) ? document.activeElement.dataset.tab : null;          // a tab has the keyboard: it keeps it
  if (old && nu) { old.replaceWith(nu); if (had) document.getElementById(tabId(had))?.focus({ preventScroll: true }); }
  else if (old && !nu) old.remove();
  else if (nu && head) { const made = head.querySelector('.made-with'); if (made) made.before(nu); else head.append(nu); }
  if (nu) { panel.id = 'results-panel'; panel.setAttribute('role', 'tabpanel'); panel.setAttribute('aria-labelledby', tabId(activeId())); }
  else { panel.removeAttribute('id'); panel.removeAttribute('role'); panel.removeAttribute('aria-labelledby'); }
}
function selectTab(ctx, id) {
  if (id === activeId()) { if (S.view && !S.running) { saveShown(); promote(S.view); ctx.render(); ctx.chat(); restoreShown(); focusTab(); } return; }
  const asked = keptEntry(id), ask = asked ? { jobId: asked.jobId, finishedAt: asked.finishedAt } : null;
  if (asked) asked.unseen = false;                                       // it is looked at now
  saveShown();
  if (id === NOW) { S.view = null; S.unseen = false; }
  else if (S.running) S.view = id;
  else if (!promote(id)) return;
  chatReset(); empathyClose();                                           // the talk with Ask Felixa and the Empathy window belong to the result that is shown
  ctx.render(); ctx.chat();                                              // (the chat panel is drawn again: a new greeting, no old talk)
  if (!restoreShown()) scroller().scrollTo({ top: 0, behavior: 'auto' });
  focusTab();
  const now = entries().find((t) => t.id === activeId());
  announce(`Showing ${now ? now.label : 'the results'}.`);
  if (ask) checkKept(ctx, ask);
}
const focusTab = () => document.getElementById(tabId(activeId()))?.focus({ preventScroll: true });
// An earlier result is only in this page and on the server for 60 minutes. When the server says it is gone (404), a tab that is only looked at goes; a result that was made the newest one stays to be read, and Felixa cannot answer about it any more.
async function checkKept(ctx, { jobId, finishedAt }) {
  if (!jobId || !Number.isFinite(finishedAt)) return;
  try { await api.job(jobId); } catch (e) {
    if (!(e && e.status === 404)) return;
    if (forgetKept(jobId)) { toast('That result was forgotten, so its tab was removed.'); announce('That result was forgotten, so its tab was removed.'); ctx.render(); }
    else if (S.jobId === jobId) { S.jobId = null; chatReset(); ctx.sync(); ctx.chat(); toast('The server forgot this result. You can read it, but Felixa cannot answer about it.'); }
  }
}

/* ---------- "Made with" ---------- */
function madeWithBlock(ctx, e) {
  const mw = e.madeWith, until = answerUntil(e);
  const changed = choicesChanged(mw, ctx.choices());
  const line = mw ? `Made with: ${mw.engine}${mw.depth ? `, ${mw.depth}` : ''}. Context: ${mw.context}. Focus: ${mw.focus}. Time frame: ${mw.timeframe}. Volume: ${mw.volume}.` : '';
  if (!line && !until && !changed) return null;
  return h('div', { class: 'made-with', 'data-made-with': '' },
    line ? h('p', { class: 'small' }, line) : null,
    until ? h('p', { class: 'small muted no-print', 'data-answer-until': '' }, `Felixa can answer about this until ${until}.`) : null,
    changed ? h('p', { class: 'small made-changed no-print', 'data-choices-changed': '' }, icon('refresh'), 'Your choices changed since this result. ', h('button', { class: 'link-btn', type: 'button', on: { click: () => ctx.go('review') } }, 'Run again')) : null);
}

function emptyResults(ctx) {
  const root = h('div', { class: 'empty', 'data-results-empty': '' }, icon('eye'),
    h('h3', null, 'No results yet.'),
    h('p', null, 'Results show up here after you press Run on the Review step. They stay while you look at other steps.'),
    h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('review') } }, icon('play'), 'Go to Review and run'));
  return { body: root, hideFoot: true };
}

/* ---------- the step ---------- */
export function viewResultsStep(ctx) {
  resolveView();                                                         // a run is over and an earlier result was looked at: it becomes the newest one; with nothing newest, the latest earlier one takes its place
  const kept = shownKept(), R = kept ? kept.result : S.result;
  let inner;
  if (R) inner = viewResults(ctx);
  else if (S.running) inner = viewRunning(ctx, 'Results');
  else inner = emptyResults(ctx);
  const tabs = tabBar(ctx), entry = kept || (S.result ? newestEntry() : null);
  if (R) inner.body.setAttribute('data-results-root', 'on'); else inner.body.setAttribute('data-results-root', 'off');
  if (tabs) { inner.body.id = 'results-panel'; inner.body.setAttribute('role', 'tabpanel'); inner.body.setAttribute('aria-labelledby', tabId(activeId())); }
  const made = entry ? madeWithBlock(ctx, entry) : null;
  void made;                                                            // the "Made with" lines are not shown on the page any more (owner request 2026-11-09); the printed report still has its line
  return { ...inner, head: [tabs].filter(Boolean), isResults: !!R, partial: !!R && isPartial(R) };
}
