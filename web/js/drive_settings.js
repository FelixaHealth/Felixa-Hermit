// Settings > Google Drive: connect or disconnect. Saving and opening stay in the Workplace.
import { h, mount, nextId } from './dom.js';
import { icon } from './icons.js';
import { api } from './api.js';
import { S } from './state.js';
import { DRV, drvLoad, drvConnect, drvDisconnect } from './drive_state.js';

export function openDriveSettings(opener, after = () => {}, go = null) {
  const tid = nextId('dlg-t'), dlg = h('dialog', { class: 'dlg', 'aria-labelledby': tid }), body = h('div');
  const close = () => { dlg.close(); dlg.remove(); after(); opener?.focus?.(); };
  const org = DRV.orgName || 'Organization';
  const draw = () => {
    const st = DRV.status;
    const kids = [];
    if (!st) kids.push(h('p', { class: 'muted' }, 'Looking for Google Drive.'));
    else if (!st.configured) kids.push(h('p', { class: 'muted' }, 'Google Drive is not set up on this computer. Its two keys are missing.'));
    else if (st.connected) kids.push(h('p', null, 'Connected to your Google account.'), h('p', { class: 'muted' }, `Save to Drive in the Workplace puts the chat text and its full result, with quotes, in your Drive: Felixa PTB, then ${org}. Nothing is saved until you press it.`),
      DRV.list == null ? h('p', { class: 'muted' }, 'Reading your Drive folder.') : DRV.list.length ? h('ul', { class: 'wk-runs' }, DRV.list.map((f) => h('li', { class: 'wk-run' }, h('span', { class: 'wp-main' }, h('span', { class: 'wp-name' }, f.name), h('span', { class: 'wp-sub' }, f.at ? `Saved ${new Date(f.at).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}` : 'Saved')),
        go ? h('button', { class: 'btn btn-sm', type: 'button', 'data-drive-open': f.id, on: { click: () => api.driveFile(f.id).then((r) => { S.result = r.result; S.jobId = null; S.view = null; close(); go('results'); }).catch((e) => { DRV.error = (e && e.message) || 'That file could not be opened.'; draw(); }) } }, icon('eye'), 'Open results') : null))) : h('p', { class: 'muted' }, 'Nothing saved in Drive for this organization yet.'),
      h('div', null, h('button', { class: 'btn', type: 'button', 'data-drive': 'disconnect', on: { click: () => drvDisconnect(draw) } }, 'Disconnect Google Drive')));
    else kids.push(h('p', { class: 'muted' }, 'Connect your Google account to keep chats and full results in your own Drive. PTB can see only the files it makes. Nothing is saved until you press Save to Drive.'),
      h('div', null, h('button', { class: 'btn btn-primary', type: 'button', 'data-drive': 'connect', disabled: DRV.busy, on: { click: () => drvConnect(org, draw) } }, icon('cloud'), DRV.busy ? 'Waiting for Google' : 'Connect Google Drive')));
    if (DRV.error) kids.push(h('p', { class: 'field-error', role: 'alert' }, DRV.error));
    mount(body, ...kids);
  };
  dlg.append(h('div', { class: 'dlg-in' }, h('h2', { id: tid }, 'Google Drive'), body, h('div', { class: 'dlg-actions' }, h('button', { class: 'btn', type: 'button', on: { click: close } }, 'Close'))));
  dlg.addEventListener('cancel', (e) => { e.preventDefault(); close(); });
  document.body.append(dlg); dlg.showModal();
  if (DRV.status) draw(); else { draw(); api.driveStatus().then((s) => { DRV.status = s; draw(); }).catch(() => { DRV.status = { configured: false, connected: false }; draw(); }); }
}
