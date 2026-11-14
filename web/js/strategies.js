// The "Hints" of the Insights tab: what was noticed in this chat (computed from the result on the screen), ways to reduce conflict and escalation, and a few specific ways for each of the 12 pre-toxic behaviours.
// The ways are plain habits of communication for people in a chat. They describe messages, never people, and they say nothing about what anyone meant. Nothing here is stored or sent.
import { h, plural } from './dom.js';
import { icon } from './icons.js';
import { catName } from './categories.js';

// One entry for each of the 12 questions of the Focus step, in their order (cat1 to cat12).
export const BEHAVIOUR_STRATEGIES = [
  ['Trust Erosion', 'Making others doubt someone', ['Ask the person who is doubted to give their side, in the same chat, before anyone decides.', 'Ask for the message or the fact behind a doubt. A doubt with nothing behind it can be set aside.', 'Reply to the point that was made, and keep remarks about character out of it.']],
  ['Covert Manipulation', 'Steering what others decide or do, in a hidden way', ['Say plainly what you are being asked to do, and what it would cost you.', 'Ask for the request in one clear sentence, with no guilt and no deadline attached.', 'Take time before you answer. A pause takes the pressure off a quick yes.']],
  ['Social Influence and Persuasion', 'Shaping what others think or do', ['Ask what the evidence is, and who gains if the group agrees.', 'Invite one other view before the group decides.', 'Offer information, not pressure, and leave the choice with each person.']],
  ['Division and Polarization', 'Setting people or groups apart', ['Name what both sides share before you talk about what divides them.', 'Describe the problem, not a camp: say "this plan" rather than "your side".', 'Ask a third person to sum up both views without taking a side.']],
  ['Exclusion and Isolation', 'Leaving someone out or cutting them off', ['Answer a left-out person\'s message, even briefly, so it is not ignored.', 'Add the person back to the thread, and say why they are needed.', 'Bring a side conversation back to the group when it is about the group.']],
  ['Reputation and Credibility', 'Changing how others see someone', ['Talk to the person, not about them. Raise a concern with them first.', 'Correct a false claim with a fact and the message it comes from.', 'Pause before you share something that could change how others see a person.']],
  ['Boundaries and Autonomy', 'Making it hard for someone to say no', ['Treat the first "no" as the answer. Do not ask again in other words.', 'Say your own limit once, in a calm sentence, and keep to it.', 'Offer a smaller option that the person can accept, never a bigger push.']],
  ['Dependency and Attachment', 'Making someone lean too much on one person', ['Encourage the person to ask more than one source for help.', 'Share the work and the know-how, so that no single person is the only way.', 'Notice when every answer goes through one person, and spread them out.']],
  ['Authority and Power', 'Using rank or status to get a way', ['Give the reason behind an order, so that it can be questioned.', 'Invite a view before a decision, even from the least senior person.', 'Keep rank out of the argument. Talk about the task, not the title.']],
  ['Emotional Provocation', 'Stirring up strong feelings', ['Wait before you answer a message meant to upset you, then reply to the point.', 'Name the feeling without blame: "I feel upset by this", not "you always".', 'Move heated topics to a call or a meeting when the chat keeps heating up.']],
  ['Conflict Seeding', 'Starting arguments between other people', ['Check a claim with the person it is about before you pass it on.', 'Do not carry messages between two people. Suggest that they talk directly.', 'Say, calmly and in the open, when two people are being set against each other.']],
  ['Concealment and Accountability Avoidance', 'Hiding or dodging responsibility', ['Ask a clear question and wait for a clear answer: who does what, by when.', 'Write decisions and owners in the chat, so that they can be found later.', 'Own your part first. It makes it easier for others to do the same.']],
];

export const GENERAL_STRATEGIES = [
  ['Pause before you reply', 'A short break stops many arguments before they start.'],
  ['Answer the point, not the person', 'Keep to what was said or done. Leave out labels and "always" and "never".'],
  ['Ask before you assume', 'Ask a question about why a message was written before you decide what it meant.'],
  ['Say one need and one request', 'One calm sentence for what you need, and one for what you ask for.'],
  ['Change the place when it heats up', 'When wording gets sharp, move to a call or a meeting, or take a break and return later.'],
  ['Repair early', 'A short apology or "I hear you" lowers the heat. In PTB these are the green flags.'],
  ['Agree on how the group talks', 'No insults, no shouting, and a reply within a day. Agreeing it early makes it easy to point to later.'],
  ['Keep safety out of the chat', 'If a message threatens someone\'s safety, contact the right help at once instead of answering in the chat.'],
];

const num = (v) => Number(v) || 0;
const catNo = (id) => num(String(id).replace(/\D/g, ''));
const when = (s) => s;

// What the result on the screen shows, in at most six plain sentences. Message numbers only, never people.
export function observationsOf(R, V) {
  const out = [], flags = Array.isArray(V && V.flags) ? V.flags : [];
  if (flags.length) {
    const top = Math.max(...flags.map((f) => num(f.risk && f.risk.level))), name = (flags.find((f) => num(f.risk && f.risk.level) === top) || {}).risk?.level_name;
    out.push(`${plural(flags.length, 'flag')} show at this level of the meter. The strongest has strength ${top}${name ? ` (${name})` : ''}.`);
  }
  const found = ((V && V.answers) || []).filter((a) => a.state === 'found');
  if (found.length) out.push(`The questions with the most to look at: ${found.slice(0, 3).map((a) => catName(a.category_id)).join(', ')}.`);
  const E = R && R.escalation;
  if (E && Array.isArray(E.episodes)) {
    const st = (E.escalation_starts || [])[0], hot = E.episodes.filter((e) => e.stage === 'S3' || e.stage === 'S4'), resolved = E.episodes.filter((e) => e.deescalation && e.deescalation.resolved);
    if (st) out.push(`Escalation started at message ${st.n}${hot.length ? ` and turned into conflict in ${plural(hot.length, 'exchange')}` : ''}.`);
    if (E.toxic && E.toxic.incidents && E.toxic.incidents.length) out.push(`${plural(E.toxic.incidents.length, 'message')} with insults, aggression or hostility came after marked wording.`);
    if (resolved.length) out.push(`${plural(resolved.length, 'exchange')} calmed down and ${resolved.length === 1 ? 'was' : 'were'} resolved, in ${resolved.map((e) => plural(e.deescalation.steps, 'step', 'steps')).join(' and ')}.`);
    else if ((E.green_flags || []).length) out.push('Some messages calmed things down (green flags), but no exchange was fully resolved.');
    else if (st) out.push('No message calmed things down in the exchanges read.');
  }
  const rose = (Array.isArray(R && R.tracks) ? R.tracks : []).filter((t) => t.direction === 'rose' && t.key !== 'empathy' && t.key !== 'moral');
  if (rose.length) out.push(`Along the chat, wording went up in: ${rose.map((t) => t.name).join(', ')}.`);
  return out.slice(0, 6);
}

const list = (items) => h('ul', { class: 'st-list' }, items.map((x) => h('li', null, x)));

export function insightsSection(R, V) {
  const obs = observationsOf(R, V), found = new Set(((V && V.answers) || []).filter((a) => a.state === 'found').map((a) => catNo(a.category_id)));
  const row = (i) => { const [name, about, tips] = BEHAVIOUR_STRATEGIES[i];
    return h('article', { class: `st-card${found.has(i + 1) ? ' found' : ''}`, 'data-cat': String(i + 1) },
      h('h4', null, name, found.has(i + 1) ? h('span', { class: 'st-found' }, 'Found in this chat') : null), h('p', { class: 'hm-sub' }, about), list(tips)); };
  const mine = BEHAVIOUR_STRATEGIES.map((_, i) => i).filter((i) => found.has(i + 1)), rest = BEHAVIOUR_STRATEGIES.map((_, i) => i).filter((i) => !found.has(i + 1));
  return h('section', { class: 'res-block st-block', 'aria-labelledby': 'h-st', 'data-anchor': 'sec:strategies' },
    h('div', { class: 'section-title' }, h('h2', { id: 'h-st', tabindex: '-1' }, 'Hints'), h('p', null, 'What was noticed in this chat, and ways to reduce conflict and escalation.')),
    h('h3', { class: 'st-h' }, 'What we noticed'),
    obs.length ? list(obs) : h('p', { class: 'muted' }, 'Nothing stands out at this level of the meter.'),
    h('h3', { class: 'st-h' }, 'Ways to reduce conflict and escalation'),
    h('ul', { class: 'st-list st-general' }, GENERAL_STRATEGIES.map(([t, d]) => h('li', null, h('b', null, `${t}. `), d))),
    h('h3', { class: 'st-h' }, 'For each pre-toxic behaviour'),
    mine.length ? h('div', { class: 'st-cards' }, mine.map(row)) : h('p', { class: 'muted' }, 'No question found a behaviour at this level of the meter. The ways for every behaviour are below.'),
    h('details', { class: 'st-more' }, h('summary', null, icon('chevron'), mine.length ? 'The other behaviours' : 'All the behaviours'), h('div', { class: 'st-cards' }, rest.map(row))));
}
