// The Review section "Disagreement": for each exchange the Disagreement tab read, three questions (the disagreement, how the messages were said, the highest stage: Right, Wrong or Not sure, which way a wrong one went, and for the stage which stage it really was),
// a file of the answers (message numbers and answers, no words unless the box for the marked words is ticked), and a count of how the tab did, from the answers on this page and from label files (earlier ones, or another person's).
// The count also sets the stage the tab said against the stage it really was, and scores the reading in this result against the real stages in the added files (the files name the exchange itself, so a later reading of the same chat can be scored).
// The answers are held in memory beside the result and go when the result goes. Only a file you ask for leaves the page (a download on this computer, nothing is sent). The counting is in label_model.js.
import { h, nextId, plural } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { getReviewer, setReviewer } from './review_kit.js';
import { cleanName, NAME_MAX } from './review_core.js';
import { QUESTIONS, STAGES, WAY_WORDS, MAX_PEOPLE, TRUST_MIN, PAGE, labelLine, readerSnapshot, parseLabelFile, tally, agreement, repeated, waysFor, stagesFor, currentReading, rescore } from './label_model.js';

const states = new WeakMap();                                              // result -> { answers: Map(exchange id -> { stance, said, stage, way, truth: { stage } }), files: [{ name, lines, bad }], notice: '' }
const stateOf = (R) => { if (!states.has(R)) states.set(R, { answers: new Map(), files: [], notice: '' }); return states.get(R); };
const ANSWERS = [['right', 'Right'], ['wrong', 'Wrong'], ['not_sure', 'Not sure']];
const STANCE = { agree: 'Agrees', neutral: 'Neutral', disagree: 'Disagrees', none: 'Opens the talk' };
const ASKS = { stance: 'Disagreement', said: 'How it was said', stage: 'Highest stage' };
const WAY_LEGEND = { stance: 'Which way was the count wrong?', said: 'Which way was the reading wrong?', stage: 'Which was the highest stage?' };
const WAY_LABELS = { too_many: 'Too many disagreements', too_few: 'Too few disagreements', too_sharp: 'Read as sharper than it was', missed: 'Sharp messages missed' };
const stageLabel = (T, s) => `${s}${(T.stages || {})[s] ? ` ${T.stages[s]}` : ''}`;
const MAX_FILES = 20, MAX_BYTES = 5 * 1024 * 1024, SHOWN = 12;
const when = (t) => { if (t == null) return ''; const d = new Date(Number(t) * 1000); return Number.isNaN(d.getTime()) ? '' : d.toLocaleString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false }); };
const nums = (a) => (a.length ? `${a.slice(0, 5).join(', ')}${a.length > 5 ? ' and more' : ''}` : '');
const answered = (me) => QUESTIONS.filter((q) => ['right', 'wrong', 'not_sure'].includes(me[q])).length;
const setText = (el, text) => { if (el.textContent !== text) el.textContent = text; };               // a status that says the same again is not announced again

// The three questions of one exchange, worded from what the tab said. For a talk longer than the stretch that is listed, the wording says which messages the numbers are about.
function asks(T, ex) {
  const s = readerSnapshot(ex), a = s.attacks.length, o = s.off_topic.length, w = ex.window || {}, part = w.total > w.shown;
  const said = a || o
    ? `How it was said${part ? ` in messages ${w.from_n} to ${w.to_n}` : ''}: the tab marks ${plural(a, 'message')} as ${a === 1 ? 'an attack' : 'attacks'} and ${o} as off topic or policing. ${a ? `Attacks: ${nums(s.attacks)}. ` : ''}${o ? `Off topic or policing: ${nums(s.off_topic)}. ` : ''}Is that right?`
    : `How it was said${part ? ` in messages ${w.from_n} to ${w.to_n}` : ''}: the tab marks no message as an attack or as off topic. Is that right?`;
  return { stance: `Disagreement${part ? ` in all ${w.total} messages` : ''}: the tab counts ${s.disagreeing} of ${s.replies} replies as disagreeing. Is that right?`, said, stage: `Highest stage: ${s.stage}${(T.stages || {})[s.stage] ? ` (${T.stages[s.stage]})` : ''}. Is that right?` };
}

function exchangeCard(T, ex, st, sync) {
  const me = st.answers.get(ex.episode_id) || { way: {} };
  if (!me.way) me.way = {};
  st.answers.set(ex.episode_id, me);
  const text = asks(T, ex), snap = readerSnapshot(ex), done = h('p', { class: 'small muted pg-done', role: 'status' }, '');
  const chosen = (q) => (q === 'stage' ? me.truth && me.truth.stage : me.way[q]);                  // the stage it really was (for the stage), or the way the answer was wrong
  const say = () => {
    const n = answered(me), open = QUESTIONS.filter((q) => me[q] === 'wrong' && !chosen(q)).length;
    setText(done, n ? `${n} of 3 answered.${open ? ` Choose the way or the stage for ${plural(open, 'Wrong answer')}.` : ''}` : '');
  };
  const qs = QUESTIONS.map((q) => {
    const name = nextId('lbq'), wayName = nextId('lbw'), stage = q === 'stage', opts = stage ? stagesFor(snap) : waysFor(q, snap);
    const pick = (v) => { if (stage) me.truth = { stage: v }; else me.way[q] = v; };             // the way of a wrong stage (too high, too low) is written into the file from the stage that was named
    const wayRadios = opts.map((v) => h('label', null, h('input', { type: 'radio', name: wayName, value: v, checked: chosen(q) === v, on: { change: () => { pick(v); say(); sync(); } } }), h('span', null, stage ? stageLabel(T, v) : WAY_LABELS[v])));
    const way = h('fieldset', { class: 'pg-q dlb-way', hidden: me[q] !== 'wrong' }, h('legend', null, WAY_LEGEND[q]), h('div', { class: 'seg', role: 'radiogroup' }, wayRadios));
    const pickOne = () => { if (!stage && opts.length === 1) { me.way[q] = opts[0]; way.querySelector('input').checked = true; } };      // only one way is possible: it is chosen (a stage is always named)
    const forget = () => { if (stage) delete me.truth; else delete me.way[q]; way.querySelectorAll('input').forEach((i) => { i.checked = false; }); };
    if (me[q] === 'wrong') pickOne();
    return h('div', { class: 'dlb-ask' }, h('fieldset', { class: 'pg-q' }, h('legend', null, text[q]),
      h('div', { class: 'seg', role: 'radiogroup' }, ANSWERS.map(([v, label]) => h('label', null, h('input', { type: 'radio', name, value: v, checked: me[q] === v, on: { change: () => {
        me[q] = v;
        if (v === 'wrong') pickOne(); else forget();
        way.hidden = v !== 'wrong'; say(); sync();
      } } }), h('span', null, label))))), way);
  });
  say();
  const msgs = Array.isArray(ex.messages) ? ex.messages : [], sm = ex.summary || {}, w = ex.window || {}, part = w.total > w.shown;
  const lines = msgs.map((m) => h('li', { class: 'cx-ev' }, h('span', { class: 'cx-ev-head' }, `Message ${m.n}${m.t != null ? ` · ${when(m.t)}` : ''} · ${m.speaker}${m.answers != null ? ` answers ${m.answers_speaker}` : ' opens the talk'}`),
    h('span', { class: 'cx-ev-code' }, `${STANCE[m.stance] || ''} · ${m.what} · stage ${m.stage_now}`), m.quote ? h('q', { class: 'cx-quote' }, m.quote) : null));
  return h('article', { class: 'rx-ex dlb-ex', 'data-label-exchange': ex.episode_id, tabindex: '-1' },
    h('h4', null, `Exchange ${ex.episode_id.replace(/^E0*/, '#')}, ${sm.messages} messages${part ? ` (${w.from_n} to ${w.to_n} listed)` : ''}, ${sm.calm_disagreement ? 'disagreement with nothing marked' : `stage ${sm.highest_stage}`}`),
    h('details', { class: 'cx-evidence pg-read' }, h('summary', null, icon('eye'), 'What the tab said, message by message'), h('ul', { class: 'cx-evs' }, lines)),
    ...qs, done);
}

// The counts, as tables of numbers (no percentages).
const th = (t, scope) => h('th', { scope: scope || 'col' }, t);
// A table that can be wider than the screen scrolls inside a box that the keyboard can reach and that has a name.
const scroller = (name, table) => h('div', { class: 'dlb-scroll', tabindex: '0', role: 'region', 'aria-label': name }, table);
const td = (t) => h('td', null, String(t));
// The stage the tab said (rows) against the stage it really was (columns), for the exchanges where the real stage is known (a Right answer, or a Wrong one that named the stage). A row appears only for a stage the tab said.
function stageTable(p) {
  if (!p.stages.known) return [];
  const rows = STAGES.map((s, i) => [s, p.stages.matrix[i]]).filter(([, r]) => r.some(Boolean));
  const caption = `${p.reviewer}: the stage the tab said, against the stage it really was (${plural(p.stages.known, 'exchange')})`;
  return [scroller(caption, h('table', { class: 'dlb-table dlb-stages' }, h('caption', null, caption),
    h('thead', null, h('tr', null, th('The tab said'), ...STAGES.map((s) => th(`Was ${s}`)))),
    h('tbody', null, rows.map(([s, r]) => h('tr', null, th(s, 'row'), ...r.map(td)))))),
  h('p', { class: 'small muted' }, 'Each row is the stage the tab said and each column the stage it really was. Where they are the same, the tab was right. Exchanges where the stage was not answered, answered Not sure, or answered Wrong without naming the stage are left out.')];
}
// The facts of one person's added files scored against the reading in this result.
function rescoreFacts(r, leftOut) {
  const is = (n) => (n === 1 ? 'is' : 'are');
  return h('ul', { class: 'bul dlb-facts' },
    r.labels ? h('li', null, `${r.reviewer}: the added files name a real stage for ${plural(r.labels, 'exchange')}. ${r.found} of those ${is(r.found)} in this result.`) : null,
    r.missing ? h('li', null, `${r.missing} of those ${is(r.missing)} not in this result. Another chat or time frame, a different split of the exchange${leftOut ? `, or being one of the ${leftOut} left out of the list` : ''} can cause this.`) : null,
    r.found ? h('li', null, `Of ${r.found === 1 ? 'that 1' : `those ${r.found}`}, the stage now is the same as the real stage in ${r.same}, too high in ${r.high} and too low in ${r.low}.`) : null,
    r.changed ? h('li', null, `The stage changed since the label was made for ${r.changed} of them. ${r.better} now ${r.better === 1 ? 'matches' : 'match'} the real stage, and ${r.worse} no longer ${r.worse === 1 ? 'matches' : 'match'} it.`) : null,
    r.other_banter ? h('li', null, `${plural(r.other_banter, 'label')} ${r.other_banter === 1 ? 'was' : 'were'} made at another banter level than this reading.`) : null,
    r.other_rules ? h('li', null, `${plural(r.other_rules, 'label')} ${r.other_rules === 1 ? 'was' : 'were'} made with other word lists than the ones now.`) : null,
    r.other_engine ? h('li', null, `${plural(r.other_engine, 'label')} ${r.other_engine === 1 ? 'was' : 'were'} made with another engine than this result.`) : null,
    r.old_form ? h('li', null, `${r.reviewer}: ${plural(r.old_form, 'line')} ${r.old_form === 1 ? 'does' : 'do'} not say which exchange ${r.old_form === 1 ? 'it is' : 'they are'} about, so ${r.old_form === 1 ? 'it cannot' : 'they cannot'} be matched to a reading.`) : null);
}
function tables(lines, T, engine) {
  const all = tally(lines), people = all.slice(0, MAX_PEOPLE), pairs = agreement(lines, people.map((p) => p.reviewer));
  if (!all.length) return [h('p', { class: 'muted' }, 'Nothing to count yet. Answers on this page, and label files added here, are counted.')];
  const out = [], same = repeated(lines);
  if (same) out.push(h('p', { class: 'small dlb-warn' }, `${plural(same, 'line')} repeat a name and an exchange. The later answer to each question stands. Two people need two different names.`));
  if (all.length > MAX_PEOPLE) out.push(h('p', { class: 'small dlb-warn' }, `Only ${MAX_PEOPLE} names are counted.`));
  for (const p of people) {
    const ways = [].concat(...QUESTIONS.map((q) => Object.entries(p.q[q].ways).map(([w, n]) => `${WAY_WORDS[w]}: ${n}`)));
    const unsaid = QUESTIONS.reduce((n, q) => n + p.q[q].unsaid, 0);
    const checked = p.distinct === p.exchanges ? `${p.reviewer}: ${plural(p.exchanges, 'exchange')} checked` : `${p.reviewer}: ${plural(p.exchanges, 'reading')} checked, of ${plural(p.distinct, 'exchange')}`;      // one exchange checked under two readings is one exchange
    out.push(scroller(checked, h('table', { class: 'dlb-table' }, h('caption', null, checked),
      h('thead', null, h('tr', null, th('Question'), th('Right'), th('Wrong'), th('Not sure'))),
      h('tbody', null, QUESTIONS.map((q) => h('tr', null, th(ASKS[q], 'row'), td(p.q[q].right), td(p.q[q].wrong), td(p.q[q].not_sure)))))),
    h('ul', { class: 'bul dlb-facts' },
      p.distinct < TRUST_MIN ? h('li', null, `Only ${plural(p.distinct, 'exchange')} checked: too few to trust.`) : null,
      h('li', null, `False alarms: ${p.heated.checked} of the ${plural(p.heated.all, 'exchange')} the tab put at S2 or higher ${p.heated.checked === 1 ? 'was' : 'were'} answered Right or Wrong for the stage. In ${p.heated.false_alarms} of those the stage was too high.`),
      h('li', null, `Misses: ${p.quiet.checked} of the ${plural(p.quiet.all, 'exchange')} the tab put at S0 or S1 ${p.quiet.checked === 1 ? 'was' : 'were'} answered Right or Wrong for the stage. In ${p.quiet.misses} of those the stage was too low.`),
      h('li', null, `Too sharp: ${p.sharp.checked} of the ${plural(p.sharp.all, 'exchange')} with attacks or off-topic messages marked ${p.sharp.checked === 1 ? 'was' : 'were'} answered Right or Wrong for how it was said. In ${p.sharp.too_sharp} of those the tab read them as sharper than they were.`),
      unsaid ? h('li', null, `${plural(unsaid, 'Wrong answer')} did not say which way or which stage, so ${unsaid === 1 ? 'it is' : 'they are'} in no count above.`) : null,
      ways.length ? h('li', null, `Wrong answers by way: ${ways.join('; ')}.`) : null),
    ...stageTable(p));
  }
  for (const a of pairs) {
    const both = `${a.a} and ${a.b} checked ${plural(a.items, 'exchange')} in common`;
    if (a.items) out.push(scroller(both, h('table', { class: 'dlb-table' }, h('caption', null, both),
      h('thead', null, h('tr', null, th('Question'), th('Both answered'), th('Alike'), th('Both said Right'), th('Both said Wrong'))),
      h('tbody', null, QUESTIONS.map((q) => h('tr', null, th(ASKS[q], 'row'), td(a.q[q].both), td(a.q[q].agree), td(a.q[q].reader_right), td(a.q[q].reader_wrong)))))),
    h('p', { class: 'small muted' }, 'The last two columns count the exchanges where both people said Right, or both said Wrong. They do not compare which way. Not sure is left out.'));
    if (a.truth.both) out.push(h('p', { class: 'small' }, `${a.a} and ${a.b} both named the real stage for ${plural(a.truth.both, 'exchange')}, also where they checked different readings of it. They named the same stage for ${a.truth.same}.`));
  }
  if (people.length > 1 && !pairs.length) out.push(h('p', { class: 'small muted' }, 'No two of these people checked the same exchange of the same chat, so there is nothing to compare.'));
  const scored = rescore(lines, currentReading(T), T && T.rules, engine, T && T.banter);
  const leftOut = Number(T && T.summary && T.summary.left_out) || 0;
  if (scored.length) out.push(h('h4', { class: 'dlb-sub' }, 'Added files scored against the reading now'), ...scored.map((r) => rescoreFacts(r, leftOut)));
  return out;
}

function countBlock(st, mine, T, engine) {
  const fid = nextId('lbf'), note = h('p', { class: 'small', role: 'status' }, ''), report = h('div', { class: 'dlb-report' });
  const clear = h('button', { class: 'btn btn-sm', type: 'button', hidden: true }, icon('x'), 'Forget the added files');
  const all = () => [...st.files.flatMap((f) => f.lines), ...mine()];
  const draw = () => {
    const bad = st.files.reduce((n, f) => n + f.bad, 0), read = st.files.reduce((n, f) => n + f.lines.length, 0);
    const files = st.files.length ? `${plural(st.files.length, 'file')} added: ${plural(read, 'line')} read${bad ? `, ${plural(bad, 'line')} not read` : ''}.` : '';
    setText(note, [files, st.notice].filter(Boolean).join(' '));
    clear.hidden = !st.files.length;
    report.replaceChildren(...tables(all(), T, engine));
  };
  const input = h('input', { type: 'file', id: fid, class: 'input', accept: '.jsonl,.json,.txt,text/plain', multiple: true, 'aria-describedby': `${fid}-d`, on: { change: async () => {
    const files = [...input.files]; input.value = ''; const said = [];
    for (const f of files) {
      if (st.files.length >= MAX_FILES) { said.push(`Only ${MAX_FILES} files can be added in all.`); break; }
      if (f.size > MAX_BYTES) { said.push(`${f.name} is too big to read here.`); continue; }
      try { st.files.push({ name: f.name, ...parseLabelFile(await f.text(), `file ${f.name}`) }); } catch { said.push(`${f.name} could not be read.`); }
    }
    st.notice = [...new Set(said)].join(' ');
    draw();
  } } });
  clear.addEventListener('click', () => { st.files.length = 0; st.notice = 'The added files were forgotten.'; draw(); input.focus({ preventScroll: true }); });
  draw();
  const block = h('details', { class: 'dlb-count' }, h('summary', null, 'Count how the tab did'),
    h('div', { class: 'dlb-count-body' },
      h('p', { class: 'hm-sub', id: `${fid}-d` }, 'Your answers on this page are counted. You can add label files, from earlier or from another person, to count them too. Two people who checked the same exchanges are compared. The real stages in the files score the reading now. Numbers only.'),
      h('label', { class: 'dlb-label', for: fid }, 'Add label files'), input, note, clear, report));
  block.redraw = draw;
  return block;
}

// The section for the Review layer. Null when this result has no Disagreement reading.
export function labelsSection(R) {
  const T = R && R.talk_flow, exs = T && Array.isArray(T.exchanges) ? T.exchanges.slice(0, SHOWN) : [];
  if (!exs.length) return null;
  const eu = R.summary && R.summary.engine_used, engine = eu && eu.key ? [eu.key, eu.model, eu.mode].filter((x) => typeof x === 'string' && x).join(':').slice(0, 60) : '';           // which engine read the chat: its flags are part of what the reading is made from
  const st = stateOf(R), id = nextId('lb-h'), sync = { fn: null };
  const cards = exs.map((ex) => exchangeCard(T, ex, st, () => sync.fn && sync.fn()));
  const nid = nextId('lbn'), wid = nextId('lbk'), status = h('p', { class: 'small', role: 'status' }, '');
  const typed = h('input', { type: 'text', id: nid, class: 'input', maxlength: NAME_MAX, placeholder: 'Initials', value: getReviewer() === 'Me' ? '' : getReviewer(), autocomplete: 'off', 'aria-describedby': `${nid}-d`, on: {
    input: () => { setReviewer(typed.value); sync.fn && sync.fn(); },                 // what is typed stays as typed (a space, an empty box); it is tidied when the box is left
    change: () => { typed.value = reviewer(); sync.fn && sync.fn(); },
  } });
  const reviewer = () => (typed.value.trim() ? cleanName(typed.value) : '');
  const words = h('input', { type: 'checkbox', id: wid });
  const btn = h('button', { class: 'btn btn-primary', type: 'button', disabled: true }, icon('download'), 'Save my answers as a file');
  const mine = () => { const w = new Date().toISOString(); return exs.map((ex) => { const l = labelLine(T, ex, st.answers.get(ex.episode_id), { reviewer: reviewer() || 'This page', when: w, engine }); return l ? parseLabelFile(JSON.stringify(l), PAGE).lines[0] : null; }).filter(Boolean); };
  const counter = countBlock(st, mine, T, engine);
  const paint = () => {
    const n = exs.filter((ex) => { const m = st.answers.get(ex.episode_id); return m && answered(m); }).length;
    btn.disabled = !n || !reviewer();
    setText(status, !n ? 'Answer at least one question above to make a file.' : !reviewer() ? 'The file needs your name or initials.' : `${plural(n, 'exchange')} answered.`);
    counter.redraw();
  };
  sync.fn = paint;
  btn.addEventListener('click', () => {
    const w = new Date().toISOString(), lines = exs.map((ex) => labelLine(T, ex, st.answers.get(ex.episode_id), { reviewer: reviewer(), when: w, words: words.checked, engine })).filter(Boolean);
    if (!lines.length || !reviewer()) return;
    const name = `ptb-disagreement-labels-${w.slice(0, 10)}.jsonl`;
    const url = URL.createObjectURL(new Blob([`${lines.map((l) => JSON.stringify(l)).join('\n')}\n`], { type: 'application/x-ndjson' }));
    const a = h('a', { href: url, download: name }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 2000);
    setText(status, `The file ${name} was saved to your Downloads folder. ${plural(lines.length, 'exchange')} ${lines.length === 1 ? 'is' : 'are'} in it, ${words.checked ? 'with the marked words' : 'with message numbers and your answers, and no words'}.`);
  });
  paint();
  return h('section', { class: 'rva-card dlb-card', 'aria-labelledby': id, 'data-label-section': '' },
    h('h3', { id }, 'Disagreement: is the reading right?'),
    h('p', { class: 'muted' }, 'Say if the Disagreement tab read each exchange right. PTB keeps only the marked words, so read the rest in your own copy of the chat, by message number and time. If the tab was right about some messages and wrong about others, choose Wrong and the way that fits most. For the stage, choose Wrong and then the stage it really was. Not sure leaves a question out of the counts.'),
    h('div', { class: 'rx-list' }, cards),
    h('div', { class: 'pg-teach' }, h('h4', null, 'Save your answers'),
      h('p', { class: 'hm-sub' }, 'The file is made here, on this computer, and nothing is sent anywhere. Keep it to count later, to compare with a second person, or to score a later reading of the same chat.'),
      h('label', { class: 'dlb-label', for: nid }, 'Your name or initials, for the file'), typed, h('p', { class: 'small muted', id: `${nid}-d` }, 'Two people who compare their files need two different names.'),
      h('label', { class: 'check', for: wid }, words, h('span', null, 'Also write the marked words of each message. Tick this only if everyone in the chat agreed.')),
      btn, status),
    counter);
}

// After the layer opens: go to the exchange that was asked for from the Disagreement tab ("label:E001"), if any. True when it was this section's.
// The card is found by comparing the attribute, so no id can break a selector. For the first card the section is scrolled into view, so that the heading and the instructions are seen too.
export function focusLabels(root) {
  const m = /^label:(.*)$/s.exec(S.reviewFocus || ''); if (!m) return false;
  S.reviewFocus = '';
  const cards = root ? [...root.querySelectorAll('[data-label-exchange]')] : [], el = cards.find((e) => e.getAttribute('data-label-exchange') === m[1]);
  if (el) { (el === cards[0] ? el.closest('section') || el : el).scrollIntoView({ block: 'start', behavior: 'instant' }); el.focus({ preventScroll: true }); }
  return true;
}
