const $ = id => document.getElementById(id);
let ticket = null;
async function post(url, body) {
  const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), credentials: 'same-origin'});
  let d = {}; try { d = await r.json(); } catch (e) {}
  if (!r.ok) throw new Error(d.error || 'Something went wrong');
  return d;
}
function fail(m) { $('err').textContent = m; $('err').hidden = false; }
async function run(btn, fn) { document.querySelector('.ttl').classList.add('busy'); btn.disabled = true; $('err').hidden = true; try { await fn(); } catch (e) { fail(e.message); } finally { btn.disabled = false; document.querySelector('.ttl').classList.remove('busy'); } }
$('f1').addEventListener('submit', e => { e.preventDefault(); run(e.submitter, async () => {
  const d = await post('/api/login', {email: $('email').value.trim(), password: $('pw').value});
  if (d.step === 'code') { ticket = d.ticket; $('f1').hidden = true; $('f2').hidden = false; decode($('title'), 'Check it is you'); $('code').focus(); }
  else location.href = '/';
}); });
$('f2').addEventListener('submit', e => { e.preventDefault(); run(e.submitter, async () => {
  await post('/api/login/code', {ticket, code: $('code').value.trim()}); location.href = '/';
}); });

/* the title letters scramble into code and decode left to right, like the Hermit app's welcome screen */
const GL = '01ABCDEF23456789#$%&*+=<>/?!@;:~^', rnd = () => GL[Math.floor(Math.random() * GL.length)];
function decode(el, text, ms = 800) {
  text = text || el.textContent; el.textContent = '';
  const sr = document.createElement('span'); sr.className = 'sr'; sr.textContent = text; el.append(sr);
  const vis = document.createElement('span'); vis.setAttribute('aria-hidden', 'true'); el.append(vis);
  const slots = [];
  text.split(' ').forEach((w, wi, a) => { const ws = document.createElement('span'); ws.className = 'ww';
    for (const ch of w) { const c = document.createElement('span'); c.className = 'wch'; c.textContent = ch; ws.append(c); slots.push({c, ch}); }
    vis.append(ws); if (wi < a.length - 1) vis.append(' '); });
  slots.forEach(s => s.w = s.c.getBoundingClientRect().width);            // each slot keeps the width of its real letter: nothing jumps
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const t0 = Date.now(), n = slots.length;
  slots.forEach((s, i) => { s.c.style.width = s.w + 'px'; s.c.className = 'wch wx'; s.c.textContent = rnd(); s.at = t0 + 300 + i / Math.max(1, n - 1) * ms * .82 + Math.random() * ms * .18; });
  const timer = setInterval(() => { let left = 0;
    slots.forEach(s => { if (s.done) return; if (Date.now() >= s.at) { s.done = true; s.c.textContent = s.ch; s.c.className = 'wch'; } else { left++; if (Math.random() < .55) s.c.textContent = rnd(); } });
    if (!left) clearInterval(timer); }, 45);
}
decode($('mh'), 'Master', 900); decode($('title'), 'Sign in', 700);

/* Face ID, Touch ID or Windows Hello: the device checks your face or finger and signs a one-time challenge. */
const b64 = {enc: b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''), dec: s => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0))};
(async () => {
  if (!window.PublicKeyCredential) return;
  try { const r = await fetch('/api/passkey/available'); if (!(await r.json()).enabled) return; } catch (e) { return; }
  $('face').hidden = false;
  $('face').addEventListener('click', () => run($('face'), async () => {
    const o = await post('/api/passkey/login/options', {});
    let cred;
    try { cred = await navigator.credentials.get({publicKey: {challenge: b64.dec(o.challenge), rpId: o.rpId, userVerification: 'required', timeout: o.timeout}}); }
    catch (e) { throw new Error('Face ID was cancelled or is not set up on this device.'); }
    const r = cred.response;
    await post('/api/passkey/login', {ticket: o.ticket, id: cred.id, clientDataJSON: b64.enc(r.clientDataJSON), authenticatorData: b64.enc(r.authenticatorData), signature: b64.enc(r.signature)});
    location.href = '/';
  }));
})();
