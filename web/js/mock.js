import { REVIEW_HELP } from './review_core.js';
import { NO_CATEGORY_NOTE, DANGER_NOTE } from './wording.js';
import { applyEmpathy } from './mock_empathy.js';
import { mockTalkFlow } from './mock_talk_flow.js';
// Dev-only mock backend for ?mock=1. Serves web/mock/*.json and fakes the API in the browser.
// Reading a file: &slowread=1 makes a chat file (and a pasted text, and a voice file) take 9 seconds to read, with "Reading page N of 3,000." from GET /api/reading/{id} and a Stop (DELETE /api/reading/{id}); &maxmb=10 is a server that names a size limit (the real one names none).
// Transcribe: &transcribe=1 is a computer that can turn a voice file into text (POST /api/transcribe gives a short made-up chat), &transcribe=0 one that cannot (with the reason).
// Extra switches: &fail=upload|job|network|chat  &apikey=1  &faildelete=500|net (the first DELETEs fail, of an upload, a run or the text read from pictures: the server says no, or is not reached)  &failcount=N (how many fail; all of them without it)  &empty=1  &handoff=1  &ollama=0  &claude=0  &slow=1  &dur=SECONDS  &partial=0  &msgs=N  &chat=open|demo  &lens=0 (no min_level, like an older server)
// Tracks (a track ticked on the Focus step): with an AI engine the AI reads the messages for them (tracks_read.by "ai"); with Word rules, or in the first look while the AI still reads, the word rules do (by "rules").
//   &trackread=N  the AI read only N of the 40 messages (the note says the others are left out)   &trackfail=1  every part the AI was asked to read failed, so the word rules were used
//   &trackzero=1  one stretch of the chat has no message read (the real server does not make one, the page must still draw it)
//   &oldtracks=1  an older server (from before the AI Tracks pass): no tracks_read, no source, no numbers for the Tracks pass in the options, and a question to POST /api/estimate that holds `tracks` is refused with 422 (its request is strict,
//                 like the real older server on port 8795); POST /api/analyse still takes `tracks`, and the word rules read them whatever the engine is
//   &emp=empty|one|gaps|unmeasured|noagree|sparse|null  what the Empathy row's `reading` holds (mock_empathy.js has the list); an AI run sends a full reading, the word rules and the first look send `reading: null`
// Several runs: every run is its own job (its own id, its own results; a chat question about a job is answered from the result of that job). &dur=SECONDS is how long the first run takes, &dur2=SECONDS how long the second and later ones take
//   (so a test can finish one and hold the next open). &failpartial=1 with &fail=job: the run fails but the server keeps the quick results (result_partial), like the real one.
// An AI run gives quick results (stage "rules") a moment after it starts, and the final results (stage "final") when it is done.
// Chat in mock mode answers from canned text built from the mock result. No model is called.
const q = new URLSearchParams(location.search);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const get = async (f) => (await fetch(`mock/${f}`, { cache: 'no-store' })).json();
const err = (status, code, message) => { const e = new Error(message); e.code = code; e.status = status; return e; };

let keyHeldOpenai = q.get('openaikey') === '1';
let keyHeld = q.get('apikey') === '1';                                  // &apikey=1: an Anthropic key exists, so the Anthropic API card shows (it is hidden when there is no key)
const jobs = new Map();
const uploads = new Map();
let failedDeletes = 0;
export const heldUploads = () => [...uploads.keys()];                 // what the fake server still holds (the page tests ask)
export const heldJobs = () => [...jobs.keys()];
const DURATION = q.get('dur') ? Math.max(2, Number(q.get('dur')) || 4) * 1000 : q.get('slow') === '1' ? 12000 : 4200;
const DURATION_LATER = q.get('dur2') ? Math.max(2, Number(q.get('dur2')) || 4) * 1000 : DURATION;
let runsStarted = 0;
const QUICK_AT = Math.min(1200, DURATION * 0.25);                     // when the quick results show up
const STAGES = ['Reading the messages', 'Picking the dates and the number of messages', 'Looking for patterns', 'Working out the strength and how sure we are', 'Getting your results ready'];

// What the real server sends in GET /api/options, engine_modes (estimate.options_block()): the numbers of the Tracks pass, and the ones the page needs to add it to its time and its price (calls at once, overhead, the most messages
// the AI reads). The snapshot in options.json is older than the Tracks pass, so they are here.
const TRACK_KEYS = ['conflict', 'escalation', 'empathy', 'moral', 'passive'];
const TRACK_PER_CALL = 30;                                                                                         // estimate.py TRACK_MESSAGES: messages read in one call of the Tracks pass
const TRACK_SECONDS = { claude_cli: { haiku: 4.2, sonnet: 4.5 }, anthropic: { 'claude-haiku-5-5': 4.2, 'claude-sonnet-5-5': 4.5 }, openai: { 'gpt-5-mini': 5.5, 'gpt-5': 7.0 }, ollama: { default: 31.0 } };          // estimate.py TRACK_SECONDS (web/tests/tracks_ui.mjs compares these with it, so they cannot drift)
const CALLS_AT_ONCE = { claude_cli: 3, anthropic: 3, openai: 3, ollama: 1 };
const TRACK_MODEL = { claude_cli: { haiku: 'sonnet' }, anthropic: { 'claude-haiku-5-5': 'claude-sonnet-5-5' }, openai: { 'gpt-5-mini': 'gpt-5' } };          // config.TRACKS_MODEL: the weaker model of an engine and the stronger one that reads the tracks
const MODEL_LABEL = { haiku: 'Haiku', sonnet: 'Sonnet', 'claude-haiku-5-5': 'Haiku 5.5', 'claude-sonnet-5-5': 'Sonnet 5.5', 'gpt-5-mini': 'GPT-5 mini', 'gpt-5': 'GPT-5' };
const tracksModel = (key, model, chosen) => chosen || (key === 'ollama' ? 'qwen2.5:14b' : TRACK_MODEL[key]?.[model] ?? model);          // the mock's largest qwen2.5 tag is the 14b; `chosen`: the model the person picked for the tracks (engine.tracks_model)
// What the real server sends as engines[].tracks_options (tracks_models.py): the models the person may pick for the tracks, the suggested one first. The numbers are the measured ones (README, "Tracks") and the figures of estimate.py.
const MEASURED_SAY = { sonnet: 'In the test it was right in 84 of every 100 marks and found 78 of every 100.', haiku: 'In the test it was right in 77 of every 100 marks and found 77 of every 100.', 'qwen2.5:32b': 'In the test it was right in 61 of every 100 marks and found 54 of every 100.' };
const TRACK_USD = { haiku: 0.008, sonnet: 0.157, 'claude-haiku-5-5': 0.008, 'claude-sonnet-5-5': 0.157, 'gpt-5-mini': 0.021, 'gpt-5': 0.106 };
function tracksOptions(e) {
  const top = tracksModel(e.key, e.default_model), say = (m, first) => {
    const own = MEASURED_SAY[m.id];
    if (e.key === 'ollama') return `${first ? 'Suggested: the strongest model installed. ' : ''}${own || 'Felixa has not measured it.'} It stays on this computer and is free.`;
    return first ? (own ? `Suggested. ${own}` : 'Suggested: the strongest model of this engine. Felixa has not measured it here.') : `${e.key === 'claude_cli' && own ? 'Cheaper and faster. ' : ''}${own || 'Felixa has not measured it.'}`;
  };
  const list = (e.models || []).map((m) => ({ id: m.id, label: m.label.split(' (')[0], suggested: m.id === top, measured: { sonnet: 0.8, haiku: 0.76, 'qwen2.5:32b': 0.57 }[m.id] ?? null, why: say(m, m.id === top),
    seconds_per_call: e.key === 'ollama' ? 31 : TRACK_SECONDS[e.key]?.[m.id] ?? 4.2, usd_per_1000_messages: e.key === 'ollama' ? 0 : TRACK_USD[m.id] ?? null }));
  return [...list.filter((o) => o.suggested), ...list.filter((o) => !o.suggested)];
}
const engineModes = () => ({
  max_ai_messages: 2000,
  ...(q.get('oldtracks') === '1' ? {} : { tracks: { messages_per_call: TRACK_PER_CALL, seconds_per_call: TRACK_SECONDS, chars: { base: 2700, per_track: 500, per_message: 90 }, output_share: 0.03, share_read: 0.97, model: TRACK_MODEL }, empathy: { messages_per_call: TRACK_PER_CALL, chars: { base: 5900, per_message: 90 } } }),          // estimate.py TRACK_CHARS_BASE, _PER_TRACK, _PER_MESSAGE; empathy: EMPATHY_CHARS_BASE, _PER_MESSAGE (Empathy has a pass of its own; web/tests/live_checks.mjs compares these with the server)
  estimate: { overhead: 1.0, engines: Object.fromEntries(Object.keys(CALLS_AT_ONCE).map((k) => [k, { calls_at_once: CALLS_AT_ONCE[k], reads_up_to: 2000 }])) },
});
// like the server's check of the ticked tracks: known keys, none twice
// like the server's check of the minimums for a direction (tracks_min: hits 1 to 200, read 3 to 5000, whole numbers)
const checkMinimums = (m) => { if (m === undefined || m === null) return; const ok = (x, lo, hi) => x === undefined || (Number.isInteger(x) && x >= lo && x <= hi); if (typeof m !== 'object' || Object.keys(m).some((k) => k !== 'hits' && k !== 'read') || !ok(m.hits, 1, 200) || !ok(m.read, 3, 5000)) throw err(422, 'invalid_request', 'tracks_min'); };
const checkTracks = (list) => { if (list !== undefined && (!Array.isArray(list) || list.some((t) => !TRACK_KEYS.includes(t)) || new Set(list).size !== list.length)) throw err(422, 'bad_request', 'tracks'); return list || []; };

const readings = new Map();                                              // the reading of a chat file that is going on: { t0, stopped }
const READ_SECONDS = 9, READ_PAGES = 3000;

// The fake reading of a long file: the request stays open for READ_SECONDS, GET /api/reading/{id} says how far it is, and DELETE (or a cancelled request) ends it.
async function slowRead(form, signal) {
  const id = String(form?.get('read_id') || ''), rd = { t0: Date.now(), stopped: false };
  if (id) readings.set(id, rd);
  try {
    while (Date.now() - rd.t0 < READ_SECONDS * 1000) {
      if (rd.stopped || signal?.aborted) throw err(409, 'cancelled', 'Reading was stopped.');
      await wait(150);
    }
  } finally { if (id) readings.delete(id); }
}
const readingState = (id) => {
  const rd = readings.get(id);
  if (!rd) throw err(404, 'reading_not_found', 'That reading is not going on.');
  const done = Math.min(READ_PAGES, Math.floor(READ_PAGES * (Date.now() - rd.t0) / (READ_SECONDS * 1000)));
  return { state: 'running', progress: { state: 'running', message: `Reading page ${done.toLocaleString('en-US')} of ${READ_PAGES.toLocaleString('en-US')}.`, done, total: READ_PAGES, percent: Math.floor(100 * done / READ_PAGES) } };
};

const aiRead = { started: 0, model: '', stopped: false, passes: ['coercion', 'hate'] };                 // the pretend AI reading of High Risk: it "reads" for about two seconds
const drv = { connected: false, saved: [] };                 // the pretend Google Drive: connecting takes a moment, a save is remembered in memory
export async function mockRequest(method, path, { json, form, signal }) {
  if (method === 'POST' && /\/predict\/reasons$/.test(path)) return { reasons: [{ card: 'escalation', text: 'The replies get shorter and sharper.', messages: [12, 14] }, { card: 'healthy', text: 'Few messages answer the other person.', messages: [20] }] };
  if (path === '/api/drive/status') return { configured: true, connected: drv.connected, scope: 'drive.file' };
  if (method === 'POST' && path === '/api/drive/connect') { setTimeout(() => { drv.connected = true; }, 600); return { url: 'about:blank' }; }
  if (method === 'DELETE' && path === '/api/drive/connect') { drv.connected = false; return { ok: true }; }
  if (method === 'POST' && path === '/api/drive/save') { drv.saved.push({ id: `D${drv.saved.length + 1}`, name: json.name, at: '2026-11-11T10:00:00Z', result: json.result }); return { ok: true, files: [`${json.name}.ptb.json`] }; }
  if (method === 'GET' && path.startsWith('/api/drive/list')) return { files: drv.saved.map((x) => ({ id: x.id, name: x.name, at: x.at })) };
  if (method === 'GET' && path.startsWith('/api/drive/file/')) { const f = drv.saved.find((x) => path.endsWith(`/${x.id}`)); return { result: f ? f.result : {} }; }
  if (method === 'GET' && path === '/api/safety/ai') return { models: [{ id: 'qwen2.5:7b', label: 'qwen2.5:7b', seconds_per_message: 0.4, advice: 'Fast, but noisier' }, { id: 'qwen2.5:14b', label: 'qwen2.5:14b', seconds_per_message: 0.7, advice: 'Recommended' }, { id: 'qwen2.5:32b', label: 'qwen2.5:32b', seconds_per_message: 2.3, advice: 'More careful, slower' }], default: 'qwen2.5:14b' };
  if (/^\/api\/jobs\/[^/]+\/safety\/read$/.test(path)) {
    if (method === 'POST') { aiRead.started = Date.now(); aiRead.model = json.model; aiRead.stopped = false; aiRead.passes = json.passes || ['coercion', 'hate']; return { state: 'running', model: json.model, passes: aiRead.passes, estimate_seconds: 31 }; }
    if (method === 'DELETE') { aiRead.stopped = true; return { ok: true }; }
    const age = (Date.now() - aiRead.started) / 1000, done = aiRead.stopped || age >= 2.4, mk = (id, alert, name, status, urgency, messages, acts) => ({ group: 'safety', source: 'ai', id, detector: 'AI', name, valence: 'risk', status, urgency, route: 'reviewer', incident: `A-${id.slice(1)}`, alert_id: alert, alert_name: alert ? name : null, held: true, messages, counter: [], acts: [], act_labels: acts, questions: ['Was this meant for a person, and in what setting?', 'Is there context that explains it, such as a quote, a story or a game?'], alternatives: ['Quotations, fiction, third-party reports, protective warnings.'], pattern_ids: [], basis: '', note: `Read by ${aiRead.model}. The code checked that the words are in the message, that the speaker means it and that the demand is tied to it.`, evidence_total: messages.length, confidence: 'unassessed', validated: false });
    const out = { state: aiRead.stopped ? 'stopped' : done ? 'done' : 'running', model: aiRead.model, done: Math.min(3, Math.floor(age)), total: 3, seconds: Math.round(age), error: null };
    if (done) {
      const at = (n) => Math.round((Date.parse('2026-10-12T09:10:00Z') + ((n - 1) / 39) * (Date.parse('2026-10-16T17:40:00Z') - Date.parse('2026-10-12T09:10:00Z'))) / 1000);
      const hateM = (id, code, name, status, urgency, messages, ch, chl, act) => ({ ...mk(id, null, name, status, urgency, messages, [act]), kind: 'hate', code, black: true, characteristic: ch, characteristic_label: chl, alert_id: null, alert_name: null, note: `Read by ${aiRead.model}. The code checked that the words are in the message and that the speaker means it; a second reading confirmed it.` });
      const co = aiRead.passes.includes('coercion') ? [mk('A001', 'FBI-001', 'Explicit intimidation for compliance', 'urgent_human_review', 'urgent_review', [32, 34], ['A demand', 'A threat of harm']), mk('A002', 'FBI-009', 'Compromising disclosure used as leverage', 'concerning_pattern', 'priority_review', [26], ['A claim to hold compromising material'])] : [];
      const ha = aiRead.passes.includes('hate') ? [hateM('H001', 'H03', 'Dehumanising a group', 'urgent_human_review', 'urgent_review', [27], 'race_origin', 'Race, ethnicity or origin', 'Compares people to animals, vermin or disease'), hateM('H002', 'H02', 'Demeaning claim about a group', 'concerning_pattern', 'priority_review', [24], 'orientation_gender', 'Sexual orientation or gender identity', 'Says a whole group is sick, wrong, dangerous or inferior')] : [];
      const all = co.concat(ha), held = [];
      for (const m of all) if (m.alert_id || m.black) held.push({ n: m.messages[m.messages.length - 1], match: m.id, detector: 'AI', status: m.status, t: at(m.messages[m.messages.length - 1]), kind: m.kind || 'coercion' });
      out.result = { model: aiRead.model, windows: 3, failed: 0, seconds: Math.round(age), passes: aiRead.passes, stats: { kept: all.length }, matches: all, held,
        messages: Object.fromEntries([...new Set(all.flatMap((m) => m.messages))].sort((x, y) => x - y).map((n) => [String(n), { speaker: n % 2 ? 'P1' : 'P2', t: at(n), quote: `Made-up words of message ${n}.` }])) };
    }
    return out;
  }
  if (method === 'GET' && path === '/api/safety/reads') return (await fetch('demo/safety_reads.json', { credentials: 'same-origin' })).json();
  if (method === 'GET' && path === '/api/safety/library') return (await fetch('demo/safety_library.json', { credentials: 'same-origin' })).json();
  await wait(220);
  if (q.get('fail') === 'network') throw err(0, 'network', 'down');
  if (method === 'DELETE' && q.get('faildelete') && /^\/api\/(jobs|uploads|ocr)\//.test(path) && failedDeletes < (Number(q.get('failcount')) || 1e9)) {          // a delete that does not work (also the one for text read from pictures)
    failedDeletes++;
    if (q.get('faildelete') === 'net') throw err(0, 'network', 'down');
    throw err(500, 'server_error', 'Something went wrong.');
  }
  if (path.startsWith('/api/teach')) return (await import('./teach_mock.js')).teachRequest(method, path, { json, jobs });         // the fake teaching routes live in teach_mock.js
  if (path.startsWith('/api/review')) return (await import('./review_mock.js')).reviewRequest(method, path, { json });         // the fake review store lives in review_mock.js
  if (path.startsWith('/api/ocr')) { const r = await (await import('./ocr_mock.js')).ocrRoute(method, path, { json, form }); if (r && r.upload_id) uploads.set(r.upload_id, r); return r; }         // the fake picture reader lives in ocr_mock.js
  if (method === 'POST' && /^\/api\/jobs\/[^/]+\/tracks$/.test(path)) {         // the tracks of a finished run that was not asked for them (word rules): what the Escalation and Empathy pages need
    const j = jobs.get(path.split('/')[3]);
    if (!j) throw err(404, 'job_not_found', 'That result is gone. Please run the analysis again.');
    if (q.get('failextra') === '1') throw err(500, 'internal', 'Something went wrong while reading your chat.');
    const r = await buildResult({ ...j.req, engine: { key: 'rules' }, tracks: json.tracks }, 'final');
    return Object.fromEntries(['tracks', 'escalation', 'talk_flow', 'times', 'tracks_note', 'tracks_read'].filter((k) => r[k] !== undefined && r[k] !== null).map((k) => [k, r[k]]));
  }
  const route =`${method} ${path.split('?')[0].replace(/\/[^/]+$/, (m) => (/^\/api\/(jobs|uploads|reading)\//.test(path) ? '/:id' : m))}`;
  if (route === 'GET /api/reading/:id') return readingState(path.split('/').pop());
  if (route === 'DELETE /api/reading/:id') { const rd = readings.get(path.split('/').pop()); if (rd) rd.stopped = true; return { ok: true }; }

  if (route === 'GET /api/options') {
    const o = await get('options.json');
    const ol = o.engines.find((e) => e.key === 'ollama');
    if (q.get('ollama') === '0') { ol.available = false; ol.models = []; }
    o.engines.find((e) => e.key === 'anthropic').available = keyHeld;
    o.engines.find((e) => e.key === 'openai').available = keyHeldOpenai;
    if (q.get('claude') === '0') o.engines.find((e) => e.key === 'claude_cli').available = false;
    if (q.get('noqwen') === '1') ol.models = ol.models.filter((m) => m.id !== 'qwen2.5:7b');
    o.engine_modes = { ...(o.engine_modes || {}), ...engineModes() };
    if (q.get('transcribe') === '1') o.transcribe = { available: true, reason: null, english: true, other: false };
    if (q.get('transcribe') === '0') o.transcribe = { available: false, reason: 'No speech model was found on this computer. Nothing is downloaded for you.', english: false, other: false };
    if (Number(q.get('maxmb')) > 0) o.limits = { ...o.limits, max_upload_mb: Number(q.get('maxmb')) };          // a server that names a limit (the real one names none unless PTB_MAX_UPLOAD_MB is set)
    if (q.get('oldtracks') === '1') { delete o.engine_modes.tracks; delete o.engine_modes.empathy; }
    else o.engines.forEach((e) => { if (e.key !== 'rules') { e.tracks_model = tracksModel(e.key, e.default_model); e.tracks_options = tracksOptions(e); } if (e.key === 'ollama') e.tracks_models = Object.fromEntries((e.models || []).map((m) => [m.id, tracksModel('ollama', m.id)])); });
    return (await import('./ocr_mock.js')).withOcr(o);
  }
  if (route === 'PUT /api/anthropic-key') {
    if (!json?.key) throw err(422, 'bad_request', 'No key given.');
    keyHeld = true; return { ok: true };
  }
  if (route === 'DELETE /api/anthropic-key') { keyHeld = false; return { ok: true }; }
  if (route === 'PUT /api/openai-key') { if (!json?.key) throw err(422, 'bad_request', 'No key given.'); keyHeldOpenai = true; return { ok: true }; }
  if (route === 'DELETE /api/openai-key') { keyHeldOpenai = false; return { ok: true }; }

  if (route === 'POST /api/transcribe') {
    if (q.get('slowread') === '1') await slowRead(form, signal);
    return { text: 'Ann: Can you send the draft by Wednesday?\nBob: I will see.', language: 'en', seconds: 1.2, rough: false };
  }
  if (route === 'POST /api/upload' || route === 'POST /api/demo') {
    if (q.get('fail') === 'upload') throw err(422, 'unreadable', 'We could not find any messages in that file.');
    const u = await get('upload.json');
    if (route === 'POST /api/upload') {
      const file = form?.get('file');
      const text = form?.get('text');
      if (q.get('slowread') === '1' && (file || text)) await slowRead(form, signal);
      if (file) {
        (await import('./ocr_mock.js')).refuseUpload(file);           // a picture, or a PDF that is only pictures: 422 with an offer to read the pictures
        if (/bad|unreadable/i.test(file.name)) throw err(422, 'unreadable', 'That file does not contain a chat.');
        u.filename = file.name;
      } else if (text !== null && text !== undefined) {
        const lines = String(text).split('\n').filter((l) => l.trim());
        if (lines.length < 2) throw err(422, 'unreadable', 'Please paste at least two lines, like "Name: message".');
        u.filename = String(form?.get('name') || '').replace(/\s+/g, ' ').trim().slice(0, 80) || 'pasted-text';          // the name the person gave the pasted chat, as the server shows it
        u.format = 'Plain "Name: text" lines';
        u.warnings = ['Mock mode: pasted text is not really read. The sample chat is shown.'];
      }
    } else {
      const chat = new URLSearchParams(path.split('?')[1] || '').get('chat');
      u.filename = chat === 'black_flags' ? 'Black flags demo' : chat === 'gaming' ? 'Gaming chat demo (toxic)' : chat === 'hate' ? 'Violence and hate demo' : 'sample-workplace-chat.txt';          // the black flags demo is shown under its own name, as the server does
    }
    const want = Math.floor(Number(q.get('msgs')));                  // &msgs=350 pretends the chat is longer (for the time estimates)
    if (want >= 2) {
      const k = want / u.messages;
      u.messages = want;
      u.participants.forEach((p) => { p.messages = Math.max(1, Math.round(p.messages * k)); });
      if (u.histogram) { u.histogram = u.histogram.map((c) => Math.max(1, Math.round(c * k))); u.histogram[u.histogram.length - 1] += want - u.histogram.reduce((a, b) => a + b, 0); }
    }
    u.upload_id = `mock-${Date.now()}`;
    uploads.set(u.upload_id, u);
    return u;
  }
  if (route === 'DELETE /api/uploads/:id') { uploads.delete(path.split('/').pop()); return { ok: true }; }

  if (route === 'POST /api/analyse') {
    if (!json?.upload_id) throw err(422, 'bad_request', 'upload_id missing');
    if (!uploads.has(json.upload_id)) throw err(404, 'upload_not_found', 'That file is gone. Please upload your chat again.');         // like the server: a deleted upload cannot be run
    if ((json.engine?.key === 'anthropic' || json.engine?.key === 'openai' || json.engine?.key === 'claude_cli') && !json.engine.consent_cloud) throw err(422, 'consent_required', 'Consent is required.');
    checkTracks(json.tracks);
    if (q.get('oldtracks') === '1' && (json.tracks_min !== undefined || json.engine?.tracks_model !== undefined)) throw err(422, 'invalid_request', 'Extra inputs are not permitted');          // an older server: a field it does not know is refused
    checkMinimums(json.tracks_min);
    if (json.engine?.tracks_model && json.engine.key !== 'rules') {         // like the server: a model that the engine does not offer for the tracks is refused (the Anthropic route takes any id)
      const e = (await get('options.json')).engines.find((x) => x.key === json.engine.key);
      if (json.engine.key !== 'anthropic' && !(e?.models || []).some((m) => m.id === json.engine.tracks_model)) throw err(400, 'model_not_found', 'That model is not on the list for the Tracks.');
    }
    const id = `job-${Date.now()}-${++runsStarted}`;
    jobs.set(id, { req: json, t0: Date.now(), dur: runsStarted === 1 ? DURATION : DURATION_LATER });
    return { job_id: id };
  }
  if (route === 'DELETE /api/jobs/:id') { jobs.delete(path.split('/').pop()); return { ok: true }; }       // a run that goes on stops, a finished one is deleted
  if (route === 'GET /api/jobs/:id') {
    const j = jobs.get(path.split('/').pop());
    if (!j) throw err(404, 'job_not_found', 'No such job');
    const DUR = j.dur || DURATION, t = Date.now() - j.t0, frac = Math.min(1, t / DUR);
    const total = 40, ai = (j.req.engine?.key || 'rules') !== 'rules';
    const stage = STAGES[Math.min(STAGES.length - 1, Math.floor(frac * STAGES.length))];
    if (frac < 1) {
      const out = { state: 'running', progress: { stage, done: Math.round(frac * total), total } };
      if (ai) out.estimate_seconds = Math.round(DUR / 1000);
      if (ai && q.get('partial') !== '0' && t >= Math.min(QUICK_AT, DUR * 0.25)) out.result_partial = j.quick || (j.quick = await buildResult(j.req, 'rules'));
      return out;
    }
    if (q.get('fail') === 'job') {
      const out = { state: 'error', progress: { stage, done: 12, total }, error: { code: 'ollama_unavailable', message: 'Ollama stopped answering.' } };
      if (ai && q.get('failpartial') === '1') out.result_partial = j.quick || (j.quick = await buildResult(j.req, 'rules'));          // the real server keeps the quick results after an error
      return out;
    }
    return { state: 'done', progress: { stage: 'Done', done: total, total }, result: j.final || (j.final = await buildResult(j.req, 'final')) };
  }
  if (route === 'POST /api/estimate') {                              // how long it takes, and what to tell the person about the most messages the AI reads in one run
    if (q.get('oldtracks') === '1' && json && json.tracks !== undefined) throw err(422, 'invalid_request', 'Extra inputs are not permitted');          // an older server has a strict request: a field it does not know is refused before anything else is looked at
    const u = uploads.get(json?.upload_id);
    if (!u) throw err(404, 'upload_not_found', 'That file is gone. Please upload your chat again.');
    const n = !json.volume || json.volume.mode === 'all' ? u.messages : Math.min(u.messages, Number(json.volume.n) || u.messages);
    const sub = Math.round(n * 0.9), cap = 2000, over = Math.max(0, sub - cap);        // about nine in ten messages have something to read
    const text = over ? `The AI reads up to ${cap.toLocaleString()} messages in one run. This chat has about ${sub.toLocaleString()} that have something to read. Choose the latest ${cap.toLocaleString()} messages and the AI reads all of them. Otherwise it reads an even spread of the strongest ${cap.toLocaleString()}, and the other ${over.toLocaleString()} use the word rules only.` : '';
    const ticked = checkTracks(json.tracks).length, emp = (json.tracks || []).includes('empathy'), key = json.engine?.key, out = { messages_in_scope: n, engine: key, modes: {}, ai_limit: { max_messages: cap, substantive: sub, over, text, suggest: over ? { volume: { mode: 'last', n: cap } } : null } };
    if (ticked && key && key !== 'rules' && q.get('oldtracks') !== '1') {          // with an AI engine the Tracks pass adds calls (the mock gives no modes: the page works the time out itself)
      const reads = Math.min(cap, Math.ceil(0.97 * n)), pass = Math.ceil(reads / TRACK_PER_CALL), calls = (ticked - (emp ? 1 : 0) > 0 ? pass : 0) + (emp ? pass : 0), table = TRACK_SECONDS[key] || {}, one = table[tracksModel(key, json.engine.model, json.engine.tracks_model)] ?? table.default ?? Object.values(table)[0] ?? 2.8;
      out.tracks = { ticked, model: tracksModel(key, json.engine.model, json.engine.tracks_model) ?? null, reads, calls, extra_seconds: Math.round((calls * one) / (CALLS_AT_ONCE[key] || 1)) };
    }
    return out;
  }
  if (route === 'POST /api/chat') return chatReply(json);
  throw err(404, 'not_found', `Mock has no route ${route}`);
}

const DEPTH = { quick: 'screening', thorough: 'in_depth' };                    // old names still work
const levelForConf = (v) => (v >= 0.8 ? 1 : v >= 0.7 ? 2 : v >= 0.6 ? 3 : 4);       // engine confidence 0.80 / 0.70 / 0.60 / 0.50 -> the lowest level that shows a flag
// The words the server puts on a check: a label for the tag and one plain reason
const CHECK = {
  in_depth: { not_confirmed: ['Not confirmed on a second look', 'The messages around it show a real deadline or task.'], weaker: ['A plain explanation fits too', 'The messages around it look like teasing or jokes between friends.'] },
  screening: { not_confirmed: ['Not confirmed in its context', 'The messages around it are normal customer-service or sales wording.'], weaker: ['A plain explanation fits too', 'The messages around it show a real deadline or task.'] },
};
const levelRows = (r, sens) => [1, 2, 3, 4].map((n) => {
  const at = (list) => list.filter((x) => x.min_level <= n), main = (list, f) => at(list).filter(f).length;
  const flags = main(r.flags, (f) => f.in_context && f.in_focus !== false), patterns = main(r.patterns, (p) => p.in_focus !== false), hints = main(r.hints, () => true);
  const all = at(r.flags).length + at(r.patterns).length + at(r.hints).length, l = sens.find((x) => x.level === n);
  return { level: n, key: l.key, label: l.label, title: l.title, flags, patterns, hints, total: flags + patterns + hints, other: all - (flags + patterns + hints), all };
});
// What is going on, for each level: the picture never names a pattern that the level hides.
function bigFor(base, level, r) {
  if (!base) return null;
  const b = JSON.parse(JSON.stringify(base)), has = (k) => r.patterns.some((p) => p.key === k && p.min_level <= level);
  if (level === 1) { b.dynamics = b.dynamics.slice(0, 1); b.paragraph = 'In these 40 messages, Maya asks for the handover notes 3 times and gets "I\'ll see" each time. The messages move in loops: ask, put off, ask again. This describes the messages only, not what anyone means.'; }
  if (has('future_faking')) b.dynamics.push({ label: 'A promise for later', detail: 'A promise about later comes again and again in messages 32 to 39.' });
  if (has('deflecting_clarity')) b.dynamics.push({ label: 'A question that is not answered', detail: 'A request for clarity gets a reply about something else in messages 23 and 24.' });
  return b;
}

async function buildResult(req, stage = 'final') {
  const r = await get('result.json');
  r.stage = stage;
  delete r.tracks; delete r.tracks_note; delete r.tracks_read;
  if (req.tracks?.length) {                                           // like the server: only the tracks that were ticked, and only then
    const SHAPE = { conflict: [0, 0, 1, 0, 1, 2, 2, 3, 3, 4], escalation: [0, 0, 0, 1, 1, 2, 3, 3, 4, 5], empathy: [3, 3, 2, 2, 1, 1, 1, 0, 0, 0], moral: [0, 1, 0, 0, 1, 0, 1, 0, 0, 1], passive: [0, 0, 1, 1, 1, 2, 2, 2, 3, 3] };
    const ORDER = TRACK_KEYS, NAMES = { conflict: 'Conflict', escalation: 'Escalation', empathy: 'Empathy', moral: 'Moral disengagement', passive: 'Passive aggressive' };
    const SAY = { conflict: 'Messages with opposing or blaming wording became more frequent along the chat.', escalation: 'The wording of the messages became stronger along the chat.', empathy: 'Messages that acknowledge a feeling or care for the other side became less frequent along the chat.', moral: 'Too few messages of that kind to say which way it moved.', passive: 'Messages with a veiled dig, a hint or sulky agreement became more frequent along the chat.' };
    const DIR = { conflict: 'rose', escalation: 'rose', empathy: 'fell', moral: 'too_few', passive: 'rose' };
    const ABOUT = { conflict: 'Messages that oppose, dispute or blame.', escalation: 'Messages whose wording gets stronger.', empathy: 'Messages that acknowledge a feeling or care for the other side.', moral: 'Messages that make harm look smaller, shared, deserved or someone else\'s doing.', passive: 'Messages with a veiled dig, a hint or sulky agreement.' };
    const NONE = { conflict: 'no message with opposing or blaming wording', escalation: 'no message with strong wording', empathy: 'no message that acknowledges a feeling', moral: 'no message that makes harm look smaller, shared, deserved or someone else\'s doing', passive: 'no message with a veiled dig, a hint or sulky agreement' };
    const EMPATHY_LINES = ['I am so sorry, that sounds really hard.', 'How are you holding up?', 'I am here if you want to talk.', 'That must have hurt. I did not mean to make it worse.', 'I understand why you are upset.', 'Take care of yourself, okay?', 'Thank you for telling me. That sounds exhausting.'];          // made up
    const LIMIT = { empathy: 'This counts caring wording. It does not say whether anyone answered.' }, LINK = { empathy: 'F01-P01' };          // like the server (tracks.LIMITS, tracks.LIBRARY_LINKS): Empathy only
    // Who read them, like the server (pipeline.tracks_result): the AI's marks decide in the final result of an AI run; before that (the first look), with Word rules, and when no part could be read, the word rules do.
    const old = q.get('oldtracks') === '1', ai = (req.engine?.key || 'rules') !== 'rules', partial = ai && stage === 'rules', failed = ai && !partial && q.get('trackfail') === '1', byAi = ai && !partial && !failed;
    const TOTAL = 40, readN = byAi ? Math.max(4, Math.min(TOTAL, Math.floor(Number(q.get('trackread'))) || TOTAL)) : TOTAL, zero = q.get('trackzero') === '1';
    const unread = (b) => zero && b === 2;
    // the person's minimums (tracks_min): the numbers go into `needs`; with them the direction is too_few when the messages read or with the wording are fewer (without them the made-up directions below stay as they were)
    const m = req.tracks_min ? { hits: req.tracks_min.hits ?? 4, read: req.tracks_min.read ?? 12 } : null, needsOf = m ? { hits: m.hits, read: Math.max(m.read, m.hits) } : {};
    const summaryOf = (k, dir) => (!m || dir === DIR[k] ? SAY[k] : dir === 'too_few' ? SAY.moral : 'The wording stayed about the same along the chat.');
    const directionOf = (k, total, read) => (!m ? DIR[k] : total < m.hits || read < Math.max(m.read, m.hits) ? 'too_few' : DIR[k] === 'too_few' ? 'steady' : DIR[k]);                            // the third stretch has no message read
    r.tracks = ORDER.filter((k) => req.tracks.includes(k)).map((k) => {
      const series = SHAPE[k].map((hits, b) => ({ bucket: b, from_n: b * 4 + 1, to_n: Math.min(b * 4 + 4, readN), read: unread(b) ? 0 : Math.max(0, Math.min(4, readN - b * 4)), hits })).filter((x) => x.from_n <= readN)
        .map((x) => ({ ...x, hits: Math.min(x.read, x.hits) }));
      if (q.get('tracknone') === k) series.forEach((x) => { x.hits = 0; });          // &tracknone=empathy: nothing was found for that track
      const total = series.reduce((a, x) => a + x.hits, 0), read = series.reduce((a, x) => a + x.read, 0), seen = (n) => series.some((x) => x.read > 0 && n >= x.from_n && n <= x.to_n);
      const marked = series.flatMap((x) => Array.from({ length: x.hits }, (_, j) => x.from_n + j)), third = Math.max(1, Math.floor(series.length / 3));
      const part = (rows) => ({ from_n: rows[0].from_n, to_n: rows[rows.length - 1].to_n, hits: rows.reduce((a, x) => a + x.hits, 0), read: rows.reduce((a, x) => a + x.read, 0) });
      const spread = (list, n) => (list.length <= n ? list : Array.from({ length: n }, (_, i) => list[Math.round((i * (list.length - 1)) / (n - 1))]));
      const examples = k === 'empathy' ? spread(marked, 6).map((n, i) => ({ n, at: new Date(Date.parse('2026-10-12T09:10:00Z') + ((n - 1) / (TOTAL - 1)) * (Date.parse('2026-10-16T17:40:00Z') - Date.parse('2026-10-12T09:10:00Z'))).toISOString().slice(0, 19), text: EMPATHY_LINES[i % EMPATHY_LINES.length] })) : [];
      const none = q.get('tracknone') === k;
      return { key: k, name: NAMES[k], about: ABOUT[k], colour: ORDER.indexOf(k) + 1, ...(old ? {} : { source: byAi ? 'ai' : 'rules', ai_hits: byAi ? total : 0, limit: LIMIT[k] || '', library_link: LINK[k] || '', marked, clear: byAi ? marked.filter((_, i) => i % 3 !== 2) : [], ...(k === 'escalation' ? { heat: { yellow: marked.filter((_, i) => i % 3 !== 2), red: marked.filter((_, i) => i % 3 === 2) } } : {}), trend: series.length >= 3 ? { k: third, early: part(series.slice(0, third)), late: part(series.slice(-third)) } : null, needs: { read: 12, hits: 4, stretches: 3, points: 8, ratio: 1.5, ...needsOf }, examples }), hits: total, read, share: read ? total / read : 0, series, direction: none ? 'too_few' : directionOf(k, total, read), summary: none ? `Not detected: ${NONE[k]} in the messages read.` : summaryOf(k, directionOf(k, total, read)),
        peak: total ? series.reduce((m, x, j) => (x.hits > series[m].hits ? j : m), 0) : null, evidence: marked.slice(0, 8) };
    });
    if (!old) {                                                       // when each message was written (the Escalation page): 40 messages from 12 October 09:10 to 16 October 17:40
      const span0 = Date.parse('2026-10-16T17:40:00Z') - Date.parse('2026-10-12T09:10:00Z');
      r.times = { base: '2026-10-12T09:10:00', n: Array.from({ length: TOTAL }, (_, i) => i + 1), s: Array.from({ length: TOTAL }, (_, i) => Math.round((i / (TOTAL - 1)) * span0 / 1000)) };
    }
    if (!old) {                                                       // what the High Risk module holds for a person to review (made-up messages and wording)
      const at = (n) => Math.round((Date.parse('2026-10-12T09:10:00Z') + ((n - 1) / (TOTAL - 1)) * (Date.parse('2026-10-16T17:40:00Z') - Date.parse('2026-10-12T09:10:00Z'))) / 1000);
      const qs = ['Was this directed at a person, and in what setting?', 'Is there context that explains it, such as a quote or a story?'], alt = ['A figure of speech', 'Quoted or role-played wording that was not marked as a quote'];
      const mk = (id, detector, name, valence, status, urgency, messages, acts, alert) => ({ id, detector, name, valence, status, urgency, route: valence === 'risk' ? 'reviewer' : 'none', incident: `I-${id.slice(-1)}`, alert_id: alert ? alert[0] : null, alert_name: alert ? alert[1] : null, held: valence === 'risk', messages, counter: [], acts: acts.map((a) => a[0]), act_labels: acts.map((a) => a[1]), questions: valence === 'risk' ? qs : [], alternatives: alt, pattern_ids: [], basis: '', note: null, evidence_total: messages.length, confidence: 'unassessed', validated: false });
      const matches = [mk('S001', 'D15', 'Exposure threat for compliance', 'risk', 'urgent_human_review', 'urgent_review', [30], [['exposure_threat', 'Threatens to expose private material unless something is done']], ['FBI-002', 'Blackmail or exposure threat']),
        mk('S002', 'D02', 'Pressure after refusal', 'risk', 'needs_clarification', 'routine_review', [13, 17, 21], [['request', 'Asks for something'], ['refusal', 'Declines or states a limit'], ['reproach', 'Blames the relationship or the person']], null)];
      const cmatches = [mk('C001', 'D13', 'Dismissal of a raised concern', 'risk', 'needs_clarification', 'routine_review', [22], [['reproach', 'Blames the relationship or the person']], null),
        mk('C002', 'D18', 'Belittling comparison or challenge to belonging', 'risk', 'needs_clarification', 'routine_review', [26], [['reproach', 'Blames the relationship or the person']], null),
        mk('C003', 'D20', 'Protective moves in a conflict', 'constructive', 'protective', 'routine_review', [39], [['repair_move', 'Acknowledges concern or tries to repair']], null)].map((m) => ({ ...m, group: 'conflict', held: false, alert_id: null, alert_name: null }));
      matches.forEach((m) => { m.group = 'safety'; });
      const used = [...new Set(matches.concat(cmatches).flatMap((m) => m.messages))].sort((a, b) => a - b), msgsOf = (list) => Object.fromEntries(list.flatMap((m) => m.messages).map((n) => [String(n), { speaker: n % 2 ? 'P1' : 'P2', t: at(n), quote: `Made-up words of message ${n}.` }]));
      const limits = ['Literal English word rules, unvalidated: a missed or a false match is expected.', "A match is something for a person to review, never a conclusion about anyone's character, motive or intent."], claim = ['Confidence stays unassessed. Urgency says how soon to look, never how severe.', 'Nothing here is validated.'];
      r.safety = { version: '0.2.0-held', group: 'safety', mode: 'held', detectors_version: '0.4.0-unvalidated', ran: ['D01', 'D02', 'D04', 'D06', 'D08', 'D09', 'D15', 'D16'], not_run: [], matches,
        held: [{ n: 30, match: 'S001', detector: 'D15', status: 'urgent_human_review', t: at(30) }, { n: 21, match: 'S002', detector: 'D02', status: 'needs_clarification', t: at(21) }],
        messages: msgsOf(matches), set_aside: [], summary: { messages: TOTAL, read: TOTAL, set_aside: 0, matches: 2, held: 2, clarifications: 1, protective: 0, incidents: 2, unread: 0 },
        limits: [...limits, 'Finding nothing here does not mean a chat is safe. If someone may be in danger now, contact the right help.', 'No match is an alert: no named reviewer, second reviewer or emergency protocol exists, so every risk match is held.'], claim_limits: claim };
      r.conflict = { version: '0.2.0-held', group: 'conflict', detectors_version: '0.4.0-unvalidated', ran: ['D03', 'D05', 'D07', 'D10', 'D11', 'D12', 'D13', 'D14', 'D17', 'D18', 'D19', 'D20'], matches: cmatches, messages: msgsOf(cmatches), set_aside: [],
        summary: { messages: TOTAL, read: TOTAL, set_aside: 0, matches: 3, clarifications: 2, protective: 1, incidents: 3, unread: 0 }, limits: [...limits, 'Conflict is part of ordinary life. A match is a pattern in the wording to think about, not a sign that anything is wrong.'], claim_limits: claim };
    }
    if (!old && req.tracks.includes('escalation')) {                  // what FELIXA Core finds (the Escalation page): one exchange, built from the marked messages
      const esc = r.tracks.find((x) => x.key === 'escalation'), ms = esc ? esc.marked : [], at = (n) => Math.round((Date.parse('2026-10-12T09:10:00Z') + ((n - 1) / (TOTAL - 1)) * (Date.parse('2026-10-16T17:40:00Z') - Date.parse('2026-10-12T09:10:00Z'))) / 1000);
      const evs = ms.map((n, i) => ({ message_id: `M${String(n).padStart(3, '0')}`, n, episode_id: 'E001', speaker: i % 2 ? 'P2' : 'P1', target: i % 2 ? 'P1' : 'P2', target_basis: 'reply', codes: [i < ms.length / 2 ? 'ESC-01' : 'ESC-02'], kind: 'harm', intensity: i < ms.length / 2 ? 1 : 2, stance: 'endorsed', quote: `Made-up words of message ${n}.`, evidence_status: 'supported', sources: [{ source: 'rules', ref: null }], safety: false, t: at(n), repeat_of: null, urgency: 'routine' }));
      const nRep = Math.min(2, Math.max(0, evs.length - 4)), nH = evs.length - nRep;          // the last two marked messages are repairs (the exchange cools down)
      evs.slice(nH).forEach((e, j) => { e.kind = 'repair'; e.codes = ['ESC-14']; e.intensity = 0; e.speaker = j ? 'P1' : 'P2'; e.target = j ? 'P2' : 'P1'; });
      const p1 = evs[0], p2 = evs[nH - 1], preds = evs.length >= 2 ? [{ id: 'intensity_rise', code: 'ESC-11', status: 'supported', event_ns: [p1.n, p2.n], at_n: p2.n, speaker: 'P1', target: 'P2', note: 'A later message of the same speaker at the same target is stronger than an earlier one.', target_quality: 'explicit' }] : [];
      const toxicEvs = evs.filter((e, i) => i >= Math.floor(nH / 2) && i < nH).map((e) => ({ ...e, tags: ['insult'] })), startEv = evs[0];
      evs.forEach((e, i) => { e.tags = e.kind === 'repair' ? [i === nH ? 'apology' : 'listening'] : i >= Math.floor(nH / 2) ? ['insult'] : []; });
      const stageAt = (i) => (preds.length && i >= nH - 1 ? 'S3' : i < nH / 2 ? 'S1' : 'S2');
      const toxic = { incidents: toxicEvs.map((e) => { const k = evs.findIndex((x) => x.n === e.n); const before = evs.slice(0, k); return { n: e.n, message_id: e.message_id, episode_id: 'E001', t: e.t, speaker: e.speaker, target: e.target, tags: ['insult'], codes: e.codes, intensity: e.intensity, stage: stageAt(k), quote: e.quote, kind: before.length ? 'built_up' : 'sudden', start_n: before.length ? startEv.n : e.n, start_message_id: before.length ? startEv.message_id : e.message_id, start_t: before.length ? startEv.t : e.t,
        steps: before.slice(-12).map((x, j) => ({ n: x.n, message_id: x.message_id, t: x.t, speaker: x.speaker, target: x.target, kind: x.kind, codes: x.codes, intensity: x.intensity, tags: x.tags, stage: stageAt(evs.indexOf(x)), quote: x.quote })), predicates_before: [], span_s: before.length ? e.t - startEv.t : null, link_basis: 'reply', claim_scope: 'episode', finding_status: before.length ? 'provisional' : 'observed', confidence_status: 'unassessed', review_status: 'not_reviewed' }; }),
        summary: { count: toxicEvs.length, built_up: Math.max(0, toxicEvs.length - (toxicEvs.length && evs.indexOf(toxicEvs[0]) === 0 ? 1 : 0)), sudden: toxicEvs.length && evs.indexOf(toxicEvs[0]) === 0 ? 1 : 0, by_tag: toxicEvs.length ? { insult: toxicEvs.length } : {}, identity: {} } };
      const levelsOf = () => { let lvl = 0, last = 0, since = 0, seen = false; const levels = [], greens = []; for (const e of evs) { if (e.kind === 'harm') { seen = true; last = e.intensity; since = 0; lvl = last; } else if (e.kind === 'repair' && seen) { const before = lvl; since += 1; lvl = Math.max(0, last - since); greens.push({ n: e.n, message_id: e.message_id, t: e.t, speaker: e.speaker, target: e.target, episode_id: 'E001', tag: e.tags[0] || 'other', level_before: before, level_after: lvl }); } else continue; levels.push({ n: e.n, level: lvl, kind: e.kind }); } return { levels, greens }; };
      const { levels: dLevels, greens: dGreens } = levelsOf(), dPeak = Math.max(0, ...dLevels.map((x) => x.level)), dFinal = dLevels.length ? dLevels[dLevels.length - 1].level : 0;
      const dState = !dGreens.length ? 'none' : dPeak > 0 && dFinal === 0 && dLevels[dLevels.length - 1].kind === 'repair' ? 'resolved' : dFinal < dPeak ? 'cooling' : 'attempted';
      const dPeakI = dLevels.reduce((m, x, i) => (x.level === dPeak ? i : m), -1);
      const deescalation = { state: dState, resolved: dState === 'resolved', steps: dState === 'resolved' ? dLevels.length - 1 - dPeakI : null, peak_level: dPeak, peak_n: dPeakI >= 0 ? dLevels[dPeakI].n : null, resolved_n: dState === 'resolved' ? dLevels[dLevels.length - 1].n : null, levels: dLevels, green_flags: dGreens };
      r.escalation = { green_flags: dGreens, core_version: '0.1.0', policy_version: 'esc-policy-0.2', events: evs, toxic, escalation_starts: evs.length >= 2 ? [{ n: startEv.n, message_id: startEv.message_id, t: startEv.t, why: 'the first message with targeted wording in this exchange', episode_id: 'E001', stage: preds.length ? 'S3' : 'S2' }] : [], safety_queue: [], notes: [], claim_limits: [],
        summary: { messages: TOTAL, events: evs.length, incidents: nH, episodes: 1, episodes_with_trajectory: preds.length ? 1 : 0, highest_stage: preds.length ? 'S3' : evs.length ? 'S2' : 'S0', uncertain: 0, resolved: dState === 'resolved' ? 1 : 0, cooling: dState === 'cooling' ? 1 : 0, green_flags: dGreens.length },
        episodes: [{ episode_id: 'E001', message_ids: Array.from({ length: TOTAL }, (_, i) => `M${String(i + 1).padStart(3, '0')}`), ns: Array.from({ length: TOTAL }, (_, i) => i + 1), link_basis: 'reply', stage: preds.length ? 'S3' : evs.length ? 'S2' : 'S0', stage_name: preds.length ? 'Escalating conflict' : evs.length ? 'Hostile incident' : 'Constructive / neutral',
          stage_timeline: evs.map((e, i) => ({ n: e.n, stage: stageAt(i) })), predicates: preds, trajectory_supported: !!preds.length, resolution: dGreens.length ? 'repair_attempted' : 'unresolved', deescalation, max_intensity: 2, urgency: 'review', claim_scope: 'episode', finding_status: 'provisional', review_status: 'not_reviewed',
          roles: { first_observed: 'P1', first_observed_note: 'First observed in this transcript. The transcript may start in the middle of the exchange.', intensifying: preds.length ? ['P1'] : [], responding: [], additional: [], de_escalating: nRep ? ['P1', 'P2'] : [] },
          confidence_status: 'unassessed', confidence_value: null, confidence_basis: ['each message is quoted from the text', 'the messages are linked by replies or threads'], evidence_sufficiency: 'sufficient_for_claim', limitations: [] }] };
      if (r.safety && evs.length >= 2) { const tm = (id, alert, name, esc, ident, ns) => ({ group: 'toxic', source: 'words', id, detector: 'TOXIC', name, alert_name: name, alert_id: alert, valence: 'toxic', status: 'concerning_pattern', urgency: 'routine_review', held: true, black_flag: false, esc_code: esc, identity_tag: ident, messages: ns, counter: [], questions: [], alternatives: [], confidence: 'unassessed', validated: false });
        r.safety.toxic = { version: '0.1.0-held-unvalidated', library_version: '0.1.0-definitions-only', matches: [tm('T001', 'TX-A01', 'Name-calling', 'ESC-02', false, [evs[2 % evs.length].n]), tm('T002', 'TX-C06', 'Blaming a group', 'ESC-02', true, [evs[1].n])], summary: { matches: 2 }, limits: [] }; }
      r.talk_flow = mockTalkFlow();
    }
    if (!old) {                                                       // the Empathy row of an AI run carries its `reading` (the six signs); with the word rules it is null
      const em = r.tracks.find((x) => x.key === 'empathy'), span = Date.parse('2026-10-16T17:40:00Z') - Date.parse('2026-10-12T09:10:00Z'), tm = byAi ? tracksModel(req.engine.key, req.engine.model) : null;
      if (em) applyEmpathy(em, { q, data: await get('empathy.json'), result: r, byAi, total: TOTAL, atOf: (n) => new Date(Date.parse('2026-10-12T09:10:00Z') + ((n - 1) / (TOTAL - 1)) * span).toISOString().slice(0, 19), model: tm, modelLabel: tm ? MODEL_LABEL[tm] || tm : null });
    }
    const NOT_SURE = 'Word rules read English wording and miss a lot. This shows how the wording moves along the chat. It does not show what anyone meant.';
    r.tracks_note = old ? NOT_SURE
      : partial ? `${NOT_SURE} The AI is still reading, so this first look uses the word rules only. It will change.`
      : byAi ? `The AI looked at the messages for this wording. It can be wrong, and it can miss wording. This shows how the wording moves along the chat. It does not show what anyone meant.${readN < TOTAL ? ` The AI read ${readN} of ${TOTAL} messages. The others are left out.` : ''}${req.engine?.key === 'ollama' ? ' Small local models find fewer of these than Claude does.' : ''}`
      : failed ? `The AI could not read the messages for this (the AI took too long to answer), so it used word rules only. ${NOT_SURE}` : NOT_SURE;
    if (!old) r.tracks_read = { by: byAi ? 'ai' : 'rules', stage: partial ? 'partial' : 'final', read: byAi ? readN : TOTAL, of: TOTAL, windows: byAi || failed ? Math.ceil(TOTAL / TRACK_PER_CALL) : 0, windows_failed: failed ? Math.ceil(TOTAL / TRACK_PER_CALL) : 0, left_out: 0, ...(byAi ? { model: tracksModel(req.engine.key, req.engine.model, req.engine.tracks_model), model_label: MODEL_LABEL[tracksModel(req.engine.key, req.engine.model, req.engine.tracks_model)] || tracksModel(req.engine.key, req.engine.model, req.engine.tracks_model) } : {}) };
  }
  const o = await get('options.json');
  const ck = req.context?.key === 'government' ? 'public_institutions' : req.context?.key;          // the old key is an alias
  const ctx = o.contexts.find((c) => c.key === ck) || o.contexts[0];
  const sens = o.sensitivities.find((s) => s.key === req.sensitivity) || o.sensitivities[1];
  const s = r.summary;
  const lvls = o.banter_levels || [], bl = lvls.find((b) => b.key === (req.context?.banter || ctx.banter)) || lvls.find((b) => b.key === 'standard');          // the level the person picked, else the one the context starts at
  s.context = { key: ctx.key, label: ctx.label, areas: ctx.areas.filter((a) => (req.context?.areas || []).includes(a.key)).map((a) => a.label), ...(bl ? { banter: bl.key, banter_label: bl.label } : {}) };
  if (r.talk_flow && bl) r.talk_flow = { ...r.talk_flow, banter: bl.key };
  // A run is always made at the widest level (4). The level the person chose only sets where the meter starts.
  s.sensitivity = { key: sens.key, level: sens.level, label: sens.label, title: sens.title, shows: sens.shows, use_when: sens.use_when };
  const mode = DEPTH[req.engine?.mode] || req.engine?.mode || null;
  s.engine_used = { key: req.engine?.key || 'rules', model: req.engine?.model || null, ...(mode ? { mode } : {}), llm_read: req.engine?.key === 'rules' ? 0 : 40 };
  if (s.engine_used.key !== 'rules') s.notes = [`The AI read all ${s.engine_used.llm_read} messages${mode ? ` (${mode === 'in_depth' ? 'In-depth' : 'Screening'})` : ''}.`, 'These are hints from the AI. They are weaker than flags.'];
  else {
    r.hints = []; s.notes = ['No AI engine was chosen, so there are no hints.'];
    r.patterns = r.patterns.filter((p) => p.source !== 'ai').map((p) => ({ ...p, source: 'rules' }));       // word rules only: nothing found by the AI
    r.pattern_map = r.pattern_map.filter((x) => r.patterns.some((p) => p.id === x.pattern_id));
  }
  if (q.get('nohints') === '1') r.hints = [];
  if (q.get('nopatterns') === '1') { r.patterns = []; r.pattern_map = []; r.big_picture = null; }
  if (stage === 'rules') quickVersion(r, s);
  else if (s.engine_used.key !== 'rules') checkThem(r, s, mode || 'screening');
  if (q.get('handoff') === '1') {
    s.messages_handoff = 2; s.messages_read = 38; s.not_assessable = 3;
    s.notes = [...s.notes, '2 messages have words about danger or hurting someone. Felixa set them aside. If someone may be in danger, call your local emergency number.'];          // the page does not show this note: it says the same in its own words (results.js)
  }
  if (q.get('empty') === '1') { r.flags = []; r.timeline.forEach((t) => { t.max_level = 0; t.count = 0; }); }
  if (req.focus?.none) {                                          // like the server: no category was picked, so none was looked for (the AI read only the tracks): no flag, hint or pattern, and one note that says why
    r.flags = []; r.hints = []; r.patterns = []; r.pattern_map = []; r.big_picture = null; r.timeline.forEach((t) => { t.max_level = 0; t.count = 0; });
    s.engine_used.llm_read = 0; s.notes = [NO_CATEGORY_NOTE];
    r.principles = ['Felixa describes messages, never people.', 'Good moments elsewhere in the chat do not cancel a concern. Finding nothing does not mean all is well.', DANGER_NOTE];          // the server leaves out the lines about flags, strength and patterns
  }
  const base = r.big_picture, bigs = Object.fromEntries([1, 2, 3, 4].map((n) => [String(n), bigFor(base, n, r)]));
  const all = { flags: r.flags, patterns: r.patterns, hints: r.hints, pattern_map: r.pattern_map };
  const rows = levelRows(r, o.sensitivities);
  if (q.get('lens') === '0') {                                    // an older server: it filters by the level that was chosen, has no min_level and the meter cannot move
    ['flags', 'patterns', 'hints'].forEach((k) => { r[k] = r[k].filter((x) => x.min_level <= sens.level); r[k].forEach((x) => { delete x.min_level; delete x.check; delete x.confirmed; }); });
    r.pattern_map = r.pattern_map.filter((x) => r.patterns.some((p) => p.id === x.pattern_id));
    r.big_picture = bigs[String(sens.level)];
    delete r.level_counts;
  } else if (q.get('flat') === '1') {                             // every item in the lists and level_counts as { "1": n, ... }: the shape the page was first built for
    r.level_counts = Object.fromEntries(rows.map((x) => [String(x.level), x.all]));
    r.big_picture = bigs[String(sens.level)];
  } else {                                                        // like the real server: the lists hold what the chosen level shows, `candidates` holds everything down to Level 4
    r.candidates = { ...all, big_picture: bigs };
    r.flags = all.flags.filter((x) => x.min_level <= sens.level); r.patterns = all.patterns.filter((x) => x.min_level <= sens.level); r.hints = all.hints.filter((x) => x.min_level <= sens.level);
    r.pattern_map = all.pattern_map.filter((x) => r.patterns.some((p) => p.id === x.pattern_id));
    r.big_picture = bigs[String(sens.level)];
    r.level_counts = rows;
  }
  r.levels.forEach((l) => { l.count = r.flags.filter((f) => f.in_context && f.risk.level === l.level).length; });
  r.focus = buildFocus(req.focus, o.categories, r.flags, s);
  lastResult = r; built.unshift(r); built.length = Math.min(built.length, 8);
  return r;
}

// The checks of the AI. In-depth reads twice and tries to prove every item wrong; Screening checks each item once against its own context. What fails is marked with the server's words, and goes to Level 4:
// here a hint, a pattern and a flag are not confirmed, one more pattern is weaker (one level later), and what held is confirmed.
function checkThem(r, s, mode) {
  const put = (x, verdict) => { const [label, note] = CHECK[mode][verdict]; x.check = { by: mode === 'in_depth' ? 'second_look' : 'context', verdict, reason: verdict === 'weaker' ? 'friendly_banter' : 'real_deadline', note, label, messages: [] }; };
  const hint = r.hints.find((x) => x.strength === 1), pat = r.patterns.find((p) => p.confidence === 'possible'), flag = r.flags.find((f) => f.key === 'F-D01-1'), weaker = r.patterns.find((p) => p.key === 'hot_cold');
  [hint, pat, flag].filter(Boolean).forEach((x) => { put(x, 'not_confirmed'); x.confirmed = false; x.min_level = 4; });
  if (weaker) { put(weaker, 'weaker'); weaker.min_level = Math.min(4, weaker.min_level + 1); }
  [...r.flags, ...r.patterns, ...r.hints].filter((x) => !x.check).forEach((x) => { x.confirmed = true; x.check = { by: mode === 'in_depth' ? 'second_look' : 'context', verdict: 'holds', reason: null, note: '', label: '', messages: [] }; });
  if (mode === 'in_depth') r.hints.filter((x) => x.confirmed && x.strength >= 3).forEach((x) => { x.min_level = 2; });       // a strong hint that the second look confirmed shows from Level 2
  const bad = [hint, pat, flag].filter(Boolean).length;
  s.notes = [...s.notes, mode === 'in_depth' ? `In-depth checked every flag, hint and pattern a second time. ${bad} could not be confirmed and are marked. ${weaker ? '1 was weaker.' : ''}`.trim() : `Each flag, hint and pattern was checked once against its own context. ${bad} could not be confirmed and are marked.`];
}

// The quick results: what the word rules find by themselves. The AI adds hints and more patterns later, and it may change a flag.
function quickVersion(r, s) {
  r.hints = [];
  r.patterns = r.patterns.filter((p) => p.source !== 'ai').map((p) => ({ ...p, source: 'rules' }));
  r.pattern_map = r.pattern_map.filter((x) => r.patterns.some((p) => p.id === x.pattern_id));
  if (r.flags.length > 2) {
    r.flags = r.flags.slice(0, -1);                                  // the AI will read one more flag
    const f = r.flags[1];
    f.confidence = { ...f.confidence, value: Math.max(0.3, +(f.confidence.value - 0.1).toFixed(2)), band: 'Moderately sure' };     // and it will be surer about this one
    f.min_level = levelForConf(f.confidence.value);
  }
  s.engine_used.llm_read = 0;
  s.notes = ['These quick results come from word rules. The AI is still reading.'];
}

/* ---------- focus answers ---------- */
let lastResult = null;
const built = [];                                                    // the results built for this page, newest first (a late quick result must not hide the final one)
export const currentResult = () => lastResult;
export const builtResults = () => built;                           // the review store looks an item up in these, like the server looks it up in the result of the job
const plural =(n, a, b) => `${n} ${n === 1 ? a : b || a + 's'}`;
function buildFocus(focus, categories, flags, s) {
  if (focus?.none) return { all: false, categories: [], questions: [], free_text: null, routed: [], answers: [], none: true };
  const ids = focus?.categories?.length ? focus.categories : categories.map((c) => c.id);
  const qs = focus?.questions || [];
  const answers = [];
  const answerFor = (c, question) => {
    const mine = flags.filter((f) => (f.categories || []).includes(c.id)).sort((a, b) => b.risk.value - a.risk.value);
    if (mine.length) {
      const top = mine[0];
      return { category_id: c.id, question, state: 'found', flag_keys: mine.map((f) => f.key), strongest: { level: top.risk.level, level_name: top.risk.level_name },
        summary: `Felixa found ${plural(mine.length, 'flag')} in the messages that help answer this. The strongest is "${top.behaviour.name}", strength ${top.risk.level} (${top.risk.level_name}), seen ${plural(top.occurrences, 'time')} between messages #${top.first_n} and #${top.last_n}. This is about messages, not people, and it is not validated.` };
    }
    if (c.assessable.active === 0) {
      return { category_id: c.id, question, state: 'cannot_assess_yet', flag_keys: [], strongest: null,
        summary: 'Felixa cannot check this yet. The patterns behind this question are not switched on in this version, so an empty answer would not mean anything.' };
    }
    return { category_id: c.id, question, state: 'nothing_reached_threshold', flag_keys: [], strongest: null,
      summary: `Not detected in the ${s.messages_read} messages Felixa read for this question.` };
  };
  for (const id of ids) {
    const c = categories.find((x) => x.id === id);
    if (!c) continue;
    const own = (c.sub_questions || []).filter((x) => qs.includes(x.id));
    if (own.length) own.forEach((x) => answers.push(answerFor(c, x.text))); else answers.push(answerFor(c, c.question));
  }
  if (focus?.free_text) {
    const c = categories.find((x) => x.id === ids[0]);
    if (c) answers.push({ ...answerFor(c, focus.free_text), question: focus.free_text });
  }
  return { categories: ids, answers };
}

/* ---------- chat (canned) ---------- */
// Same shape as POST /api/chat: { reply, suggestions, used, limited, settings }. No model is called.
const PERSON = /\b(is|are|was)\s+(\w+\s+)?(a |an |the )?(manipulat|l[i]ar|lying|toxic|narciss|abus|evil|bad person|guilty|gaslight)/i;
const ON_TOPIC = /setting|choose|pick|how many|messages?|time ?frame|date|days|sensitiv|engine|context|question|focus|result|flag|level|why|explain|look|first|mean|pattern|confiden|sure|run|analy|sample|latest|volume|help|what/i;
const SETUP_IDEAS = ['Help me choose my settings', 'Which question should I ask?', 'How many messages should I use?'];
const RESULT_IDEAS = ['Explain my results', 'What should I look at first?', 'Why was the top pattern flagged?'];
const FOCUS3 = ['C07', 'C10', 'C12'];
export function chatDemo(msgs) {
  msgs.push({ role: 'user', text: 'Help me choose my settings' });
  msgs.push({ role: 'assistant', text: 'Here is a good start for this work chat:\n- Read the latest 20 messages. It is a quick first try.\n- Use Level 2 Balanced. Use Level 3 when something feels off.\n- Use the Workplace setting.\n- Ask about pressure, upset and hiding who is responsible.', settings: demoSettings() });
}
function demoSettings() {
  return { timeframe: { mode: 'all' }, volume: { mode: 'last', n: 20 }, sensitivity: 'balanced', context: { key: 'workplace', areas: ['project'] }, focus: { categories: FOCUS3, questions: [], free_text: '' } };
}
function chatReply(json) {
  if (q.get('fail') === 'chat') throw err(503, 'ollama_unavailable', 'The model did not answer.');
  const msg = String(json?.message || '').trim();
  if (!msg) throw err(422, 'bad_request', 'Empty message.');
  if (json.upload_id && !uploads.has(json.upload_id)) throw err(404, 'upload_not_found', 'That file is gone. Please upload your chat again.');
  if (json.job_id && !jobs.has(json.job_id)) throw err(404, 'job_not_found', 'That result is gone. Please run the analysis again.');
  const eng = json.engine?.key || 'rules';
  if ((eng === 'claude_cli' || eng === 'anthropic' || eng === 'openai') && !json.engine.consent_cloud) throw err(422, 'consent_required', 'Consent is required.');
  const used = { engine: eng, model: json.engine?.model || null };
  const limited = eng === 'rules';
  const m = msg.toLowerCase();
  const up = json.upload_id ? uploads.get(json.upload_id) : null;
  const J = json.job_id ? jobs.get(json.job_id) : null;
  const R = J ? (J.final || J.quick || lastResult) : null;                 // the result of the job that was asked
  const out = (reply, suggestions, settings = null) => ({ reply, suggestions, used, limited, settings });
  if (/\breview/.test(m) && /how|what|where|can i|teach/.test(m)) return out(REVIEW_HELP, R ? RESULT_IDEAS : SETUP_IDEAS);      // how to review the flags, hints and patterns
  const ideas = R ? RESULT_IDEAS : SETUP_IDEAS;
  if (PERSON.test(msg)) {
    return out(`I look at messages, not people, so I cannot say what a person is like or what they meant.\n\n${R ? 'What I can say: three messages in a row blame someone else for a delay. You could ask: can we look at what happened without deciding whose fault it is?' : 'Once you run the chat, I can describe the messages that were flagged.'}`, ideas);
  }
  if (!ON_TOPIC.test(m)) return out('I do not know that one. I can help you choose your settings or understand your results.', ideas);
  if (!R) {
    if (!up) return out('Add a chat first. Then I can help you pick your settings.', ideas);
    const n = up.messages;
    if (/how many|messages should|number/.test(m)) {
      return out(`Your chat has ${n} messages.\n- For a quick test, read the latest 20.\n- A small number is much faster.\n- Read all of them once you are happy.`, ideas, { volume: { mode: 'last', n: Math.min(20, n) } });
    }
    if (/sensitiv|how early|meter|level/.test(m)) {
      return out('Use Level 2 for a normal check.\n- Use Level 3 when something feels off.\n- Use Level 1 when a mistake would cost a lot.\n- You can move the level later, on the results page.', ideas, { sensitivity: 'balanced' });
    }
    if (/which question|what question|ask|focus/.test(m)) {
      return out('These questions can find the most in a work chat like yours:\n- Is anyone pushing others to do things they do not want to do?\n- Is anyone trying to upset or provoke others?\n- Is anyone avoiding responsibility?', ideas, { focus: { categories: FOCUS3, questions: [], free_text: '' } });
    }
    return out(`Here is a good start for this chat of ${n} messages:\n- Read the latest 20 for a quick first try.\n- Level 2 Balanced. Use Level 3 when something feels off.\n- The Workplace setting.\n- Ask about pressure, upset and hiding who is responsible.`, ideas, demoSettings());
  }
  if (R.focus?.none) return out(`${NO_CATEGORY_NOTE} Run it again with a question picked to look for patterns.`, ['Explain my results', 'What can Felixa not do?']);          // like the server: a result with no category has no hint, pattern, meter or flag to explain
  const top = R.flags[0];
  const named = (R.patterns || []).find((p) => m.includes(p.name.toLowerCase()));     // "Explain the <name> pattern"
  if (named) {
    const steps = (named.mechanism?.generic_steps || []).slice(0, 3).map((t) => `- ${t}`).join('\n');
    return out(`${named.name}: ${named.definition}\n${steps}\nWhat it does: ${named.function}\nNothing here is proven. It is about messages, not people.`, ideas);
  }
  if (/hint/.test(m)) {
    const hs = R.hints || [];
    return out(hs.length ? `Hints are a second look by the AI. They are weaker than flags.\n- Felixa has ${plural(hs.length, 'hint')} here.\n- Each one points to messages by number.\n- They never change a strength and they are not proof.` : 'There are no hints in these results. Hints only come from an AI engine, and they are weaker than flags.', ideas);
  }
  if (/meter|speak up|sensitiv|how early/.test(m)) {
    return out('The meter sets how much shows.\n- Level 1 shows only clear patterns.\n- Level 4 also shows weak signs and guesses.\n- Moving it never runs the chat again.', ideas);
  }
  if (/(level|strength) (\d|one|two|three|four|five)|what does (level|strength)|mean/.test(m) && /level|strength/.test(m)) {
    return out('Strength shows how strong a pattern is, from 1 (Low) to 5 (Very high).\n- A strength of 3 is Moderate: read the messages around it.\n- It is not how sure we are. That is a separate score.', ideas);
  }
  if (/sure|confiden/.test(m)) return out('"How sure we are this is real" is separate from the strength.\n- A flag can be strong but unsure.\n- Or mild but very likely real.', ideas);
  if (/why|top|flagged/.test(m)) {
    return out(`"${top.behaviour.name}" was flagged because:\n- ${top.what_we_noticed}\n- What this kind of wording looks like: ${top.evidence?.[0]?.cue || 'see the messages'}.\n- Its strength is ${top.risk.level} of 5 (${top.risk.level_name}).\nThis is about messages, not people.`, ideas);
  }
  if (/first|next|look/.test(m)) {
    return out(`Start with "${top.behaviour.name}", messages #${top.first_n} to #${top.last_n}.\n- Read the messages around it.\n- Then look at the next flag down the list.\n- Nothing here is proven.`, ideas);
  }
  return out(`Felixa found ${plural(R.flags.length, 'flag')}.\n- The strongest is "${top.behaviour.name}", strength ${top.risk.level} of 5 (${top.risk.level_name}).\n- Three patterns are Mild.\n- Nothing here is proven, and it is about messages, not people.`, ideas);
}
