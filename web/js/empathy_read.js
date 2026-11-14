// The content of the Empathy window for a run that the AI read for empathy (the Empathy row carries `reading`, built by server/ptb_app/empathy_read.py; the shape is in the contract of the Empathy rebuild).
// It follows the owner's definition of online empathy: the definition and its three components (what wording shows of them), six signs in the wording (emotional recognition, perspective-taking, emotional validation,
// supportive responses, sensitivity to distress, empathic failures) with the count, the count in every 100 messages, who wrote them and a few of the messages themselves (the person's own words, shown here only),
// the same over time (three charts, each with a text for a screen reader and the numbers as a table), the direction of caring wording with what it needs, how well the reading agrees with three AI helpers on made-up
// chats, and what the window does not say (including the parts of the chat that were not read).
// Counts are messages, never people. Cognitive and affective empathy are inner states: Felixa only counts wording that shows them. Nothing here is proven.
// Every block survives a part that is missing (undefined, null): it says what is missing or draws less, and never shows "NaN" or "undefined".
import { h, bdi, plural, fmtDate } from './dom.js';
import { icon } from './icons.js';
import { num, seen, range, cap, clean, seriesOf, gapsOf, section, stretchChart, trendBlock, needBlock } from './empathy_parts.js';

// What each tag of the reading is called in the window (the owner's names for the six signs, and plain names for the tags inside them).
export const TAG_WORDS = {
  recognition: 'emotional recognition', perspective: 'perspective-taking', validation: 'emotional validation', concern: 'concern or compassion', support: 'support', distress: 'distress',
  'failure:dismiss': 'dismissing', 'failure:mock': 'mocking', 'failure:minimize': 'minimizing', 'failure:exploit': 'exploiting',
};
export const DEFINITION = 'Online empathy is the ability to recognize, understand and respond to another person\'s feelings, experiences and views in chats, comments and messages.';
export const INNER = ['Cognitive and affective empathy are inner states. Nobody can see them in a chat.', 'Felixa only counts wording that shows them.'];
const COMPONENTS = [
  ['cognitive', 'Cognitive empathy', 'Understanding another person\'s feelings or view, even when you disagree.'],
  ['affective', 'Affective empathy', 'An emotional response to another person\'s situation, such as concern or compassion.'],
  ['behavioural', 'Behavioural empathy', 'Showing understanding, validation, concern or support in words.'],
];
const SIGNS = {
  recognition: ['Emotional recognition', 'Messages that name or acknowledge what the other person feels, or that they are going through something hard.'],
  perspective: ['Perspective-taking', 'Messages that show an understanding of a view that is not the writer\'s own, also when the writer disagrees.'],
  validation: ['Emotional validation', 'Messages that say the other person\'s feelings are understandable, without having to agree about the facts.'],
  support: ['Supportive responses', 'Messages that offer reassurance, help, company or encouragement, or that show worry and compassion for the other person.'],
  distress: ['Sensitivity to distress', 'Messages in which the writer shows hurt, strain or need. Felixa then looks at the next messages by someone else.'],
  failures: ['Empathic failures', 'Messages that dismiss, mock or minimize another person\'s feelings, or use their distress.'],
};
const KINDS = [
  ['dismiss', 'Dismissing', 'Waving the feeling or the person away.'],
  ['mock', 'Mocking', 'Ridiculing the feeling, or the person for having it.'],
  ['minimize', 'Minimizing', 'Making the feeling or the hurt look smaller than it is.'],
  ['exploit', 'Exploiting', 'Wording that uses someone\'s distress to get something, or to control them.'],
];
export const EXAMPLES_MAX = 4;
export const NOT_SAID = [
  'These numbers describe messages. They never describe people.',
  'Felixa counts wording only. Wording is not a feeling.',
  'It can miss irony and sarcasm, or take a joke as meant. Other languages and cultures can differ. English, Polish and Spanish were tried.',
  'It is not a medical or psychological test, and it gives no score to any person.',
];

const obj = (v) => (v && typeof v === 'object' && !Array.isArray(v) ? v : {});
const list = (v) => (Array.isArray(v) ? v : []);
const fig = (v) => { const x = Number(v); return Number.isFinite(x) ? (Number.isInteger(x) ? String(x) : x.toFixed(1)) : '0'; };
const msgs = (n) => plural(num(n), 'message');
// A figure of "in every 100": the server sends whole numbers from 0 to 100; a fraction between 0 and 1 is taken as a share. Anything else is "not measured yet".
export const in100 = (v) => { if (v == null || v === '') return null; const x = Number(v); if (!Number.isFinite(x)) return null; return Math.max(0, Math.min(100, Math.round(x > 0 && x < 1 ? x * 100 : x))); };
export const NOT_YET = 'not measured yet';

// P1, P2 ... are the labels the run uses; they are the people of the chat in the order of their first message, which is the order of summary.participants. A label with no name stays as it is.
export function nameOf(R, label) {
  const m = /^P(\d+)$/.exec(String(label ?? '')), names = R && R.summary && Array.isArray(R.summary.participants) ? R.summary.participants : [];
  const n = m ? names[Number(m[1]) - 1] : null;
  return n ? String(n) : String(label ?? '');
}

const tile = (k, v, sub) => h('div', { class: 'emp-stat' }, h('span', { class: 'k' }, k), h('b', null, v), sub ? h('span', { class: 'sub' }, sub) : null);
const figs = (...tiles) => h('div', { class: 'emp-stats emp-figs' }, tiles);
const emptyLine = (ctx) => h('p', { class: 'emp-none muted' }, ctx.nothing ? 'Nothing was read, so there is nothing to count.' : 'Not detected in the messages read. That does not mean there was none.');
const missingLine = () => h('p', { class: 'emp-none muted' }, 'No figures came with this run for this part.');

// Who wrote them: one line for each writer with a small bar (a text for each: the name and the number).
function whoList(R, by, title) {
  const rows = Object.entries(obj(by)).map(([k, v]) => [k, num(v)]).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
  if (!rows.length) return null;
  const max = Math.max(...rows.map((r) => r[1]));
  return h('div', { class: 'emp-who-box' }, h('p', { class: 'emp-who-title small muted' }, title),
    h('ul', { class: 'emp-who' }, rows.map(([k, v]) => h('li', null, h('span', { class: 'who' }, bdi(nameOf(R, k))), h('span', { class: 'emp-meter', 'aria-hidden': 'true' }, h('i', { style: { width: `${Math.max(4, (v / max) * 100)}%` } })), h('b', null, String(v))))));
}
// The same in one line of text ("Maya 5, Jonas 7"), for the small lines inside a block.
function whoInline(R, by) {
  const rows = Object.entries(obj(by)).map(([k, v]) => [k, num(v)]).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
  if (!rows.length) return null;
  return h('span', { class: 'emp-who-line' }, 'By writer: ', rows.flatMap(([k, v], i) => [i ? ', ' : '', bdi(nameOf(R, k)), ` ${v}`]), '.');
}

// One message in the person's own words: where it sits, who wrote it, when, and the words. `before` is a word for the kind it is shown under.
function metaOf(R, e, before) {
  return h('p', { class: 'meta' }, before ? `${before}: message ` : 'Message ', num(e.n).toLocaleString(), e.who ? [', ', bdi(nameOf(R, e.who))] : '', e.at ? `, ${fmtDate(e.at)}` : '');
}
function exampleList(R, items, before) {
  const rows = list(items).filter((e) => e && typeof e === 'object' && e.text != null).slice(0, EXAMPLES_MAX);
  if (!rows.length) return null;
  return h('ol', { class: 'emp-ex' }, rows.map((e, i) => h('li', null,
    h('span', { class: 'num', 'aria-hidden': 'true' }, String(i + 1)),
    h('div', null, metaOf(R, e, before), h('p', { class: 'quote', dir: 'auto' }, clean(e.text))))));
}
const sign = (key, ...kids) => { const [title, what] = SIGNS[key]; const s = section(title, what, ...kids); s.classList.add('emp-ind'); s.setAttribute('data-ind', key); return s; };

// ---- the definition and the three components ---------------------------------------------------------------------------------------------------------------------------------------------------------------
function definitionBlock(ctx) {
  const comps = obj(ctx.reading.components);
  return section('What empathy means here', 'The words of this window follow this definition.',
    h('p', { class: 'emp-defn' }, DEFINITION),
    h('div', { class: 'emp-comps' }, COMPONENTS.map(([k, name, what]) => {
      const c = obj(comps[k]), from = list(c.from).map((t) => TAG_WORDS[t]).filter(Boolean);
      return h('div', { class: 'emp-comp', 'data-comp': k }, h('h4', null, name), h('p', { class: 'what' }, what),
        c.count == null ? h('p', { class: 'cnt muted' }, 'No count came with this run.') : h('p', { class: 'cnt' }, h('b', null, num(c.count).toLocaleString()), ` ${num(c.count) === 1 ? 'message' : 'messages'} with wording that shows it`),
        from.length ? h('p', { class: 'small muted' }, `Counted from: ${from.join(', ')}.`) : null);
    })),
    h('p', { class: 'emp-inner' }, icon('info'), h('span', null, INNER.join(' '))));
}

function overview(ctx) {
  const { reading: r, t } = ctx, care = num(r.care_messages), read = num(r.read), per = read ? (care / read) * 100 : 0;
  return figs(
    tile('Messages read', read.toLocaleString(), num(r.of) > read ? `of ${num(r.of).toLocaleString()}` : ''),
    tile('With caring wording', care.toLocaleString(), read ? `${fig(per)} in every 100 read` : ''),
    tile('Empathic failures', num(obj(r.failures).count).toLocaleString(), read ? `${fig(obj(r.failures).per100)} in every 100 read` : ''),
    tile('Distress moments', num(obj(r.distress).moments).toLocaleString(), ''),
    tile('Which way', ctx.dirLabel, ''));
}

// ---- the six signs -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
function careSign(ctx, tag) {
  const d = obj(ctx.reading.indicators)[tag];
  if (!d || typeof d !== 'object') return sign(tag, missingLine());
  const c = num(d.count);
  if (!c) return sign(tag, figs(tile('Messages', '0', '')), emptyLine(ctx));
  return sign(tag, figs(tile('Messages', c.toLocaleString(), `${fig(d.per100)} in every 100 read`)), whoList(ctx.R, d.by, 'Who wrote them'), exampleList(ctx.R, d.examples));
}

function supportSign(ctx) {
  const ind = obj(ctx.reading.indicators), parts = [['support', 'Support'], ['concern', 'Concern or compassion']];
  if (parts.every(([k]) => !ind[k] || typeof ind[k] !== 'object')) return sign('support', missingLine());
  if (parts.every(([k]) => !num(obj(ind[k]).count))) return sign('support', figs(tile('Messages', '0', '')), emptyLine(ctx));
  const lines = parts.map(([k, name]) => {
    const d = obj(ind[k]), c = num(d.count);
    return h('li', { class: 'emp-line', 'data-tag': k }, h('b', null, name), c ? ` ${msgs(c)}, ${fig(d.per100)} in every 100 read. ` : ' Not detected in the messages read. ', c ? whoInline(ctx.R, d.by) : null);
  });
  const examples = parts.map(([k, name]) => exampleList(ctx.R, obj(ind[k]).examples, name));
  return sign('support', h('ul', { class: 'emp-lines' }, lines), ctx.nothing ? emptyLine(ctx) : null, ...examples);
}

const OUTCOME = {
  care: 'The next reply by someone else had caring wording.',
  failure: 'The next reply by someone else had an empathic failure.',
  unclear: 'This could not be told, because a later message was not read.',
  nobody: 'Nobody else wrote after this message, so nothing could answer it.',
};
function distressSign(ctx) {
  const d = obj(ctx.reading.distress);
  if (!ctx.reading.distress || typeof ctx.reading.distress !== 'object') return sign('distress', missingLine());
  const m = num(d.moments), win = num(d.window) || 4;
  if (!m) return sign('distress', figs(tile('Moments', '0', '')), emptyLine(ctx));
  const out = (k, text, n) => h('li', { 'data-outcome': k }, icon(k === 'care' ? 'check' : k === 'failure' ? 'x' : 'minus'), h('span', { class: 'k' }, text), h('b', null, String(num(n))));
  const items = list(d.items).filter((e) => e && typeof e === 'object' && e.text != null).slice(0, 8).map((e) => {
    const rep = e.reply && typeof e.reply === 'object' && e.reply.text != null ? e.reply : null, k = String(e.outcome);
    const looked = e.looked == null ? win : num(e.looked);                                                              // how many later messages by someone else there were to look at (at most the window)
    const say = k === 'none' ? `None of the next ${looked === 1 ? 'message' : `${looked} messages`} by someone else had caring wording.` : (k === 'unclear' && e.looked != null && looked === 0 ? OUTCOME.nobody : OUTCOME[k] || '');
    const tags = rep ? list(rep.tags).filter((t) => t !== 'distress').map((t) => TAG_WORDS[t]).filter(Boolean) : [];          // the wording of the reply that decided it (a reply may also show distress: that is not what answered)
    return h('li', { class: 'emp-moment', 'data-outcome': k },
      metaOf(ctx.R, e, 'Moment'), h('p', { class: 'quote', dir: 'auto' }, clean(e.text)),
      say ? h('p', { class: 'emp-out' }, say) : null,
      rep ? h('div', { class: 'emp-reply' }, metaOf(ctx.R, rep, 'Reply'), h('p', { class: 'quote', dir: 'auto' }, clean(rep.text)), tags.length ? h('p', { class: 'small muted' }, `Wording: ${tags.join(', ')}.`) : null) : null);
  });
  const alone = ctx.people === 1;
  return sign('distress',
    figs(tile('Moments', m.toLocaleString(), `${msgs(ctx.reading.read)} read`)),
    alone ? h('p', { class: 'emp-none muted' }, 'Only one person wrote in this chat, so no message by someone else could answer. The moments are counted. The answers are not.') : null,
    h('p', null, `For each moment, Felixa looked at up to ${win} later messages by someone else. The first one with caring wording or an empathic failure decided it.`),
    h('ul', { class: 'emp-outs' }, out('care', 'Answered with caring wording', d.care), out('failure', 'Answered with an empathic failure', d.failure), out('none', 'Not answered with caring wording', d.none), out('unclear', 'Could not be told', d.unclear)),
    d.unclear == null ? null : h('p', { class: 'small muted' }, '"Could not be told" means that a later message was set aside or not read, or that nobody else wrote after it.'),
    whoList(ctx.R, Object.fromEntries(Object.entries(obj(d.by)).map(([k, v]) => [k, obj(v).moments])), 'Messages that show distress, by writer'),
    whoList(ctx.R, Object.fromEntries(Object.entries(obj(d.answered_by)).map(([k, v]) => [k, num(obj(v).care) + num(obj(v).failure)])), 'Replies that decided it, by writer'),
    items.length ? h('ol', { class: 'emp-ex emp-moments' }, items) : null);
}

function failureSign(ctx) {
  if (!ctx.reading.failures || typeof ctx.reading.failures !== 'object') return sign('failures', missingLine());
  const f = obj(ctx.reading.failures), c = num(f.count), kinds = obj(f.kinds);
  if (!c) return sign('failures', figs(tile('Messages', '0', '')), emptyLine(ctx));
  const kindLine = ([k, name, what]) => {
    const d = obj(kinds[k]), n = num(d.count);
    return h('li', { class: 'emp-kind', 'data-kind': k }, h('p', { class: 'emp-line' }, h('b', null, name), n ? ` ${msgs(n)}. ` : ' Not detected. ', h('span', { class: 'muted' }, what), ' ', n ? whoInline(ctx.R, d.by) : null), n ? exampleList(ctx.R, d.examples, name) : null);
  };
  return sign('failures', figs(tile('Messages', c.toLocaleString(), `${fig(f.per100)} in every 100 read`)), whoList(ctx.R, f.by, 'Who wrote them'), h('ul', { class: 'emp-kinds' }, KINDS.map(kindLine)));
}

// ---- over time, and the direction -------------------------------------------------------------------------------------------------------------------------------------------------------------------
function overTime(ctx) {
  const { reading: r, t } = ctx, rs = Array.isArray(r.series) ? r.series.filter((s) => s && typeof s === 'object') : null;
  const like = (field, fallback) => {
    const series = rs ? rs.map((s) => ({ ...s, hits: num(s[field]) })) : fallback;
    const sum = (k) => series.reduce((a, s) => a + num(s[k]), 0);
    return { ...t, series, hits: sum('hits'), read: sum('read') };
  };
  const care = like('care', seriesOf(t)), dis = like('distress', []), fail = like('failures', []);
  const sub = (title, row, what, peak) => h('div', { class: 'emp-over' }, h('h4', null, title), stretchChart(row, what, peak));
  return section('Over time', 'Each bar is one stretch of the chat. A taller bar means a bigger share of its messages. In a short chat one message moves a bar a lot.',
    sub('Caring wording', care, 'caring wording', true),
    sub('Distress moments', dis, 'a sign of distress', false),
    sub('Empathic failures', fail, 'an empathic failure', false),
    readingTable(rs || [], t));
}
function readingTable(rs, t) {
  const gaps = gapsOf({ ...t, series: rs }), rows = [];
  rs.forEach((s, i) => {
    const g = i > 0 ? gaps.find(([a, b]) => a > num(rs[i - 1].to_n) && b < num(s.from_n)) : null;
    if (g) rows.push(h('tr', { class: 'gap' }, h('td', null, cap(range(g[0], g[1]))), h('td', null, 'not read'), h('td', null, ''), h('td', null, ''), h('td', null, '')));
    rows.push(h('tr', null, h('td', null, cap(range(s.from_n, s.to_n))), h('td', null, seen(s) ? num(s.read).toLocaleString() : 'not read'), h('td', null, seen(s) ? num(s.care).toLocaleString() : ''), h('td', null, seen(s) ? num(s.distress).toLocaleString() : ''), h('td', null, seen(s) ? num(s.failures).toLocaleString() : '')));
  });
  return h('details', { class: 'emp-table-wrap' }, h('summary', null, 'Show the numbers as a table'),
    h('table', { class: 'emp-table' },
      h('caption', { class: 'sr-only' }, 'Messages with caring wording, distress and empathic failures in each stretch of the chat'),
      h('thead', null, h('tr', null, ['Stretch', 'Read', 'Caring', 'Distress', 'Failures'].map((c) => h('th', { scope: 'col' }, c)))),
      h('tbody', null, rows)));
}
export const directionBlocks = (ctx) => [
  section('Up, down or about the same?', 'This is about caring wording only. Felixa compares the first third of the stretches with the last third.', trendBlock(ctx.t)),
  section('Is there enough to say?', null, needBlock(ctx.t)),
];

// ---- how well it agrees with three AI helpers ------------------------------------------------------------------------------------------------------------------------------------------------------------
function pairRow(label, pair) {
  const p = obj(pair), f = in100(p.found), r = in100(p.right);
  if (f === null && r === null) return h('tr', null, h('th', { scope: 'row' }, label), h('td', { colspan: '2', class: 'emp-notyet' }, NOT_YET));
  return h('tr', null, h('th', { scope: 'row' }, label), h('td', { class: f === null ? 'emp-notyet' : '' }, f === null ? NOT_YET : String(f)), h('td', { class: r === null ? 'emp-notyet' : '' }, r === null ? NOT_YET : String(r)));
}
function modelCard(m, title, isThis) {
  const x = obj(m), tags = Object.entries(obj(x.tags)).filter(([k, v]) => TAG_WORDS[k] && v && typeof v === 'object');
  const head = h('h4', null, title, isThis ? h('span', { class: 'emp-badge' }, 'Read this chat') : null);
  if (!m || typeof m !== 'object') return h('article', { class: 'emp-model', 'data-this': String(isThis) }, head, h('p', { class: 'emp-notyet' }, `This model is ${NOT_YET}. Felixa has no figures for it.`));
  return h('article', { class: 'emp-model', 'data-this': String(isThis) }, head,
    h('table', { class: 'emp-table emp-agree-table' },
      h('caption', { class: 'sr-only' }, `How well ${title} agrees with the three AI helpers`),
      h('thead', null, h('tr', null, h('th', { scope: 'col' }, 'It marks'), h('th', { scope: 'col' }, 'Finds, of 100'), h('th', { scope: 'col' }, 'Right, of 100'))),
      h('tbody', null, pairRow('Caring wording, five signs together', x.care), pairRow('Empathic failures', x.failure), pairRow('Distress moments', x.distress))),
    tags.length ? h('details', { class: 'emp-table-wrap' }, h('summary', null, 'Show each sign'),
      h('table', { class: 'emp-table emp-agree-table' },
        h('caption', { class: 'sr-only' }, `Each sign, ${title}`),
        h('thead', null, h('tr', null, ['Sign', 'Finds, of 100', 'Right, of 100', 'Marked by the helpers'].map((c) => h('th', { scope: 'col' }, c)))),
        h('tbody', null, tags.map(([k, v]) => { const f = in100(v.found), r = in100(v.right); return h('tr', null, h('th', { scope: 'row' }, cap(TAG_WORDS[k])), h('td', null, f === null ? NOT_YET : String(f)), h('td', null, r === null ? NOT_YET : String(r)), h('td', null, v.of == null ? '' : msgs(v.of))); })))) : null);
}
function agreementBlock(ctx) {
  const ag = ctx.reading.agreement, sec = (...kids) => section('How well it agrees with three AI helpers', 'Three AI helpers marked the same made-up chats. No person labelled them, and a person may agree with them less than an AI reader does.', ...kids);
  const said = h('p', { class: 'small muted' }, 'Finds: of every 100 messages the helpers marked, how many it marked too. Right: of every 100 messages it marked, how many the helpers also marked.');
  if (!ag || typeof ag !== 'object') return sec(h('p', { class: 'emp-notyet' }, `Agreement figures are ${NOT_YET}.`), said);
  const all = list(ag.models).filter((m) => m && typeof m === 'object'), asked = ctx.reading.model;
  // the model that read the chat: `this_model`, or (while nothing was measured, `this_model` is null) its own entry in the list, so that it is not shown twice
  const mine = ag.this_model && typeof ag.this_model === 'object' ? ag.this_model : (asked != null ? all.find((m) => m.id === asked) || null : null), others = all.filter((m) => m !== mine && !(mine && m.id != null && m.id === mine.id));
  const label = String(ctx.reading.model_label || ctx.reading.model || 'The model that read this chat');
  const helpers = obj(ag.helpers), hs = [['care', 'Caring wording'], ['failure', 'Empathic failures'], ['distress', 'Distress moments']].filter(([k]) => in100(helpers[k]) !== null);
  return sec(
    typeof ag.measured_on === 'string' && ag.measured_on ? h('p', { class: 'small muted' }, `Measured: ${ag.measured_on}.`) : null,
    said,
    h('div', { class: 'emp-models' }, modelCard(mine, String(mine && (mine.label || mine.id) || label), true), others.map((m) => modelCard(m, String(m.label || m.id || 'Another model'), false))),
    hs.length ? h('ul', { class: 'emp-helpers' }, hs.map(([k, name]) => h('li', null, h('b', null, name), `: the helpers agreed with each other on about ${in100(helpers[k])} of every 100 marks.`))) : null,
    h('p', { class: 'small muted' }, 'Real chats are different from these. The figures are not a promise for your chat.'));
}

// ---- what this does not say, and what was not read -----------------------------------------------------------------------------------------------------------------------------------------------------------
// The parts of the chat that were not read, in words. (The numbers are the server's: how many messages were read of how many, the parts that failed, the messages left out, and the stretches it names.)
export function unreadLines(ctx) {
  const r = ctx.reading, out = [], read = num(r.read), of = num(r.of);
  if (of > read) out.push(`Felixa read ${read.toLocaleString()} of ${of.toLocaleString()} messages that could be read. The others were left out or could not be read.`);
  if (num(r.windows_failed) > 0) out.push(`${plural(num(r.windows_failed), 'part')} of ${num(r.windows).toLocaleString()} could not be read.`);
  if (num(r.left_out) > 0) out.push(`${plural(num(r.left_out), 'message')} ${num(r.left_out) === 1 ? 'was' : 'were'} left out of the reading.`);
  const gaps = Array.isArray(ctx.t.unread) ? ctx.t.unread.filter((g) => Array.isArray(g) && num(g[1]) >= num(g[0])).map((g) => [num(g[0]), num(g[1])]) : gapsOf(ctx.t);
  if (gaps.length) out.push(`${gaps.slice(0, 4).map(([a, b]) => cap(range(a, b))).join(', ')}${gaps.length > 4 ? ` and ${gaps.length - 4} more` : ''} ${gaps.length === 1 && gaps[0][0] === gaps[0][1] ? 'was' : 'were'} not read.`);
  return out;
}
function notSaid(ctx) {
  const un = unreadLines(ctx);
  return section('What this does not say', null,
    h('ul', { class: 'emp-list' }, NOT_SAID.map((s) => h('li', null, s))),
    un.length ? h('div', { class: 'emp-unread' }, h('h4', null, 'What was not read'), h('ul', { class: 'emp-list' }, un.map((s) => h('li', null, s)))) : null,
    null);          // the row's own `limit` line (the Tracks block shows it) is not repeated here: its words were written for a count of caring wording, and this window also looks at the replies
}

// ---- the whole content -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
export function readingBody(R, t, dirLabel) {
  const reading = t.reading, people = R && R.summary && Array.isArray(R.summary.participants) ? R.summary.participants.length : 0;
  const ctx = { R, t, reading, dirLabel: dirLabel || 'Nothing was read', people, nothing: !(num(reading.read) > 0) };
  return [
    definitionBlock(ctx),
    overview(ctx),
    careSign(ctx, 'recognition'), careSign(ctx, 'perspective'), careSign(ctx, 'validation'), supportSign(ctx), distressSign(ctx), failureSign(ctx),
    overTime(ctx),
    ...directionBlocks(ctx),
    agreementBlock(ctx),
    notSaid(ctx),
  ];
}
