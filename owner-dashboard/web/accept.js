const $ = id => document.getElementById(id);
const token = new URLSearchParams(location.search).get('token') || '';
const fail = m => { $('err').textContent = m; $('err').hidden = false; };
async function post(url, body) {
  const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), credentials: 'same-origin'});
  let d = {}; try { d = await r.json(); } catch (e) {}
  if (!r.ok) throw new Error(d.error || 'Something went wrong'); return d;
}
(async () => {
  try {
    const r = await fetch('/api/invite/' + encodeURIComponent(token)); const d = await r.json();
    if (!r.ok) throw new Error(d.error);
    $('who').textContent = `${d.email} · ${d.organization}`; $('f1').hidden = false;
  } catch (e) { fail(e.message || 'This invitation is not valid any more'); }
})();
$('f1').addEventListener('submit', async e => {
  e.preventDefault(); $('err').hidden = true; e.submitter.disabled = true;
  try {
    const d = await post('/api/accept', {token, password: $('pw').value});
    $('f1').hidden = true; $('done').hidden = false; $('title').textContent = 'Account created'; if (d.secret) { $('key').value = d.secret; $('uri').href = d.uri; $('keyblock').hidden = false; $('plain').hidden = true; }
  } catch (er) { fail(er.message); e.submitter.disabled = false; }
});
