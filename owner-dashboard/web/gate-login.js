(function () {
  var f = document.getElementById('f'), c = document.getElementById('code'), b = document.getElementById('go'), m = document.getElementById('msg');
  f.addEventListener('submit', function (e) {
    e.preventDefault();
    if (!c.value.trim()) { m.textContent = 'Type the code first.'; return; }
    b.disabled = true; m.textContent = '';
    fetch('/api/gate/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code: c.value, remember: document.getElementById('keep').checked }), credentials: 'same-origin' })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return [r, j]; }); })
      .then(function (a) {
        if (a[0].ok) { location.replace('/'); return; }
        m.textContent = a[1].message || 'That did not work. Try again.'; b.disabled = false; c.select();
      })
      .catch(function () { m.textContent = 'Could not reach the server. Try again.'; b.disabled = false; });
  });
})();
