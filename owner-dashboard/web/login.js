const $ = id => document.getElementById(id);
/* Signing in from the Research Lab leads back to it. */
function onward() { try { const n = sessionStorage.getItem('hermit.next'); sessionStorage.removeItem('hermit.next'); if (n === 'research.html') return n; } catch (e) {} return './'; }
let ticket = null, typed = null;
async function post(url, body) {
  const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), credentials: 'same-origin'});
  let d = {}; try { d = await r.json(); } catch (e) {}
  if (!r.ok) throw new Error(d.error || 'Something went wrong');
  return d;
}
function fail(m) { $('err').className = 'error'; $('err').textContent = m; $('err').hidden = false; }
async function run(btn, fn) { document.querySelector('.ttl').classList.add('busy'); btn.disabled = true; $('err').hidden = true; try { await fn(); } catch (e) { fail(e.message); } finally { btn.disabled = false; document.querySelector('.ttl').classList.remove('busy'); } }
$('f1').addEventListener('submit', e => { e.preventDefault(); run(e.submitter, async () => {
  typed = {email: $('email').value.trim(), password: $('pw').value};
  const d = await post('api/login', {...typed, remember: $('keep').checked});
  if (d.step === 'code') { ticket = d.ticket; $('f1').hidden = true; $('f2').hidden = false; title('Check it is you'); $('code').focus(); }
  else { await remember(); location.href = onward(); }
}); });
$('fo').addEventListener('submit', e => { e.preventDefault(); run(e.submitter || $('fo').querySelector('button'), async () => {
  await post('api/login/owner-code', {code: $('ocode').value.trim(), remember: $('keep').checked}); await remember(); location.href = onward();
}); });
$('forgot').addEventListener('click', () => { $('f1').hidden = true; $('f3').hidden = false; $('femail').value = $('email').value; $('err').hidden = true; title('Forgot password', 700); $('femail').focus(); });
$('back').addEventListener('click', () => { $('f3').hidden = true; $('f1').hidden = false; $('err').hidden = true; title('Sign in', 600); });
$('f3').addEventListener('submit', e => { e.preventDefault(); run(e.submitter, async () => {
  const d = await post('api/forgot', {email: $('femail').value.trim()});
  $('f3').hidden = true; $('f1').hidden = false; title('Sign in', 600);
  $('err').className = 'note'; $('err').textContent = d.mail ? 'If that address has an account, a reset link is on its way. It works once, for 2 hours.' : 'E-mail is not set up yet, so no link can be sent. Sign in with Face ID, or ask Felixa to send you a reset link.'; $('err').hidden = false;
}); });
$('f2').addEventListener('submit', e => { e.preventDefault(); run(e.submitter, async () => {
  await post('api/login/code', {ticket, code: $('code').value.trim(), remember: $('keep').checked}); await remember(); location.href = onward();
}); });

/* the name Felixa Master stays; the steps after the first name themselves under it */
function title(t) { const s = $('step'), plain = t === 'Sign in'; s.hidden = plain; s.textContent = plain ? '' : t; }
title('Sign in');

/* Face ID, Touch ID or Windows Hello: the device checks your face or finger and signs a one-time challenge.
   The Face ID button shows only on a device where a passkey was added. The email box also offers the passkey by itself where the browser can. */
const b64 = {enc: b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''), dec: s => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0))};
let condAbort = null;
async function faceSignIn(conditional) {
  const o = await post('api/passkey/login/options', {});
  const opts = {publicKey: {challenge: b64.dec(o.challenge), rpId: o.rpId, userVerification: 'required', timeout: o.timeout}};
  if (conditional) { opts.mediation = 'conditional'; condAbort = new AbortController(); opts.signal = condAbort.signal; }
  let cred;
  try { cred = await navigator.credentials.get(opts); }
  catch (e) { if (conditional) return false; throw new Error('No passkey was used. If this device has none yet, sign in with your password first, then choose Set up in the box that appears.'); }
  if (!cred) return false;
  const r = cred.response;
  await post('api/passkey/login', {ticket: o.ticket, id: cred.id, clientDataJSON: b64.enc(r.clientDataJSON), authenticatorData: b64.enc(r.authenticatorData), signature: b64.enc(r.signature), remember: $('keep').checked});
  try { localStorage.setItem('hermit.face', '1'); } catch (e) {}
  location.href = onward();
  return true;
}
(async () => {
  if (!window.PublicKeyCredential) return;
  try { const r = await fetch('api/passkey/available'); if (!(await r.json()).enabled) return; } catch (e) { return; }
  $('face').hidden = false; $('face').addEventListener('click', () => { if (condAbort) condAbort.abort(); run($('face'), () => faceSignIn(false)); });
  try {
    if (PublicKeyCredential.isConditionalMediationAvailable && await PublicKeyCredential.isConditionalMediationAvailable()) {
      try { await faceSignIn(true); } catch (e) {}                                                       // waits quietly; the browser shows the passkey under the email box
    }
  } catch (e) {}
})();

/* Ask the browser to save the password (Chrome and Android; other browsers offer it from the form itself). It never holds the sign-in up. */
async function remember() {
  try { if (typed && window.PasswordCredential && navigator.credentials.store) await Promise.race([navigator.credentials.store(new PasswordCredential({id: typed.email, password: typed.password, name: typed.email})), new Promise(r => setTimeout(r, 400))]); } catch (e) {}
}
