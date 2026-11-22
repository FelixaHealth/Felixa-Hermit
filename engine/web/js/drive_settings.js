// Settings > Google Drive: connect or disconnect. Chats and results are never saved to Drive.
import { h, mount, nextId } from './dom.js';
import { icon } from './icons.js';
import { api } from './api.js';
import { DRV, drvConnect, drvDisconnect } from './drive_state.js';

export function openDriveSettings(opener, after = () => {}) {
  const tid = nextId('dlg-t'), dlg = h('dialog', { class: 'dlg', 'aria-labelledby': tid }), body = h('div');
  const close = () => { dlg.close(); dlg.remove(); after(); opener?.focus?.(); };
  const org = DRV.orgName || 'Organization';
  const draw = () => {
    const st = DRV.status;
    const kids = [];
    if (!st) kids.push(h('p', { class: 'muted' }, 'Looking for Google Drive.'));
    else if (!st.configured) kids.push(h('p', { class: 'muted' }, 'Google Drive is not set up on this computer. Its two keys are missing.'));
    else if (st.connected) kids.push(h('p', null, 'Connected to your Google account.'), h('p', { class: 'muted' }, 'Chats and results are never saved to Drive. PTB can see only the files it makes.'),
      h('div', null, h('button', { class: 'btn', type: 'button', 'data-drive': 'disconnect', on: { click: () => drvDisconnect(draw) } }, 'Disconnect Google Drive')));
    else kids.push(h('p', { class: 'muted' }, 'Connect your Google account. PTB can see only the files it makes. Chats and results are never saved to Drive.'),
      h('div', null, h('button', { class: 'btn btn-primary', type: 'button', 'data-drive': 'connect', disabled: DRV.busy, on: { click: () => drvConnect(org, draw) } }, icon('cloud'), DRV.busy ? 'Waiting for Google' : 'Connect Google Drive')));
    if (DRV.error) kids.push(h('p', { class: 'field-error', role: 'alert' }, DRV.error));
    mount(body, ...kids);
  };
  dlg.append(h('div', { class: 'dlg-in' }, h('h2', { id: tid }, 'Google Drive'), body, h('div', { class: 'dlg-actions' }, h('button', { class: 'btn', type: 'button', on: { click: close } }, 'Close'))));
  dlg.addEventListener('cancel', (e) => { e.preventDefault(); close(); });
  document.body.append(dlg); dlg.showModal();
  if (DRV.status) draw(); else { draw(); api.driveStatus().then((s) => { DRV.status = s; draw(); }).catch(() => { DRV.status = { configured: false, connected: false }; draw(); }); }
}
