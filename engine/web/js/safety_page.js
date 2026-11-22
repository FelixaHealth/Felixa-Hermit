// The High Risk page (FELIXA High Risk, FBSI): messages that match a pattern which can come before harm, each one HELD for a person to review. Nothing here raises an alert and nothing is validated: no named reviewer,
// second reviewer or emergency protocol exists. It describes messages, never people; it quotes only behind a reviewer-only click. It uses the result that is in memory (result.safety) and keeps nothing.
// Only the analysis is here (held matches, questions, the Sensitivity meter, the AI reading). What it reads and the 55 alerts are reference data, in About (js/about_highrisk.js).
import { h, mount, nextId } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { api } from './api.js';
import { sensitivityBar, levelNow } from './sens.js';
import { openReview } from './review_open.js';
import { relatedBack } from './related.js';
import { openHelp } from './ui.js';

const num = (v) => Number(v) || 0;
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
export const SAFETY_SAYS = ['Only matches that could become an alert and call for an urgent look.', 'Also patterns that came back more than once.', 'Also questions to ask about single messages.', 'Everything the detectors read, including small signs.'];
const STATUS_FROM = { urgent_human_review: 1, concerning_pattern: 2, needs_clarification: 3, observed: 4 };
export const statusShown = (status, lv) => (STATUS_FROM[status] || 4) <= lv;                 // what the Sensitivity meter keeps: Careful, urgent review only; Balanced adds repeated patterns; Sensitive adds questions
const URGENCY = { urgent_review: 'Urgent review', priority_review: 'Priority review', routine_review: 'Routine review' };
const STATUS_WORDS = { urgent_human_review: 'Held for a person to review', concerning_pattern: 'A pattern that came back, held for review', needs_clarification: 'A question to ask', observed: 'Seen, held for review', protective: 'A protective move' };
const when = (t) => { if (t == null) return ''; const d = new Date(Number(t) * 1000); return Number.isNaN(d.getTime()) ? '' : d.toLocaleString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false }); };
const note = (text, ...kids) => h('div', { class: 'esc-note' }, h('p', null, text), ...kids);
const FOOT = 'Finding nothing here does not mean a chat is safe. The word rules catch few cases. If someone may be in danger now, contact the right help instead of waiting for this page.';

function box(cls, title, sub) { return h('div', { class: `sf-box ${cls}` }, h('b', null, title), sub ? h('span', null, sub) : null); }
export function candidateCard(m, SF, ctx, opts = {}) {
  const WORDS = opts.words || STATUS_WORDS;
  const ns = m.messages || [], key = ns[ns.length - 1], earlier = ns.slice(0, -1);
  const rows = ns.concat(m.counter || []).filter((n, i, a) => a.indexOf(n) === i).sort((a, b) => a - b).map((n) => { const q = (SF.messages || {})[String(n)] || {}; return h('li', { class: 'cx-ev' }, h('span', { class: 'cx-ev-head' }, `Message ${n}${q.t != null ? ` · ${when(q.t)}` : ''}${q.speaker ? ` · ${q.speaker}` : ''}`), h('q', { class: 'cx-quote' }, q.quote || '')); });
  const at = (SF.messages || {})[String(key)] || {};
  return h('article', { class: `sf-card ${m.status === 'urgent_human_review' ? 'hot' : ''}`, 'data-match': m.id, 'data-detector': m.detector },
    h('div', { class: 'sf-head' }, h('h3', null, m.name), h('span', { class: `sf-chip${opts.soft ? ' soft' : ''}` }, WORDS[m.status] || 'Held for review'), m.source === 'ai' ? h('span', { class: 'sf-chip ai' }, 'Read by the AI') : null, m.characteristic_label ? h('span', { class: 'sf-chip ai' }, m.characteristic_label) : null, opts.soft ? null : h('span', { class: 'muted small' }, URGENCY[m.urgency] || '')),
    h('p', { class: 'hm-sub' }, `${ns.length > 1 ? `Messages ${ns.join(', ')}` : `Message ${key}`}${at.t != null ? `, ${when(at.t)}` : ''}.${m.alert_name ? ` Matches the definition: ${m.alert_name} (${m.alert_id}).` : ''}`),
    h('div', { class: 'sf-diagram', role: 'img', 'aria-label': `Pattern: ${earlier.length ? `earlier messages ${earlier.join(', ')}; ` : ''}the act: ${(m.act_labels || []).join(', ')}; review asked for: ${URGENCY[m.urgency] || 'review'}, held.` },
      box('c0', 'Earlier messages', earlier.length ? `Messages ${earlier.join(', ')}` : 'None: one message is enough'), h('span', { class: 'sf-arrow', 'aria-hidden': 'true' }, icon('arrow-right')),
      box('c1', 'The act', (m.act_labels || []).join(' · ') || 'Read from the wording'), h('span', { class: 'sf-arrow', 'aria-hidden': 'true' }, icon('arrow-right')),
      box('c2', opts.soft ? 'What to do' : 'Review asked for', opts.soft ? 'Read the messages and think about it' : `${URGENCY[m.urgency] || 'Review'}, held`)),
    m.questions && m.questions.length ? h('div', { class: 'sf-q' }, h('h4', null, 'Questions to ask'), h('ul', { class: 'st-list' }, m.questions.map((q) => h('li', null, q)))) : null,
    m.alternatives && m.alternatives.length ? h('div', { class: 'sf-q' }, h('h4', null, 'It could also be'), h('ul', { class: 'st-list' }, m.alternatives.map((q) => h('li', null, q)))) : null,
    m.note ? h('p', { class: 'small muted' }, m.note) : null,
    h('details', { class: 'cx-evidence no-print pg-read' }, h('summary', null, icon('eye'), 'Read the messages (for a reviewer)'), h('ul', { class: 'cx-evs' }, rows)),
    m.valence === 'risk' && !opts.soft ? h('div', { class: 'pg-act no-print' }, h('button', { class: 'btn', type: 'button', 'data-review-match': m.id, on: { click: () => openReview(m.id) } }, icon('check'), 'Review this match (in Review)')) : null,
    h('p', { class: 'small muted' }, opts.soft ? 'Confidence: unassessed. This is a pattern in the wording, not a conclusion about anyone.' : 'Confidence: unassessed. This is something for a person to look at, not a conclusion about anyone.'));
}

// ---- the AI reading (coercion): a local model proposes, code proves; the person starts it, sees the time and can stop it ------------------------------------------------------------------------------------------
const ai = { opts: null, engine: '', consent: false, model: '', state: 'idle', done: 0, total: 0, seconds: 0, error: '', timer: null, loading: false, passes: { coercion: true, hate: true } };
const PASS_NAMES = { coercion: 'Coercion', hate: 'Violence and hate' };
const timeWords = (s) => (s < 90 ? `${Math.max(5, Math.round(s / 5) * 5)} seconds` : `${Math.round(s / 60)} minutes`);
function mergeAi(R, res) {
  const SF = R.safety;
  SF.matches = SF.matches.filter((m) => m.source !== 'ai').concat(res.matches || []);
  SF.held = SF.held.filter((x) => x.detector !== 'AI').concat(res.held || []);
  SF.messages = { ...SF.messages, ...(res.messages || {}) };
  SF.ai = { model: res.model, seconds: res.seconds, windows: res.windows, failed: res.failed };
  const risk = SF.matches.filter((m) => m.valence === 'risk');
  Object.assign(SF.summary, { matches: SF.matches.length, held: risk.length, clarifications: risk.filter((m) => m.status === 'needs_clarification').length });
}
function pollAi(R) {
  clearInterval(ai.timer);
  ai.timer = setInterval(async () => {
    try {
      const st = await api.safetyReadStatus(S.jobId);
      Object.assign(ai, { done: st.done, total: st.total, seconds: st.seconds });
      if (st.state !== 'running') {
        clearInterval(ai.timer); ai.state = 'idle';
        if (st.state === 'error') ai.error = st.error === 'ollama_unreachable' ? 'The local Ollama stopped answering.' : 'The AI reading did not work. Nothing was changed.';
        if (st.result && S.result === R) mergeAi(R, st.result);
      }
    } catch (e) { clearInterval(ai.timer); ai.state = 'idle'; ai.error = 'The AI reading could not be followed. Nothing was changed.'; }
    repaint();
  }, 1500);
}
function aiCard(SF) {
  const R = S.result, m = ai.opts && ai.opts.models ? ai.opts.models : null;
  if (!ai.opts && !ai.loading) { ai.loading = true; api.safetyAiOptions().then((o) => { ai.opts = o; ai.engine = ai.engine || (o.claude && o.claude.available ? 'claude_cli' : 'ollama'); ai.model = ai.model || (ai.engine === 'claude_cli' ? o.claude.default : o.default) || ''; }).catch(() => { ai.opts = { models: [] }; }).finally(() => { ai.loading = false; repaint(); }); }
  const done = SF.ai, n = num(SF.summary && SF.summary.read), id = nextId('sai');
  const body = [h('p', { class: 'hm-sub' }, 'Word rules find few cases. An AI can read what messages do, such as a hint of a threat. Code then checks every claim: the words must be in the message, the speaker must mean it, and a demand must be tied to it.')];
  if (ai.state === 'running') {
    body.push(h('p', { role: 'status', class: 'sf-ai-status' }, `Reading with ${ai.model}: part ${Math.min(ai.done + 1, Math.max(1, ai.total))} of ${Math.max(1, ai.total)}, ${ai.seconds} s so far.`),
      h('button', { class: 'btn', type: 'button', on: { click: () => { api.safetyReadStop(S.jobId).catch(() => {}); } } }, icon('x'), 'Stop reading'));
  } else if (!m) body.push(h('p', { class: 'small muted' }, 'Looking for local models.'));
  else if (!m.length && !(ai.opts && ai.opts.claude && ai.opts.claude.available)) body.push(note('Neither the Claude command nor a local Ollama model was found, so the AI cannot read. Start one and open this page again.'));
  else {
    const cl = ai.opts.claude && ai.opts.claude.available ? ai.opts.claude : null, useC = !!cl && (ai.engine === 'claude_cli' || !m.length);
    if (useC && ai.engine !== 'claude_cli') ai.engine = 'claude_cli';
    const list = useC ? cl.models.map((x) => ({ ...x, advice: '' })) : m;
    if (!list.some((x) => x.id === ai.model)) ai.model = useC ? cl.default : (ai.opts.default || (m[0] && m[0].id) || '');
    const spm = useC ? cl.seconds_per_message : (m.find((x) => x.id === ai.model) || m[0]).seconds_per_message, chosen = Object.keys(PASS_NAMES).filter((k) => ai.passes[k]);
    if (cl && m.length) body.push(h('div', { class: 'sf-ai-row', role: 'group', 'aria-label': 'Which AI reads' }, h('span', { class: 'esc-step-label' }, 'Engine'), ...[['claude_cli', 'Claude (your Claude login)'], ['ollama', 'On this computer (Ollama)']].map(([k, label]) => { const cid = nextId('sae'); return h('label', { class: 'check', for: cid }, h('input', { type: 'radio', name: 'sf-engine', id: cid, checked: ai.engine === k, on: { change: () => { ai.engine = k; ai.model = ''; ai.error = ''; repaint(); } } }), h('span', null, label)); })));
    body.push(h('div', { class: 'sf-ai-row', role: 'group', 'aria-label': 'What to read for' }, h('span', { class: 'esc-step-label' }, 'Read for'), ...Object.entries(PASS_NAMES).map(([k, label]) => { const cid = nextId('sap'); return h('label', { class: 'check', for: cid }, h('input', { type: 'checkbox', id: cid, checked: ai.passes[k], on: { change: (e) => { ai.passes[k] = e.target.checked; ai.error = ''; repaint(); } } }), h('span', null, label)); })),
      h('div', { class: 'sf-ai-row' }, h('label', { for: id, class: 'esc-step-label' }, 'Model'),
      h('select', { class: 'input', id, on: { change: (e) => { ai.model = e.target.value; ai.error = ''; repaint(); } } }, list.map((x) => h('option', { value: x.id, selected: x.id === ai.model }, x.advice ? `${x.label} · ${x.advice}` : x.label))),
      h('button', { class: 'btn btn-primary', type: 'button', 'data-ai-read': '', on: { click: async () => { ai.error = ''; if (!chosen.length) { ai.error = 'Pick at least one thing to read for.'; repaint(); return; } if (useC && !ai.consent) { ai.error = 'Tick the box first: the text goes to Anthropic.'; repaint(); return; } try { await api.safetyReadStart(S.jobId, ai.model, chosen, useC ? { engine: 'claude_cli', consent: true } : {}); Object.assign(ai, { state: 'running', done: 0, total: 0, seconds: 0 }); pollAi(R); } catch (e) { ai.error = (e && e.message) || 'The AI reading could not start.'; } repaint(); } } }, icon('sparkle'), done ? 'Read again' : 'Read with the AI')),
      useC ? h('label', { class: 'check', for: `${id}c` }, h('input', { type: 'checkbox', id: `${id}c`, checked: ai.consent, on: { change: (e) => { ai.consent = e.target.checked; ai.error = ''; } } }), h('span', null, cl.consent_text)) : null,
      h('p', { class: 'small muted' }, `About ${timeWords(n * spm * Math.max(1, chosen.length) * (ai.passes.hate ? 1.1 : 1))} for ${n.toLocaleString('en-US')} messages. ${useC ? 'The text goes to Anthropic through your Claude login.' : 'Nothing leaves this computer.'}`));
  }
  if (ai.error) body.push(h('p', { class: 'field-error', role: 'alert' }, ai.error));
  if (done && ai.state !== 'running') body.push(h('p', { class: 'sf-ai-done' }, icon('check'), `Read by ${done.model} in ${timeWords(done.seconds)}${done.failed ? `. ${done.failed} ${done.failed === 1 ? 'part' : 'parts'} could not be read` : ''}. ${SF.matches.filter((x) => x.source === 'ai').length} matches added. Every one is still held for a person.`));
  return h('section', { class: 'esc-card sf-ai no-print', 'aria-labelledby': 'sf-ai-h' }, h('h2', { id: 'sf-ai-h' }, 'Read with an AI'), ...body);
}

function heldPanel(SF, ctx) {  // High Risk: coercion and danger, everything held
  const lv = levelNow(), all = SF.matches || [], risk = all.filter((m) => m.valence === 'risk' && statusShown(m.status, lv)), prot = all.filter((m) => m.valence !== 'risk');
  const hiddenN = all.filter((m) => m.valence === 'risk').length - risk.length, sm = SF.summary || {};
  const tile = (cls, label, big, unit, sub) => h('div', { class: `esc-sum ${cls}` }, h('p', { class: 'hm-l' }, label), h('p', { class: 'hm-big' }, String(big), h('span', null, unit)), sub ? h('p', { class: 'hm-sub' }, sub) : null);
  const sums = h('div', { class: 'esc-sums' },
    tile('red', 'Held for review', risk.filter((m) => m.status !== 'needs_clarification').length, ' matches', 'A person looks at each one. None is an alert.'),
    tile('', 'Questions to ask', risk.filter((m) => m.status === 'needs_clarification').length, ' questions', 'Single messages that call for a question.'),
    tile('', 'Detectors that read', (SF.ran || []).length, ' detectors', 'Threats, exposure, pressure after a refusal, secrecy, held papers.'),
    tile('', 'Set aside', num(sm.set_aside), ' messages', 'Words about danger are read here and never quoted.'));
  return [sums, S.jobId ? aiCard(SF) : null,
    h('section', { class: 'esc-card', 'aria-labelledby': 'sf-h' }, h('h2', { id: 'sf-h' }, 'Held for review'),
      risk.length ? h('div', { class: 'sf-list' }, risk.map((m) => candidateCard(m, SF, ctx))) : h('p', { class: 'hm-sub' }, hiddenN ? `Nothing shows at this level. ${plural(hiddenN, 'match', 'matches')} show at a higher level of the meter.` : 'Nothing in this chat matched. This does not mean a chat is safe.'),
      hiddenN && risk.length ? h('p', { class: 'small muted' }, `${plural(hiddenN, 'more match', 'more matches')} show at a higher level of the meter.`) : null),
    h('ul', { class: 'cx-notes' }, (SF.limits || []).map((t) => h('li', { class: 'small muted' }, t)))];
}

let page = null, current = null;
let repaint = () => redraw();                                      // what draws the page that is open (the Conflict page uses the loaders of this file too)
function redraw() { if (page && page.isConnected && current) { const y = document.getElementById('main'); const top = y ? y.scrollTop : 0; mount(page, ...current()); if (y) y.scrollTop = top; } }

export function viewSafety(ctx) {
  repaint = () => redraw();
  const R = S.result, meta = { title: 'High Risk', lead: '', hidden: false };
  const lead = h('p', { class: 'esc-lead' }, 'Messages that match a pattern which can come before harm. Each one is held for a person to look at. Nothing raises an alert.');
  if (!R) return { body: h('div', { class: 'esc-page' }, lead, note('There is no analysis in this visit yet. Run a chat to see High Risk here.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('upload') } }, icon('upload'), 'Start an analysis'))), hideFoot: true, eyebrow: 'Results', meta };
  const SF = R.safety;
  page = h('div', { class: 'esc-page' });
  current = () => {
    const body = !SF ? [note('High Risk was not read for this analysis. Run the chat again to see it here.', h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('upload') } }, icon('upload'), 'Start an analysis'))] : heldPanel(SF, ctx);
    const sens = SF ? sensitivityBar((n) => SAFETY_SAYS[n - 1], () => redraw()) : null;
    const info = h('button', { class: 'cf-info no-print', type: 'button', title: 'What High Risk reads', 'aria-label': 'What High Risk reads', on: { click: (e) => openHelp(e.currentTarget, 'highrisk') } }, icon('info'));
    return [relatedBack('safety'), h('div', { class: 'cf-top' }, h('div', { class: 'cf-top-l' }, lead), h('div', { class: 'cf-top-r no-print' }, info)), sens, h('div', { id: 'sf-panel' }, ...body), h('p', { class: 'hm-sub sf-foot' }, icon('info'), FOOT)];
  };
  mount(page, ...current());
  return { body: page, hideFoot: true, eyebrow: 'Results', meta };
}
