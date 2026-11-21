const $ = id => document.getElementById(id);
$('f').addEventListener('submit', async e => {
  e.preventDefault(); $('err').hidden = $('ok').hidden = true; e.submitter.disabled = true;
  try {
    const r = await fetch('/api/password', {method: 'POST', headers: {'Content-Type': 'application/json'}, credentials: 'same-origin', body: JSON.stringify({current: $('cur').value, new: $('new').value})});
    const d = await r.json().catch(() => ({}));
    if (r.status === 401) { location.href = '/login.html'; return; }
    if (!r.ok) throw new Error(d.error || 'Something went wrong');
    $('ok').hidden = false; $('f').reset();
  } catch (er) { $('err').textContent = er.message; $('err').hidden = false; }
  e.submitter.disabled = false;
});
