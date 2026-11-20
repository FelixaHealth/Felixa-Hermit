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

export function openLiveSources(opener) {
  const tid = nextId('dlg-t'), dlg = h('dialog', { class: 'dlg', 'aria-labelledby': tid }), body = h('div');
  let list = null, err = '', busy = false, timer = null;
  const stop = () => { clearInterval(timer); dlg.close(); dlg.remove(); opener?.focus?.(); };
  const load = () => api.sources().then((r) => { list = (r.sources || []).filter((s) => s.kind === 'live'); draw(); }).catch((e) => { err = errText(e); draw(); });
  const input = h('input', { type: 'text', class: 'input', 'aria-label': 'Twitch channel', placeholder: 'twitch.tv/channel', autocomplete: 'off', spellcheck: 'false' });
  const connect = () => {
    const ch = channelOf(input.value);
    if (!CHANNEL.test(ch)) { err = ERR.bad_channel; draw(); return; }
    busy = true; err = ''; draw();
    api.twitchConnect(ch).then(() => { busy = false; input.value = ''; load(); }).catch((e) => { busy = false; err = errText(e); draw(); });
  };
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); connect(); } });
  function draw() {
    const rows = (list || []).map((s) => h('li', { class: 'ls-row' }, h('span', null, rowText(s)), ' ',
      h('button', { class: 'btn btn-sm', type: 'button', 'data-stop': s.id, on: { click: () => api.removeSource(s.id).then(load).catch((e) => { err = errText(e); draw(); }) } }, 'Stop')));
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
