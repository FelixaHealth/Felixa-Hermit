// Google Drive: the state Settings uses (connected or not). Memory only. Chats and results are never saved to Drive (the Save button was removed on 2026-11-18).
import { api } from './api.js';

export const DRV = { status: null, orgName: '', busy: false, error: '' };          // Google Drive: connected or not
let drvTimer = null;
export function drvLoad(orgName, repaint, force = false) {
  if (!force && DRV.status && DRV.orgName === orgName) return;
  DRV.orgName = orgName;
  api.driveStatus().then((s) => { DRV.status = s; repaint(); })
    .catch((e) => { DRV.status = DRV.status || { configured: false, connected: false }; DRV.error = (e && e.message) || ''; repaint(); });
}
export function drvConnect(orgName, repaint) {
  DRV.error = ''; DRV.busy = true; repaint();
  api.driveConnect().then((r) => {
    window.open(r.url, '_blank', 'noopener');
    let tries = 0; clearInterval(drvTimer);
    drvTimer = setInterval(() => { tries++; api.driveStatus().then((s) => { if (s.connected || tries > 60) { clearInterval(drvTimer); DRV.busy = false; drvLoad(orgName, repaint, true); } }).catch(() => {}); }, 2000);
  }).catch((e) => { DRV.busy = false; DRV.error = (e && e.message) || 'Google Drive could not be connected.'; repaint(); });
}
export function drvDisconnect(repaint) {
  clearInterval(drvTimer);
  return api.driveDisconnect().then(() => { DRV.status = { ...(DRV.status || {}), connected: false }; DRV.error = ''; repaint(); });
}
