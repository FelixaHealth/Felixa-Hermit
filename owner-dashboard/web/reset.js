const $ = id => document.getElementById(id);
const q = new URLSearchParams(location.search), token = q.get('token') || '';
/* A link from Hermit or Phantom (app=hermit or app=phantom) shows that app and ends at its sign-in page; Master's own link (no app) stays as it was. */
const APP = {hermit: ['Hermit', 'hermit-logo.png', 'https://www.felixahealth.com/hermit/app/'], phantom: ['Phantom', 'phantom-logo.png', 'https://www.felixahealth.com/phantom/app/']}[q.get('app')];
if (APP) { if ($('logo')) $('logo').setAttribute('aria-label', 'Felixa ' + APP[0]); $('title').textContent = 'Reset your ' + APP[0] + ' password'; document.title = 'Reset password · Felixa ' + APP[0]; $('signin').href = APP[2]; $('signin').textContent = 'Go to ' + APP[0] + ' sign in'; }
const fail = m => { $('err').textContent = m; $('err').hidden = false; };
async function post(url, body) {
  const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), credentials: 'same-origin'});
  let d = {}; try { d = await r.json(); } catch (e) {}
  if (!r.ok) throw new Error(d.error || 'Something went wrong'); return d;
}
(async () => {
  try {
    const r = await fetch('api/reset/' + encodeURIComponent(token)); const d = await r.json();
    if (!r.ok) throw new Error(d.error);
    $('who').textContent = d.email; $('f1').hidden = false;
  } catch (e) { fail(e.message || 'This invitation is not valid any more'); }
})();
$('f1').addEventListener('submit', async e => {
  e.preventDefault(); $('err').hidden = true; e.submitter.disabled = true;
  try {
    const d = await post('api/reset', {token, password: $('pw').value});
    $('f1').hidden = true; $('done').hidden = false; $('title').textContent = APP ? 'Password saved' : 'Sign-in reset'; if (d.secret) { $('key').value = d.secret; $('uri').href = d.uri; $('keyblock').hidden = false; $('plain').hidden = true; }
  } catch (er) { fail(er.message); e.submitter.disabled = false; }
});
