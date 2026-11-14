// The Review section, part "Escalation exchanges": for each exchange that PTB marked, the messages (for a reviewer), three questions (the yellow flag, the red flag, the highest step: Right, Wrong or Not sure),
// and the file to teach Ollama. Answers are held in memory beside the result and go when the result goes. Only a file you ask for leaves the page (a download on this computer, nothing is sent).
import { h, nextId } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { evRows, exchangeFacts, STAGES } from './escalation.js';

const reviews = new WeakMap();                                             // result -> Map(exchange id -> { start, conflict, stage, startN, conflictN })
const ANSWERS = [['right', 'Right'], ['wrong', 'Wrong'], ['not_sure', 'Not sure']];
const KEYS = ['start', 'conflict', 'stage'];
export const marksOf = (R) => { if (!reviews.has(R)) reviews.set(R, new Map()); return reviews.get(R); };
export const checkedCount = (R) => [...marksOf(R).values()].filter((m) => KEYS.some((k) => m[k] === 'right' || m[k] === 'wrong')).length;
export const hasExchanges = (R) => exchangeFacts(R).length > 0;
// High Risk matches (result.safety): one answer for each, Right, Wrong or Not sure. Held in memory beside the result like the answers about exchanges.
const smarks = new WeakMap();
const safetyMarksOf = (R) => { if (!smarks.has(R)) smarks.set(R, new Map()); return smarks.get(R); };
const safetyMatches = (R) => ((R && R.safety && Array.isArray(R.safety.matches)) ? R.safety.matches : []).filter((m) => m.valence === 'risk');
const safetyChecked = (R) => [...safetyMarksOf(R).values()].filter((v) => v === 'right' || v === 'wrong').length;
const countText = (R) => { const n = checkedCount(R), k = safetyChecked(R); const parts = []; if (n) parts.push(`${n} ${n === 1 ? 'exchange' : 'exchanges'}`); if (k) parts.push(`${k} High Risk ${k === 1 ? 'match' : 'matches'}`); return parts.length ? `${parts.join(' and ')} checked.` : 'Check at least one item above to make a file.'; };
function safetyReview(m, R, sync) {
  const SF = R.safety, marks = safetyMarksOf(R), name = nextId('rsq'), ns = m.messages || [];
  const rows = ns.concat(m.counter || []).filter((n, i, a) => a.indexOf(n) === i).sort((a, b) => a - b).map((n) => { const q = (SF.messages || {})[String(n)] || {}; return h('li', { class: 'cx-ev' }, h('span', { class: 'cx-ev-head' }, `Message ${n}${q.speaker ? ` · ${q.speaker}` : ''}`), h('q', { class: 'cx-quote' }, q.quote || '')); });
  return h('article', { class: 'rx-ex', 'data-exchange': m.id, tabindex: '-1' },
    h('h4', null, `${m.name}, ${ns.length > 1 ? `messages ${ns.join(', ')}` : `message ${ns[0]}`}`),
    h('details', { class: 'cx-evidence pg-read' }, h('summary', null, icon('eye'), 'Read the messages (for a reviewer)'), h('ul', { class: 'cx-evs' }, rows)),
    h('fieldset', { class: 'pg-q' }, h('legend', null, 'Is it right that this was held for a person to look at?'),
      h('div', { class: 'seg', role: 'radiogroup' }, ANSWERS.map(([v, label]) => h('label', null, h('input', { type: 'radio', name, value: v, checked: marks.get(m.id) === v, on: { change: () => { marks.set(m.id, v); sync(); } } }), h('span', null, label))))));
}

function exchangeReview(f, R, sync) {
  const { ep, startN, conflictN } = f, me = marksOf(R).get(ep.episode_id) || { startN, conflictN };
  marksOf(R).set(ep.episode_id, me);
  const E = R.escalation, events = (E && E.events) || [];
  const asks = [['start', `Yellow flag: escalation starts at message ${startN}.`], ['conflict', conflictN != null ? `Red flag: it turns into conflict at message ${conflictN}.` : 'No red flag: it did not turn into conflict.'], ['stage', `Highest step: ${ep.stage} · ${STAGES[ep.stage] || ep.stage}.`]];
  const done = h('p', { class: 'small muted pg-done', role: 'status' }, '');
  const say = () => { const n = KEYS.filter((k) => me[k]).length; done.textContent = n ? `${n} of 3 answered.` : ''; };
  const qs = asks.map(([k, text]) => {
    const name = nextId('rxq');
    return h('fieldset', { class: 'pg-q' }, h('legend', null, text),
      h('div', { class: 'seg', role: 'radiogroup' }, ANSWERS.map(([v, label]) => h('label', null, h('input', { type: 'radio', name, value: v, checked: me[k] === v, on: { change: () => { me[k] = v; say(); sync(); } } }), h('span', null, label)))));
  });
  say();
  const span = ep.ns && ep.ns.length ? `messages ${ep.ns[0]} to ${ep.ns[ep.ns.length - 1]}` : '';
  return h('article', { class: 'rx-ex', 'data-exchange': ep.episode_id, tabindex: '-1' },
    h('h4', null, `Exchange ${ep.episode_id.replace(/^E0*/, '#')}${span ? `, ${span}` : ''}`),
    h('details', { class: 'cx-evidence pg-read' }, h('summary', null, icon('eye'), 'Read the messages (for a reviewer)'), h('ul', { class: 'cx-evs' }, evRows(ep, events))),
    ...qs, done);
}

function teachBlock(R, facts, sync) {
  const cid = nextId('rxc'), status = h('p', { class: 'small', role: 'status' }, '');
  const consent = h('input', { type: 'checkbox', id: cid });
  const btn = h('button', { class: 'btn btn-primary', type: 'button', disabled: true }, icon('download'), 'Make the teaching file for Ollama');
  const paint = () => { const n = checkedCount(R) + safetyChecked(R); btn.disabled = !(consent.checked && n > 0); status.textContent = countText(R); };
  sync.fn = paint;
  consent.addEventListener('change', paint);
  btn.addEventListener('click', () => {
    const events = (R.escalation && R.escalation.events) || [], lines = [];
    for (const [id, m] of marksOf(R)) {
      const a = {}; for (const k of KEYS) if (m[k] === 'right' || m[k] === 'wrong') a[k] = m[k];
      if (!Object.keys(a).length) continue;
      const f = facts.find((x) => x.ep.episode_id === id); if (!f) continue;
      lines.push(JSON.stringify({ task: 'escalation_exchange', exchange: id, ptb_said: { stage: f.ep.stage, start_message: m.startN, conflict_message: m.conflictN }, answers: a,
        messages: events.filter((e) => e.episode_id === id).map((e) => ({ n: e.n, speaker: e.speaker, target: e.target || null, kind: e.kind, codes: e.codes, text: e.quote || '' })) }));
    }
    for (const [id, v] of safetyMarksOf(R)) {
      if (v !== 'right' && v !== 'wrong') continue;
      const m = safetyMatches(R).find((x) => x.id === id); if (!m) continue;
      lines.push(JSON.stringify({ task: 'safety_match', match: id, detector: m.detector, status: m.status, answer: v, messages: (m.messages || []).map((n) => ({ n, speaker: ((R.safety.messages || {})[String(n)] || {}).speaker || null, text: ((R.safety.messages || {})[String(n)] || {}).quote || '' })) }));
    }
    if (!lines.length) return;
    const name = `ptb-escalation-teaching-${new Date().toISOString().slice(0, 10)}.jsonl`;
    const url = URL.createObjectURL(new Blob([`${lines.join('\n')}\n`], { type: 'application/x-ndjson' }));
    const a = h('a', { href: url, download: name }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 2000);
    status.textContent = `The file ${name} was saved to your Downloads folder. ${lines.length} ${lines.length === 1 ? 'item is' : 'items are'} in it.`;
  });
  paint();
  return h('div', { class: 'pg-teach' }, h('h4', null, 'Teach Ollama'),
    h('p', { class: 'hm-sub' }, 'Your answers can become a teaching file. It is made here, on this computer, and nothing is sent anywhere.'),
    h('label', { class: 'check', for: cid }, consent, h('span', null, 'Write a file with the messages of the exchanges I checked, what PTB marked and what I answered.')),
    btn, status);
}

// The section for the Review and teaching layer. Null when this chat has no marked exchange.
export function exchangesSection(R) {
  const facts = R ? exchangeFacts(R) : [], safety = safetyMatches(R);
  if (!facts.length && !safety.length) return null;
  const sync = { fn: null }, id = nextId('rx-h');
  const list = facts.slice(0, 12).map((f) => exchangeReview(f, R, () => sync.fn && sync.fn()));
  return h('section', { class: 'rva-card rx-card', 'aria-labelledby': id },
    h('h3', { id }, 'Exchanges and High Risk matches'),
    h('p', { class: 'muted' }, 'Say if PTB marked each exchange and each High Risk match right. Read the messages first. Not sure leaves the item out of the teaching file.'),
    facts.length ? h('h4', { class: 'rx-sub' }, 'Escalation exchanges') : null, h('div', { class: 'rx-list' }, list),
    safety.length ? h('h4', { class: 'rx-sub' }, 'High Risk matches') : null, safety.length ? h('div', { class: 'rx-list' }, safety.slice(0, 20).map((m) => safetyReview(m, R, () => sync.fn && sync.fn()))) : null,
    teachBlock(R, facts, sync),
    facts.length > 12 ? h('p', { class: 'small muted' }, `${facts.length - 12} more exchanges are not shown.`) : null);
}

// After the layer opens: go to the exchange that was asked for, if any.
export function focusExchange(root) {
  const id = S.reviewFocus; S.reviewFocus = '';
  const el = id && root ? [...root.querySelectorAll('[data-exchange]')].find((e) => e.getAttribute('data-exchange') === id) : null;          // compared, not put in a selector: no id can break the lookup
  if (el) { el.scrollIntoView({ block: 'start', behavior: 'instant' }); el.focus({ preventScroll: true }); }
}
