// The pages of the menu entry "Pre-toxic Patterns": a page with a box for each question that was asked (the boxes of the Results page, drawn by the same code: asked.js), and the page of one box, with an arrow back.
// A box opens its details on a page of its own (not beside the boxes). It describes messages, never people, and nothing is proven. Nothing is kept.
import { h } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { catName } from './categories.js';
import { answerCard, answerPanel, askedOf, flagsOf } from './asked.js';
import { flagCard, useFocusOf } from './results.js';
import { patternMap, patternDiagrams } from './patterns.js';
import { drawPending } from './diagram.js';
import { sensitivityBar } from './sens.js';
import { levelsFrom, levelOf } from './lens.js';

const meta = { title: 'Pre-toxic Patterns', lead: '', hidden: false };
const note = (text, ...kids) => h('div', { class: 'esc-note' }, h('p', null, text), ...kids);
const bar = (ctx) => sensitivityBar((n) => (levelsFrom(S.options && S.options.sensitivities)[n - 1] || {}).shows || '', () => ctx.repaint());
const lead = () => h('p', { class: 'esc-lead' }, 'One box for each question that was asked about the chat. Pick a box to open its details.');

export function viewPatterns(ctx) {
  const R = S.result;
  if (!R) return { body: h('div', { class: 'esc-page' }, lead(), note('There is no analysis in this visit yet. Run a chat to see its answers here.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('upload') } }, icon('upload'), 'Start an analysis'))), hideFoot: true, eyebrow: 'Results', meta };
  const { V, line } = askedOf(R), list = R.focus ? V.answers : [];
  if (!list.length) return { body: h('div', { class: 'esc-page' }, lead(), note('There are no answers to show for this analysis.', h('button', { class: 'btn', type: 'button', on: { click: () => ctx.go('results') } }, icon('eye'), 'Open results'))), hideFoot: true, eyebrow: 'Results', meta };
  const kit = { get flags() { return V.flags; }, onView: (a) => { S.askedCat = String(a.category_id); ctx.go('pattern'); } };
  return { body: h('div', { class: 'esc-page' }, lead(), bar(ctx), h('p', { class: 'small muted' }, line), 
    h('div', { class: 'pp-grid', 'aria-label': 'Answers' }, list.map((a) => answerCard(a, null, kit)))), hideFoot: true, eyebrow: 'Results', meta };
}

export function viewPattern(ctx) {
  const R = S.result;
  if (!R || !R.focus) return viewPatterns(ctx);
  const { V } = askedOf(R), a = V.answers.find((x) => String(x.category_id) === S.askedCat);
  if (!a) return viewPatterns(ctx);                                       // nothing picked (a reload), or the answer is gone: the boxes
  useFocusOf(R);
  const back = h('button', { class: 'btn pp-back', type: 'button', 'aria-label': 'Back to Pre-toxic Patterns', on: { click: () => ctx.go('patterns') } }, icon('arrow-left'), 'Pre-toxic Patterns');
  const flags = flagsOf(V.flags, a);
  // "Show the flags" does not leave the page: it brings the flags of this question, drawn right here under the details, into view
  const flagsHead = h('h2', { id: 'pp-flags-h' }, `Flags for this question (${flags.length})`);
  const flagsSec = h('section', { class: 'esc-card pp-flags', id: 'pp-flags', tabindex: '-1', 'aria-labelledby': 'pp-flags-h' }, flagsHead,
    h('p', { class: 'hm-sub' }, 'The flags that helped answer this question.'),
    flags.length ? h('div', { class: 'flags' }, flags.map((f) => flagCard(f, 'h3'))) : h('p', { class: 'hm-sub' }, 'No flag fits this question at this level of the meter.'));
  const kit = { get flags() { return V.flags; }, onFlags: () => { flagsSec.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' }); flagsSec.focus({ preventScroll: true }); } };
  // the Patterns Map of this question: the patterns that help answer it, each bar leads to that pattern on the Patterns Map
  const related = V.patterns.filter((p) => (Array.isArray(p.categories) ? p.categories : []).map(String).includes(String(a.category_id)));
  const map = related.length ? patternMap(R, related, (id) => { S.jumpPattern = id; ctx.go('results'); }) : null;
  const mapSec = h('section', { class: 'esc-card pp-map', 'aria-labelledby': 'pp-map-h' }, h('h2', { id: 'pp-map-h' }, 'Patterns Map for this question'),
    map ? [h('p', { class: 'hm-sub' }, 'Where the patterns for this question run along the chat. Pick a bar to open that pattern on the Patterns Map.'), map]
      : h('p', { class: 'hm-sub' }, 'No pattern on the Patterns Map is linked to this question at this level of the meter.'),
    related.length ? h('div', { class: 'pp-pictures' }, related.map((p) => { const d = patternDiagrams(p, 'h4'); return d ? h('article', { class: 'pp-picture', 'data-pattern-id': p.id, 'aria-label': `Pictures of ${p.name}` }, h('h3', null, p.name), d) : null; })) : null,
    h('div', { class: 'pp-map-go' }, h('button', { class: 'btn', type: 'button', 'data-open-map': '', on: { click: () => { S.jumpPattern = related.length ? related[0].id : true; ctx.go('results'); } } }, icon('arrow-right'), 'Open the Patterns Map')));
  requestAnimationFrame(() => drawPending());
  return { body: h('div', { class: 'esc-page pp-detail' }, h('div', { class: 'pp-bar' }, back), bar(ctx), answerPanel(a, kit), flagsSec, mapSec), hideFoot: true, eyebrow: 'Pre-toxic Patterns', meta: { title: catName(a.category_id), lead: '', hidden: true } };
}
