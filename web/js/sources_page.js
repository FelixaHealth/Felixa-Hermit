// The Sources page: where the text comes from. Live (a public Twitch channel), Upload (a chat file, a pasted text or a voice file) and Scrape (public comments from a link).
// Everything is kept in the server's memory only. People are P1, P2, P3 (Person A, B, C in a file). "Read now" reads a source with the word rules (no AI); "Open results" makes it the chat of the page.
import { h, mount } from './dom.js';
import { S } from './state.js';
import { api } from './api.js';
import { toast, confirmDialog } from './ui.js';
import { letGoOfChat, adoptUpload, noteHeld } from './forget.js';
import { confirmReplace } from './nav_run.js';
import { channelOf, CHANNEL, ERR, errText, summaryOf } from './live_sources.js';

export const TABS = [['live', 'Live'], ['upload', 'Upload'], ['scrape', 'Scrape']];
const KIND = { live: 'Live', text: 'Text file', dl: 'Decipher Lab', voice: 'Voice', yt: 'YouTube', rd: 'Reddit', tw: 'Twitch', twl: 'Twitch live' };
export const kindName = (s) => KIND[s.k] || s.label || 'Source';
export const titleOf = (s) => (s.label && s.label.toLowerCase().startsWith(kindName(s).toLowerCase()) ? s.label : `${kindName(s)}${s.label && s.label !== kindName(s) ? `: ${s.label}` : ''}`);
export const sizeText = (s) => `${s.messages_in_window ?? s.messages ?? 0} messages, ${s.people ?? 0} people`;
export const canRead = (s) => !s.status || s.status === 'Ready';
const scrapeText = (e) => (e && e.code === 'scrape_failed' ? e.message : errText(e));

// A read of a source becomes the chat and the results of the page, as if a file had been uploaded and run with the word rules.
export async function adoptRead(x, ctx) {
  if (S.running) { toast('A run is going on. Wait for it, or stop it, first.'); return false; }
  if (!(await confirmReplace())) return false;
  await letGoOfChat();
  adoptUpload(x.upload_id);
  S.upload = { upload_id: x.upload_id, filename: `${x.label || 'Source'}`, format: 'source', messages: x.messages, participants: x.participants || [], ignored_lines: 0, contact_only: 0, pasted_blocks: 0, repeated_messages: 0, first_at: null, last_at: null, has_times: true, preview: [], warnings: [] };
  S.lost = false; S.timeframe = { mode: 'all', days: 30, from: '', to: '' }; S.volume = { mode: 'all', n: 50 };
  S.result = x.result; S.jobId = x.job_id; S.running = false; S.job = null; S.partialNote = null; S.finishedAt = Date.now();
  S.run = { engine: 'rules', tracksModel: null };
  ['upload', 'review', 'results'].forEach((k) => S.visited.add(k));
  noteHeld(); ctx.go('results');
  return true;
}

export function viewSources(ctx) {
  const page = h('div', { class: 'esc-page src-page' });
  let tab = S.sourcesTab || 'live', list = null, err = '', busy = '', timer = null;
  const read = {};          // read[id] = { busy } | { head, top, job_id, ... } | { err }
  const forgetRead = (r) => { if (r && r.job_id && !r.adopted) { api.cancelJob(r.job_id).catch(() => {}); api.deleteUpload(r.upload_id).catch(() => {}); } };
  const load = () => api.sources().then((r) => { list = r.sources || []; if (page.isConnected) draw(); }).catch((e) => { err = errText(e); if (page.isConnected) draw(); });
  const tick = () => { if (!page.isConnected) { clearInterval(timer); timer = null; Object.values(read).forEach(forgetRead); return; } if (!busy) load(); };
  const fail = (e) => { busy = ''; err = scrapeText(e); draw(); };
  const done = () => { busy = ''; err = ''; load(); };

  const live = () => {
    const input = h('input', { type: 'text', class: 'input', 'aria-label': 'Twitch channel', placeholder: 'twitch.tv/channel', autocomplete: 'off', spellcheck: 'false' });
    const go = () => { const ch = channelOf(input.value); if (!CHANNEL.test(ch)) { err = ERR.bad_channel; draw(); return; } busy = 'live'; err = ''; draw(); api.twitchConnect(ch).then(done).catch(fail); };
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); go(); } });
    return [h('p', { class: 'muted' }, 'Read the chat of one public Twitch channel while it is live. No account or key is needed, and nothing is written to the chat.'),
      h('div', null, input, ' ', h('button', { class: 'btn btn-primary', type: 'button', 'data-live': 'connect', disabled: !!busy, on: { click: go } }, busy === 'live' ? 'Connecting' : 'Connect'))];
  };
  const upload = () => {
    const file = h('input', { type: 'file', 'aria-label': 'Chat file or voice file', 'data-upload': 'file' });
    const go = () => { const f = file.files && file.files[0]; if (!f) { err = ERR.unreadable; draw(); return; } const form = new FormData(); form.append('file', f, f.name); busy = 'upload'; err = ''; draw(); api.uploadSource(form).then(done).catch(fail); };
    return [h('p', { class: 'muted' }, 'A chat file, or a voice file. It is read on this computer and kept in memory only.'),
      h('div', null, file, ' ', h('button', { class: 'btn btn-primary', type: 'button', 'data-upload': 'add', disabled: !!busy, on: { click: go } }, busy === 'upload' ? 'Reading' : 'Add'))];
  };
  const scrape = () => {
    const url = h('input', { type: 'text', class: 'input', 'aria-label': 'Link', placeholder: 'A YouTube video, a Reddit thread or a Twitch replay', autocomplete: 'off', spellcheck: 'false' });
    const go = () => { const u = url.value.trim(); if (!u) { err = 'Paste a link first.'; draw(); return; } busy = 'scrape'; err = ''; draw(); api.scrapeSource(u).then(done).catch(fail); };
    url.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); go(); } });
    return [h('p', { class: 'muted' }, 'The public comments under a link. Links, mentions and phone numbers are masked.'),
      h('div', null, url, ' ', h('button', { class: 'btn btn-primary', type: 'button', 'data-scrape': 'add', disabled: !!busy, on: { click: go } }, busy === 'scrape' ? 'Reading' : 'Add'))];
  };

  async function readNow(s) {
    forgetRead(read[s.id]); read[s.id] = { busy: true }; draw();
    try {
      const start = await api.readSource(s.id), { job_id } = start;
      for (let i = 0; i < 120; i++) {
        const j = await api.job(job_id);
        if (j.state === 'error') throw new Error('The reading did not finish.');
        if (j.state === 'done') { read[s.id] = { ...summaryOf(j.result), job_id, upload_id: start.upload_id, result: j.result, label: s.label, messages: start.messages, participants: start.participants }; break; }
        await new Promise((r) => setTimeout(r, 500));
      }
      if (read[s.id].busy) read[s.id] = { err: 'The reading took too long.' };
    } catch (e) { read[s.id] = { err: errText(e) }; }
    if (page.isConnected) draw(); else forgetRead(read[s.id]);
  }
  async function openIt(id) {
    const r = read[id]; if (!r || !r.job_id) return;
    if (await adoptRead(r, ctx)) r.adopted = true;
  }
  const remove = (s) => { forgetRead(read[s.id]); delete read[s.id]; api.removeSource(s.id).then(load).catch((e) => { err = errText(e); draw(); }); };

  const row = (s) => {
    const r = read[s.id];
    return h('li', { class: 'ls-row', 'data-source': s.id },
      h('span', null, h('b', null, titleOf(s)), ` ${sizeText(s)}${s.status && s.status !== 'Ready' ? `, ${s.status}` : ''}`), ' ',
      canRead(s) ? h('button', { class: 'btn btn-sm', type: 'button', 'data-read': s.id, disabled: !!(r && r.busy), on: { click: () => readNow(s) } }, 'Read now') : null, ' ',
      h('button', { class: 'btn btn-sm', type: 'button', 'data-stop': s.id, on: { click: () => remove(s) } }, s.kind === 'live' ? 'Stop' : 'Remove'),
      r && (r.err ? h('p', { class: 'field-error', role: 'alert' }, r.err) : r.busy ? h('p', { class: 'muted' }, 'Reading.')
        : h('div', { 'data-result': s.id }, h('p', null, r.head), ...(r.top || []).map((t) => h('p', { class: 'muted' }, t)),
          h('button', { class: 'btn btn-sm', type: 'button', 'data-open-results': s.id, on: { click: () => openIt(s.id) } }, 'Open results'))));
  };

  function draw() {
    const tabBar = h('div', { class: 'tabs', role: 'tablist', 'aria-label': 'Where the text comes from' }, TABS.map(([k, label]) => h('button', { class: 'tab', role: 'tab', type: 'button', 'data-tab': k, 'aria-selected': String(tab === k), on: { click: () => { tab = S.sourcesTab = k; err = ''; draw(); } } }, label)));
    mount(page, h('p', { class: 'esc-lead' }, 'Where the text comes from. Everything is kept in memory only and is gone when the app closes.'), tabBar,
      h('div', { role: 'tabpanel' }, ...(tab === 'live' ? live() : tab === 'upload' ? upload() : scrape())),
      err ? h('p', { class: 'field-error', role: 'alert' }, err) : null,
      list === null ? h('p', { class: 'muted' }, 'Looking for sources.') : list.length ? h('ul', { class: 'ls-list' }, ...list.map(row)) : h('p', { class: 'muted' }, 'No sources yet.'));
  }
  draw(); load();
  timer = setInterval(tick, 5000);          // the counts of a live source grow while the chat is read
  return { body: page, hideFoot: true, eyebrow: 'Sources', meta: { title: 'Sources', lead: '', hidden: false } };
}
