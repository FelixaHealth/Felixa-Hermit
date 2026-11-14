// The fake server of the teaching routes for ?mock=1 (the real ones are server/ptb_app/teach_routes.py). Made-up lines only. It answers like the server: nothing is kept without the tick, an answer must fit the message,
// the export needs the consent tick, and a forgotten run answers "not kept". The masked text is a few made-up lines in the same shape ("[name]" and "[email]" in place of names and contact details).
import { TEACH_CONSENT, TEACH_TICK, TEACH_EMP_TAGS, TEACH_EMP_GROUPS } from './wording.js';

const err = (status, code, message) => { const e = new Error(message); e.code = code; e.status = status; return e; };
const NAMES = { conflict: 'Conflict', escalation: 'Escalation', empathy: 'Empathy', moral: 'Moral disengagement', passive: 'Passive aggressive' };
const LINES = ['You never listen to me.', 'I disagree, that is not what happened.', 'Per my last email, the report is due.', 'Must be nice to have free time.', 'Stop blaming me.', 'It is not my fault, [name] told me to.',
  'Send it to [email] when you can.', 'I understand, that sounds hard.', 'Fine. Whatever you want.', 'Everyone does it, it is no big deal.', 'Can you send the file?', 'Thanks, got it.', 'Okay.', 'See you at five.'];
const kept = new Map();                                    // job id -> { answers: {track: {n: answer}}, emp: {n: {answer, tag}}, forgotten }
// The Empathy part (the reading is a pass of its own): 30 made-up messages, each with the tags the AI gave it. The first 20 carry a tag (13 of them a care tag), the last 10 carry none; a few are failures and a few are moments of distress with the reply that decided them.
const EMP_TAGS = Object.keys(TEACH_EMP_TAGS), tagInfo = (key) => ({ key, name: TEACH_EMP_TAGS[key] });
const EMP_GROUP = { recognition: 'care', perspective: 'care', validation: 'care', concern: 'care', support: 'care', distress: 'distress', 'failure:dismiss': 'failure', 'failure:mock': 'failure', 'failure:minimize': 'failure', 'failure:exploit': 'failure' };
const EMP_GIVEN = [['distress'], ['recognition', 'support'], ['failure:dismiss'], ['concern'], ['validation'], ['failure:minimize'], ['perspective'], ['support'], ['distress'], ['failure:mock'], ['recognition'], ['failure:exploit'], ['concern', 'support'], ['recognition'], ['validation'], ['support'], ['distress'], ['recognition', 'concern'], ['support'], ['concern']];
function empRows() {
  const out = [];
  for (let i = 0; i < 30; i++) {
    const n = 101 + 3 * i, tags = i < EMP_GIVEN.length ? EMP_GIVEN[i] : [];
    out.push({ n, tagged: tags.length > 0, tags: tags.map(tagInfo), before: [{ n: n - 2, who: 'P1', text: LINES[(i + 3) % LINES.length] }, { n: n - 1, who: 'P2', text: LINES[(i + 5) % LINES.length] }], who: i % 2 ? 'P2' : 'P1', text: LINES[(i + 1) % LINES.length],
      ...(i === 0 ? { reply: { who: 'P2', text: 'That sounds really hard. I am here.', tags: [tagInfo('recognition'), tagInfo('support')] } } : {}) });
  }
  return out;
}
const empAnswers = (s) => (s.emp = s.emp || {});
function empStatus(s) {
  const rows = empRows(), a = empAnswers(s), c = { right: 0, wrong: 0, not_sure: 0, add: 0 }; Object.values(a).forEach((v) => { c[v.answer] += 1; });
  const of = { care: 0, failure: 0, distress: 0 }, ag = { care: 0, failure: 0, distress: 0 };
  rows.forEach((r) => { const v = a[r.n]; if (!v || !['right', 'wrong'].includes(v.answer)) return; new Set(r.tags.map((t) => EMP_GROUP[t.key])).forEach((g) => { of[g] += 1; if (v.answer === 'right') ag[g] += 1; }); });
  const agreement = Object.fromEntries(Object.keys(of).map((g) => [g, of[g] >= 10 ? { agreed: ag[g], of: of[g], text: `You agreed with ${ag[g]} of ${of[g]} readings you checked.` } : null]));
  return { name: 'Empathy', messages: 90, marks: EMP_GIVEN.length, checked: c, asked: rows.length, agreement, group_names: { ...TEACH_EMP_GROUPS }, tags: EMP_TAGS.map((key) => ({ ...tagInfo(key), group: EMP_GROUP[key] })) };
}
const FOLDER = '/Users/you/Library/Application Support/PTB/exports';

function rowsOf(track, keys) {
  const k = keys.indexOf(track) + 1, out = [];
  for (let i = 0; i < 21; i++) {
    const n = 20 * k + 3 * i + 4, marked = i < 11;
    out.push({ n, marked, kind: i < 8 ? 'likely' : i < 11 ? 'clear' : 'unmarked', before: [{ n: n - 2, who: 'P1', text: LINES[(i + 3) % LINES.length] }, { n: n - 1, who: 'P2', text: LINES[(i + 5) % LINES.length] }], who: i % 2 ? 'P2' : 'P1', text: LINES[(i + k) % LINES.length] });
  }
  return out;
}

const tracksOf = (j) => (j.req.tracks || []).filter((t) => t !== 'empathy');          // Empathy has its own pass and its own group: it is not a track of the old Tracks pass
function statusOf(id, j, s) {
  const keys = tracksOf(j), a = s.answers;
  const tracks = keys.map((key) => {
    const c = { right: 0, wrong: 0, not_sure: 0, add: 0 }; Object.values(a[key] || {}).forEach((v) => { c[v] += 1; });
    const of = c.right + c.wrong;
    return { key, name: NAMES[key], marks_clear: 3, marks_likely: 8, marks: 11, checked: c, asked: 21, agreement: of >= 10 ? { agreed: c.right, of, text: `You agreed with ${c.right} of ${of} marks you checked.` } : null };
  });
  const emp = (j.req.tracks || []).includes('empathy') ? empStatus(s) : null, ec = emp ? emp.checked.right + emp.checked.wrong + emp.checked.add : 0;
  const checked = tracks.reduce((t, x) => t + x.checked.right + x.checked.wrong + x.checked.add, 0) + ec;
  return { enabled: true, kept: true, consent_text: TEACH_CONSENT, keep_text: TEACH_TICK, folder: FOLDER, teacher: { engine: j.req.engine.key, model: 'sonnet', label: 'Sonnet' }, teacher_text: 'Read by Sonnet.', can_teach: j.req.engine.key !== 'openai', refusal: j.req.engine.key === 'openai' ? { code: 'not_claude', text: 'Only the marks of Claude can make teaching files. Run again with Claude to make some.' } : null,
    messages: 120, windows: 5, few: '5 windows. Teaching a model usually needs many hundreds. Keep these files and add the ones from other runs.', minutes: 60, min_to_show: 10, checked, tracks, empathy: emp, windows_by_task: emp ? { ...(tracks.length ? { tracks: 5 } : {}), empathy: 4 } : { tracks: 5 }, few_by_task: {}, legal: '', others: '' };
}

export function teachRequest(method, path, { json, jobs }) {
  const u = new URL(path, 'http://x'), route = `${method} ${u.pathname}`, id = json?.job_id || u.searchParams.get('job_id');
  const j = jobs.get(id);
  if (route === 'GET /api/teach/tracks/guide') return { title: 'How to teach the local AI from the Tracks and Empathy', intro: 'These files can teach the local model to read the Tracks and Empathy like Claude did. Felixa only prepares the files.', not_run: 'Nothing in this how-to was run on the computer that made the files.',
    steps: [{ title: 'Keep the test apart', text: 'eval.jsonl is for testing only. Never train on it.' }, { title: 'Train an adapter', text: 'Use a tool such as MLX LM on a Mac.', command: 'python -m mlx_lm lora --model Qwen/Qwen2.5-32B-Instruct --train --data ./folder --max-seq-length 4096 --mask-prompt --adapter-path ./adapter' }], words: [], limits: ['Never share these files or the adapter.'] };
  if (!j) throw err(404, 'job_not_found', 'That result is gone. Please run the analysis again.');
  if (route === 'GET /api/teach/tracks/status' && !kept.has(id) && !(j.req.teach_keep && j.req.engine.key !== 'rules' && (j.req.tracks || []).length)) return { enabled: true, kept: false, reason: 'not_kept', text: 'Nothing was kept for this run. Tick the box on the Review step before you run, and use an AI engine and a track.' };
  if (!kept.has(id)) { if (!(j.req.teach_keep && j.req.engine.key !== 'rules' && (j.req.tracks || []).length)) throw err(404, 'not_kept', 'Nothing was kept for this run. Tick the box on the Review step before you run, and use an AI engine and a track.'); kept.set(id, { answers: {}, forgotten: false }); }
  const s = kept.get(id);
  if (s.forgotten) { if (route === 'GET /api/teach/tracks/status') return { enabled: true, kept: false, reason: 'not_kept', text: 'Nothing was kept for this run. Tick the box on the Review step before you run, and use an AI engine and a track.' }; throw err(404, 'not_kept', 'Nothing was kept for this run.'); }
  if (route === 'GET /api/teach/tracks/status') return statusOf(id, j, s);
  if (route === 'GET /api/teach/empathy/check') {
    if (!(j.req.tracks || []).includes('empathy')) throw err(422, 'invalid_request', 'Empathy was not read in this run.');
    const off = Number(u.searchParams.get('offset') || 0), lim = Number(u.searchParams.get('limit') || 10), all = empRows(), a = empAnswers(s);
    return { total: all.length, offset: off, limit: lim, rows: all.slice(off, off + lim).map((r) => { const v = a[r.n]; return { ...r, answer: v ? v.answer : null, added: v && v.answer === 'add' ? v.tag : null }; }) };
  }
  if (route === 'PUT /api/teach/empathy/check') {
    const row = (j.req.tracks || []).includes('empathy') ? empRows().find((r) => r.n === json.n) : null, tag = json.tag === undefined ? null : json.tag;
    const adds = row && json.answer === 'add' && EMP_TAGS.includes(tag) && !row.tags.some((t) => t.key === tag) && row.tags.length < 4;          // a tag the AI missed: not one it gave
    const fits = row && (json.answer === null ? tag === null : adds || (tag === null && (json.answer === 'not_sure' || (row.tagged && ['right', 'wrong'].includes(json.answer)))));
    if (!fits) throw err(422, 'invalid_request', 'That answer does not fit this message.');
    const a = empAnswers(s); if (json.answer === null) delete a[json.n]; else a[json.n] = { answer: json.answer, tag };
    const st = statusOf(id, j, s); return { ok: true, empathy: st.empathy, checked: st.checked };
  }
  if (route === 'GET /api/teach/tracks/check') {
    const track = u.searchParams.get('track'), off = Number(u.searchParams.get('offset') || 0), lim = Number(u.searchParams.get('limit') || 10);
    if (!tracksOf(j).includes(track)) throw err(422, 'invalid_request', 'That track was not read in this run.');
    const all = rowsOf(track, tracksOf(j));
    return { track, total: all.length, offset: off, limit: lim, rows: all.slice(off, off + lim).map((r) => { const a = (s.answers[track] || {})[r.n] || null; return { n: r.n, marked: r.marked, before: r.before, who: r.who, text: r.text, answer: a, ...(a ? { strength: r.kind === 'unmarked' ? null : r.kind } : {}) }; }) };
  }
  if (route === 'PUT /api/teach/tracks/check') {
    const row = tracksOf(j).includes(json.track) ? rowsOf(json.track, tracksOf(j)).find((r) => r.n === json.n) : null;
    const ok = row && (json.answer === null || (row.marked ? ['right', 'wrong', 'not_sure'] : ['add', 'not_sure']).includes(json.answer));
    if (!ok) throw err(422, 'invalid_request', 'That answer does not fit this message.');
    const per = (s.answers[json.track] = s.answers[json.track] || {}); if (json.answer === null) delete per[json.n]; else per[json.n] = json.answer;
    const st = statusOf(id, j, s); return { ok: true, tracks: st.tracks, checked: st.checked, strength: json.answer === null || !row.marked ? null : row.kind };
  }
  if (route === 'GET /api/teach/tracks/sample') return { empathy: (j.req.tracks || []).includes('empathy') ? [{ lines: [{ n: 1, who: 'P1', text: LINES[0] }, { n: 2, who: 'P2', text: LINES[7] }, { n: 3, who: 'P1', text: LINES[4] }], answer: '{"seen":3,"r":[{"n":1,"t":["distress"]},{"n":2,"t":["recognition","support"]},{"n":3,"t":[]}]}' }] : [], windows: tracksOf(j).length ? [{ lines: [{ n: 1, who: 'P1', text: LINES[0] }, { n: 2, who: 'P2', text: LINES[1] }, { n: 3, who: 'P1', text: LINES[4] }], answer: '{"seen":3,"r":[{"n":1,"t":[{"k":"conflict","c":3}]},{"n":2,"t":[{"k":"conflict","c":2}]},{"n":3,"t":[{"k":"conflict","c":3},{"k":"escalation","c":2}]}]}' }] : [] };
  if (route === 'POST /api/teach/tracks/export') {
    if (json.consent !== true) throw err(400, 'consent_required', 'To make the files, tick the box that says what is written and where. Nothing was written.');
    if (j.req.engine.key === 'openai') throw err(422, 'not_claude', 'Only the marks of Claude can make teaching files. Run again with Claude to make some.');
    const both = (j.req.tracks || []).includes('empathy') && tracksOf(j).length, only = (j.req.tracks || []).includes('empathy') && !tracksOf(j).length, t = only ? 0 : 5, e = both || only ? 4 : 0, FEW = 'Teaching a model usually needs many hundreds. Keep these files and add the ones from other runs.';
    return { ok: true, folder: `${FOLDER}/20261103-101500`, name: '20261103-101500', files: ['train.jsonl', 'valid.jsonl', 'eval.jsonl', 'manifest.json', 'README.txt', 'Modelfile.example'], counts: { train: t + e, valid: 0, eval: 0 }, side: 'train',
      by_task: { ...(t ? { tracks: { train: t, valid: 0, eval: 0 } } : {}), ...(e ? { empathy: { train: e, valid: 0, eval: 0 } } : {}) },
      few: `${t + e} windows. ${FEW}`, few_by_task: both ? { tracks: `Tracks: 5 windows. ${FEW}`, empathy: `Empathy: 4 windows. ${FEW}` } : {},
      text: `Made ${t + e} training windows, 0 to watch the training and 0 held back for testing.${both ? ' Tracks: 5. Empathy: 4.' : ''} They are in a folder on this computer. This chat went to the training file.`,
      statement: 'Not proven. Small data. A few windows can teach a model very little, and they can make it worse. Test any new model on eval.jsonl only, and compare it with the stock model before you use it.' };
  }
  if (route === 'DELETE /api/teach/tracks') { s.forgotten = true; return { ok: true, forgot: true }; }
  throw err(404, 'not_found', 'Not found.');
}
