// The FEM tab of the Escalation page. FEM, the Felixa Escalation Model, is read beside the Core for the same chat and shown side by side. It is not the engine of the app: the Core stays as it is, and nothing here
// replaces it. FEM reads timing and reply links as well as words; without them it reads from words and message order only and says so. It has not been tested against human labels: no accuracy is claimed. Nothing is sent to a model, nothing is kept.
import { h } from './dom.js';
import { S } from './state.js';
import { api } from './api.js';
import { chartBlock } from './fem_chart.js';
import { demBlock } from './dem_panel.js';

const LEVEL = { S0: 0, S1: 1, S2: 2, S3: 3, S4: 4 };
const NAMES = ['Constructive or neutral', 'Emerging tension', 'Hostile incident', 'Escalating conflict', 'Breakdown'];
const QUIET = ['Nothing', 'Possibly ignored', 'Frozen out', 'Shut out'];
// How FEM agreed with three AI labellers on the last clean test (60 made-up chats nobody had seen, one local AI reader). Agreement with AI labels, NOT accuracy: there are no human labels. Source: docs/FEM_BUILD_LOG.md, third fresh set.
export const AGREEMENT = { chats: 60, loudWithinOne: 100, loudExact: 68, escalationPointWithinOne: 67, escalationPointChats: 6, falseEscalationShare: 27, falseEscalationFlags: 11, falseEscalationWrong: 3 };
export function agreementLines(a = AGREEMENT) {
  return [`Stage within one step of the AI labellers: ${a.loudWithinOne}% (exact: ${a.loudExact}%).`,
    `Escalating message within one message of theirs: ${a.escalationPointWithinOne}%, but only ${a.escalationPointChats} chats had one, so this is a rough guide.`,
    `Escalation flags that the labellers rated lower: ${a.falseEscalationWrong} of ${a.falseEscalationFlags} (${a.falseEscalationShare}%).`];
}
const states = new WeakMap();          // result -> 'loading' | 'failed'
const choice = { model: undefined, profile: '' };   // the reader the person picked: '' = word rules only, else an Ollama model of this computer; undefined = not chosen yet (the app's default model, if Ollama is there)

// The local models the AI reader may use: Ollama on this computer only (the chat does not leave it).
export function localModels(options) { const e = options && Array.isArray(options.engines) ? options.engines.find((x) => x.key === 'ollama') : null; return e && e.available && Array.isArray(e.models) ? e.models.map((m) => ({ id: m.id, label: m.label || m.id })) : []; }
export function defaultReader(options) { const e = options && Array.isArray(options.engines) ? options.engines.find((x) => x.key === 'ollama') : null; const ms = localModels(options); return e && e.default_model && ms.some((m) => m.id === e.default_model) ? e.default_model : (ms[0] ? ms[0].id : ''); }

// What the Core says: the highest stage and the first message at S2 and at S3 (from the stage after each message).
export function coreFacts(E) {
  const eps = E && Array.isArray(E.episodes) ? E.episodes : [];
  const tl = eps.flatMap((e) => (Array.isArray(e.stage_timeline) ? e.stage_timeline : []));
  const first = (lv) => { const hit = tl.filter((x) => (LEVEL[x.stage] || 0) >= lv).map((x) => x.n); return hit.length ? Math.min(...hit) : null; };
  const top = eps.reduce((m, e) => Math.max(m, LEVEL[e.stage] || 0), 0);
  return { stage: top, s1: first(1), s2: first(2), s3: first(3), s4: first(4) };
}

// A Toxic name for a counted message (names only; it never moves a stage). Joined by message number to the mark FEM made there, and only when the Toxic entry names the same finding (its ESC code matches the Pattern Library row of the mark). T is R.safety.toxic.
const ESC_OF_PL = { P02: 'ESC-02', P05: 'ESC-05', P08: 'ESC-10' };
export function toxicNameFor(mark, T) {
  if (!mark || !Array.isArray(mark.pattern) || !mark.pattern.length || !T || !Array.isArray(T.matches)) return '';
  const codes = new Set(mark.pattern.map((p) => ESC_OF_PL[p && p.id]).filter(Boolean));
  const hit = [...T.matches, ...(Array.isArray(T.promoted) ? T.promoted : [])].filter((m) => m && Array.isArray(m.messages) && m.messages.includes(mark.n) && m.esc_code && codes.has(m.esc_code) && (m.name || m.alert_name));
  return [...new Set(hit.map((m) => m.name || m.alert_name))].slice(0, 2).join(', ');
}

// What FEM says: the first message of each stage (the marks T, I, E, B, with the pattern name when there is one) and the quiet track. `read: false` carries the plain reason.
export function femFacts(F, T) {
  if (!F) return null;
  if (F.status !== 'read') return { read: false, failed: F.status === 'failed', reason: F.reason || 'FEM did not read this chat.' };
  const ex = Array.isArray(F.exchange_results) ? F.exchange_results : [];
  const by = ex.flatMap((x) => (x.loud && Array.isArray(x.loud.by_message) ? x.loud.by_message : []));
  const first = (lv) => { const hit = by.filter((s) => s.stage >= lv).map((s) => s.n); return hit.length ? Math.min(...hit) : null; };
  const marks = Array.isArray(F.marks) ? F.marks : [];
  const mk = (m, track) => { const hit = marks.filter((x) => x.mark === m && x.track === track).map((x) => x.n); return hit.length ? Math.min(...hit) : null; };
  // The name the pattern library gives the first message of a mark (a label only; it changes no stage and no mark). '' when the mark has none.
  const pat = (m) => { const hit = marks.filter((x) => x.mark === m && x.track === 'loud').sort((a, b) => a.n - b.n)[0]; const p = hit && Array.isArray(hit.pattern) ? hit.pattern[0] : null; const tx = toxicNameFor(hit, T); return p && p.name ? (tx ? `${p.name}: ${tx}` : p.name) : ''; };
  const quiet = ex.flatMap((x) => (Array.isArray(x.quiet) ? x.quiet : []));
  const qm = marks.filter((x) => x.mark === 'Q' && x.track === 'quiet').sort((a, b) => a.n - b.n)[0]; const quietPattern = qm && Array.isArray(qm.pattern) && qm.pattern[0] && qm.pattern[0].name ? qm.pattern[0].name : '';          // what the data showed (never why)
  return { read: true, s1Pattern: pat('T'), s2Pattern: pat('I'), s3Pattern: pat('E'), s4Pattern: pat('B'), stage: ex.reduce((m, x) => Math.max(m, (x.loud && x.loud.peak) || 0), 0), s1: first(1), s2: first(2), s3: first(3), s4: first(4), quiet: quiet.reduce((m, p) => Math.max(m, p.stage || 0), 0), quietMark: mk('Q', 'quiet'), quietPattern,
    orderOnly: F.mode === 'order_only', closeCall: ex.some((x) => x.loud && x.loud.close_call && x.loud.close_call.is) };
}

const at = (n) => (n == null ? 'none' : `message ${n}`);
const withName = (n, name) => (n != null && name ? `${at(n)} (${name})` : at(n));

export function differences(core, fem) {
  if (!fem || !fem.read) return [];
  const out = [];
  if (core.stage !== fem.stage) out.push(`The highest stage differs: the Core says S${core.stage}, FEM says S${fem.stage}.`);
  if (core.s2 !== fem.s2) out.push(`The first hostile message differs: the Core says ${at(core.s2)}, FEM says ${at(fem.s2)}.`);
  if (core.s3 !== fem.s3) out.push(`The first escalating message differs: the Core says ${at(core.s3)}, FEM says ${at(fem.s3)}.`);
  if (fem.quiet >= 1) out.push(`FEM's quiet track reached Q${fem.quiet} (${QUIET[fem.quiet].toLowerCase()}). The Core has no quiet track.`);
  return out;
}

function row(label, core, fem) { return h('tr', null, h('th', { scope: 'row' }, label), h('td', null, core), h('td', null, fem)); }

function analyticsBlock(a) {
  if (!a || !Array.isArray(a.speakers) || !a.speakers.length) return null;
  const rows = a.speakers.slice(0, 12).map((s) => h('tr', null, h('th', { scope: 'row' }, s.speaker), h('td', null, String(s.messages)), h('td', null, s.share == null ? 'unknown' : `${Math.round(s.share * 100)}%`), h('td', null, String(s.longest_run)),
    h('td', null, s.followed_by_another_speaker == null ? 'unknown' : `${Math.round(s.followed_by_another_speaker * 100)}%`)));
  return h('div', { class: 'fem-an' }, h('h3', null, 'The chat in numbers'), h('p', { class: 'hm-sub' }, 'From the order of messages and who wrote them. It does not say whether anything is hostile.'),
    h('table', { class: 'fem-table' }, h('thead', null, h('tr', null, h('th', null, 'Person'), h('th', null, 'Messages'), h('th', null, 'Share'), h('th', null, 'Longest run'), h('th', null, 'Followed by someone else'))), h('tbody', null, rows)),
    a.repeats && a.repeats.length ? h('p', { class: 'hm-sub' }, `${a.repeats.length} message${a.repeats.length === 1 ? '' : 's'} repeated word for word by the same person.`) : null);
}

// What the High Risk (safety) reading held for a person, for the same chat. A separate lane: it is read from the result as it is, never changes a stage or a mark, and is never an alert.
// `shown(status)` is the Sensitivity filter of the Safety page. Words about danger are never quoted here; only the alert name and the message numbers.
export function heldFacts(SF, shown = () => true) {
  if (!SF || !Array.isArray(SF.matches)) return { items: [], setAside: 0, flags: [] };
  const items = SF.matches.filter((m) => m && m.held && (m.group || 'safety') === 'safety' && shown(m.status)).map((m) => ({ name: m.alert_name || m.name || 'A pattern', ns: Array.isArray(m.messages) ? m.messages : [] }));
  const n = SF.summary && Number.isFinite(SF.summary.set_aside) ? SF.summary.set_aside : (Array.isArray(SF.set_aside) ? SF.set_aside.length : 0);
  const nameOf = (id) => { const m = SF.matches.find((x) => x && x.id === id); return m ? (m.alert_name || m.name || '') : ''; };
  const seen = new Set(), flags = [];          // the black flags: where the reading moves into High Risk, and every direct threat, pressure after a refusal, exposure threat, held identity papers and complete coercion match; once per message and name
  for (const x of (Array.isArray(SF.held) ? SF.held : [])) {
    if (!x || !Number.isFinite(x.n) || !shown(x.status)) continue;
    const name = nameOf(x.match), key = `${x.n}|${name}`;
    if (!seen.has(key)) { seen.add(key); flags.push({ n: x.n, name }); }
  }
  flags.sort((a, b) => a.n - b.n);
  return { items, setAside: n, flags };
}

function heldBlock(H) {
  if (!H.items.length && !H.setAside && !H.flags.length) return null;
  const where = (ns) => (ns.length > 1 ? `messages ${ns.join(', ')}` : ns.length ? `message ${ns[0]}` : 'no message number');
  const more = H.items.length - 8;
  return h('div', { class: 'fem-held', role: 'status' }, h('h3', null, 'Black Flags: held for a person'),
    H.items.length ? h('p', { class: 'hm-sub' }, 'The safety reading found wording a person should look at. None of it is an alert, and none of it changes a stage.') : null,
    H.flags.length ? h('div', null, h('p', { class: 'hm-sub' }, 'Each black flag marks a message where the chat moves into High Risk. A person should review it.'), h('ul', null, H.flags.map((f) => h('li', null, h('b', null, 'Black flag: '), `${f.name ? `${f.name}, ` : ''}message ${f.n}`)))) : null,
    H.items.length ? h('ul', null, H.items.slice(0, 8).map((x) => h('li', null, `${x.name}: ${where(x.ns)}`))) : null,
    more > 0 ? h('p', { class: 'hm-sub' }, `${more} more on the Safety page.`) : null,
    H.setAside ? h('p', { class: 'hm-sub' }, `${H.setAside} message${H.setAside === 1 ? ' was' : 's were'} set aside because of words about danger. FEM did not read ${H.setAside === 1 ? 'it' : 'them'}, so its stage may miss ${H.setAside === 1 ? 'it' : 'them'}.`) : null,
    h('p', { class: 'hm-sub' }, 'A match is about messages, never about a person.'));
}

// Which setting (profile) FEM read with and why: chosen in the tab, decided by the context, or General because nothing more specific fits. A setting moves thresholds, never what a sign means.
const PROFILE_LABEL = { general: 'General', gaming_adults: 'Gaming and adults', gaming_shooter: 'Shooters and battle royale', gaming_team: 'Team strategy games', gaming_casual: 'Casual, co-op and family games', kids: 'Kids' };
export function profileLine(F) {
  if (!F || !F.profile || !F.profile.name) return '';
  const label = PROFILE_LABEL[F.profile.name] || 'General';
  if (F.profile_source === 'chosen') return `Read with the ${label} setting, as you chose.`;
  if (F.profile_source === 'context') return `Read with the ${label} setting, from the context you picked.`;
  return `Read with the ${label} setting. No more specific setting fits this context.`;
}

// Which engine's stages the other pages of the app show now (step H). Off by default: the Core's. The Predictions pages always keep the Core's answer until the outlook exists.
export const stagesApplied = (R) => !!R && (R.femApplied !== undefined ? !!R.femApplied : !!(R.escalation && R.escalation.stage_source && R.escalation.stage_source.engine === 'felixa_fem'));
export function stagesLine(R) {
  return stagesApplied(R) ? "The Escalation, Conflict and related pages now show FEM's stages. The Predictions pages still use the Core." : "The other pages show the Core's stages.";
}

const readerNow = () => (choice.model === undefined ? defaultReader(S.options) : choice.model);

// Reads the chat with FEM (the AI reader if one is chosen), puts FEM's stages into the pages and repaints. Used by the first read and by "Read again with the AI reader".
function runRead(R, repaint) {
  states.set(R, 'loading'); repaint();
  api.jobFem(S.jobId, readerNow() || null, choice.profile || null).then((got) => { if (S.result !== R) return; if (got.fem) R.fem = got.fem; R.dem = got.dem || null; if (got.escalation && got.escalation.stage_source && got.escalation.stage_source.engine === 'felixa_fem') { R.escalation_core = got.escalation_core || R.escalation_core || R.escalation; R.escalation = got.escalation; R.femApplied = true; R.escalation_fem = got.escalation; } else if (got.escalation && !R.escalation) R.escalation = got.escalation; if (got.times && !R.times) R.times = got.times; states.delete(R); repaint(); })
    .catch(() => { if (S.result !== R) return; states.set(R, 'failed'); repaint(); });
}

// A read without the AI reader finds much less. When the run used word rules only and Ollama is there, offer one button to read again with the AI reader (the app's default model unless the person picked another).
export const canReread = (R, options) => !!(R && R.fem && !R.fem.reader && R.fem.status === 'read' && localModels(options).length && defaultReader(options));
function rereadBlock(R, repaint) {
  const st = states.get(R); if (!canReread(R, S.options) || !S.jobId) return null;
  return h('div', { class: 'esc-note fem-reread', role: 'status' }, h('p', null, 'This reading used word rules only. The AI reader on this computer finds much more. Your text does not leave this computer.'),
    h('button', { class: 'btn btn-primary', type: 'button', disabled: st === 'loading', on: { click: () => { if (choice.model === undefined || choice.model === '') choice.model = defaultReader(S.options); runRead(R, repaint); } } }, st === 'loading' ? 'Reading with the AI reader...' : 'Read again with the AI reader'),
    st === 'failed' ? h('p', { class: 'field-error', role: 'alert' }, 'The AI reader could not read this chat now. Nothing is shown as calm. You can try again.') : null);
}

export function femPanel(R, repaint, shown) {
  const intro = h('p', { class: 'hm-sub' }, 'FEM runs beside the Core. It reads times and reply links as well as words. A chat without them is still read, from words and message order only, and it says so. It has not been checked against human labels, so no claim is made that it is right.');
  const wrap = (...kids) => [h('section', { class: 'esc-card fem-card', 'aria-labelledby': 'fem-h' }, h('h2', { id: 'fem-h' }, 'FEM beside the Core'), intro, ...kids)];
  const st = states.get(R);
  if (!R.fem) {
    const btn = h('button', { class: 'btn btn-primary', type: 'button', disabled: st === 'loading' || !S.jobId, on: { click: () => runRead(R, repaint) } }, st === 'loading' ? 'Reading with FEM...' : 'Read this chat with FEM');
    const ms = localModels(S.options), pick = h('select', { class: 'input fem-reader', 'aria-label': 'How FEM reads the chat', on: { change: (e) => { choice.model = e.target.value; repaint(); } } },
      h('option', { value: '', selected: readerNow() === '' }, 'Word rules only (no AI)'), ms.map((m) => h('option', { value: m.id, selected: readerNow() === m.id }, `AI reader on this computer: ${m.label}`)));
    const setPick = h('select', { class: 'input fem-reader', 'aria-label': 'The setting FEM reads with', on: { change: (e) => { choice.profile = e.target.value; repaint(); } } },
      h('option', { value: '', selected: !choice.profile }, 'Automatic: from the context'), h('option', { value: 'general', selected: choice.profile === 'general' }, 'General'), h('option', { value: 'gaming_adults', selected: choice.profile === 'gaming_adults' }, 'Gaming and adults'), h('option', { value: 'gaming_shooter', selected: choice.profile === 'gaming_shooter' }, 'Shooters and battle royale (Fortnite, Call of Duty)'), h('option', { value: 'gaming_team', selected: choice.profile === 'gaming_team' }, 'Team strategy games (League, Dota, Overwatch)'), h('option', { value: 'gaming_casual', selected: choice.profile === 'gaming_casual' }, 'Casual, co-op and family games (Minecraft, Roblox)'), h('option', { value: 'kids', selected: choice.profile === 'kids' }, 'Kids'));
    const how = h('p', { class: 'hm-sub' }, ms.length ? 'The AI reader runs on Ollama on this computer. Your text does not leave it. It is slower than word rules and finds much more. If it does not work, FEM says so and shows nothing as calm.' : 'The AI reader needs Ollama on this computer. It was not found, so FEM reads with word rules only.');
    return wrap(ms.length ? h('div', { class: 'fem-pick' }, h('label', { class: 'hm-sub' }, 'Read with'), pick) : null, h('div', { class: 'fem-pick' }, h('label', { class: 'hm-sub' }, 'Setting'), setPick), h('p', { class: 'hm-sub' }, 'A setting moves how much counts as a warning sign. It never changes what a sign means, and it never changes the High Risk lane.'), how, btn, st === 'failed' ? h('p', { class: 'field-error', role: 'alert' }, 'FEM could not read this chat now. Nothing is shown as calm. You can try again.') : null,
      !S.jobId ? h('p', { class: 'hm-sub' }, 'The chat is no longer on the server, so FEM cannot read it. Run the analysis again.') : null);
  }
  const F = femFacts(R.fem, R.safety && R.safety.toxic), C = coreFacts(R.escalation_core || R.escalationCore || R.escalation), HF = heldFacts(R.safety, shown), HB = heldBlock(HF), CH = chartBlock(R.fem, R.safety, [...HF.flags.map((f) => f.n), ...HF.items.flatMap((i) => i.ns)], ((R.tracks || []).find((t) => t && t.key === 'empathy') || {}).marked || [], R.times);
  const A = analyticsBlock(R.fem.analytics);
  if (!F.read) return wrap(h('div', { class: 'esc-note', role: 'status' }, h('p', null, h('b', null, F.failed ? 'FEM could not read this chat.' : 'FEM did not read this chat.')), h('p', null, F.reason),
    h('p', null, `The Core read it on words alone and says S${C.stage}. FEM gives no stage and no risk here, and this is not "calm".`)), HB, A);
  const diffs = differences(C, F); const rd = R.fem.reader ? h('p', { class: 'hm-sub' }, `Read with the AI reader ${R.fem.reader.model}: ${R.fem.reader.messages_read} of ${R.fem.reader.messages_total} messages` + (R.fem.reader.failed_windows ? `. ${R.fem.reader.failed_windows} of ${R.fem.reader.windows} parts did not work; those messages were read by word rules only.` : '.')) : h('p', { class: 'hm-sub' }, 'Read with word rules only (no AI).');
  const apply = h('div', { class: 'fem-apply' }, h('label', { class: 'hm-sub' }, h('input', { type: 'checkbox', checked: stagesApplied(R), disabled: !R.escalation_core && !S.jobId, on: { change: (e) => {
    const on = e.target.checked;
    if (R.escalation_core) {          // both answers are in the result: switch without asking the server
      if (!R.escalation_fem && stagesApplied(R)) R.escalation_fem = R.escalation;
      R.escalation = on ? (R.escalation_fem || R.escalation) : R.escalation_core; R.femApplied = on; repaint(); return;
    }
    api.jobFemStages(S.jobId, on).then((got) => { if (S.result !== R || !got.escalation) return; if (!R.escalation_core) R.escalation_core = R.escalation; R.escalation = got.escalation; R.femApplied = on; repaint(); }).catch(() => { e.target.checked = !on; });
  } } }), " Show FEM's stages on the other pages"), h('p', { class: 'hm-sub' }, stagesLine(R)));
  return wrap(CH, apply, h('table', { class: 'fem-table', 'aria-label': 'The Core and FEM side by side' }, h('thead', null, h('tr', null, h('th', null, ''), h('th', null, 'Core'), h('th', null, 'FEM'))),
    h('tbody', null,
      row('Highest stage', `S${C.stage}: ${NAMES[C.stage]}`, `S${F.stage}: ${NAMES[F.stage]}`),
      row('S1 Tension (T): first sign of tension', at(C.s1), withName(F.s1, F.s1Pattern)),
      row('S2 Incident (I): first hostile message', at(C.s2), withName(F.s2, F.s2Pattern)),
      row('S3 Escalation (E): it feeds itself', at(C.s3), withName(F.s3, F.s3Pattern)),
      row('S4 Breakdown (B)', at(C.s4), withName(F.s4, F.s4Pattern)),
      row('Quiet track (Q): frozen out', 'not given', F.orderOnly ? 'Off: no times' : F.quiet ? `Q${F.quiet}: ${QUIET[F.quiet]}${F.quietMark != null ? ` (from message ${F.quietMark}${F.quietPattern ? `: ${F.quietPattern}` : ''})` : ''}` : 'Q0: Nothing'))),
    rereadBlock(R, repaint), rd, h('p', { class: 'hm-sub' }, profileLine(R.fem)), R.fem.reader_failed ? h('p', { class: 'esc-note', role: 'status' }, 'The AI reader did not work for this chat, so it was read with word rules only. Word rules find much less: treat the stage as weaker.') : null, F.orderOnly ? h('p', { class: 'esc-note', role: 'status' }, R.fem.read_basis || 'Read from words and message order only.') : null,
    F.closeCall ? h('p', { class: 'esc-note', role: 'status' }, 'This is a close call. The stage sits on the border between S2 and S3 and rests on the least evidence that moves it over. A different reader could draw the line one stage away.') : null,
    HB,
    demBlock(R.dem),
    h('div', { class: 'fem-diff', role: 'status' }, diffs.length ? diffs.map((d) => h('p', null, d)) : h('p', null, 'The Core and FEM agree on the stage and the escalating message here.')),
    h('p', { class: 'hm-sub' }, 'Neither is shown to be right: there are no human labels for this chat. The quiet track describes a pattern and cannot tell busy from ignoring.'),
    h('div', { class: 'fem-agree' }, h('h3', null, 'How FEM agreed with AI labellers'), h('p', { class: 'hm-sub' }, `On ${AGREEMENT.chats} made-up chats nobody had seen. This is only how closely it matched AI labels, not a measure of being right. It has not been checked against human labels.`), h('ul', null, agreementLines().map((l) => h('li', null, l)))), A);
}
