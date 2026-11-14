// The About section for Conflict: the four kinds, the five levels, the flags, and (folded) what each conflict detector reads. Definitions live here, not on the page.
import { h, mount } from './dom.js';
import { api } from './api.js';
import { KINDS, LADDER } from './conflict_kinds.js';

const dot = (k) => { const i = h('i', { class: 'cf-dot' }); i.style.setProperty('background', KINDS[k].color); return i; };
const MEANS = { pressure: 'Pushing someone to do something, with guilt or by dodging.', attacks: 'Words aimed at a person: insults, mocking, brushing a worry off.', away: 'Going cold, shutting out, putting someone down in a quiet way.', calm: 'Owning it, saying sorry, listening, or starting fresh.' };
const LEVELS = ['Normal talk.', 'Some edge in the wording.', 'Clearly hostile wording.', 'Open conflict.', 'It broke down.'];

export function conflictAbout() {
  const list = h('div', { class: 'small muted' }, 'Loading the list...');
  api.safetyReads().then((d) => {
    const ds = (Array.isArray(d) ? d : (d && d.detectors) || []).filter((x) => x.group === 'conflict');
    mount(list, ...ds.map((x) => h('details', null, h('summary', null, x.name), h('p', null, 'Needs: ' + [].concat(x.needs || []).join('; ')), (x.exclusions || []).length ? h('p', null, 'Does not count: ' + x.exclusions.join('; ')) : null, (x.questions || []).length ? h('p', null, 'Question to ask: ' + x.questions.join(' ')) : null)));
  }).catch(() => mount(list, 'The list could not be loaded.'));
  return h('section', { 'data-about': 'conflict', id: 'about-conflict', tabindex: '-1' },
    h('h3', null, 'Conflict'),
    h('p', null, 'The Conflict page shows what kind of conflict a chat had, how hot it got, and how it calmed down. Each incident is one exchange.'),
    h('ul', { class: 'bul' }, ['pressure', 'attacks', 'away', 'calm'].map((k) => h('li', null, dot(k), h('b', null, ` ${KINDS[k].name}: `), MEANS[k]))),
    h('p', null, h('b', null, 'How hot (the black line): '), LADDER.map((l, i) => `${l}: ${LEVELS[i]}`).join(' ')),
    h('p', null, h('b', null, 'Flags: '), 'Y is where escalation starts. R is where it turns into conflict. G is where it starts to calm down. B is a black flag from High Risk.'),
    h('details', null, h('summary', null, 'What each conflict check reads'), list));
}
