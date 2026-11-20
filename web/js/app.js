import { h, mount, scroller, scrolled } from './dom.js';
import { icon, hydrateIcons } from './icons.js';
import { S, initialEngine, defaultModel } from './state.js';
import { api, MOCK } from './api.js';
import { describeError } from './errors.js';
import { announce, toast, clearToast, confirmDialog, openHelp, callout } from './ui.js';
import { STEP_META, ORDER, SECTIONS, runDemo, viewSetup, viewUpload, viewTimeframe, viewVolume, viewEngine, viewContext, viewFocus, viewReview, viewRunning, summaries, SETUP_KEYS, choicesSig } from './steps.js';
import { adoptResult, refreshPrintLine, exportCurrent, hasShownResult } from './results.js';
import { viewResultsStep, saveShown, restoreShown, paintTabs } from './nav_results.js';
import { stepMark, setupLines, paintRun, confirmReplace, NO_CHAT } from './nav_run.js';
import { layerPopstate, setLayerSteps } from './review_kit.js';
import { setAbout } from './about_store.js';
import { empathyRefresh } from './empathy_hook.js';
import { liveRun, shownKept } from './kept.js';
import { isPartial } from './live.js';
import { initChat, openChat, refreshChat as chatStage } from './chat.js';
import { viewHome, viewWorkplace, hasSetup, openEdit, deleteSetup, noteRun } from './home.js';
import { viewEscalation } from './escalation.js';
import { viewEmpathy } from './empathy_page.js';
import { viewSafety } from './safety_page.js';
import { openDriveSettings } from './drive_settings.js';
import { openLiveSources } from './live_sources.js';
import { viewConflict } from './conflict_page.js';
import { viewPredictions } from './predictions_page.js';
import { loadShowcase, adoptShowcase, isShowcase, showcaseBanner } from './showcase.js';
import { setNav } from './related.js';
import { viewPatterns, viewPattern } from './patterns_page.js';
import { catName } from './categories.js';
import { capture, restore } from './keep.js';
import { initReview } from './review.js';
import { modesOf, defaultMode, settled } from './live.js';
import { idsOf, dropJob, letGoOfAll, letGoOfChat, noteHeld, adoptUpload, onPageHide, takeLeft, cleanStale } from './forget.js';
import { LEAVE_NOTE, DELETE_FAILED_TOAST } from './wording.js';
import { RV } from './review_core.js';
import { keepTracksModelValid } from './settings_core.js';
import { watchHeadings } from './headings.js';

/* ---------- theme (the only thing remembered, and only in this browser) ---------- */
const root = document.documentElement;
function storedTheme() { try { return localStorage.getItem('ptb-theme'); } catch { return null; } }
function effectiveTheme() { return root.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); }
function paintThemeButton() {
  const btn = document.getElementById('btn-theme'), dark = effectiveTheme() === 'dark';
  btn.setAttribute('aria-label', dark ? 'Theme: switch to light mode' : 'Theme: switch to dark mode');          // the visible word "Theme" comes first (audit wave 4, PG-06)
  btn.firstElementChild?.replaceWith(icon(dark ? 'sun' : 'moon'));
}
const t0 = storedTheme();
if (t0 === 'light' || t0 === 'dark') root.dataset.theme = t0;

/* ---------- navigation ---------- */
const view = { cur: null };
const PAGES = ['home', 'workplace', 'escalation', 'empathy', 'conflict', 'predictions', 'safety', 'patterns', 'pattern'];          // pages that are not steps of a new analysis
const ctx = { go, render, swap, runDemo: () => runDemo(ctx), stopAi, sync, updateProgress, refreshOptions, openChat: () => openChat(), useDifferentChat, addChatAgain, repaint, watching, choices: choicesSig, chat: () => chatStage() };

// Every step can be reached at any time once a chat is there (Results too: it shows the progress, the results, or a note that there are none yet). Only the Upload step needs nothing.
// A read of a live source (live_sources.js) becomes the chat and the results of the page, as if a file had been uploaded and run with the word rules. false when the person keeps what is there.
async function adoptLive(x) {
  if (S.running) { toast('A run is going on. Wait for it, or stop it, first.'); return false; }
  if (!(await confirmReplace())) return false;
  await letGoOfChat();
  adoptUpload(x.upload_id);
  S.upload = { upload_id: x.upload_id, filename: `Live: ${x.label || 'source'}`, format: 'live', messages: x.messages, participants: x.participants || [], ignored_lines: 0, contact_only: 0, pasted_blocks: 0, repeated_messages: 0, first_at: null, last_at: null, has_times: true, preview: [], warnings: [] };
  S.lost = false; S.timeframe = { mode: 'all', days: 30, from: '', to: '' }; S.volume = { mode: 'all', n: 50 };
  S.result = x.result; S.jobId = x.job_id; S.running = false; S.job = null; S.partialNote = null; S.finishedAt = Date.now();
  S.run = { engine: 'rules', tracksModel: null };
  ['upload', 'review', 'results'].forEach((k) => S.visited.add(k));
  noteHeld(); go('results');
  return true;
}
function reachable() { return true; }          // every step can be opened at any time, with or without a chat
// Is the person looking at the run: on the Review step (it shows the progress) or on Results with the newest result. Only then does an arrival draw anything on the main part of the page.
function watching() { return S.step === 'review' || (S.step === 'results' && !S.view); }

// focus: false on the very first draw of the page (boot). The page title (h1) takes the focus when the person moves to another step, but not at the start: the first Tab must reach "Skip to content".
// Nothing asks and nothing stops: a run that is going on goes on while any other step is shown (it is only stopped by its own Stop button, or when the person goes to another website).
function go(id, { push = true, focus = true } = {}) {
  const asked = id, section = SECTIONS.includes(id) ? id : null;
  if (section) { id = 'upload'; S.setupTab = section; }                                           // Time frame and Volume are cards of the Upload page
  if (!PAGES.includes(id) && (!ORDER.includes(id) || !reachable(id))) id = 'upload';
  const inPatterns = (x) => x === 'patterns' || x === 'pattern';
  // A bar with one click back appears only on the Results page the person reached from Pre-toxic Patterns (a bar of the pattern map, a link); on every other page there is none. The menu item Pre-toxic Patterns returns to the page that was left.
  if (inPatterns(S.step) && id === 'results') S.back = { id: S.step, cat: S.step === 'pattern' ? S.askedCat || null : null };
  else if (id !== 'results') S.back = null;
  if (inPatterns(id)) S.lastPatterns = id;
  if (S.relatedBack && id !== S.relatedBack) S.relatedBack = '';        // the way back to the Patterns Map is on the place that was opened from a pattern, and nowhere else
  if (S.step === 'results' && id !== 'results') saveShown();           // the place on the page and the cards that are open come back with the result
  S.visited.add(S.step);
  if (S.upload) S.visited.add('upload');
  if (id === 'results' && !S.view) S.unseen = false;                   // the newest result is looked at now
  if (!PAGES.includes(id) && id !== 'results') S.lastStep = id;
  S.step = id;
  if (push && location.hash !== `#${id}`) history.pushState(null, '', `#${id}`);
  else if (!push && asked !== id && location.hash !== `#${id}`) history.replaceState(null, '', `#${id}`);          // an address that cannot be shown (#results with no results) is not left in the bar
  render();
  chatStage();
  document.title = `${STEP_META[id].label} · Pre-Toxic Behaviour`;
  const main = document.getElementById('main');
  const card = section && S.upload && document.getElementById(`sec-${section}`);
  if (card) card.scrollIntoView({ block: 'start', behavior: 'auto' });
  else if (!(id === 'results' && restoreShown())) scroller().scrollTo({ top: 0, behavior: 'auto' });          // Results: back where the person was (keep.js); every other step starts at the top
  if (focus) (main.querySelector('h1') || main).focus({ preventScroll: true });
  announce(`${STEP_META[id].label}.`);
}

// Stops the AI and keeps the quick results (the ones from word rules). The Stop buttons are the only way to stop a run: no step, no address and no Back button does it.
function stopAi({ quiet = false } = {}) {
  dropJob(idsOf().job);
  S.running = false; S.job = null; S.jobId = null; noteHeld();    // the server forgets a stopped job
  clearToast();                                                    // "Quick results are ready. The AI is still reading" is not true any more
  if (S.result) { S.result = settled(S.result); S.partialNote = { kind: 'stopped' }; S.finishedAt = Date.now(); }          // the note "the AI is still reading" must not stay
  empathyRefresh(shownKept() ? shownKept().result : S.result, false);          // the window belongs to the result that is shown (an earlier one may be)
  if (quiet) return;
  announce(S.result ? 'The AI was stopped. You keep the quick results.' : 'The AI was stopped.');
  swap();
}
// The page comes Back from another site, and the AI had been stopped when it left: no polling of a run that is gone, no error screen. The page says so (LEAVE_NOTE) and the person can run it again.
// With quick results on screen they stay, with the note at the top; without them the Review step shows the note.
function cameBack() {
  if (!takeLeft()) return;
  announce(LEAVE_NOTE);
  if (S.result) { S.result = settled(S.result); S.partialNote = { kind: 'left' }; swap(); }
  else { S.leftNote = true; repaint(); chatStage(); }
  const main = document.getElementById('main');
  if (!main.contains(document.activeElement)) (main.querySelector('h1') || main).focus({ preventScroll: true });          // the button that had the focus (Stop) is gone
}
// Draws what a run changed. The main part is drawn again only when the person is looking at the run (the Review step, or Results with the newest result); anywhere else the steps, "Your setup" and the tabs are
// updated and nothing moves. Returns true when the main part was drawn.
function repaint() {
  if (watching()) { render(); chatStage(); return true; }
  if (['home', 'escalation', 'empathy', 'conflict', 'predictions', 'safety', 'patterns', 'pattern'].includes(S.step)) { render(); chatStage(); return true; }          // Home shows the analysis of this visit: it draws it when it arrives
  renderStepper(); renderSetup(); paintAreas(); paintHeader(); paintTabs(ctx); noteHeld(); chatStage();
  return false;
}
// Draws the page again with new results, and keeps what the person was doing: scroll place, open cards, focus. Only when the results are on screen (see repaint).
function swap({ idMap } = {}) {
  adoptResult(S.result);
  noteRun();                                                              // Home keeps this visit's result under the organization that was active (memory only)
  empathyRefresh(shownKept() ? shownKept().result : S.result, !shownKept() && liveRun() && isPartial(S.result));
  if (S.step === 'results' && S.view && !S.running) { saveShown(); render(); restoreShown(); chatStage(); return; }          // the run is over while an earlier result is looked at: it stays on screen, and is now a result like any other (kept.js, resolveView)
  if (S.step !== 'results' || S.view) { repaint(); return; }
  const snap = capture(document.getElementById('main'));
  S.still = true;
  try { render(); } finally { S.still = false; }
  restore(snap, { idMap });
  chatStage();
}

/* ---------- stepper ---------- */
function renderStepper() {
  const cur = S.step;
  const items = [];
  ORDER.forEach((id, i) => {
    if (id === 'results') return;                                          // Results is an item of the menu of its own, not one of the steps of a new analysis
    const state = id === cur ? 'current' : (S.visited.has(id) && !!S.upload ? 'done' : 'todo');
    const ok = reachable(id), mark = stepMark(id);
    // A step that cannot be reached is not "disabled" (that would take it out of the Tab order and give no reason): it says why, and a click does nothing.
    items.push(h('li', { class: 'step', 'data-state': state, 'data-id': id },
      h('button', { class: 'step-btn', type: 'button', 'aria-disabled': ok ? null : 'true', title: ok ? null : NO_CHAT, 'aria-current': id === cur ? 'step' : null,
        on: { click: () => { if (ok && (id !== cur || S.running)) go(id); } } },
      h('span', { class: 'step-num' }, state === 'done' && !(mark && mark.kind === 'run') ? icon('check') : id === 'results' ? icon('eye') : String(i + 1), mark ? mark.node : null),                       // (a step that is reading is not "done")
      h('span', { class: 'step-label' }, STEP_META[id].label, state === 'done' ? h('span', { class: 'sr-only' }, mark && mark.kind === 'run' ? ' (reading)' : ' (done)') : null, ok ? null : h('span', { class: 'sr-only' }, ` (${NO_CHAT})`)))));
  });
  const ol = document.getElementById('stepper');
  mount(ol, items);
  const curEl = ol.querySelector('[data-state="current"]');
  if (curEl && ol.scrollWidth > ol.clientWidth) ol.scrollLeft = curEl.offsetLeft - ol.clientWidth / 2 + curEl.offsetWidth / 2;
}

/* ---------- setup panel ---------- */
const narrowMq = matchMedia('(max-width: 859px)');
const isNarrow = () => narrowMq.matches || document.body.classList.contains('chat-docked');
function renderSetup() {
  const sm = S.upload ? summaries() : {};
  const rows = SETUP_KEYS.map((k) => {
    const s = sm[k], ok = reachable(k);
    return h('button', { class: 'setup-row', 'data-id': k, type: 'button', 'aria-disabled': ok ? null : 'true', title: ok ? null : NO_CHAT, 'aria-label': ok ? `Edit ${STEP_META[k].label}` : `${STEP_META[k].label}. ${NO_CHAT}`, on: { click: () => { if (ok) go(k); } } },
      h('span', { class: 'ico' }, icon(STEP_META[k].icon)),
      h('span', null, h('span', { class: 'k' }, STEP_META[k].label), h('span', { class: `v ${s ? '' : 'unset'}` }, s ? s.v : 'Not set yet'),
        k === 'sensitivity' && s && /Level (\d)/.test(s.v) ? h('span', { class: 'mini-meter', 'aria-hidden': 'true' }, [1, 2, 3, 4].map((n) => h('i', { class: n <= Number(/Level (\d)/.exec(s.v)[1]) ? 'on' : '' }))) : null),
      ok && s ? h('span', { class: 'edit', 'aria-hidden': 'true' }, icon('edit')) : null);
  });
  const collapsed = isNarrow() && !S.setupOpen;
  mount(document.getElementById('setup'), h('div', { class: 'setup-card', 'data-collapsed': String(collapsed) },
    h('div', { class: 'setup-head' }, h('h2', null, 'Your setup'),
      h('span', { class: 'setup-dots', 'aria-hidden': 'true' }, SETUP_KEYS.map((k) => h('i', { 'data-id': k, class: sm[k] ? 'on' : '' }))),
      h('button', { class: 'btn btn-ghost btn-sm setup-toggle', type: 'button', 'aria-expanded': String(!collapsed), 'aria-controls': 'setup-body',
        on: { click: () => { S.setupOpen = !S.setupOpen; renderSetup(); } } }, collapsed ? 'Show' : 'Hide')),
    setupLines(ctx, choicesSig()),                                       // the first lines: the run that is going on, new results, choices that changed
    h('div', { class: 'setup-body', id: 'setup-body' }, rows)));
}

/* ---------- main panel ---------- */
function panelShell(meta, bodyNode, foot, eyebrow, headExtra) {
  return h('section', { class: `panel${S.still ? ' still' : ''}`, 'aria-labelledby': 'step-title' },
    h('div', { class: `panel-head${meta.hidden ? ' sr-only' : ''}` }, h('p', { class: 'eyebrow' }, eyebrow), h('h1', { id: 'step-title', tabindex: '-1' }, meta.title), meta.lead ? h('p', { class: 'lead' }, meta.lead) : null, ...(headExtra || [])),
    h('div', { class: 'panel-body' }, bodyNode), foot || null);
}
// These three steps work on the messages of the chat, so with no chat they say so and point to Upload; the other steps need no chat.
function needsChat(id) {
  const root = h('div', { 'data-needs-chat': '' },
    h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => go('upload') } }, icon('upload'), 'Upload file'));          // no box and no words: only the button that leads to the Upload step (owner request 2026-11-09)
  return { body: root, hideFoot: true };
}
function viewFor(id) {
  if (id === 'home') return viewHome(ctx);
  if (id === 'workplace') return viewWorkplace(ctx);
  if (id === 'escalation') return viewEscalation(ctx);
  if (id === 'empathy') return viewEmpathy(ctx);
  if (id === 'conflict') return viewConflict(ctx);
  if (id === 'predictions') return viewPredictions(ctx);
  if (id === 'safety') return viewSafety(ctx);
  if (id === 'patterns') return viewPatterns(ctx);
  if (id === 'pattern') return viewPattern(ctx);
  if (!S.upload && ['review'].includes(id)) return needsChat(id);
  switch (id) {
    case 'upload': return viewSetup(ctx);
    case 'engine': return viewEngine(ctx);
    case 'context': return viewContext(ctx);
    case 'focus': return viewFocus(ctx);
    case 'review': return S.running ? viewRunning(ctx, 'Check and run') : viewReview(ctx);          // a run that is going on (or has failed) is shown here: no Run button, so Run cannot be pressed twice
    case 'results': return viewResultsStep(ctx);
    default: return viewSetup(ctx);
  }
}
// After the person leaves Pre-toxic Patterns (by a bar of the pattern map, by the menu, by any link) a bar at the top of the page leads back, in one click, to the place they left: the page of the box, or the boxes.
function backBar(id) {
  const b = S.back;
  if (!b || id !== 'results') return null;
  const name = b.id === 'pattern' && b.cat ? `: ${catName(b.cat)}` : '';
  return h('div', { class: 'back-bar no-print' },
    h('button', { class: 'btn back-btn', type: 'button', 'data-back-patterns': '', 'aria-label': `Back to Pre-toxic Patterns${name}`, on: { click: () => go(b.id) } }, icon('arrow-left'), `Back to Pre-toxic Patterns${name}`),
    h('button', { class: 'btn btn-ghost btn-icon', type: 'button', 'aria-label': 'Close this bar', title: 'Close this bar', on: { click: (e) => { S.back = null; e.currentTarget.closest('.back-bar')?.remove(); } } }, icon('x')));
}
let nextBtn, nextNote;
function renderMain() {
  const main = document.getElementById('main');
  const id = S.step;
  document.documentElement.classList.remove('has-live');
  if (!S.options) return;
  const v = viewFor(id); view.cur = v;
  if (!S.result && !shownKept()) setAbout([], []);                       // with no result on the page, About has nothing to say about one
  const meta = { ...STEP_META[id], ...(v.meta || {}), ...(v.title ? { title: v.title } : {}), ...(v.lead ? { lead: v.lead } : {}) };
  let foot = null;
  if (!v.hideFoot) {
    const i = ORDER.indexOf(id);
    nextBtn = h('button', { class: 'btn btn-primary', type: 'button', on: { click: onNext } }, v.nextLabel || 'Next', icon(v.nextIcon || 'arrow-right'));
    nextNote = h('span', { class: 'foot-note', role: 'status' });
    foot = h('div', { class: 'panel-foot' },
      i > 0 ? h('button', { class: 'btn', type: 'button', on: { click: () => go(ORDER[i - 1]) } }, icon('arrow-left'), 'Back') : h('span'),
      nextNote, nextBtn);
  }
  const eyebrow = v.eyebrow || (id === 'results' ? 'Results' : `Step ${ORDER.indexOf(id) + 1} of ${ORDER.length - 1}`);
  document.documentElement.dataset.step = id;
  const demoBar = isShowcase(S.result) && !shownKept() && (id === 'results' || PAGES.includes(id)) && id !== 'workplace' ? showcaseBanner(ctx) : null;          // the demo says it is the demo
  mount(main, backBar(id), demoBar, panelShell(meta, v.body, foot, eyebrow, v.head));
  syncNext();
}
// Next is switched off only where there is nothing to go on with: the Upload step with no chat, and Run on the Review step (it keeps its checks). On every other step Next stays on, and a problem is shown as a plain note beside it.
const HARD_GATE = new Set(['upload', 'review']);
function onNext() {
  const v = view.cur, r = v.canNext();
  if (!r.ok && !r.soft && HARD_GATE.has(S.step)) { nextNote.textContent = r.reason; return; }
  if (v.onNext) { v.onNext(); return; }
  go(ORDER[ORDER.indexOf(S.step) + 1]);
}
function syncNext() {
  const v = view.cur;
  if (!v?.canNext || !nextBtn) return;
  const r = v.canNext();
  nextBtn.disabled = !r.ok && !r.soft && HARD_GATE.has(S.step);
  nextNote.textContent = r.ok ? '' : r.reason;
}
function sync() { syncNext(); renderSetup(); renderStepper(); paintAreas(); paintHeader(); paintTabs(ctx); noteHeld(); document.dispatchEvent(new Event('ptb:engine')); }
// The run moved on: the page of the run (when it is shown) and the marks on the steps and in "Your setup" change where they stand.
function updateProgress() {
  if (S.running && view.cur?.redraw) view.cur.redraw();
  paintRun(() => { renderStepper(); paintAreas(); renderSetup(); }, choicesSig());
}
function paintHeader() { document.getElementById('btn-delete').disabled = !S.upload; const none = !hasShownResult(); document.getElementById('btn-download').disabled = none; document.getElementById('btn-print').disabled = none; }
// The areas of the app (Home, New analysis, Results, Review): the row under the header. New analysis is every step before Results.
const areaOf = (step) => (step === 'pattern' ? 'patterns' : PAGES.includes(step) ? step : step === 'results' ? 'results' : 'new');
function paintAreas() {
  const cur = areaOf(S.step), teach = document.getElementById('btn-teach');
  document.documentElement.dataset.area = cur;                              // the steps of a new analysis are shown under "New analysis" only while that is the area
  document.querySelectorAll('.area-bar [data-area]').forEach((b) => {
    if (b.dataset.area === 'review') b.hidden = !teach || teach.hidden;
    if (b.dataset.area === cur) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
    if (b.dataset.area === 'results') { b.querySelector('.step-mark')?.remove(); const m = stepMark('results'); if (m) b.append(m.node); }          // the dot for new results is on Results in the menu
  });
}
// Under 1180 px the menu is a drawer: the three strips in the header open it, a choice, the dark part or Escape close it.
function wireMenu() {
  const btn = document.getElementById('btn-menu'), nav = document.getElementById('side-menu'), scrim = document.getElementById('menu-scrim');
  if (!btn || !nav || !scrim) return;
  const set = (on) => { document.documentElement.toggleAttribute('data-menu-open', on); btn.setAttribute('aria-expanded', String(on)); scrim.hidden = !on; };
  btn.addEventListener('click', () => set(!document.documentElement.hasAttribute('data-menu-open')));
  scrim.addEventListener('click', () => set(false));
  nav.addEventListener('click', (e) => { if (e.target.closest('[data-area], .step-btn')) set(false); });
  document.getElementById('settings-dock')?.addEventListener('click', (e) => { if (e.target.closest('#btn-help, .settings-menu button')) set(false); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && document.documentElement.hasAttribute('data-menu-open')) { set(false); btn.focus(); } });
}
function wireAreas() {
  document.querySelectorAll('.area-bar [data-area]').forEach((b) => b.addEventListener('click', () => {
    const a = b.dataset.area;
    if (a === 'patterns' && S.lastPatterns && S.result) go(S.lastPatterns);          // the menu leads back to the page of Pre-toxic Patterns that was left, not always to the boxes
    else if (PAGES.includes(a)) go(a);
    else if (a === 'results') go('results');
    else if (a === 'review') document.getElementById('btn-teach')?.click();
    else go(PAGES.includes(S.step) || S.step === 'results' ? (S.lastStep || 'upload') : S.step);
  }));
}
function render() { adoptShowcase(); renderStepper(); renderSetup(); renderMain(); paintHeader(); paintAreas(); noteHeld(); }

async function refreshOptions() {
  try { S.options = await api.options(); } catch (e) { toast(describeError(e).title); }
  // keep the engine choice valid
  const eng = S.options.engines.find((x) => x.key === S.engine.key);
  if (!eng) S.engine = initialEngine(S.options);
  else {
    if (S.engine.key !== 'rules' && !(eng.models || []).some((m) => m.id === S.engine.model)) S.engine.model = defaultModel(eng);
    if (modesOf(eng).length && !modesOf(eng).some((m) => m.key === S.engine.mode)) S.engine.mode = defaultMode(eng);
  }
  keepTracksModelValid();                                    // a model that the engine no longer offers for the tracks goes back to the suggestion
}

/* ---------- the app: a service worker and the Install button ---------- */
// PTB can be installed as an app on this computer (a window of its own, no address bar). The service worker only says so when PTB is not running (sw.js); it keeps nothing of the chat.
// A round arrow above the Ask Felixa button that takes you back to the top of the page. It shows after you have scrolled down a screen or so. The page scrolls in the window or, on a wide window, in #main (dom.js).
function wireToTop() {
  const btn = h('button', { class: 'to-top no-print', type: 'button', id: 'to-top', 'aria-label': 'Back to the top', title: 'Back to the top', hidden: true,
    on: { click: () => { const calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches; scroller().scrollTo({ top: 0, behavior: calm ? 'instant' : 'smooth' }); const t = document.querySelector('main h1'); if (t) { t.setAttribute('tabindex', '-1'); t.focus({ preventScroll: true }); } } } }, icon('arrow-up'));
  document.body.append(btn);
  const sync = () => { btn.hidden = scrolled() < 400; };
  window.addEventListener('scroll', sync, { passive: true });
  const main = document.getElementById('main'); if (main) main.addEventListener('scroll', sync, { passive: true });
  window.addEventListener('resize', sync); window.addEventListener('hashchange', () => setTimeout(sync, 50));
  sync();
}
function wirePwa() {
  const local = ['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname);
  if ('serviceWorker' in navigator && (location.protocol === 'https:' || local)) navigator.serviceWorker.register('sw.js', { scope: './' }).catch(() => { /* not installable here: the page works all the same */ });
  const btn = document.getElementById('btn-install');
  let offer = null;
  addEventListener('beforeinstallprompt', (e) => { e.preventDefault(); offer = e; if (btn) btn.hidden = false; });
  btn?.addEventListener('click', async () => { if (!offer) return; try { offer.prompt(); await offer.userChoice; } catch { /* closed */ } offer = null; btn.hidden = true; });
  addEventListener('appinstalled', () => { offer = null; if (btn) btn.hidden = true; announce('PTB is installed as an app.'); });
}

/* ---------- header actions ---------- */
// Delete my upload and Start over: the page forgets everything, and the server lets go of the upload AND of the run (a run that goes on is stopped, a finished one is deleted).
async function forgetUpload(reason) {
  const answered = letGoOfAll();                                 // the page is clean at once; the server answers a moment later
  refreshChat();
  go('upload');
  toast((await answered) ? reason : DELETE_FAILED_TOAST);       // "deleted" only when the server said it let go; a refusal, no answer or no reply is "could not delete" (forget.js keeps the ids and tries again)
}
// "Use a different chat": the chat, its results and the talk about them go, on the server too. The setup stays.
// It asks first when there is something to lose (a run, results, earlier results). Returns true when the chat was let go of (false: the person said no), so the Upload step can draw itself again.
async function useDifferentChat() {
  if (!(await confirmReplace())) return false;
  const answered = letGoOfChat();
  chatStage();
  ctx.sync();
  answered.then((ok) => { if (!ok) toast(DELETE_FAILED_TOAST); });
  return true;
}
// The upload is gone behind the page (it was deleted, it timed out, or PTB started again): the page forgets it too and asks for the chat again.
async function addChatAgain() {
  if (!(await confirmReplace())) return;
  letGoOfChat();
  chatStage();
  go('upload');
}
function refreshChat() { document.dispatchEvent(new CustomEvent('ptb:reset')); }
// The logo is a link to "./". A plain click used to reload the page, and a reload deletes the chat and the results without a word (the page lets go of them when it goes away). Now a plain click goes to the Upload step and loses nothing:
// the chat, the setup and the results stay, and "Results" in the steps leads back. A click with a key held (a new tab or window) is left to the browser. The Upload step is not drawn again when it is already there
// (it may hold text that was typed and not sent, or pictures that are being checked). A run that is going on goes on: the logo, like every other way out, stops nothing and asks nothing.
function onLogo(e) {
  if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  if (S.step === 'upload') {
    scroller().scrollTo({ top: 0, behavior: 'auto' });
    const main = document.getElementById('main');
    (main.querySelector('h1') || main).focus({ preventScroll: true });
    announce(`${STEP_META.upload.label}.`);
    return;
  }
  go('upload');
}
// What the dialogs promise must be true: reviews the person chose to keep are not part of the chat, so they are named.
const keptReviews = () => (RV.status && RV.status.count > 0 ? ' Reviews you chose to keep stay on this computer.' : '') + (RV.status && RV.status.exports > 0 ? ' Teaching files you made stay on this computer too.' : '');
// Settings: one round button at the bottom left. Its menu holds "Review and teaching" and "How to read this" (the buttons keep their ids).
function wireSettings() {
  const btn = document.getElementById('btn-settings'), menu = document.getElementById('settings-menu'), dock = document.getElementById('settings-dock');
  const close = (back) => { menu.hidden = true; btn.setAttribute('aria-expanded', 'false'); if (back) btn.focus(); };
  const paintOrg = () => { const d = document.getElementById('btn-org-delete'); if (d) d.hidden = !hasSetup(); };
  btn.addEventListener('click', () => { paintOrg(); const open = menu.hidden; menu.hidden = !open; btn.setAttribute('aria-expanded', String(open)); if (open) menu.querySelector('button:not([hidden])')?.focus(); });
  menu.addEventListener('click', (e) => { if (e.target.closest('button')) close(false); });
  dock.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !menu.hidden) { e.stopPropagation(); close(true); } });
  document.addEventListener('pointerdown', (e) => { if (!menu.hidden && !dock.contains(e.target)) close(false); }, true);
}
function wireOrgSettings() {
  document.getElementById('btn-live')?.addEventListener('click', () => openLiveSources(document.getElementById('btn-settings'), adoptLive));
  document.getElementById('btn-drive')?.addEventListener('click', (e) => openDriveSettings(document.getElementById('btn-settings'), () => { if (S.step === 'workplace') render(); }, (id) => go(id)));
  document.getElementById('btn-org-edit')?.addEventListener('click', () => { openEdit(); go('workplace'); });
  document.getElementById('btn-org-delete')?.addEventListener('click', async () => {
    if (await confirmDialog({ title: 'Delete this organization?', text: 'The active organization kept in this browser is deleted. Your chats and results are not touched.', confirm: 'Delete', danger: true })) { deleteSetup(); go('workplace'); announce('The organization was deleted.'); }
  });
}
function wireHeader() {
  wireAreas(); wireMenu();
  // "Skip to content" moves the focus to the main part and nothing else. It must not put #main in the address: the page takes the address for a step, does not know #main, and would show the Upload step.
  document.querySelector('.skip')?.addEventListener('click', (e) => { e.preventDefault(); document.getElementById('main').focus(); });
  wireSettings(); wireOrgSettings(); wirePwa(); wireToTop();
  document.getElementById('btn-download').addEventListener('click', () => exportCurrent());
  document.getElementById('btn-print').addEventListener('click', () => window.print());
  document.getElementById('btn-help').addEventListener('click', (e) => openHelp(matchMedia('(max-width: 1179px)').matches ? document.getElementById('btn-menu') : e.currentTarget));          // on a narrow page About sits in the drawer, which closes: the focus comes back to the three strips
  document.querySelector('a.brand')?.addEventListener('click', onLogo);
  document.getElementById('btn-theme').addEventListener('click', () => {
    const next = effectiveTheme() === 'dark' ? 'light' : 'dark';
    root.dataset.theme = next;
    try { localStorage.setItem('ptb-theme', next); } catch { /* not remembered, still works */ }
    paintThemeButton();
  });
  document.getElementById('btn-delete').addEventListener('click', async () => {
    if (!S.upload) return;
    if (await confirmDialog({ title: 'Delete my upload?', text: `The chat and any results are deleted right away. You would need to add the chat again.${keptReviews()}`, confirm: 'Delete', danger: true })) forgetUpload('Your upload was deleted.');
  });
  document.getElementById('btn-restart').addEventListener('click', async () => {
    if (!S.upload && !S.result) { go('upload'); return; }
    if (await confirmDialog({ title: 'Start over?', text: `Your choices, the upload and any results are forgotten.${keptReviews()}`, confirm: 'Start over' })) forgetUpload('Started over.');
  });
  matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', paintThemeButton);
  // The page really goes away (a reload, the tab closes): the server lets go of the run and the upload now, and a run that is going on stops. A page that only goes into the back/forward cache keeps them.
  addEventListener('pagehide', onPageHide);
  // Back to a page that was put aside (the person went to another site and came Back): the results and the upload are still there, but a run that was going on was stopped when the page left (forget.js).
  addEventListener('pageshow', (e) => { if (e.persisted) cameBack(); });
  // A file dropped beside the drop box would open in this tab and take the page away, and with it the chat and the results (the server lets go of them now). It is ignored instead.
  for (const ev of ['dragover', 'drop']) addEventListener(ev, (e) => { if (e.dataTransfer && [...(e.dataTransfer.types || [])].includes('Files')) e.preventDefault(); });
  narrowMq.addEventListener?.('change', renderSetup);
  addEventListener('popstate', () => { if (layerPopstate()) return; go(location.hash.slice(1) || 'upload', { push: false }); });          // the Back of a full-screen layer (Review) closes the layer and moves nothing else
  // print: open every evidence list, then restore
  let was = [];
  addEventListener('beforeprint', () => { refreshPrintLine(); was = [...document.querySelectorAll('details.evidence, details.ans-more')].map((d) => [d, d.open]); was.forEach(([d]) => { d.open = true; }); });
  addEventListener('afterprint', () => { was.forEach(([d, o]) => { d.open = o; }); });
}

/* ---------- boot ---------- */
async function boot() {
  hydrateIcons();
  paintThemeButton();
  wireHeader();
  if (MOCK) document.querySelector('.topbar-in .brand').after(h('span', { class: 'badge' }, 'Mock mode'));
  const main = document.getElementById('main');
  watchHeadings(main);                                // a note title right under the page title becomes an h2, so the headings never skip a level
  const left = await cleanStale();                    // ids an earlier page of this tab left behind (it died without saying goodbye): the server lets go of them, quietly
  try {
    S.options = await api.options();
  } catch (e) {
    const d = describeError(e);
    renderStepper(); renderSetup();
    mount(main, h('section', { class: 'panel' }, h('div', { class: 'panel-body' }, callout('error', d.title, h('p', null, d.text)),
      h('div', null, h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => location.reload() } }, icon('refresh'), 'Try again')))));
    return;
  }
  S.engine = initialEngine(S.options);
  setNav({ go, repaint });
  await loadShowcase();                                                       // the demo result is ready before the first page is drawn
  initChat({ onDock: renderSetup, onApply: () => { render(); }, onForgot: () => { if (S.step === 'results') render(); else { renderStepper(); renderSetup(); } } });          // onForgot: the server let go of an earlier result, so its tab is gone
  initReview({ onReady: () => { if (S.result && S.step === 'results' && !S.view) swap(); } });                 // review controls appear when the server says review is on
  setLayerSteps({ list: ORDER.map((id) => ({ id, label: STEP_META[id].label })), go: (id) => go(id), ok: reachable });          // the row of steps in the header of the full-screen layers (Review): the steps of the page lie behind them
  const want = location.hash.slice(1);
  const q = new URLSearchParams(location.search).get('home'), landing = want === 'home' || (!want && q !== '0' && (!MOCK || q === '1'));          // the front page is Home; the fake backend of the page checks starts on Upload unless it is asked for Home (?home=1)
  S.lost = left || (ORDER.includes(want) && want !== 'upload' && !S.upload);        // a reload keeps neither the chat nor the results: the Upload step says so once
  if (['workplace', 'escalation', 'empathy', 'conflict', 'predictions', 'safety', 'patterns', 'pattern'].includes(want)) { go(want, { push: false, focus: false }); return; }
  if (landing) { history.replaceState(null, '', '#home'); go('home', { push: false, focus: false }); return; }
  go(ORDER.includes(want) || SECTIONS.includes(want) ? want : 'upload', { push: false, focus: false });          // go() shows the Upload step for a step that cannot be shown yet, and takes the address out of the bar. No focus on the title at the start (the first Tab reaches "Skip to content")
}
boot();
