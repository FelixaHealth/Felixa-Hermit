// The boxes of "Pre-toxic Patterns" (one for each question that was asked) and the panel with the details of one of them. Used by the Results page (results.js) and by the pages of the menu (patterns_page.js), so the two never differ.
// The caller says where the flags are (ctx.flags: the flags at the level of the meter), what a click on "View details" does (ctx.onView) and what "See the flags" does (ctx.onFlags). It describes messages, never people.
import { h, nextId, plural, printable } from './dom.js';
import { icon, levelGlyph } from './icons.js';
import { cats, catName, catIcon, resultFocusIds } from './categories.js';
import { S } from './state.js';
import { lensAt, levelOf } from './lens.js';

export const screenOnly = (text) => h('span', { class: 'no-print' }, text);          // a sentence that tells the reader to use a control of the screen: hidden in the printed report
export const pill = (level, name) => h('span', { class: `lvl-pill lv-${level}` }, levelGlyph(level), `${level} ${name || ''}`.trim());

export const STATE = {
  found: { cls: 'found', icon: 'check', label: 'Found in the messages' },
  nothing_reached_threshold: { cls: 'none', icon: 'minus', label: 'Not detected' },
  cannot_assess_yet: { cls: 'cannot', icon: 'info', label: 'Felixa cannot check this yet' },
};
export const STATE_NOTE = {
  nothing_reached_threshold: 'That does not mean nothing is wrong. Messages that are too short or unclear cannot be judged.',
  cannot_assess_yet: 'This is not the same as finding nothing. Felixa does not check for this pattern in this version yet.',
};
export const flagsOf = (flags, a) => (a.flag_keys || []).map((k) => flags.find((f) => f.key === k)).filter(Boolean).sort((x, y) => y.risk.value - x.risk.value);
export function answerCard(a, sel, ctx) {
  const st = STATE[a.state] || STATE.nothing_reached_threshold, hid = nextId('ans'), top = flagsOf(ctx.flags, a)[0], on = sel === String(a.category_id);
  const lvl = a.strongest ? a.strongest.level : 0;
  const conf = top && top.confidence && Number.isFinite(top.confidence.value) ? `${Math.round(top.confidence.value * 100)}%` : '\u2014';
  // every card has the same parts in the same places (icon and name, the question, strength and how sure, the button), found or not
  return h('article', { class: `ans pp-card lv-${lvl} ans-${st.cls}${on ? ' on' : ''}`, 'aria-labelledby': hid, 'data-state': a.state, 'data-cat': String(a.category_id) },
    h('div', { class: 'ans-top' }, h('span', { class: 'pp-ico', 'aria-hidden': 'true' }, icon(catIcon(a.category_id))), h('span', { class: 'ans-cat', id: hid }, catName(a.category_id)), h('span', { class: 'pp-check', 'aria-hidden': 'true', hidden: !on }, icon('check'))),
    h('p', { class: 'pp-q' }, a.question),
    h('div', { class: 'pp-meta' },
      levelGlyph(lvl),
      a.strongest ? h('span', { class: `lvl-pill lv-${lvl}` }, a.strongest.level_name) : h('span', { class: `state-badge ${st.cls}` }, a.state === 'nothing_reached_threshold' && a.lens_note ? 'Not detected at this level' : st.label),          // the meter hides a flag of this question: it was detected, at a higher level
      h('span', { class: 'pp-conf' }, `Sure ${conf}`)),
    h('button', { class: 'btn btn-sm pp-view', type: 'button', 'aria-pressed': String(on), 'aria-label': `View details: ${catName(a.category_id)}`, on: { click: () => ctx.onView(a) } }, 'View details', icon('arrow-right')));
}
export function answerPanel(a, ctx) {
  const st = STATE[a.state] || STATE.nothing_reached_threshold, fl = flagsOf(ctx.flags, a), top = fl[0], keys = fl.map((f) => f.key);
  const qs = [...new Set(fl.map((f) => f.question).filter(Boolean))].slice(0, 4);
  const conf = top && top.confidence && Number.isFinite(top.confidence.value) ? top.confidence : null;
  return h('aside', { class: 'pp-panel', 'aria-label': `Details: ${catName(a.category_id)}` },
    h('div', { class: 'pp-panel-head' }, h('h3', null, h('span', { class: `pp-ico lv-${top ? top.risk.level : 0}`, 'aria-hidden': 'true' }, icon(catIcon(a.category_id))), catName(a.category_id)), h('span', { class: 'pp-selected' }, icon('check'), 'Selected')),
    h('p', { class: 'pp-state' }, h('span', { class: `state-badge ${st.cls}` }, icon(st.icon), a.state === 'nothing_reached_threshold' && a.lens_note ? 'Not detected at this level' : st.label)),
    h('h4', null, 'Summary'),
    h('p', { class: 'ans-sum' }, printable(a.summary)),
    a.lens_note || a.lens_hint ? h('p', { class: 'small muted' }, a.lens_note || '', a.lens_hint ? screenOnly(`${a.lens_note ? ' ' : ''}${a.lens_hint}`) : null) : null,
    STATE_NOTE[a.state] ? h('p', { class: 'small muted' }, STATE_NOTE[a.state]) : null,
    top ? h('div', { class: 'pp-stats' },
      h('div', null, h('span', { class: 'k' }, 'Strength'), pill(top.risk.level, top.risk.level_name)),
      conf ? h('div', { class: 'pp-sure' }, h('span', { class: 'k' }, 'How sure'), h('b', null, `${Math.round(conf.value * 100)}%`), conf.band ? h('span', { class: 'small muted' }, conf.band) : null) : null) : null,
    fl.length ? h('h4', null, 'Key signals') : null,
    fl.length ? h('ul', { class: 'pp-signals' }, fl.slice(0, 3).map((f) => h('li', null, h('b', null, f.behaviour.name), f.what_we_noticed ? h('span', { class: 'small muted' }, ` ${printable(f.what_we_noticed)}`) : null))) : null,
    qs.length ? h('div', { class: 'pp-follow' }, h('h4', null, icon('message'), 'Suggested follow-up questions'), h('ol', null, qs.map((q) => h('li', null, q)))) : null,
    keys.length ? h('button', { class: 'btn btn-sm', type: 'button', 'aria-label': `Show the ${plural(keys.length, 'flag')} for ${catName(a.category_id)}`, on: { click: () => ctx.onFlags(keys) } }, icon('arrow-right'), `Show the ${plural(keys.length, 'flag')}`) : null);          // every answer has one: they say which question they are for
}

// What the boxes show for a result: the ids of the categories that were asked (null = all of them), the result at the level of the meter, and the line that says what the focus was. One place for the Results page and the pages of the menu.
export function focusIdsOf(R) {
  const all = cats().map((c) => String(c.id)); let ids = resultFocusIds(R);
  if (ids && all.length && all.every((x) => ids.includes(x))) ids = null;
  return ids;
}
export function askedOf(R) {
  const ids = focusIdsOf(R), out = (f) => ids && !(f.categories || []).some((c) => ids.includes(String(c))), inFocus = (x) => !ids || ids.includes(String(x.category_id));
  const pick = { flag: (f) => f.in_context !== false && !out(f), pattern: (p) => p.in_focus !== false, hint: inFocus };
  return { ids, V: lensAt(R, levelOf(S.sensitivity), pick), line: ids ? `Your focus: ${ids.map(catName).join(', ')}.` : 'Your focus: all categories.' };
}
