// A run that goes on while other steps are shown: what tells the person about it (a mark on the steps, a line in "Your setup"), the question before a new chat replaces results, and why a step cannot be reached.
// Nothing in here moves the page: it only shows. Every mark has words for a screen reader, never colour alone.
import { h } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { confirmDialog } from './ui.js';
import { progressPercent } from './live.js';
import { liveRun, hasResults, choicesChanged, anyUnseen } from './kept.js';

export const NO_CHAT = 'Add a chat first.';                           // why a step cannot be reached before a chat is there

// The question before something replaces the run, the results and the earlier results: a new chat, "Use a different chat", "Add the chat again". It asks only when there is something to lose, and says so in plain words.
// true: go on (nothing to lose, or the person said yes).
export function confirmReplace() {
  if (!hasResults()) return Promise.resolve(true);
  return confirmDialog({ title: 'This replaces your results', text: 'A new chat starts again. The results you have now, and any earlier results of this chat, are forgotten. A run that is going on stops.', confirm: 'Replace them' });
}

/* ---------- the state of the run, in words ---------- */
// kind: 'run' (the AI reads), 'fail' (it could not finish and the error is waiting on the Review step) or 'none'.
export function runState() {
  if (liveRun()) {
    const pct = S.job.progress ? progressPercent(S.job.progress) : null;
    return { kind: 'run', pct, text: pct == null ? 'The AI is starting.' : 'The AI is reading.' };
  }
  if (S.running && S.job && S.job.error) return { kind: 'fail', pct: null, text: 'The AI could not finish.' };
  return { kind: 'none', pct: null, text: '' };
}

/* ---------- a mark on a step of the stepper ---------- */
// Review & run: a spinner then the percent while the AI reads, a "!" when it could not finish. Results: a dot when a result came while the person was elsewhere.
// The mark is inside the number circle, because the labels of the steps are hidden on narrow screens and when Ask Felixa is docked. Its words are its aria-label, which becomes part of the name of the step.
export function stepMark(id) {
  if (id === 'review') {
    const r = runState();
    if (r.kind === 'run') return { kind: 'run', label: r.text, node: h('span', { class: 'step-mark', 'data-kind': 'run', role: 'img', 'aria-label': r.text }, h('span', { class: 'mark-spin', 'aria-hidden': 'true' })) };          // only a spinner at the side: the percent is in the circle of the page "Reading the chat" (owner request 2026-11-09)
    if (r.kind === 'fail') return { kind: 'fail', label: r.text, node: h('span', { class: 'step-mark', 'data-kind': 'fail', role: 'img', 'aria-label': `${r.text} Open this step to try again.` }, '!') };
  }
  if (id === 'results' && anyUnseen()) return { kind: 'new', label: 'New results are ready.', node: h('span', { class: 'step-mark', 'data-kind': 'new', role: 'img', 'aria-label': 'New results are ready.' }) };
  return null;
}

/* ---------- the first lines in "Your setup" ---------- */
// "The AI is reading, 42 percent. Open. Stop." / "New results are ready. Open." / "Your choices changed since this result. Run again."
// sigNow: what the choices are now (steps.js, choicesSig). Not the only place that says it: the steps carry the marks, and the Review step and Results carry their own words.
function linesKey(sigNow) { return `${runState().kind}|${anyUnseen() ? 1 : 0}|${S.result ? 1 : 0}|${choicesChanged(S.madeWith, sigNow) && S.result ? 1 : 0}`; }
export function setupLines(ctx, sigNow) {
  const r = runState(), lines = [];
  const btn = (label, aria, on) => h('button', { class: 'link-btn', type: 'button', 'aria-label': aria, on: { click: on } }, label);
  if (r.kind === 'run') lines.push(h('p', { class: 'setup-run-line', 'data-kind': 'run' }, h('span', { class: 'mark-spin', 'aria-hidden': 'true' }), h('span', { class: 'setup-run-text', 'data-run-text': '' }, r.text), ' ',
    btn('Open', 'Open the run that is going on', () => ctx.go(S.result ? 'results' : 'review')), ' ', btn('Stop', 'Stop the AI', () => ctx.stopAi())));
  else if (r.kind === 'fail') lines.push(h('p', { class: 'setup-run-line', 'data-kind': 'fail' }, icon('alert'), h('span', { class: 'setup-run-text', 'data-run-text': '' }, r.text), ' ', btn('Open', 'Open the Review step', () => ctx.go('review'))));
  if (anyUnseen() && S.result) lines.push(h('p', { class: 'setup-run-line', 'data-kind': 'new' }, icon('eye'), h('span', null, 'New results are ready.'), ' ', btn('Open', 'Open the new results', () => ctx.go('results'))));
  if (S.result && choicesChanged(S.madeWith, sigNow)) lines.push(h('p', { class: 'setup-run-line', 'data-kind': 'changed' }, icon('refresh'), h('span', null, 'Your choices changed since this result.'), ' ', btn('Run again', 'Run again with your new choices', () => ctx.go('review'))));
  if (!lines.length) return null;
  return h('div', { class: 'setup-run no-print', 'data-key': linesKey(sigNow), role: 'group', 'aria-label': 'The run and the results' }, lines);
}

const linesNeeded = (sigNow) => runState().kind !== 'none' || (anyUnseen() && !!S.result) || (!!S.result && choicesChanged(S.madeWith, sigNow));
// The run moved on (a poll): the words and the percent are changed where they stand, so nothing is drawn again and no button loses the focus. When the shape changed (a run began or ended, an error came), `rebuild` draws the steps and the setup.
export function paintRun(rebuild, sigNow) {
  const want = stepMark('review'), have = document.querySelector('#stepper .step[data-id="review"] .step-mark');
  const line = document.querySelector('#setup .setup-run');
  if ((want ? want.kind : '') !== (have ? have.dataset.kind : '') || (line ? line.dataset.key : '') !== (linesNeeded(sigNow) ? linesKey(sigNow) : '')) { rebuild(); return; }
  if (have && want) {
    if (want.kind === 'run') have.replaceChildren(...want.node.childNodes);
    have.setAttribute('aria-label', want.node.getAttribute('aria-label'));
  }
  const t = document.querySelector('#setup .setup-run [data-run-text]'), r = runState();
  if (t && t.textContent !== r.text) t.textContent = r.text;
}
