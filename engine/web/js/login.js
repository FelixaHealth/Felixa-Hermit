// The sign-in page of a private copy: sends the access code, then opens the app. Nothing is kept in the page.
const form = document.getElementById('login-form'), err = document.getElementById('login-err'), box = document.getElementById('code');
form.addEventListener('submit', async (e) => {
  e.preventDefault(); err.textContent = '';
  try {
    const r = await fetch('/api/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code: box.value }) });
    if (r.ok) { location.replace('/'); return; }
    const j = await r.json().catch(() => ({}));
    err.textContent = j.message || 'That did not work. Try again.'; box.value = ''; box.focus();
  } catch { err.textContent = 'No answer. Check the connection and try again.'; }
});
