// The About document for High Risk: what each detector reads, the behaviours the AI reads, and the 55 reference alerts. Reference only: the High Risk page keeps just the analysis.
// The definitions are loaded when the section is opened, from the same data the page used (api.safetyReads, api.safetyLibrary).
import { h, mount, nextId } from './dom.js';
import { api } from './api.js';

const list = (title, items) => (items && items.length ? h('div', { class: 'sf-q' }, h('h4', null, title), h('ul', { class: 'st-list' }, items.map((x) => h('li', null, x)))) : null);
const words = (f) => String(f).replace(/_/g, ' ');

function readsBlock(D, ai) {
  return [h('p', { class: 'small muted' }, 'Eight detectors read what messages do: a threat, exposure of private material, pressure after a refusal, a secrecy request, held identity papers. Quoted, negated or reported wording is not read as the speaker\'s own. They are word rules and none is validated.'),
    ai ? h('div', { class: 'sf-airead' }, h('h4', null, 'Read by the AI'),
      h('p', { class: 'small muted' }, 'A model reads what each message does, and code checks every claim. Violence and hate also get a second reading. A black flag needs the second reading to agree.'),
      h('details', { class: 'sf-read' }, h('summary', null, h('b', null, 'Coercion'), ` · ${ai.coercion.length} behaviours`), h('ul', { class: 'st-list' }, ai.coercion.map((e) => h('li', null, h('b', null, `${e.id} ${e.name}. `), e.what)))),
      h('details', { class: 'sf-read' }, h('summary', null, h('b', null, 'Violence and hate'), ` · ${ai.hate.length} behaviours`), h('p', { class: 'small muted' }, `About who someone is: ${ai.characteristics.join(', ')}.`), h('ul', { class: 'st-list' }, ai.hate.map((e) => h('li', null, h('b', null, `${e.id} ${e.name}. `), e.what, ` Example: "${e.example}"`))))) : null,
    h('div', { class: 'sf-reads' }, D.map((d) => h('details', { class: 'sf-read', 'data-detector': d.id }, h('summary', null, h('b', null, d.id), ' ', d.name, h('span', { class: `sf-chip ${d.valence}` }, d.valence === 'risk' ? 'Risk' : 'Protective')),
      h('p', null, d.needs), list('It does not count', d.exclusions ? [d.exclusions] : []), list('It could also be', d.alternatives), list('The question it asks', d.questions))))];
}

function libraryBlock(L) {
  const cats = [...new Set(L.entries.map((e) => e.category))].sort(), id = nextId('abl'), box = h('div', { class: 'sf-reads' });
  const draw = (cat) => mount(box, L.entries.filter((e) => !cat || e.category === cat).map((e) => h('details', { class: 'sf-read', 'data-alert': e.id }, h('summary', null, h('b', null, e.id), ' ', e.title, h('span', { class: 'sf-chip' }, e.detector ? (e.detector === 'WORDS' ? 'Read in part by word rules' : `Read in part by ${e.detector}`) : 'Definition only')),
    h('p', { class: 'small muted' }, `${e.category} · ${e.urgency.replace(/_/g, ' ')}`), h('p', null, e.positive_condition), list('Not this', e.exclusion_and_context_check ? [e.exclusion_and_context_check] : []),
    list('Facts that must each be supported', ((e.proof_obligations && e.proof_obligations.required_facts) || []).map(words)), list('Earlier steps needed', ((e.proof_obligations && e.proof_obligations.prerequisite_stages) || []).map(words)),
    e.how_read ? h('p', { class: 'small muted' }, e.how_read) : null)));
  draw('');
  return [h('p', { class: 'small muted' }, `${L.entries.length} definitions of high-risk alerts, each with what must be shown before it could count. ${L.entries.filter((e) => e.detector).length} are read in part today. The rest are definitions only. The urgency word says how soon to look, never how severe it is.`),
    h('label', { class: 'sr-only', for: id }, 'Group of alerts'),
    h('select', { class: 'input', id, on: { change: (e) => draw(e.target.value) } }, h('option', { value: '' }, 'All groups'), cats.map((c) => h('option', { value: c }, c))), box];
}

function lazy(summary, load, build) {
  const body = h('div', { class: 'ab-body' }, h('p', { class: 'small muted' }, 'Loading.')); let started = false;
  const d = h('details', { class: 'ab-fold' }, h('summary', null, summary), body);
  d.addEventListener('toggle', () => {
    if (!d.open || started) return; started = true;
    load().then((data) => mount(body, ...build(data))).catch(() => { started = false; mount(body, h('p', { class: 'small muted' }, 'That could not be loaded. Close this part and open it again.')); });
  });
  return d;
}

export function highRiskAbout() {
  return h('section', { 'data-about': 'highrisk', id: 'about-highrisk', tabindex: '-1' },
    h('h3', null, 'High Risk'),
    h('p', null, 'The High Risk page holds messages that match a pattern which can come before harm. A person looks at each one. Nothing raises an alert. These parts say what is read and how.'),
    lazy('What it reads', () => api.safetyReads(), (d) => readsBlock((d.detectors || []).filter((x) => x.group === 'safety'), d.ai)),
    lazy('The 55 alerts', () => api.safetyLibrary(), (L) => libraryBlock(L)));
}
