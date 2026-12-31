'use strict';
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
let DATA = { requests: [], orgs: [], sources: [] };
function say(text, bad) { const m = $('msg'); m.textContent = text; m.className = 'notice' + (bad ? ' bad' : ''); m.hidden = !text; if (text) m.scrollIntoView({ block: 'nearest' }); }
async function api(path, body) {
  const r = await fetch(path, body === undefined ? { credentials: 'same-origin' } : { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (r.status === 401) { location.href = 'login.html'; throw new Error('signed out'); }
  if (!r.ok) throw new Error(d.error || ('Error ' + r.status));
  return d;
}
const when = ts => ts ? new Date(ts * 1000).toISOString().slice(0, 16).replace('T', ' ') : '';
const fmt = s => (DATA.sources.find(x => x.source === s) || {}).format || 'key';
async function act(fn, ok) { try { await fn(); if (ok) say(ok); await load(); } catch (e) { say(e.message, true); } }
function keyForm(orgId, source, label, after) {
  const f = el('form', 'keyform'); f.noValidate = true;
  const i = el('input'); i.type = 'password'; i.autocomplete = 'off'; i.placeholder = label + ' key (' + fmt(source) + ')'; i.setAttribute('aria-label', label + ' key');
  const b = el('button', 'primary', 'Save key'); b.type = 'submit';
  f.append(i, b);
  f.addEventListener('submit', ev => { ev.preventDefault(); const v = i.value.trim(); if (!v) { say('Paste the key first.', true); return; } act(() => api('api/keys/admin/set', { org_id: orgId, source, secret: v }).then(() => { i.value = ''; }), label + ' key saved. Everyone in that organisation can use it now.'); });
  return f;
}
function drawRequests() {
  const box = $('reqlist'); box.textContent = '';
  const open = DATA.requests.filter(r => !HIDE.has(r.org_id) && (r.status === 'pending' || r.status === 'approved'));
  $('reqcount').textContent = open.length ? String(open.length) : '';
  if (!DATA.requests.filter(q => !HIDE.has(q.org_id)).length) box.append(el('p', 'muted', 'No requests yet.'));
  for (const r of DATA.requests.filter(q => !HIDE.has(q.org_id))) {
    const row = el('div'), t = el('div', 't');
    t.append(el('b', '', r.label + ' for ' + r.org_name), el('div', 'muted', r.who + ' · ' + when(r.ts) + (r.note ? ' · ' + r.note : '')));
    const st = el('span', 'st ' + (r.status === 'done' ? 'active' : r.status === 'denied' ? 'locked' : 'trial'), { pending: 'new', approved: 'approved: add the key', denied: 'denied', done: 'key added' }[r.status]);
    const a = el('div', 'btns');
    if (r.status === 'pending') { const ok = el('button', 'primary', 'Approve'), no = el('button', '', 'Deny'); ok.type = no.type = 'button'; ok.onclick = () => act(() => api('api/keys/admin/decide', { id: r.id, action: 'approve' }), 'Approved. Add the key when you have it.'); no.onclick = () => act(() => api('api/keys/admin/decide', { id: r.id, action: 'deny' }), 'Denied.'); a.append(ok, no); }
    row.append(t, st, a);
    if (r.status === 'approved') row.append(keyForm(r.org_id, r.source, r.label));
    box.append(row);
  }
}
const PENCIL = 'M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4';
function iconBtn(path, title, fn) {
  const b = el('button', 'kicon'); b.type = 'button'; b.title = title; b.setAttribute('aria-label', title);
  const n = 'http://www.w3.org/2000/svg', v = document.createElementNS(n, 'svg'); v.setAttribute('viewBox', '0 0 24 24'); v.setAttribute('fill', 'none'); v.setAttribute('stroke', 'currentColor'); v.setAttribute('stroke-width', '1.9'); v.setAttribute('stroke-linecap', 'round'); v.setAttribute('stroke-linejoin', 'round'); v.setAttribute('aria-hidden', 'true');
  const p = document.createElementNS(n, 'path'); p.setAttribute('d', path); v.append(p); b.append(v); b.addEventListener('click', fn); return b;
}
const rowx = (row, name, run) => { const go = () => window.FelixaRowX && window.FelixaRowX(row, name, run); if (window.FelixaRowX) go(); else addEventListener('DOMContentLoaded', go); };
function drawOrgs() {                                // one row for each key: its name, whether it is in place, a pencil to change it and an x to remove it
  const box = $('orglist'); box.textContent = '';
  for (const o of DATA.orgs.filter(x => !HIDE.has(x.org_id))) {
    const d = el('details'); const s = el('summary', '', o.org_name + '  \u00b7  ' + o.sources.filter(x => x.connected).length + ' of ' + o.sources.length + ' keys');
    d.append(s);
    for (const x of o.sources) {
      const label = (DATA.sources.find(y => y.source === x.source) || {}).label || x.source, row = el('div', 'krow');
      const form = keyForm(o.org_id, x.source, label); form.hidden = true;
      row.append(el('b', '', label), el('span', 'st ' + (x.connected ? 'active' : 'trial'), x.connected ? 'key in place' : 'no key'), iconBtn(PENCIL, x.connected ? 'Change the key' : 'Add the key', () => { form.hidden = !form.hidden; if (!form.hidden) form.querySelector('input').focus(); }), form);
      if (x.connected) rowx(row, label + ' key of ' + o.org_name, () => api('api/keys/admin/set', { org_id: o.org_id, source: x.source, remove: true }).then(() => { say(label + ' key removed.'); return load(); }));
      d.append(row);
    }
    box.append(d);
  }
}
const KIND = { radar_source: 'Radar source', discord_bot: 'Discord bot', youtube: 'YouTube', reddit: 'Reddit', other: 'Other' };
async function drawMasterKeys() {                 // the keys the Master remembers: one list, each allowed per organization or workplace
  const box = $('mkeys'), msg = $('kmsg');
  const [kd, ov] = await Promise.all([api('api/keys'), api('api/overview')]);
  const orgs = await Promise.all(ov.organizations.filter(o => !o.removed && !o.archived && !o.personal).map(async o => ({ id: o.id, name: o.name, wps: (await api('api/orgs/' + o.id + '/workplaces')).workplaces })));
  $('mkcount').textContent = kd.keys.length || ''; box.textContent = '';
  if (!kd.keys.length) box.append(el('p', 'muted', 'No keys yet. Radar tells Hermit about each new key, or remember one below.'));
  for (const k of kd.keys) {
    const has = (o, w) => k.grants.some(g => g.org_id === o && g.workplace_id === w);
    const tick = (o, w, text) => { const l = el('label', 'tick'), cb = document.createElement('input'); cb.type = 'checkbox'; cb.checked = has(o, w); cb.setAttribute('aria-label', text);
      cb.addEventListener('change', async () => { try { await api('api/keys/grant', { id: k.id, org_id: o, workplace_id: w, allowed: cb.checked }); msg.textContent = 'Saved.'; drawMasterKeys(); } catch (e) { msg.textContent = e.message; cb.checked = !cb.checked; } });
      l.append(cb, ' ' + text); return l; };
    const row = el('div', 'wp'); row.style.cursor = 'default';
    const sec = el('code', 'sec'); sec.hidden = true;
    const show = el('button', '', 'Show key'); show.type = 'button'; show.addEventListener('click', async () => { try { sec.textContent = (await api('api/keys/reveal', { id: k.id })).secret; sec.hidden = false; } catch (e) { msg.textContent = e.message; } });
    const rev = el('button', '', k.revoked ? 'Restore' : 'Revoke'); rev.type = 'button'; rev.addEventListener('click', async () => { try { await api('api/keys/revoke', { id: k.id, revoked: !k.revoked }); drawMasterKeys(); } catch (e) { msg.textContent = e.message; } });
    const acts = el('div', 'row'); acts.append(show, rev);
    row.append(el('b', '', k.label), el('div', 'muted', (KIND[k.kind] || k.kind) + ' \u00b7 fingerprint ' + k.fingerprint + ' \u00b7 ' + (k.revoked ? 'Revoked' : k.grants.length ? 'Allowed for ' + k.grants.length : 'Not allowed anywhere yet') + ' \u00b7 last used ' + (k.last_used ? new Date(k.last_used * 1000).toLocaleString() : 'never')), acts, sec);
    for (const o of orgs) { const g = el('div', 'kg'); g.append(el('b', '', o.name), tick(o.id, 0, 'Whole organization'), ...o.wps.map(w => tick(o.id, w.id, w.name))); row.append(g); }
    box.append(row);
  }
}
$('kadd').addEventListener('click', async () => {
  try { await api('api/keys/add', { kind: $('kkind').value, label: $('klabel').value, secret: $('ksecret').value }); $('ksecret').value = ''; $('klabel').value = ''; $('kmsg').textContent = 'Remembered. Now allow it below.'; drawMasterKeys(); }
  catch (e) { $('kmsg').textContent = e.message; }
});
let HIDE = new Set();      // removed, archived and personal accounts have no place here
async function load() { const [d, ov] = await Promise.all([api('api/keys/admin'), api('api/overview')]); HIDE = new Set(ov.organizations.filter(o => o.removed || o.archived || o.personal).map(o => o.id)); DATA = d; drawRequests(); drawOrgs(); }
load().catch(e => say(e.message, true));
drawMasterKeys().catch(e => { if (e.message !== 'signed out') say('Could not load the remembered keys.', true); });
