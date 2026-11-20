// Settings > Live sources: read one public Twitch channel as a guest, and list or stop the live sources.
// The text stays in the server's memory only. People show as P1, P2, P3; no names are kept.
import { h, mount, nextId } from './dom.js';
import { api } from './api.js';

export const CHANNEL = /^[a-z0-9_]{3,25}$/;
// What the person typed ("Twitch.tv/name", "#name", "Name") becomes the channel name.
export const channelOf = (v) => String(v || '').trim().toLowerCase().replace(/^https?:\/\//, '').replace(/^(www\.)?twitch\.tv\//, '').replace(/^#/, '').replace(/[/?#].*$/, '');
export const ERR = { bad_channel: 'That is not a Twitch channel name. Use 3 to 25 letters, numbers or _.', too_many: 'That is as many live sources as can be read at once. Stop one first.', already: 'That channel is already being read.' };
export const errText = (e) => ERR[e && e.code] || (e && e.message) || 'Something went wrong.';
export const rowText = (s) => `${s.label || s.id}: ${s.messages_in_window ?? s.messages ?? 0} messages, ${s.people ?? 0} people`;

ERR.not_enough_messages = 'This source needs at least 5 messages first.';
ERR.slow_down = 'Wait a few seconds before reading this source again.';
// The short answer for a finished run: how much was read, and the strongest finds (people are P1, P2, P3).
export function summaryOf(R) {
  const sm = (R && R.summary) || {}, fl = Array.isArray(R && R.flags) ? R.flags : [];
  const top = fl.slice().sort((a, b) => ((b.risk && b.risk.value) || 0) - ((a.risk && a.risk.value) || 0)).slice(0, 5)
    .map((f) => `${(f.behaviour && f.behaviour.name) || 'Find'} (${(f.risk && f.risk.level_name) || ''}): ${f.actor || '?'} to ${f.target || '?'}, ${f.occurrences || 1} times`);
  return { head: `Read ${sm.messages_read ?? 0} messages from ${(sm.participants || []).length} people with the word rules. ${fl.length ? `${fl.length} finds.` : 'Nothing found.'}`, top };
}

export function openLiveSources(opener, adopt = async () => false) {
  const tid = nextId('dlg-t'), dlg = h('dialog', { class: 'dlg', 'aria-labelledby': tid }), body = h('div');
  let list = null, err = '', busy = false, timer = null; const read = {};          // read[id] = { busy } or { head, top } or { err }
  const stop = () => { clearInterval(timer); for (const r of Object.values(read)) if (r.job_id && !r.adopted) { api.cancelJob(r.job_id).catch(() => {}); api.deleteUpload(r.upload_id).catch(() => {}); }          // a read that was not opened as results goes
     dlg.close(); dlg.remove(); opener?.focus?.(); };
  const load = () => api.sources().then((r) => { list = (r.sources || []).filter((s) => s.kind === 'live'); draw(); }).catch((e) => { err = errText(e); draw(); });
  const input = h('input', { type: 'text', class: 'input', 'aria-label': 'Twitch channel', placeholder: 'twitch.tv/channel', autocomplete: 'off', spellcheck: 'false' });
  const connect = () => {
    const ch = channelOf(input.value);
    if (!CHANNEL.test(ch)) { err = ERR.bad_channel; draw(); return; }
    busy = true; err = ''; draw();
    api.twitchConnect(ch).then(() => { busy = false; input.value = ''; load(); }).catch((e) => { busy = false; err = errText(e); draw(); });
  };
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); connect(); } });
  async function openIt(id) {
    const r = read[id]; if (!r || !r.job_id) return;
    if (await adopt(r)) { r.adopted = true; stop(); }
  }
  async function readNow(id) {
    const old = read[id]; if (old && old.job_id && !old.adopted) { api.cancelJob(old.job_id).catch(() => {}); api.deleteUpload(old.upload_id).catch(() => {}); }
    read[id] = { busy: true }; draw();
    try {
      const start = await api.readSource(id), { job_id } = start;
      for (let i = 0; i < 120 && dlg.isConnected; i++) {
        const j = await api.job(job_id);
        if (j.state === 'error') throw new Error('The reading did not finish.');
        if (j.state === 'done') { read[id] = { ...summaryOf(j.result), job_id, upload_id: start.upload_id, result: j.result, label: (list.find((x) => x.id === id) || {}).label, messages: start.messages, participants: start.participants }; break; }
        await new Promise((r) => setTimeout(r, 500));
      }
      if (read[id].busy) read[id] = { err: 'The reading took too long.' };
    } catch (e) { read[id] = { err: errText(e) }; }
    if (dlg.isConnected) draw();
  }
  function draw() {
    const rows = (list || []).map((s) => h('li', { class: 'ls-row' }, h('span', null, rowText(s)), ' ',
      h('button', { class: 'btn btn-sm', type: 'button', 'data-read': s.id, disabled: !!(read[s.id] && read[s.id].busy), on: { click: () => readNow(s.id) } }, 'Read now'), ' ',
      h('button', { class: 'btn btn-sm', type: 'button', 'data-stop': s.id, on: { click: () => api.removeSource(s.id).then(load).catch((e) => { err = errText(e); draw(); }) } }, 'Stop'),
      read[s.id] && (read[s.id].err ? h('p', { class: 'field-error', role: 'alert' }, read[s.id].err) : read[s.id].busy ? h('p', { class: 'muted' }, 'Reading.') : h('div', { 'data-result': s.id }, h('p', null, read[s.id].head), ...(read[s.id].top || []).map((t) => h('p', { class: 'muted' }, t)), h('button', { class: 'btn btn-sm', type: 'button', 'data-open-results': s.id, on: { click: () => openIt(s.id) } }, 'Open results')))));
    mount(body,
      h('p', { class: 'muted' }, 'Read the chat of one public Twitch channel while it is live. No account or key is needed, and nothing is written to the chat. Messages stay in memory only and are gone when the app closes.'),
      h('div', null, input, ' ', h('button', { class: 'btn btn-primary', type: 'button', 'data-live': 'connect', disabled: busy, on: { click: connect } }, busy ? 'Connecting' : 'Connect')),
      err ? h('p', { class: 'field-error', role: 'alert' }, err) : null,
      list === null ? h('p', { class: 'muted' }, 'Looking for live sources.') : list.length ? h('ul', { class: 'ls-list' }, ...rows) : h('p', { class: 'muted' }, 'No live sources yet.'));
  }
  dlg.append(h('div', { class: 'dlg-in' }, h('h2', { id: tid }, 'Live sources'), body, h('div', { class: 'dlg-actions' }, h('button', { class: 'btn', type: 'button', on: { click: stop } }, 'Close'))));
  dlg.addEventListener('cancel', (e) => { e.preventDefault(); stop(); });
  document.body.append(dlg); dlg.showModal(); draw(); load();
  timer = setInterval(load, 5000);          // the counts grow while the chat is read
}
