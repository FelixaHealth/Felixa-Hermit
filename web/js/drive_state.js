// Google Drive: the state the Workplace and Settings share (connected or not, what is saved for the organization). Memory only.
import { api } from './api.js';

export const DRV = { status: null, list: null, orgName: '', busy: false, error: '', saved: new Set() };          // Google Drive: connected or not, what is saved there for this organization
let drvTimer = null;
export function drvLoad(orgName, repaint, force = false) {
  if (!force && DRV.status && DRV.orgName === orgName) return;
  DRV.orgName = orgName; DRV.list = null;
  api.driveStatus().then((s) => { DRV.status = s; if (!s.connected) { repaint(); return null; } return api.driveList(orgName).then((l) => { DRV.list = l.files || []; repaint(); }); })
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
  return api.driveDisconnect().then(() => { DRV.status = { ...(DRV.status || {}), connected: false }; DRV.list = null; DRV.error = ''; repaint(); });
}
