// API client. Only talks to same-origin /api. In ?mock=1 mode it is served by mock.js instead.
export const MOCK = typeof location !== 'undefined' && new URLSearchParams(location.search).get('mock') === '1';          // no location in node, so the tests can load this file

export class ApiError extends Error {
  constructor(code, message, status) { super(message || code); this.code = code; this.status = status || 0; }
}

const STOPPED = 'Reading was stopped.';
const stopped = (e) => !!e && e.name === 'AbortError';          // the person pressed Stop: the request was cancelled on purpose

async function request(method, path, { json, form, keepalive, signal } = {}) {
  if (MOCK) {
    const { mockRequest } = await import('./mock.js');
    return mockRequest(method, path, { json, form, signal });
  }
  const init = { method, headers: { Accept: 'application/json' }, credentials: 'same-origin', cache: 'no-store' };
  if (keepalive) init.keepalive = true;          // lets a "forget this" call finish while the page closes
  if (signal) init.signal = signal;              // lets the person stop a long reading
  if (json !== undefined) { init.headers['Content-Type'] = 'application/json'; init.body = JSON.stringify(json); }
  if (form) init.body = form;
  let res;
  try { res = await fetch(path, init); } catch (e) { if (stopped(e)) throw new ApiError('cancelled', STOPPED, 0); throw new ApiError('network', 'The PTB server could not be reached.', 0); }
  let data = null;
  let text = '';
  try { text = await res.text(); } catch (e) { if (stopped(e)) throw new ApiError('cancelled', STOPPED, 0); throw new ApiError('network', 'The PTB server could not be reached.', 0); }
  if (text) { try { data = JSON.parse(text); } catch { data = null; } }
  if (res.status === 401 && data && data.code === 'locked') { try { location.replace('/login.html'); } catch { /* the message below still shows */ } }          // the sign-in ran out (or the code changed): back to the code page, not an error card
  if (!res.ok) {
    // accept {code,message}, {error:{code,message}} and FastAPI {detail:{...}|"..."}
    const e = (data && (data.error || data.detail)) || data || {};
    const code = (typeof e === 'object' && e.code) || (data && data.code) || `http_${res.status}`;
    const msg = (typeof e === 'string' ? e : e.message) || (data && data.message) || '';
    const err = new ApiError(String(code), msg, res.status);
    err.data = e && typeof e === 'object' ? e : (data && typeof data === 'object' ? data : null);       // extra fields, for example { have, need } when there are too few reviews
    throw err;
  }
  return data;
}

// ?a=1&b=2 from an object, leaving out empty values
const query = (o = {}) => { const q = new URLSearchParams(); for (const [k, v] of Object.entries(o)) if (v !== '' && v !== null && v !== undefined) q.set(k, String(v)); return q.toString() ? `?${q}` : ''; };

export const api = {
  options: () => request('GET', '/api/options'),
  setKey: (key) => request('PUT', '/api/anthropic-key', { json: { key } }),
  forgetKey: () => request('DELETE', '/api/anthropic-key'),
  setOpenaiKey: (key) => request('PUT', '/api/openai-key', { json: { key } }),
  forgetOpenaiKey: () => request('DELETE', '/api/openai-key'),
  // A chat file, a pasted text or a voice file can take a while to read (there is no size or time limit). The page picks an id (`read.id`), asks how far the reading is (readingState) and can stop it (`read.signal`, stopReading).
  uploadFile: (file, read = {}) => { const f = new FormData(); if (read.id) f.append('read_id', read.id); f.append('file', file, file.name); return request('POST', '/api/upload', { form: f, signal: read.signal }); },
  uploadText: (text, read = {}, name = '') => { const f = new FormData(); if (read.id) f.append('read_id', read.id); f.append('text', text); if (String(name || '').trim()) f.append('name', String(name).trim()); return request('POST', '/api/upload', { form: f, signal: read.signal }); },          // name: what the person called the pasted chat (the server shows it instead of "pasted-text.txt")
  sources: () => request('GET', '/api/sources'),          // live sources and uploaded chats kept in memory (see live_sources.js)
  twitchConnect: (channel) => request('POST', '/api/sources/twitch', { json: { channel } }),
  uploadSource: (form) => request('POST', '/api/sources/upload', { form }),
  scrapeSource: (url) => request('POST', '/api/sources/scrape', { json: { url } }),
  readSource: (id) => request('POST', `/api/sources/${encodeURIComponent(id)}/analyse`),          // word rules only, no AI; the answer is a job to ask about with job()
  removeSource: (id) => request('DELETE', `/api/sources/${encodeURIComponent(id)}`),
  demo: (chat) => request('POST', chat ? `/api/demo?chat=${encodeURIComponent(chat)}` : '/api/demo'),
  transcribe: (file, read = {}) => { const f = new FormData(); if (read.id) f.append('read_id', read.id); f.append('file', file, file.name); return request('POST', '/api/transcribe', { form: f, signal: read.signal }); },
  readingState: (id) => request('GET', `/api/reading/${encodeURIComponent(id)}`),
  stopReading: (id, keepalive) => request('DELETE', `/api/reading/${encodeURIComponent(id)}`, { keepalive }),
  analyse: (body) => request('POST', '/api/analyse', { json: body }),
  job: (id) => request('GET', `/api/jobs/${encodeURIComponent(id)}`),
  safetyAiOptions: () => request('GET', '/api/safety/ai'),          // the local models that can read for coercion, and the seconds each takes for a message
  safetyReadStart: (jobId, model, passes, more = {}) => request('POST', `/api/jobs/${encodeURIComponent(jobId)}/safety/read`, { json: { model, passes, ...more } }),
  safetyReadStatus: (jobId) => request('GET', `/api/jobs/${encodeURIComponent(jobId)}/safety/read`),
  safetyReadStop: (jobId) => request('DELETE', `/api/jobs/${encodeURIComponent(jobId)}/safety/read`),
  safetyReads: () => request('GET', '/api/safety/reads'),          // what the twenty High Risk detectors read
  predictReasons: (jobId, body) => request('POST', `/api/jobs/${encodeURIComponent(jobId)}/predict/reasons`, { json: body }),          // the AI's reasons for the forecast (never the numbers)
  driveStatus: () => request('GET', '/api/drive/status'),                                                // Google Drive for the Workplace (local use only)
  driveConnect: () => request('POST', '/api/drive/connect'),
  driveDisconnect: () => request('DELETE', '/api/drive/connect'),
  safetyLibrary: () => request('GET', '/api/safety/library'),        // the 55 alert definitions (reference data)
  jobFem: (id, readerModel = null, profile = null) => request('POST', `/api/jobs/${encodeURIComponent(id)}/fem`, { json: { ...(readerModel ? { reader_model: readerModel } : {}), ...(profile ? { profile } : {}) } }),          // FEM (experimental) beside the Core for a finished run: the same chat, nothing sent to a model, nothing kept
  jobFemStages: (id, apply) => request('POST', `/api/jobs/${encodeURIComponent(id)}/fem/stages`, { json: { apply: !!apply } }),          // step H: FEM's stages (or the Core's own answer) in the Core's shape, from the last FEM reading; nothing is read again
  jobTracks: (id, keys) => request('POST', `/api/jobs/${encodeURIComponent(id)}/tracks`, { json: { tracks: keys } }),          // the tracks (word rules) for a finished run that was not asked for them: the Escalation and Empathy pages
  cancelJob: (id, keepalive) => request('DELETE', `/api/jobs/${encodeURIComponent(id)}`, { keepalive }),                    // stops a run that is going on, and deletes one that has finished
  chat: (body) => request('POST', '/api/chat', { json: body }),
  estimate: (body) => request('POST', '/api/estimate', { json: body }),
  deleteUpload: (id, keepalive) => request('DELETE', `/api/uploads/${encodeURIComponent(id)}`, { keepalive }),
  // Pictures (see ocr.js). The files go in the order the person chose. The text is held in memory by the server until it is confirmed or forgotten.
  // The page picks the id, so it can ask how far the reading is while this call is still open.
  ocrStart: (files, id) => { const f = new FormData(); if (id) f.append('ocr_id', id); files.forEach((x) => f.append('files', x, x.name)); return request('POST', '/api/ocr', { form: f }); },
  ocrStatus: (id) => request('GET', `/api/ocr/${encodeURIComponent(id)}/status`),
  ocrPrepare: () => request('POST', '/api/ocr/prepare'),
  ocrPrepareState: () => request('GET', '/api/ocr/prepare'),
  ocrConfirm: (id, body) => request('POST', `/api/ocr/${encodeURIComponent(id)}/confirm`, { json: body }),
  ocrForget: (id, keepalive) => request('DELETE', `/api/ocr/${encodeURIComponent(id)}`, { keepalive }),
  // Review and teaching (see review.js). The page never sends chat text: it sends the run, the item and the answer.
  reviewStatus: () => request('GET', '/api/review/status'),
  reviewVocab: () => request('GET', '/api/review/vocab'),
  review: (body) => request('POST', '/api/review', { json: body }),
  reviewSession: (jobId) => request('GET', `/api/review/session?job_id=${encodeURIComponent(jobId)}`),
  reviewStats: (filter = {}) => request('GET', `/api/review/stats${query(filter)}`),
  reviewContext: (jobId, type, key) => request('GET', `/api/review/context${query({ job_id: jobId, item_type: type, item_key: key })}`),
  reviewList: (limit = 50, offset = 0) => request('GET', `/api/review/list${query({ limit, offset })}`),
  reviewGuide: () => request('GET', '/api/review/guide'),
  reviewExport: (filter = {}) => request('POST', `/api/review/export${query(filter)}`),
  reviewEvaluate: (body) => request('POST', '/api/review/evaluate', { json: body }),
  reviewEvaluation: (id) => request('GET', `/api/review/evaluate/${encodeURIComponent(id)}`),
  reviewDelete: (id) => request('DELETE', `/api/review/${encodeURIComponent(id)}`),
  reviewDeleteAll: () => request('DELETE', '/api/review'),
  // Teaching files from the Tracks (see teach_check.js). The masked messages are held by the server beside the run; the page sends the run, the track, the message number and the answer.
  teachStatus: (jobId) => request('GET', `/api/teach/tracks/status${query({ job_id: jobId })}`),
  teachCheck: (jobId, track, offset = 0, limit = 10) => request('GET', `/api/teach/tracks/check${query({ job_id: jobId, track, offset, limit })}`),
  teachAnswer: (body) => request('PUT', '/api/teach/tracks/check', { json: body }),
  teachSample: (jobId) => request('GET', `/api/teach/tracks/sample${query({ job_id: jobId })}`),
  teachExport: (body) => request('POST', '/api/teach/tracks/export', { json: body }),
  teachForget: (jobId) => request('DELETE', `/api/teach/tracks${query({ job_id: jobId })}`),
  teachGuide: () => request('GET', '/api/teach/tracks/guide'),
  teachEmpathyCheck: (jobId, offset = 0, limit = 10) => request('GET', `/api/teach/empathy/check${query({ job_id: jobId, offset, limit })}`),          // the Empathy rows of the same section: one message each
  teachEmpathyAnswer: (body) => request('PUT', '/api/teach/empathy/check', { json: body }),
};
