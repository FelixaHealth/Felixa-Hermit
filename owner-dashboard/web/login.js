const $ = id => document.getElementById(id);
let ticket = null;
async function post(url, body) {
  const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), credentials: 'same-origin'});
  let d = {}; try { d = await r.json(); } catch (e) {}
  if (!r.ok) throw new Error(d.error || 'Something went wrong');
  return d;
}
function fail(m) { $('err').textContent = m; $('err').hidden = false; }
async function run(btn, fn) { btn.disabled = true; $('err').hidden = true; try { await fn(); } catch (e) { fail(e.message); } finally { btn.disabled = false; } }
$('f1').addEventListener('submit', e => { e.preventDefault(); run(e.submitter, async () => {
  const d = await post('/api/login', {email: $('email').value.trim(), password: $('pw').value});
  if (d.step === 'code') { ticket = d.ticket; $('f1').hidden = true; $('f2').hidden = false; $('title').textContent = 'Check it is you'; $('code').focus(); }
  else location.href = '/';
}); });
$('f2').addEventListener('submit', e => { e.preventDefault(); run(e.submitter, async () => {
  await post('/api/login/code', {ticket, code: $('code').value.trim()}); location.href = '/';
}); });
