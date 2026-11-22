// The Empathy page: the same content as the Empathy window (empathy.js), as a page of its own under Escalation in the menu. Nothing is calculated here: it draws what the window draws, from the same result.
// It describes messages, never people. It quotes only what the window quotes (a few messages of the Empathy row, without the writer). Nothing is kept.
import { h } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { bodyOf, titleOf, rowOf, hasWindow } from './empathy.js';
import { liveRun, shownKept } from './kept.js';
import { isPartial } from './live.js';
import { trackState, tryAgain } from './extras.js';
import { sensitivityBar, levelNow, empathyAt, EMPATHY_SAYS } from './sens.js';

function note(text, ...kids) { return h('div', { class: 'esc-note' }, h('p', null, text), ...kids); }

export function viewEmpathy(ctx) {
  const R = S.result, meta = { title: 'Empathy', lead: '', hidden: false };
  const lead = h('p', { class: 'esc-lead' }, 'How often messages acknowledge a feeling or care for the other side, and how that changes along the chat.');
  if (!R) return { body: h('div', { class: 'esc-page' }, lead, note('There is no analysis in this visit yet. Run a chat with the Empathy track picked to see it here.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('upload') } }, icon('upload'), 'Start an analysis'))), hideFoot: true, eyebrow: 'Results', meta };
  const st = trackState(R, 'empathy', ctx);
  if (st === 'loading') return { body: h('div', { class: 'esc-page' }, lead, note('Reading the chat for empathy with word rules. This takes a moment.')), hideFoot: true, eyebrow: 'Results', meta };
  if (st === 'failed') return { body: h('div', { class: 'esc-page' }, lead, note('The chat could not be read for empathy.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => tryAgain(R, ctx) } }, icon('refresh'), 'Try again'))), hideFoot: true, eyebrow: 'Results', meta };
  const t = rowOf(R);
  if (!hasWindow(t)) return { body: h('div', { class: 'esc-page' }, lead, note('The Empathy track was not picked for this analysis. Pick it on the Focus step and run again.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('focus') } }, icon('target'), 'Pick tracks'))), hideFoot: true, eyebrow: 'Results', meta };
  const live = !shownKept() && liveRun() && isPartial(S.result);
  const lv = empathyAt(t, levelNow());
  return { body: h('div', { class: 'esc-page' }, lead, sensitivityBar((n) => EMPATHY_SAYS[n - 1], () => ctx.repaint()), h('section', { class: 'esc-card emp-page', 'aria-labelledby': 'emp-page-h' }, h('h2', { id: 'emp-page-h' }, titleOf(t)), h('div', { class: 'emp-body' }, ...[].concat(bodyOf(R, lv, live))))), hideFoot: true, eyebrow: 'Results', meta };
}
